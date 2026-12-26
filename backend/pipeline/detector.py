"""Detector used by the worker: verdict plus a heatmap that contains no photo pixels."""

from __future__ import annotations

import io
import time

import numpy as np
import torch
from PIL import Image
from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget

from backend.detector_poc import VeriFramePoCDetector
from backend.pipeline import config


class Detector(VeriFramePoCDetector):
    def analyse(self, image: Image.Image) -> dict:
        start = time.perf_counter()
        tensor = self.preprocess(image.convert("RGB")).unsqueeze(0)
        with torch.no_grad():
            probs = torch.softmax(self.model(tensor), dim=1)[0]
        label = int(probs.argmax())
        mask = self.cam(input_tensor=tensor, targets=[ClassifierOutputTarget(label)])[0]
        buffer = io.BytesIO()
        Image.fromarray((mask * 255).astype(np.uint8), mode="L").save(buffer, "PNG")
        return {
            "verdict": "AI-Generated" if label == 1 else "Authentic",
            "confidence": round(float(probs[label]), 4),
            "heatmap_png": buffer.getvalue(),
            "model_version": config.MODEL_VERSION,
            "inference_ms": round((time.perf_counter() - start) * 1000, 2),
        }
