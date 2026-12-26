"""Upload validation and zero-retention temporary file guard (OWASP-aligned)."""

from __future__ import annotations

import io
import os
import tempfile
from contextlib import contextmanager
from typing import Iterator, Tuple

from PIL import Image, UnidentifiedImageError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB limit (SC4)
MAX_PIXELS = 40_000_000  # decompression-bomb limit (BR-01), checked before decoding
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}


class UploadValidationError(Exception):
    """Raised when an uploaded file fails security, size, or format checks."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_image_bytes(
    raw_bytes: bytes,
    content_type: str | None = None,
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> Tuple[Image.Image, str]:
    """Validate image size, MIME type, and Pillow decoding integrity.

    Returns a decoded RGB PIL.Image and the detected format name.
    """
    if not raw_bytes:
        raise UploadValidationError("Empty file uploaded.", status_code=400)

    if len(raw_bytes) > max_bytes:
        raise UploadValidationError(
            f"File exceeds {max_bytes // (1024 * 1024)} MB limit.", status_code=413
        )

    if content_type and content_type.lower() not in ALLOWED_CONTENT_TYPES:
        raise UploadValidationError(
            f"Unsupported media type '{content_type}'. Allowed: JPG, PNG, WebP.",
            status_code=415,
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            if img.width * img.height > MAX_PIXELS:
                raise UploadValidationError("Image exceeds 40 megapixels.", status_code=413)
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise UploadValidationError(
                    f"Unsupported image format '{fmt}'. Allowed: JPEG, PNG, WEBP.",
                    status_code=415,
                )
            rgb_image = img.convert("RGB")
            return rgb_image, fmt
    except UploadValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise UploadValidationError("Image exceeds 40 megapixels.", status_code=413) from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise UploadValidationError(
            f"Corrupted or unreadable image file: {exc}", status_code=400
        ) from exc


@contextmanager
def zero_retention_temp_file(raw_bytes: bytes, suffix: str = ".img") -> Iterator[str]:
    """Write bytes to a temporary file and guarantee immediate deletion on exit."""
    fd, temp_path = tempfile.mkstemp(prefix="veriframe_", suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw_bytes)
        yield temp_path
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
