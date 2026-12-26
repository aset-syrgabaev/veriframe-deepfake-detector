CREATE TABLE IF NOT EXISTS users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         VARCHAR(255) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role          VARCHAR(16) NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS scans (
    id          UUID PRIMARY KEY,
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename    VARCHAR(255) NOT NULL,
    sha256      CHAR(64) NOT NULL,
    status      VARCHAR(16) NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued', 'processing', 'done', 'failed')),
    attempts    INT NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS scans_user_created ON scans (user_id, created_at DESC);

-- scan_id is the primary key, so a redelivered job cannot create a second result
CREATE TABLE IF NOT EXISTS scan_results (
    scan_id       UUID PRIMARY KEY REFERENCES scans(id) ON DELETE CASCADE,
    verdict       VARCHAR(32) NOT NULL,
    confidence    REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    heatmap_png   BYTEA NOT NULL,          -- grayscale attention map only, no photo pixels
    model_version VARCHAR(64) NOT NULL,
    inference_ms  REAL NOT NULL,
    from_cache    BOOLEAN NOT NULL DEFAULT false
);
