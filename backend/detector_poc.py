"""PyTorch EfficientNet-B0 + Grad-CAM Proof-of-Concept detector."""

from __future__ import annotations

import base64
import io
import time
from dataclasses import dataclass
from typing import Tuple

import numpy as np
import timm
import torch
from PIL import Image
from pytorch_grad_cam import GradCAM
from pytorch_grad_cam.utils.image import show_cam_on_image
from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget
from torchvision import transforms

INPUT_SIZE = (224, 224)


@dataclass
class DetectionResult:
    verdict: str
    confidence: float
    inference_ms: float
    gradcam_png_base64: str


def apply_jpeg_compression(image: Image.Image, quality: int = 70) -> Image.Image:
    """Re-encode an RGB PIL image at a given JPEG quality (e.g., Q70) in memory."""
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    with Image.open(buf) as compressed:
        return compressed.convert("RGB")


class VeriFramePoCDetector:
    """CPU-friendly EfficientNet-B0 detector with Grad-CAM heatmap generation."""

    def __init__(self, pretrained: bool = False) -> None:
        self.device = torch.device("cpu")
        self.model = timm.create_model(
            "efficientnet_b0", pretrained=pretrained, num_classes=2
        ).to(self.device)
        self.model.eval()
        self.target_layers = [self.model.conv_head]
        self.cam = GradCAM(model=self.model, target_layers=self.target_layers)
        self.preprocess = transforms.Compose(
            [
                transforms.Resize(INPUT_SIZE),
                transforms.ToTensor(),
                transforms.Normalize(
                    mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]
                ),
            ]
        )

    def predict_and_explain(self, image: Image.Image) -> DetectionResult:
        """Run EfficientNet-B0 inference + Grad-CAM overlay on CPU."""
        start = time.perf_counter()

        rgb_resized = image.convert("RGB").resize(INPUT_SIZE)
        rgb_float = np.asarray(rgb_resized, dtype=np.float32) / 255.0
        input_tensor = self.preprocess(image.convert("RGB")).unsqueeze(0).to(self.device)

        with torch.no_grad():
            logits = self.model(input_tensor)
            probs = torch.softmax(logits, dim=1)[0]
            pred_idx = int(torch.argmax(probs).item())
            confidence = float(probs[pred_idx].item())

        # Grad-CAM requires gradients through the target convolutional layer
        grayscale_cam = self.cam(
            input_tensor=input_tensor,
            targets=[ClassifierOutputTarget(pred_idx)],
        )[0]
        overlay_uint8 = show_cam_on_image(rgb_float, grayscale_cam, use_rgb=True)
        overlay_img = Image.fromarray(overlay_uint8)

        png_buf = io.BytesIO()
        overlay_img.save(png_buf, format="PNG")
        gradcam_b64 = base64.b64encode(png_buf.getvalue()).decode("ascii")

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        verdict = "AI-Generated" if pred_idx == 1 else "Authentic"

        return DetectionResult(
            verdict=verdict,
            confidence=round(confidence, 4),
            inference_ms=round(elapsed_ms, 2),
            gradcam_png_base64=gradcam_b64,
        )
