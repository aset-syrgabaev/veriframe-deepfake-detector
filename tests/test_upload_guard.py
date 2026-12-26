"""Boundary and security tests for upload_guard (Jorgensen Ch. 5-6)."""

import io
import os

import pytest
from PIL import Image

from backend.upload_guard import (
    MAX_UPLOAD_BYTES,
    UploadValidationError,
    validate_image_bytes,
    zero_retention_temp_file,
)


def _encode_image(fmt: str, size=(64, 64)) -> bytes:
    img = Image.new("RGB", size, color=(120, 180, 200))
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.mark.parametrize("fmt,mime", [("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")])
def test_valid_image_formats_accepted(fmt: str, mime: str) -> None:
    raw = _encode_image(fmt)
    img, detected = validate_image_bytes(raw, content_type=mime)
    assert img.mode == "RGB"
    assert detected == fmt


def test_empty_file_rejected() -> None:
    with pytest.raises(UploadValidationError) as exc:
        validate_image_bytes(b"", content_type="image/jpeg")
    assert exc.value.status_code == 400


def test_oversized_file_rejected() -> None:
    oversized = b"x" * (MAX_UPLOAD_BYTES + 1)
    with pytest.raises(UploadValidationError) as exc:
        validate_image_bytes(oversized, content_type="image/jpeg")
    assert exc.value.status_code == 413


def test_unsupported_mime_rejected() -> None:
    raw = _encode_image("PNG")
    with pytest.raises(UploadValidationError) as exc:
        validate_image_bytes(raw, content_type="application/pdf")
    assert exc.value.status_code == 415


def test_corrupted_bytes_rejected() -> None:
    with pytest.raises(UploadValidationError) as exc:
        validate_image_bytes(b"not-a-real-image-header", content_type="image/jpeg")
    assert exc.value.status_code == 400


def test_zero_retention_temp_file_deleted() -> None:
    raw = _encode_image("JPEG")
    captured_path = ""
    with zero_retention_temp_file(raw, suffix=".jpg") as path:
        captured_path = path
        assert os.path.exists(path)
    assert not os.path.exists(captured_path)
