"""Settings, read from environment variables so nothing secret lives in code."""

import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://veriframe:veriframe@localhost:5432/veriframe")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
S3_ENDPOINT = os.getenv("S3_ENDPOINT", "localhost:9000")
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY", "minioadmin")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY", "minioadmin")
PHOTO_BUCKET = os.getenv("PHOTO_BUCKET", "photos")
SCAN_QUEUE = os.getenv("SCAN_QUEUE", "scan_jobs")
JWT_SECRET = os.getenv("JWT_SECRET", "")  # empty -> the API refuses to start

JWT_TTL_MINUTES = 60
MAX_QUEUE_DEPTH = int(os.getenv("MAX_QUEUE_DEPTH", "50"))  # FR-07 back-pressure
MAX_ATTEMPTS = 3  # BR-05
CACHE_TTL_SECONDS = 24 * 3600
PHOTO_TTL_SECONDS = 15 * 60  # BR-02 upper bound, enforced by the sweeper
MODEL_VERSION = os.getenv("MODEL_VERSION", "effnetb0-random-poc")
