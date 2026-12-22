-- 0018: the data-quality checks of PRD v2.11 (FR-DQ-001, FR-DQ-009; docs/design/dq-checks.md).
--
-- What was called "spike" compares two minutes: that is a step check, and gets that name. "spike" now means a jump
-- away that comes back; "spatial" compares a system's sites. The release before this one runs on this database (it
-- applies a rule of a kind it doesn't know as a step rule, so 'step' rules keep working). Before going back to it, turn
-- off the rules it doesn't have: a spatial rule stops its detection runs, and of a stuck rule with two fields it checks
-- the first one alone.

ALTER TABLE dq_rule DROP CONSTRAINT dq_rule_type_check;
UPDATE dq_rule SET type = 'step' WHERE type = 'spike';
ALTER TABLE dq_rule ADD CONSTRAINT dq_rule_type_check
    CHECK (type IN ('range', 'step', 'stuck', 'spike', 'spatial'));

ALTER TABLE dq_detection DROP CONSTRAINT dq_detection_type_check;
UPDATE dq_detection SET type = 'step' WHERE type = 'spike';
ALTER TABLE dq_detection ADD CONSTRAINT dq_detection_type_check
    CHECK (type IN ('range', 'step', 'stuck', 'spike', 'spatial'));

-- Each complete day's average difference of a sensor from the middle value of the system's sites. Kept because a year
-- is 1.5 million minutes per field. Worked out with the daily counts, and by the worker for days that have none.
CREATE TABLE dq_site_offset (
    component_id  integer NOT NULL REFERENCES component (id),
    field_code    text NOT NULL,
    day           date NOT NULL,
    minutes       integer NOT NULL CHECK (minutes BETWEEN 0 AND 1440),  -- compared: three or more sites report
    mean_diff     double precision,                                     -- NULL when nothing could be compared
    computed_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (component_id, field_code, day),
    CHECK ((minutes = 0) = (mean_diff IS NULL))
);
