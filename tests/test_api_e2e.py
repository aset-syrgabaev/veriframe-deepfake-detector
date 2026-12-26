"""Thin end-to-end API tests for VeriFrame FastAPI service."""

import io

from fastapi.testclient import TestClient
from PIL import Image

from backend.app import app

client = TestClient(app)


def _sample_jpeg_bytes() -> bytes:
    img = Image.new("RGB", (160, 160), color=(90, 140, 210))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _auth_header() -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "analyst@astanait.edu.kz", "password": "veriframe2026"},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_endpoint() -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_unauthenticated_scan_rejected() -> None:
    resp = client.post(
        "/api/v1/scan",
        files={"file": ("sample.jpg", _sample_jpeg_bytes(), "image/jpeg")},
    )
    assert resp.status_code == 401


def test_authenticated_scan_succeeds_and_purges_temp_file() -> None:
    headers = _auth_header()
    resp = client.post(
        "/api/v1/scan",
        headers=headers,
        files={"file": ("sample.jpg", _sample_jpeg_bytes(), "image/jpeg")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["verdict"] in {"Authentic", "AI-Generated"}
    assert body["temp_files_remaining"] == 0
    assert len(body["gradcam_png_base64"]) > 100

    history_resp = client.get("/api/v1/history", headers=headers)
    assert history_resp.status_code == 200
    assert len(history_resp.json()) >= 1


def test_corrupt_upload_rejected_400() -> None:
    headers = _auth_header()
    resp = client.post(
        "/api/v1/scan",
        headers=headers,
        files={"file": ("bad.jpg", b"corrupt-bytes", "image/jpeg")},
    )
    assert resp.status_code == 400
