"""Thin end-to-end FastAPI application for VeriFrame (PA2)."""

from __future__ import annotations

import hashlib
import hmac
import os
import tempfile
from datetime import datetime, timezone
from typing import Dict, List

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.detector_poc import VeriFramePoCDetector
from backend.upload_guard import (
    UploadValidationError,
    validate_image_bytes,
    zero_retention_temp_file,
)

APP_SECRET = os.environ.get("VERIFRAME_SECRET", "veriframe-pa2-dev-secret")
DEMO_USERS = {"analyst@astanait.edu.kz": "veriframe2026"}

app = FastAPI(title="VeriFrame Deepfake Detector API", version="0.2.0-pa2")
_detector: VeriFramePoCDetector | None = None
_scan_history: List[Dict[str, object]] = []


def get_detector() -> VeriFramePoCDetector:
    global _detector
    if _detector is None:
        _detector = VeriFramePoCDetector(pretrained=False)
    return _detector


class LoginRequest(BaseModel):
    email: str
    password: str


def _make_token(email: str) -> str:
    sig = hmac.new(APP_SECRET.encode(), email.encode(), hashlib.sha256).hexdigest()
    return f"{email}:{sig}"


def verify_bearer_token(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Bearer token.")
    token = authorization.removeprefix("Bearer ").strip()
    if ":" not in token:
        raise HTTPException(status_code=401, detail="Malformed token.")
    email, sig = token.split(":", 1)
    expected = hmac.new(APP_SECRET.encode(), email.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        raise HTTPException(status_code=401, detail="Invalid token signature.")
    return email


@app.get("/health")
def health() -> Dict[str, str]:
    return {
        "status": "ok",
        "model": "efficientnet_b0_poc",
        "retention": "zero",
    }


@app.post("/api/v1/auth/login")
def login(payload: LoginRequest) -> Dict[str, str]:
    expected_pw = DEMO_USERS.get(payload.email)
    if not expected_pw or not hmac.compare_digest(payload.password, expected_pw):
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    return {"access_token": _make_token(payload.email), "token_type": "bearer"}


@app.post("/api/v1/scan")
async def scan_image(
    file: UploadFile = File(...),
    user_email: str = Depends(verify_bearer_token),
):
    raw_bytes = await file.read()
    try:
        image, fmt = validate_image_bytes(raw_bytes, content_type=file.content_type)
    except UploadValidationError as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    temp_path_checked = ""
    with zero_retention_temp_file(raw_bytes, suffix=f".{fmt.lower()}") as temp_path:
        temp_path_checked = temp_path
        result = get_detector().predict_and_explain(image)

    temp_remaining = 1 if os.path.exists(temp_path_checked) else 0

    record = {
        "user": user_email,
        "filename": file.filename or "unnamed",
        "format": fmt,
        "verdict": result.verdict,
        "confidence": result.confidence,
        "inference_ms": result.inference_ms,
        "scanned_at": datetime.now(timezone.utc).isoformat(),
    }
    _scan_history.append(record)

    return {
        "verdict": result.verdict,
        "confidence": result.confidence,
        "inference_ms": result.inference_ms,
        "gradcam_png_base64": result.gradcam_png_base64,
        "temp_files_remaining": temp_remaining,
        "disclaimer": (
            "Probabilistic decision-support indicator only; not forensic or legal proof."
        ),
    }


@app.get("/api/v1/history")
def get_history(user_email: str = Depends(verify_bearer_token)) -> List[Dict[str, object]]:
    return [row for row in _scan_history if row["user"] == user_email]
