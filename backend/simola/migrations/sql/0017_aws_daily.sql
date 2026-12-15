-- 0017: AWS Digi's daily values (FR-DSH-014, v2.7). The release before this one runs on this database unchanged.

-- Finished days' values, worked out from their minutes and kept, as availability_daily keeps the counts: a year would
-- otherwise be half a million rows per page view. Maintained by the same recompute (rollup_dirty); a day without a row
-- here, or with another rule version, is worked out when asked for.
CREATE TABLE aws_daily (
    system_id    smallint NOT NULL REFERENCES system (id),
    day          date NOT NULL,
    rule         smallint NOT NULL,          -- simola.kpi.daily.RULE
    answer       jsonb NOT NULL,             -- the day as the API gives it
    computed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (system_id, day)
);

-- The figures start with the first sensor reading, 8 August 2024 at 02:23 UTC [D:DIGI-D13]. The server's files of 1, 2
-- and 7 August hold blank rows and it has none for 3-6 August, so those days counted as missing. Only the start moves:
-- the minutes before it stay stored and count for nothing.
UPDATE system SET coverage_start = '2024-08-08 02:23:00+00'
 WHERE code = 'DIGI-AWS' AND coverage_start < '2024-08-08 02:23:00+00';

-- Where the history is loaded already: the worker works out every day again (8 August's counts from 02:23, and all the
-- daily values), 31 days at a time, and the counts of the days before the start go.
INSERT INTO rollup_dirty (system_id, day)
SELECT s.id, d.day
  FROM system s JOIN availability_daily d ON d.scope_type = 'sla' AND d.scope_id = s.id
 WHERE s.code = 'DIGI-AWS' AND d.day >= '2024-08-08'
ON CONFLICT (system_id, day) DO UPDATE SET marked_at = now();

DELETE FROM availability_daily d
 USING system s
 WHERE s.code = 'DIGI-AWS' AND d.day < '2024-08-08'
   AND ((d.scope_type = 'sla' AND d.scope_id = s.id)
     OR (d.scope_type IN ('cdp_flow', 'cdp_reach', 'cdp_legacy')
         AND d.scope_id IN (SELECT c.id FROM cdp_node c WHERE c.system_id = s.id))
     OR (d.scope_type = 'component'
         AND d.scope_id IN (SELECT c.id FROM component c JOIN site t ON t.id = c.site_id WHERE t.system_id = s.id)));
