-- PRD v2.18 (FR-INT-001, D:KEY): keys for other applications that read SIMOLA. Each reads one thing: ``components``
-- (calibration, laik operasi and records of every component) or ``reports`` (the latest METAR, MET REPORT and TAF).
-- Only the SHA-256 of a key is stored; a key that was turned off stays as history. Additive only: earlier code
-- ignores the table (NFR-OPS-002).
CREATE TABLE application_key (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name          text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 60),
    scope         text NOT NULL CHECK (scope IN ('components', 'reports')),
    token_hash    bytea NOT NULL UNIQUE,
    created_at    timestamptz NOT NULL DEFAULT now(),
    created_by    text NOT NULL,
    last_used_at  timestamptz,                          -- refreshed at most once a minute
    revoked_at    timestamptz,
    revoked_by    text,
    CHECK ((revoked_at IS NULL) = (revoked_by IS NULL))
);
-- Two keys in use never share a name: the screen and the audit log tell them apart by it.
CREATE UNIQUE INDEX application_key_name ON application_key (lower(name)) WHERE revoked_at IS NULL;
