-- R3.12: the AFTN check (FR-ING-015, FR-RPT-005, FR-RPT-006). Adds two tables; nothing existing changes
-- (NFR-OPS-002), so the release before this one runs on a database that has them.
--
-- aftn_message keeps each CDP's AFTN log (reports/AFTN.<date>.log) as the file has it, one row per message in the
-- order logged. Re-reading a file adds only what is new.
--
-- aftn_file says which CDP's log of which UTC day was read, and when it was last read without error. A report with
-- no matching message is "not sent" only when every CDP's log for its time was read, and "unknown" otherwise
-- (E16, E17). Whether a report was sent is worked out when it is shown: nothing is written into report_entry.

CREATE TABLE aftn_message (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    system_id   smallint NOT NULL REFERENCES system (id),
    cdp_id      smallint NOT NULL REFERENCES cdp_node (id),
    file_day    date NOT NULL,                          -- the UTC day in the file's name
    seq         integer NOT NULL CHECK (seq > 0),       -- the message's place in the file
    channel     text NOT NULL,                          -- channel ID as logged, e.g. MCA012
    priority    text NOT NULL,                          -- e.g. GG
    addressees  text[] NOT NULL DEFAULT '{}',
    filing      text NOT NULL,                          -- filing time as logged, DDHHMM
    filed_at    timestamptz,                            -- the same on the calendar; NULL if it fits no nearby day
    originator  text NOT NULL,
    heading     text NOT NULL,                          -- e.g. SAID32 WIDNYMYX 280030
    text        text NOT NULL CHECK (length(text) BETWEEN 1 AND 4000),
    digest      text NOT NULL,                          -- md5 of the message as read
    ingested_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (cdp_id, file_day, seq)
);
CREATE INDEX aftn_message_time ON aftn_message (system_id, filed_at);
CREATE INDEX aftn_message_day ON aftn_message (system_id, file_day);

CREATE TABLE aftn_file (
    system_id   smallint NOT NULL REFERENCES system (id),
    cdp_id      smallint NOT NULL REFERENCES cdp_node (id),
    day         date NOT NULL,
    found       boolean NOT NULL,                       -- false: the folder was read and has no log for the day
    messages    integer NOT NULL DEFAULT 0 CHECK (messages >= 0),
    checked_at  timestamptz NOT NULL,                   -- the last time the folder was read for this day
    PRIMARY KEY (cdp_id, day)
);
CREATE INDEX aftn_file_day ON aftn_file (system_id, day);
