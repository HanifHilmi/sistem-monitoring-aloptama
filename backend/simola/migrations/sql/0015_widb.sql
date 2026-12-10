-- Post-MVP A: AWOS CAT.I Tambelan, WIDB (docs/design/tambelan.md, PRD v2.0). Additive only (NFR-OPS-002): the
-- release before this one runs on this database too (it ignores the new system type and columns).
--
-- WIDB's files are fetched from the AWOS's own web page over Tailscale (FR-ING-016) instead of a mounted share,
-- and its one CDP is reached over Starlink, so SIMOLA logs the periods without contact (FR-ING-017). WIDB doesn't
-- use AFTN [D:WIDB-T2]. Its 11 fields are a subset of WIDN's, so its minutes go into the same minute tables
-- [D:WIDB-P4]. Names stay in English in both languages (FR-L10N-001).

-- How a system's CDP files arrive, and whether the AFTN check applies to it.
ALTER TABLE system ADD COLUMN source text NOT NULL DEFAULT 'share' CHECK (source IN ('share', 'fetch'));
ALTER TABLE system ADD COLUMN aftn boolean NOT NULL DEFAULT true;

INSERT INTO system_type (code, name_en, name_id, kpi_profile)
VALUES ('AWOS_CAT1', 'AWOS CAT.I', 'AWOS CAT.I', 'sla_ola');

-- Coverage starts on 1 May 2025 [D:WIDB-T10].
INSERT INTO system (code, type_code, name_en, name_id, icao, coverage_start, sort, source, aftn)
VALUES ('WIDB-CAT1', 'AWOS_CAT1', 'AWOS CAT.I WIDB', 'AWOS CAT.I WIDB', 'WIDB', '2025-05-01 00:00:00+00', 2,
        'fetch', false);

INSERT INTO cdp_node (system_id, code, preference)
SELECT id, 'CDP1', 1 FROM system WHERE code = 'WIDB-CAT1';

INSERT INTO site (system_id, code, station_code, slug, name_en, name_id, sort)
SELECT id, 'RWY21', '21', '21', 'Runway 21', 'Runway 21', 1 FROM system WHERE code = 'WIDB-CAT1';

-- The same field definitions as WIDN's (same columns in the shared minute tables).
INSERT INTO metric_field (system_type_code, code, column_name, value_type, unit, name_en, name_id, sort)
SELECT 'AWOS_CAT1', code, column_name, value_type, unit, name_en, name_id, sort
FROM metric_field
WHERE system_type_code = 'AWOS_CAT3' AND code IN ('WS', 'WD', 'WGS', 'WGD', 'TEMP', 'DEWP', 'RH', 'QNH', 'DA', 'RA', 'SOL');

-- Runway 21's sensors [D:WIDB-T1]: no visibility sensor, ceilometer or present-weather sensor.
INSERT INTO component (site_id, type_code, sort)
SELECT st.id, ct.code, ct.sort
FROM site st
JOIN system sy ON sy.id = st.system_id AND sy.code = 'WIDB-CAT1'
JOIN component_type ct ON ct.code IN ('DCP', 'ATRH', 'BARO', 'ANEM', 'RAIN', 'SOLR');

INSERT INTO component_field (component_id, system_type_code, field_code)
SELECT c.id, 'AWOS_CAT1', v.field_code
FROM component c
JOIN site st ON st.id = c.site_id
JOIN system sy ON sy.id = st.system_id AND sy.code = 'WIDB-CAT1'
JOIN (VALUES
    ('ATRH', 'TEMP'), ('ATRH', 'DEWP'), ('ATRH', 'RH'),
    ('BARO', 'QNH'), ('BARO', 'DA'),
    ('ANEM', 'WS'), ('ANEM', 'WD'), ('ANEM', 'WGS'), ('ANEM', 'WGD'),
    ('RAIN', 'RA'),
    ('SOLR', 'SOL')
) AS v(type_code, field_code) ON v.type_code = c.type_code;

-- Mandatory fields as WIDN's at the time of this migration [D:WIDB-T4] (Admin-editable afterwards, FR-REG-003).
INSERT INTO mandatory_field (system_type_code, component_type_code, field_code)
SELECT 'AWOS_CAT1', component_type_code, field_code
FROM mandatory_field
WHERE system_type_code = 'AWOS_CAT3'
  AND component_type_code IN ('ATRH', 'BARO', 'ANEM', 'RAIN', 'SOLR')
  AND field_code IN ('WS', 'WD', 'WGS', 'WGD', 'TEMP', 'DEWP', 'RH', 'QNH', 'DA', 'RA', 'SOL');

-- A period without contact with a fetched CDP (FR-ING-017): from the last successful fetch to the next one (NULL
-- while it lasts). The cause of a gap minute is worked out when it is shown: no line inside a period = the
-- airport's electricity; no line outside = the DCP or sensors; lines inside = Starlink, no minute lost.
CREATE TABLE cdp_contact_gap (
    cdp_id      smallint NOT NULL REFERENCES cdp_node (id),
    started_at  timestamptz NOT NULL,
    ended_at    timestamptz,
    PRIMARY KEY (cdp_id, started_at),
    CHECK (ended_at IS NULL OR ended_at > started_at)
);
CREATE UNIQUE INDEX cdp_contact_gap_open ON cdp_contact_gap (cdp_id) WHERE ended_at IS NULL;

-- The history of a fetched system is fetched by its own job (FR-ING-016), one at a time.
ALTER TABLE job DROP CONSTRAINT job_type_check;
ALTER TABLE job ADD CONSTRAINT job_type_check
    CHECK (type IN ('reprocess', 'recompute', 'import_legacy', 'detect', 'fetch'));
CREATE UNIQUE INDEX job_one_active_fetch ON job (type) WHERE type = 'fetch' AND status IN ('queued', 'running');
