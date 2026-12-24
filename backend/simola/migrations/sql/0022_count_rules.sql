-- PRD v2.19 (FR-DQ-010, D:DQ-D9): a job that counts what a station's agreed rules would raise, before they are turned
-- on together, and its result for the check sheet. Additive only: earlier code ignores the column, and an
-- earlier worker that finds a count waiting marks it failed, which changes nothing (NFR-OPS-002).
ALTER TABLE job DROP CONSTRAINT job_type_check;
ALTER TABLE job ADD CONSTRAINT job_type_check
    CHECK (type IN ('reprocess', 'recompute', 'import_legacy', 'detect', 'fetch', 'count_rules'));
ALTER TABLE job ADD COLUMN result jsonb;
