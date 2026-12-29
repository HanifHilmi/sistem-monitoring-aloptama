-- PRD v2.29 (FR-PIC, D:PIC): pictures of the systems' own web pages. The newest one of each system is replaced every
-- few minutes, so there is never more than one; one a day, of 00:00 UTC, is kept. Additive only: earlier code ignores
-- the tables (NFR-OPS-002).
CREATE TABLE picture_latest (
    system_id  smallint PRIMARY KEY REFERENCES system (id),
    tried_at   timestamptz NOT NULL,
    -- ok; old: the page's own time was not ours; no_answer: the page could not be read, the picture is the last one
    state      text NOT NULL CHECK (state IN ('ok', 'old', 'no_answer')),
    taken_at   timestamptz,
    shown_at   timestamptz,               -- the time the page itself showed
    cdp_id     smallint REFERENCES cdp_node (id),
    image      bytea,
    CHECK ((image IS NULL) = (taken_at IS NULL)),
    CHECK (state = 'no_answer' OR image IS NOT NULL)
);
ALTER TABLE picture_latest ALTER COLUMN image SET STORAGE EXTERNAL;  -- a JPEG doesn't get smaller

CREATE TABLE picture_daily (
    system_id  smallint NOT NULL REFERENCES system (id),
    day        date NOT NULL,             -- the UTC day it belongs to
    taken_at   timestamptz NOT NULL,
    shown_at   timestamptz NOT NULL,
    cdp_id     smallint REFERENCES cdp_node (id),
    image      bytea NOT NULL,
    PRIMARY KEY (system_id, day)
);
ALTER TABLE picture_daily ALTER COLUMN image SET STORAGE EXTERNAL;
