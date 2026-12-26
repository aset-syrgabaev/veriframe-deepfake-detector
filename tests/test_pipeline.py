"""Integration tests for the queue pipeline. They need the services from compose.yml;
without them the whole module is skipped."""

import io
import os
import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

os.environ.setdefault("JWT_SECRET", "test-only-secret-with-at-least-32-chars")
os.environ["SCAN_QUEUE"] = f"test_{uuid.uuid4().hex[:8]}"

from backend.pipeline import config, stores, worker  # noqa: E402

try:
    stores.connect_db().close()
    stores.open_channel()[0].close()
    stores.PhotoStore()
    stores.ResultCache().redis.ping()
except Exception as exc:  # pragma: no cover
    pytest.skip(f"services not running: {type(exc).__name__}", allow_module_level=True)

from backend.pipeline.api import app  # noqa: E402
from backend.pipeline.detector import Detector  # noqa: E402

PASSWORD = "correct-horse-1"


def photo() -> bytes:
    pixels = np.random.default_rng().integers(0, 256, (120, 160, 3), np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, "JPEG")
    return buffer.getvalue()


@pytest.fixture(scope="module")
def detector():
    return Detector()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    connection, channel = stores.open_channel()
    channel.queue_delete(config.SCAN_QUEUE)
    connection.close()


@pytest.fixture
def parts():
    db = stores.connect_db()
    db.autocommit = True
    yield db, stores.PhotoStore(), stores.ResultCache()
    db.close()


@pytest.fixture
def headers(client):
    return new_user(client)


def new_user(client) -> dict:
    body = {"email": f"{uuid.uuid4().hex}@example.com", "password": PASSWORD}
    assert client.post("/api/v2/auth/register", json=body).status_code == 201
    token = client.post("/api/v2/auth/login", json=body).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def upload(client, headers, data):
    return client.post("/api/v2/scans", headers=headers, files={"file": ("p.jpg", data, "image/jpeg")})


def photo_exists(photos, scan_id) -> bool:
    return any(o.object_name == str(scan_id) for o in photos.s3.list_objects(config.PHOTO_BUCKET))


def test_core_scenario_upload_process_result(client, headers, parts, detector):
    response = upload(client, headers, photo())
    assert response.status_code == 202
    scan_id = uuid.UUID(response.json()["scan_id"])
    assert photo_exists(parts[1], scan_id)

    assert worker.process(scan_id, *parts, detector) == "done"

    scan = client.get(f"/api/v2/scans/{scan_id}", headers=headers).json()
    assert scan["status"] == "done"
    assert scan["verdict"] in {"Authentic", "AI-Generated"}
    assert 0 <= scan["confidence"] <= 1
    assert scan["heatmap_png_base64"] and scan["disclaimer"]
    assert not photo_exists(parts[1], scan_id)
    assert len(client.get("/api/v2/scans", headers=headers).json()) == 1


def test_redelivered_job_creates_no_second_result(client, headers, parts, detector):
    scan_id = uuid.UUID(upload(client, headers, photo()).json()["scan_id"])
    assert worker.process(scan_id, *parts, detector) == "done"
    assert worker.process(scan_id, *parts, detector) == "skipped"
    count = parts[0].execute("SELECT count(*) n FROM scan_results WHERE scan_id = %s", (scan_id,)).fetchone()
    assert count["n"] == 1


def test_job_that_always_crashes_ends_failed_and_photo_is_deleted(client, headers, parts):
    class Broken:
        def analyse(self, image):
            raise RuntimeError("model crashed")

    scan_id = uuid.UUID(upload(client, headers, photo()).json()["scan_id"])
    for _ in range(config.MAX_ATTEMPTS):
        with pytest.raises(RuntimeError):
            worker.process(scan_id, *parts, Broken())
    assert worker.process(scan_id, *parts, Broken()) == "failed"
    assert not photo_exists(parts[1], scan_id)


def test_same_photo_is_answered_from_cache(client, headers, parts, detector):
    data = photo()
    scan_id = uuid.UUID(upload(client, headers, data).json()["scan_id"])
    worker.process(scan_id, *parts, detector)
    second = upload(client, headers, data)
    assert second.status_code == 200
    scan = client.get(f"/api/v2/scans/{second.json()['scan_id']}", headers=headers).json()
    assert scan["status"] == "done" and scan["from_cache"] is True


def test_other_user_cannot_read_or_delete_a_scan(client, headers):
    scan_id = upload(client, headers, photo()).json()["scan_id"]
    stranger = new_user(client)
    assert client.get(f"/api/v2/scans/{scan_id}", headers=stranger).status_code == 404
    assert client.delete(f"/api/v2/scans/{scan_id}", headers=stranger).status_code == 404


def test_deleting_a_scan_removes_the_photo(client, headers, parts):
    scan_id = upload(client, headers, photo()).json()["scan_id"]
    assert client.delete(f"/api/v2/scans/{scan_id}", headers=headers).status_code == 204
    assert not photo_exists(parts[1], scan_id)


def test_full_queue_returns_503_and_keeps_nothing(client, headers, parts, monkeypatch):
    monkeypatch.setattr(config, "MAX_QUEUE_DEPTH", 0)
    before = parts[1].count()
    assert upload(client, headers, photo()).status_code == 503
    assert parts[1].count() == before
    assert client.get("/api/v2/scans", headers=headers).json() == []


def test_sweeper_deletes_forgotten_photos(client, headers, parts):
    scan_id = uuid.UUID(upload(client, headers, photo()).json()["scan_id"])
    worker.sweep(parts[0], parts[1], max_age_seconds=-5)
    assert not photo_exists(parts[1], scan_id)
    assert client.get(f"/api/v2/scans/{scan_id}", headers=headers).json()["status"] == "failed"


def test_api_sweeps_without_a_running_detector(client, headers, parts, monkeypatch):
    from backend.pipeline import api

    class RunOnce:
        calls = 0

        def wait(self, _seconds):
            self.calls += 1
            return self.calls > 1

    monkeypatch.setattr(api, "sweep", lambda db, photos: worker.sweep(db, photos, max_age_seconds=-5))
    scan_id = uuid.UUID(upload(client, headers, photo()).json()["scan_id"])
    api.sweep_loop(parts[1], RunOnce())
    assert not photo_exists(parts[1], scan_id)


@pytest.mark.parametrize("header", [{}, {"Authorization": "Bearer nonsense"}])
def test_scan_requires_a_valid_token(client, header):
    assert upload(client, header, photo()).status_code == 401
