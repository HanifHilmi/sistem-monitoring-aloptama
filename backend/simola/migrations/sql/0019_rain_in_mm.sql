-- 0019: the AWOS rain value RA is a total since the last full hour, in tenths of a millimetre (PRD v2.13, D:RA).
--
-- From this release on the reader gives millimetres; until then it gave the file's number, 10 times too high. The
-- minutes already stored are NOT changed here: reading the CDP files again corrects them (docs/runbooks/history.md),
-- which can be repeated safely. This file changes the name and the limits that were set in the old unit.
--
-- The release before this one runs on this database, but reads RA in tenths again: after going back to it and forward
-- again, reprocess the days in between.

UPDATE metric_field SET name_en = 'Rain since the full hour', name_id = 'Rain since the full hour'
WHERE code = 'RA' AND system_type_code IN ('AWOS_CAT3', 'AWOS_CAT1');

-- RA rules with a limit in the field's unit get a new version with a tenth of it, on or off as before. Stuck rules
-- hold minutes and the value 0, which stay. Detections keep the version and the limits they were raised with.
INSERT INTO dq_rule_version (rule_id, version, site_id, params, enabled, created_by)
SELECT r.id, v.version + 1, v.site_id,
       CASE WHEN r.type = 'range'
            THEN jsonb_build_object('min', trim_scale((v.params ->> 'min')::numeric / 10),
                                    'max', trim_scale((v.params ->> 'max')::numeric / 10))
            ELSE v.params || jsonb_build_object('max_change', trim_scale((v.params ->> 'max_change')::numeric / 10))
       END,
       v.enabled, 'system'
FROM dq_rule r
JOIN system s ON s.id = r.system_id AND s.type_code IN ('AWOS_CAT3', 'AWOS_CAT1')
JOIN LATERAL (SELECT * FROM dq_rule_version x WHERE x.rule_id = r.id ORDER BY x.version DESC LIMIT 1) v ON true
WHERE r.field_code = 'RA' AND r.type IN ('range', 'step', 'spike');

-- As after any new version (0006): undecided suspects of the version before go; the reread raises what still holds.
DELETE FROM dq_detection d
USING dq_rule r
WHERE r.id = d.rule_id AND r.field_code = 'RA' AND r.type IN ('range', 'step', 'spike') AND d.status = 'suspect'
  AND d.rule_version < (SELECT max(v.version) FROM dq_rule_version v WHERE v.rule_id = r.id);
