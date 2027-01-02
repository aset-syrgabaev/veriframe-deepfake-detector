"""Regression test: a tiny file that decodes to a huge image must be rejected (T-04)."""

import struct
import zlib

import pytest

from backend.upload_guard import UploadValidationError, validate_image_bytes


def png_bomb(side: int) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    packer = zlib.compressobj(9)
    row = b"\0" * (side // 8 + 2)
    pixels = b"".join(packer.compress(row) for _ in range(side)) + packer.flush()
    header = struct.pack(">IIBBBBB", side, side, 1, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


@pytest.mark.parametrize("side", [9_400, 15_000])
def test_decompression_bomb_rejected_413(side: int) -> None:
    data = png_bomb(side)
    assert len(data) < 100_000
    with pytest.raises(UploadValidationError) as exc:
        validate_image_bytes(data, content_type="image/png")
    assert exc.value.status_code == 413
