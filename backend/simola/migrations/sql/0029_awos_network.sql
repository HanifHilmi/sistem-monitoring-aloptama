-- PRD v2.43 (FR-NET-005 to FR-NET-007, D:AWOSNET): the devices of the AWOS's own network, checked every minute by a
-- small program on a computer inside that network, which hands its results in with a key of its own. A minute without a
-- row was not measured: it is never a device down. Every minute is kept, and a stored one is never changed.
-- ``equipment_id`` names equipment without a reference, so equipment can still be deleted; its ids are never used again.
-- Additive only: earlier code ignores all of it (NFR-OPS-002).
CREATE TABLE awos_minute (
    time          timestamptz NOT NULL,
    equipment_id  integer NOT NULL,
    up            boolean NOT NULL,
    delay_ms      real CHECK (delay_ms >= 0),   -- none: the device is there but ignores pings, or is down
    -- why it didn't answer, by the drawing of that time: itself, a device on the way to it, or nothing answered at all
    cause         text CHECK (cause IN ('self', 'before', 'all')),
    before_id     integer,                       -- the first silent device on the way to it
    PRIMARY KEY (equipment_id, time),
    CHECK (up = (cause IS NULL)),
    CHECK ((before_id IS NOT NULL) = (cause IS NOT NULL AND cause = 'before'))
);
SELECT create_hypertable('awos_minute', by_range('time', INTERVAL '30 days'));
ALTER TABLE awos_minute SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'equipment_id',
    timescaledb.compress_orderby = 'time DESC'
);
SELECT add_compression_policy('awos_minute', INTERVAL '40 days');

-- Which equipment of a drawing is checked: {"<equipment id>": "from" (the computer that checks) | "alert" | "quiet"}.
-- Beside the drawing and not in it, so earlier code still reads the drawing.
ALTER TABLE topology ADD COLUMN checks jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(checks) = 'object');

-- A third kind of key: it hands in the results above and reads the list of devices to check, nothing else.
ALTER TABLE application_key DROP CONSTRAINT application_key_scope_check;
ALTER TABLE application_key ADD CONSTRAINT application_key_scope_check
    CHECK (scope IN ('components', 'reports', 'awos-network'));
