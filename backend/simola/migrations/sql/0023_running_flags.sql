-- PRD v2.23 (FR-DQ-006, D:MARK): a flag may have no end while its sensor stays broken: it runs until an Admin ends it.
-- Its rows in invalid_interval end in the year 9999, so the engine and earlier code read them as they are, and the
-- checks of 0004 (minute precision, start before end) still hold for every flag that has an end. Additive only
-- (NFR-OPS-002).
ALTER TABLE flag ALTER COLUMN end_at DROP NOT NULL;
CREATE INDEX flag_running ON flag (system_id) WHERE end_at IS NULL AND removed_at IS NULL;
