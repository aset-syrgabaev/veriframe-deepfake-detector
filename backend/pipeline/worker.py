"""AI detector worker. Run:  python -m backend.pipeline.worker"""

from __future__ import annotations

import io
import logging
import os
import time
import uuid

from PIL import Image

from backend.pipeline import config, stores

log = logging.getLogger("worker")


def process(scan_id: uuid.UUID, db, photos: stores.PhotoStore, cache: stores.ResultCache, detector) -> str:
    """Handle one job and return the final scan status. May run twice for the same ID."""
    with db.transaction():
        scan = db.execute(
            """UPDATE scans SET status = 'processing', attempts = attempts + 1
               WHERE id = %s AND status IN ('queued', 'processing') RETURNING sha256, attempts""",
            (scan_id,),
        ).fetchone()
    if scan is None:  # already finished (crash after commit) or deleted by the user
        photos.delete(scan_id)
        return "skipped"
    if scan["attempts"] > config.MAX_ATTEMPTS:
        return fail(scan_id, db, photos)

    image = Image.open(io.BytesIO(photos.get(scan_id)))
    result = detector.analyse(image)
    time.sleep(float(os.getenv("POC_EXTRA_WORK_SECONDS", "0")))  # only for the kill test
    stores.save_result(db, scan_id, result, from_cache=False)
    photos.delete(scan_id)
    cache.put(scan["sha256"], result)
    return "done"


def fail(scan_id: uuid.UUID, db, photos: stores.PhotoStore) -> str:
    with db.transaction():
        db.execute("UPDATE scans SET status = 'failed', finished_at = now() WHERE id = %s", (scan_id,))
    photos.delete(scan_id)
    return "failed"


def sweep(db, photos: stores.PhotoStore, max_age_seconds: int = config.PHOTO_TTL_SECONDS) -> int:
    """Privacy safety net: close stale scans and delete any photo older than the limit."""
    expired = photos.expired(max_age_seconds)
    for scan_id in expired:
        with db.transaction():
            db.execute("""UPDATE scans SET status = 'failed', finished_at = now()
                          WHERE id = %s AND status IN ('queued', 'processing')""", (scan_id,))
        photos.delete(scan_id)
    return len(expired)


def main() -> None:
    from backend.pipeline.detector import Detector

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    logging.getLogger("pika").setLevel(logging.WARNING)
    stores.init_schema()
    db = stores.connect_db()
    db.autocommit = True
    photos, cache, detector = stores.PhotoStore(), stores.ResultCache(), Detector()
    _, channel = stores.open_channel()
    channel.basic_qos(prefetch_count=1)  # one job at a time, the rest stay in the queue

    def on_message(ch, method, _properties, body: bytes) -> None:
        scan_id = uuid.UUID(body.decode())
        try:
            log.info("%s %s", scan_id, process(scan_id, db, photos, cache, detector))
        except Exception:
            log.exception("%s attempt failed, job returns to the queue", scan_id)
            ch.basic_nack(method.delivery_tag, requeue=True)
            return
        ch.basic_ack(method.delivery_tag)  # only after the result is stored and the photo deleted

    channel.basic_consume(config.SCAN_QUEUE, on_message)
    log.info("ready")
    while True:
        channel.connection.process_data_events(time_limit=30)
        sweep(db, photos)


if __name__ == "__main__":
    main()
