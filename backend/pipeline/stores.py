"""Thin adapters around PostgreSQL, S3-compatible storage, Redis and RabbitMQ."""

from __future__ import annotations

import io
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pika
import psycopg
import redis
from minio import Minio
from psycopg.rows import dict_row

from backend.pipeline import config


# ---------- PostgreSQL ----------
def connect_db() -> psycopg.Connection:
    return psycopg.connect(config.DATABASE_URL, row_factory=dict_row, connect_timeout=5)


def init_schema() -> None:
    with connect_db() as db:
        db.execute("SELECT pg_advisory_xact_lock(42)")  # API and workers may start together
        db.execute((Path(__file__).parent / "schema.sql").read_text())


def save_result(db: psycopg.Connection, scan_id: uuid.UUID, result: dict, from_cache: bool) -> None:
    """Store the result and close the scan in one transaction. Safe to repeat."""
    with db.transaction():
        db.execute(
            """INSERT INTO scan_results
               (scan_id, verdict, confidence, heatmap_png, model_version, inference_ms, from_cache)
               VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (scan_id) DO NOTHING""",
            (scan_id, result["verdict"], result["confidence"], result["heatmap_png"],
             result["model_version"], result["inference_ms"], from_cache),
        )
        db.execute("UPDATE scans SET status = 'done', finished_at = now() WHERE id = %s", (scan_id,))


# ---------- photo storage (temporary) ----------
class PhotoStore:
    def __init__(self) -> None:
        self.s3 = Minio(config.S3_ENDPOINT, access_key=config.S3_ACCESS_KEY,
                        secret_key=config.S3_SECRET_KEY, secure=False, region="us-east-1")
        if not self.s3.bucket_exists(config.PHOTO_BUCKET):
            self.s3.make_bucket(config.PHOTO_BUCKET)

    def put(self, scan_id: uuid.UUID, data: bytes) -> None:
        self.s3.put_object(config.PHOTO_BUCKET, str(scan_id), io.BytesIO(data), len(data))

    def get(self, scan_id: uuid.UUID) -> bytes:
        response = self.s3.get_object(config.PHOTO_BUCKET, str(scan_id))
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    def delete(self, scan_id: uuid.UUID) -> None:
        self.s3.remove_object(config.PHOTO_BUCKET, str(scan_id))  # no error if already gone

    def count(self) -> int:
        return sum(1 for _ in self.s3.list_objects(config.PHOTO_BUCKET))

    def expired(self, max_age_seconds: int) -> list[uuid.UUID]:
        limit = datetime.now(timezone.utc) - timedelta(seconds=max_age_seconds)
        return [uuid.UUID(o.object_name) for o in self.s3.list_objects(config.PHOTO_BUCKET)
                if o.last_modified <= limit]


# ---------- result cache ----------
class ResultCache:
    """Keyed by photo hash AND model version, so a new model never serves old verdicts."""

    def __init__(self) -> None:
        self.redis = redis.Redis.from_url(config.REDIS_URL, socket_timeout=1, socket_connect_timeout=1)

    @staticmethod
    def _key(sha256: str) -> str:
        return f"scan:{config.MODEL_VERSION}:{sha256}"

    def get(self, sha256: str) -> dict | None:
        try:
            raw = self.redis.get(self._key(sha256))
        except redis.RedisError:
            return None  # the cache is optional: treat an outage as a miss
        if raw is None:
            return None
        data = json.loads(raw)
        data["heatmap_png"] = bytes.fromhex(data["heatmap_png"])
        return data

    def put(self, sha256: str, result: dict) -> None:
        data = {**result, "heatmap_png": result["heatmap_png"].hex()}
        try:
            self.redis.setex(self._key(sha256), config.CACHE_TTL_SECONDS, json.dumps(data))
        except redis.RedisError:
            pass


# ---------- job queue ----------
def open_channel() -> tuple[pika.BlockingConnection, pika.adapters.blocking_connection.BlockingChannel]:
    connection = pika.BlockingConnection(pika.URLParameters(config.RABBITMQ_URL))
    channel = connection.channel()
    channel.queue_declare(config.SCAN_QUEUE, durable=True)
    return connection, channel


class QueueFull(Exception):
    pass


def publish_job(scan_id: uuid.UUID) -> None:
    """Send only the scan ID. Raises if the broker does not confirm the message."""
    connection, channel = open_channel()
    try:
        depth = channel.queue_declare(config.SCAN_QUEUE, passive=True).method.message_count
        if depth >= config.MAX_QUEUE_DEPTH:
            raise QueueFull
        channel.confirm_delivery()
        channel.basic_publish("", config.SCAN_QUEUE, str(scan_id).encode(),
                              pika.BasicProperties(delivery_mode=2), mandatory=True)
    finally:
        connection.close()
