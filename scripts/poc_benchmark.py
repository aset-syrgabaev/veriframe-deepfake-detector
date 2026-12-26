"""Executable PoC benchmark for VeriFrame PA2: CPU latency & zero-retention check."""

from __future__ import annotations

import json
import os
import statistics
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.detector_poc import VeriFramePoCDetector, apply_jpeg_compression
from backend.upload_guard import validate_image_bytes, zero_retention_temp_file


def make_synthetic_image(width: int, height: int, seed: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    arr = rng.integers(0, 256, size=(height, width, 3), dtype=np.uint8)
    return Image.fromarray(arr, mode="RGB")


def main() -> None:
    detector = VeriFramePoCDetector(pretrained=False)

    # Warmup pass (excluded from steady-state timing)
    warmup_img = make_synthetic_image(256, 256, seed=0)
    _ = detector.predict_and_explain(warmup_img)

    resolutions = [(224, 224), (512, 512), (1024, 1024)]
    latencies_ms = []
    temp_leaks = 0

    for idx in range(9):
        w, h = resolutions[idx % len(resolutions)]
        img = make_synthetic_image(w, h, seed=idx + 1)
        compressed = apply_jpeg_compression(img, quality=70)

        import io
        buf = io.BytesIO()
        compressed.save(buf, format="JPEG", quality=70)
        raw_bytes = buf.getvalue()

        validated_img, _ = validate_image_bytes(raw_bytes, content_type="image/jpeg")
        with zero_retention_temp_file(raw_bytes, suffix=".jpg") as tmp_path:
            res = detector.predict_and_explain(validated_img)
            latencies_ms.append(res.inference_ms)
        if os.path.exists(tmp_path):
            temp_leaks += 1

    summary = {
        "samples": len(latencies_ms),
        "resolutions_tested": [f"{w}x{h}" for w, h in resolutions],
        "mean_ms": round(statistics.mean(latencies_ms), 2),
        "min_ms": round(min(latencies_ms), 2),
        "max_ms": round(max(latencies_ms), 2),
        "target_ms": 2000.0,
        "sc3_cpu_latency_passed": statistics.mean(latencies_ms) <= 2000.0,
        "temp_files_leaked": temp_leaks,
        "sc4_zero_retention_passed": temp_leaks == 0,
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
