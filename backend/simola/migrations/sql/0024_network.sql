-- PRD v2.27 (FR-NET, D:NET): the station's network lines. ``netcheck`` checks them every minute and measures the speed
-- of both internet lines every 30 minutes; the worker stores what it wrote. Every minute is kept. A minute without a
-- row was not measured: it is never a line down. Additive only: earlier code ignores the tables (NFR-OPS-002).
CREATE TABLE network_minute (
    time      timestamptz NOT NULL,
    line      text NOT NULL CHECK (line IN ('lan', 'wlan', 'intranet')),
    up        boolean NOT NULL,
    -- why it was down: the cable or Wi-Fi, the station's router, the provider, or only the intranet server
    cause     text CHECK (cause IN ('link', 'router', 'provider', 'server')),
    delay_ms  real CHECK (delay_ms >= 0),
    names_ok  boolean,                    -- looking up a name worked; never decides whether the line is up
    exit_id   text,                       -- a fingerprint of the public address, never the address (FR-NET-003)
    PRIMARY KEY (line, time),
    CHECK (up = (cause IS NULL))
);
SELECT create_hypertable('network_minute', by_range('time', INTERVAL '30 days'));
ALTER TABLE network_minute SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'line',
    timescaledb.compress_orderby = 'time DESC'
);
SELECT add_compression_policy('network_minute', INTERVAL '35 days');

CREATE TABLE network_speed (
    time       timestamptz NOT NULL,
    line       text NOT NULL CHECK (line IN ('lan', 'wlan')),
    down_mbps  real CHECK (down_mbps >= 0),
    up_mbps    real CHECK (up_mbps >= 0),
    -- the line was down, no connection, the test service refused, or too little arrived to tell
    failed     text CHECK (failed IN ('down', 'connection', 'service', 'short')),
    PRIMARY KEY (line, time),
    CHECK (failed IS NOT NULL OR (down_mbps IS NOT NULL AND up_mbps IS NOT NULL))
);
