"""Scan API v2. Run:  uvicorn backend.pipeline.api:app"""

from __future__ import annotations

import base64
import hashlib
import logging
import threading
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error
from fastapi import Depends, FastAPI, File, HTTPException, Response, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, Field

from backend.pipeline import config, stores
from backend.pipeline.worker import sweep
from backend.upload_guard import MAX_UPLOAD_BYTES, UploadValidationError, validate_image_bytes

DISCLAIMER = "Probabilistic decision-support indicator only; not forensic or legal proof."
hasher = PasswordHasher()
log = logging.getLogger("api")
bearer = HTTPBearer(auto_error=False)


def sweep_loop(photos: stores.PhotoStore, stop: threading.Event) -> None:
    """Delete expired photos even when no detector is running (NFR-07)."""
    while not stop.wait(30):
        try:
            with stores.connect_db() as db:
                sweep(db, photos)
        except Exception:
            log.exception("photo sweep failed, next try in 30 s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if len(config.JWT_SECRET) < 32:
        raise RuntimeError("Set JWT_SECRET to at least 32 characters.")
    stores.init_schema()
    app.state.photos = stores.PhotoStore()
    app.state.cache = stores.ResultCache()
    stop = threading.Event()
    threading.Thread(target=sweep_loop, args=(app.state.photos, stop), daemon=True).start()
    yield
    stop.set()


app = FastAPI(title="VeriFrame API", version="0.3.0-pa2", lifespan=lifespan)


class Credentials(BaseModel):
    email: str = Field(max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=10, max_length=128)


def current_user(token: HTTPAuthorizationCredentials | None = Depends(bearer)) -> uuid.UUID:
    try:
        claims = jwt.decode(token.credentials, config.JWT_SECRET, algorithms=["HS256"],
                            options={"require": ["exp", "sub"]})
        return uuid.UUID(claims["sub"])
    except (AttributeError, ValueError, jwt.PyJWTError):
        raise HTTPException(401, "Missing, invalid or expired token.") from None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_version": config.MODEL_VERSION}


@app.post("/api/v2/auth/register", status_code=201)
def register(body: Credentials) -> dict:
    try:
        with stores.connect_db() as db:
            db.execute("INSERT INTO users (email, password_hash) VALUES (%s, %s)",
                       (body.email.lower(), hasher.hash(body.password)))
    except UniqueViolation:
        raise HTTPException(409, "This email is already registered.") from None
    return {"email": body.email.lower()}


@app.post("/api/v2/auth/login")
def login(body: Credentials) -> dict:
    with stores.connect_db() as db:
        user = db.execute("SELECT id, password_hash FROM users WHERE email = %s",
                          (body.email.lower(),)).fetchone()
    try:
        hasher.verify(user["password_hash"] if user else "", body.password)
    except Argon2Error:
        raise HTTPException(401, "Wrong email or password.") from None
    expires = datetime.now(timezone.utc) + timedelta(minutes=config.JWT_TTL_MINUTES)
    token = jwt.encode({"sub": str(user["id"]), "exp": expires}, config.JWT_SECRET, "HS256")
    return {"access_token": token, "token_type": "bearer"}


@app.post("/api/v2/scans", status_code=202)
def create_scan(response: Response, file: UploadFile = File(...),
                user_id: uuid.UUID = Depends(current_user)) -> dict:
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    try:
        validate_image_bytes(data, content_type=file.content_type)
    except UploadValidationError as exc:
        raise HTTPException(exc.status_code, exc.message) from None

    scan_id, digest = uuid.uuid4(), hashlib.sha256(data).hexdigest()
    cached = app.state.cache.get(digest)
    with stores.connect_db() as db:
        db.execute("INSERT INTO scans (id, user_id, filename, sha256) VALUES (%s, %s, %s, %s)",
                   (scan_id, user_id, (file.filename or "unnamed")[:255], digest))
        if cached:
            stores.save_result(db, scan_id, cached, from_cache=True)
    if cached:
        response.status_code = 200
        return {"scan_id": str(scan_id), "status": "done"}

    try:
        app.state.photos.put(scan_id, data)
        stores.publish_job(scan_id)
    except Exception as exc:  # nothing may be left half-created
        app.state.photos.delete(scan_id)
        with stores.connect_db() as db:
            db.execute("DELETE FROM scans WHERE id = %s", (scan_id,))
        reason = "Queue is full" if isinstance(exc, stores.QueueFull) else "Scan service unavailable"
        raise HTTPException(503, f"{reason}, try again shortly.", {"Retry-After": "10"}) from exc
    return {"scan_id": str(scan_id), "status": "queued"}


SELECT_SCAN = """SELECT s.id, s.filename, s.status, s.created_at, r.verdict, r.confidence,
                        r.model_version, r.inference_ms, r.from_cache {extra}
                 FROM scans s LEFT JOIN scan_results r ON r.scan_id = s.id WHERE s.user_id = %s """


@app.get("/api/v2/scans/{scan_id}")
def get_scan(scan_id: uuid.UUID, user_id: uuid.UUID = Depends(current_user)) -> dict:
    with stores.connect_db() as db:
        scan = db.execute(SELECT_SCAN.format(extra=", r.heatmap_png") + "AND s.id = %s",
                          (user_id, scan_id)).fetchone()
    if scan is None:  # same answer for "missing" and "belongs to someone else"
        raise HTTPException(404, "Scan not found.")
    heatmap = scan.pop("heatmap_png")
    scan["heatmap_png_base64"] = base64.b64encode(heatmap).decode() if heatmap else None
    return {**scan, "disclaimer": DISCLAIMER}


@app.get("/api/v2/scans")
def list_scans(user_id: uuid.UUID = Depends(current_user)) -> list[dict]:
    with stores.connect_db() as db:
        return db.execute(SELECT_SCAN.format(extra="") + "ORDER BY s.created_at DESC LIMIT 50",
                          (user_id,)).fetchall()


@app.delete("/api/v2/scans/{scan_id}", status_code=204)
def delete_scan(scan_id: uuid.UUID, user_id: uuid.UUID = Depends(current_user)) -> None:
    with stores.connect_db() as db:
        deleted = db.execute("DELETE FROM scans WHERE id = %s AND user_id = %s", (scan_id, user_id)).rowcount
    if not deleted:
        raise HTTPException(404, "Scan not found.")
    app.state.photos.delete(scan_id)
