"""Tests for EfficientNet-B0 + Grad-CAM PoC detector."""

import base64
import io

from PIL import Image

from backend.detector_poc import VeriFramePoCDetector, apply_jpeg_compression


def test_jpeg_q70_compression_preserves_rgb() -> None:
    img = Image.new("RGB", (128, 128), color=(40, 90, 160))
    compressed = apply_jpeg_compression(img, quality=70)
    assert compressed.mode == "RGB"
    assert compressed.size == (128, 128)


def test_detector_poc_returns_verdict_and_gradcam() -> None:
    detector = VeriFramePoCDetector(pretrained=False)
    img = Image.new("RGB", (256, 256), color=(200, 100, 50))
    res = detector.predict_and_explain(img)

    assert res.verdict in {"Authentic", "AI-Generated"}
    assert 0.0 <= res.confidence <= 1.0
    assert res.inference_ms > 0.0

    decoded_png = base64.b64decode(res.gradcam_png_base64)
    with Image.open(io.BytesIO(decoded_png)) as cam_img:
        assert cam_img.format == "PNG"
        assert cam_img.size == (224, 224)
