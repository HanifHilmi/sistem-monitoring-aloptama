-- Post-MVP B, first part: AWS Digi (docs/design/aws-digi.md, PRD v2.6 §9.2.2). Additive only (NFR-OPS-002): the
-- release before this one runs on this database too (it ignores the new system type, its table and its system).
--
-- AWS Digi is a logger that reads the sensors and the AWS Digi server on the station LAN, which keeps the logger's
-- data in daily history files. SIMOLA fetches those files (FR-ING-018), so the server is counted as the system's
-- only CDP and the logger as its DCP [D:DIGI-D1] [D:DIGI-D2]. No AFTN, no AWOS alarms and no reports.
-- Names stay in English in both languages (FR-L10N-001).

INSERT INTO system_type (code, name_en, name_id, kpi_profile) VALUES ('AWS', 'AWS', 'AWS', 'sla_ola');

-- Coverage from 1 August 2024 [D:DIGI-D9]; the history job moves it to the server's earliest file if that is later.
INSERT INTO system (code, type_code, name_en, name_id, icao, coverage_start, sort, source, aftn)
VALUES ('DIGI-AWS', 'AWS', 'AWS Digi', 'AWS Digi', NULL, '2024-08-01 00:00:00+00', 3, 'fetch', false);

INSERT INTO cdp_node (system_id, code, preference) SELECT id, 'SERVER', 1 FROM system WHERE code = 'DIGI-AWS';

-- One site; the station names it (design note Q2), until then "AWS Digi".
INSERT INTO site (system_id, code, station_code, slug, name_en, name_id, sort)
SELECT id, 'DIGI', 'DIGI', 'digi', 'AWS Digi', 'AWS Digi', 1 FROM system WHERE code = 'DIGI-AWS';

-- Where the instrument is the AWOS's kind, AWS Digi uses the AWOS's component type (ATRH, BARO, ANEM, RAIN, SOLR);
-- the logger and the evaporation pan's three sensors are its own [D:DIGI-P8].
INSERT INTO component_type (code, name_en, name_id, is_dcp, sort) VALUES
    ('LOGGER',  'Logger',                            'Logger',                            true,  11),
    ('EVLEVEL', 'Evaporation Pan Level Sensor',      'Evaporation Pan Level Sensor',      false, 12),
    ('EVTEMP',  'Evaporation Pan Water Thermometer', 'Evaporation Pan Water Thermometer', false, 13),
    ('EVWIND',  'Evaporation Pan Anemometer',        'Evaporation Pan Anemometer',        false, 14);

-- All 61 parameters of the server's history files [D:DIGI-P1]; the code is the files' column name. Names and units
-- as the server's web app gives them (its paramList), with the screens' names for the ten mandatory fields; pressure
-- in hPa (the app says mb, the same unit). Ordered by the instrument they belong to (PRD §9.2.2).
INSERT INTO metric_field (system_type_code, code, column_name, value_type, unit, name_en, name_id, sort)
SELECT 'AWS', v.code, v.code, 'numeric', v.unit, v.name, v.name, v.sort
FROM (VALUES
    ('battery_voltage_avg_60',        'V',      'Battery Voltage Average 1 min',          1),
    ('battery_current_avg_60',        'A',      'Battery Current Average 1 min',          2),
    ('logger_temperature_avg_60',     '°C',     'Logger Temperature Average 1 min',       3),
    ('logger_voltage_avg_60',         'V',      'Logger Voltage Average 1 min',           4),
    ('pv_input_voltage_avg_60',       'V',      'PV Input Voltage Average 1 min',         5),
    ('backup_input_voltage_avg_60',   'V',      'Backup Input Voltage Average 1 min',     6),
    ('temperature_avg_60',            '°C',     'Air temperature',                        10),
    ('humidity_avg_60',               '%',      'Relative humidity',                      11),
    ('temperature_avg_600',           '°C',     'Temperature Average 10 min',             12),
    ('temperature_max_600',           '°C',     'Temperature Maximum 10 min',             13),
    ('temperature_min_600',           '°C',     'Temperature Minimum 10 min',             14),
    ('temperature_max_86400',         '°C',     'Temperature Maximum 1 day',              15),
    ('temperature_min_86400',         '°C',     'Temperature Minimum 1 day',              16),
    ('dewpoint_avg_60',               '°C',     'Dew Point Average 1 min',                17),
    ('wetbulb_avg_60',                '°C',     'Wetbulb Temperature Average 1 min',      18),
    ('health_temperature',            NULL,     'Health Temperature',                     19),
    ('health_humidity',               NULL,     'Health Humidity',                        20),
    ('pressure_avg_60',               'hPa',    'Pressure',                               30),
    ('qnh_avg_60',                    'hPa',    'QNH Average 1 min',                      31),
    ('qfe_avg_60',                    'hPa',    'QFE Average 1 min',                      32),
    ('qff_avg_60',                    'hPa',    'QFF Average 1 min',                      33),
    ('pressure_diff_10800',           'hPa',    'Pressure Difference 3 hour',             34),
    ('pressure_diff_43200',           'hPa',    'Pressure Difference 12 hour',            35),
    ('pressure_diff_86400',           'hPa',    'Pressure Difference 1 day',              36),
    ('health_pressure',               NULL,     'Health Pressure',                        37),
    ('wind_speed_avg_60',             'm/s',    'Wind speed',                             40),
    ('wind_direction_prevailing_60',  '°',      'Wind direction',                         41),
    ('wind_speed_avg_600',            'm/s',    'Wind Speed Average 10 min',              42),
    ('wind_speed_max_60',             'm/s',    'Wind Speed Maximum 1 min',               43),
    ('wind_speed_min_60',             'm/s',    'Wind Speed Minimum 1 min',               44),
    ('wind_speed_max_600',            'm/s',    'Wind Speed Maximum 10 min',              45),
    ('wind_speed_min_600',            'm/s',    'Wind Speed Minimum 10 min',              46),
    ('wind_speed_pick_10',            NULL,     'Wind Speed Pick 10',                     47),
    ('wind_direction_prevailing_600', '°',      'Wind Direction Prevailing 10 min',       48),
    ('wind_direction_max_60',         '°',      'Wind Direction Maximum 1 min',           49),
    ('wind_direction_min_60',         '°',      'Wind Direction Minimum 1 min',           50),
    ('wind_direction_max_600',        '°',      'Wind Direction Maximum 10 min',          51),
    ('wind_direction_min_600',        '°',      'Wind Direction Minimum 10 min',          52),
    ('wind_direction_pick_10',        NULL,     'Wind Direction Pick 10',                 53),
    ('health_wind_speed',             NULL,     'Health Wind Speed',                      54),
    ('health_wind_direction',         NULL,     'Health Wind Direction',                  55),
    ('precipitation_accum_3600',      'mm',     'Rain, last hour',                        60),
    ('precipitation_accum_10800',     'mm',     'Accumulated Precipitation 3 hour',       61),
    ('precipitation_accum_21600',     'mm',     'Accumulated Precipitation 6 hour',       62),
    ('precipitation_accum_86400',     'mm',     'Accumulated Precipitation 1 day',        63),
    ('health_precipitation',          NULL,     'Health Precipitation',                   64),
    ('solar_radiation_avg_60',        'W/m²',   'Solar radiation',                        70),
    ('solar_radiation_joule_86400',   'J/cm²',  'Total Solar Radiation 1 day',            71),
    ('sunshine_duration_accum_86400', 'hours',  'Sunshine Duration 1 day',                72),
    ('health_radiation',              NULL,     'Health Radiation',                       73),
    ('ev_water_level_avg_60',         'mm',     'Pan water level',                        80),
    ('ev_water_level_00',             'mm',     'Pan Water Level at 00 UTC',              81),
    ('evaporation_accum_86400',       'mm',     'Evaporation 1 day',                      82),
    ('health_ev_water_level',         NULL,     'Health Pan Water Level',                 83),
    ('ev_water_temperature_avg_60',   '°C',     'Pan water temperature',                  90),
    ('ev_water_temperature_max_86400', '°C',    'Pan Water Temperature Maximum 1 day',    91),
    ('ev_water_temperature_min_86400', '°C',    'Pan Water Temperature Minimum 1 day',    92),
    ('health_ev_water_temperature',   NULL,     'Health Pan Water Temperature',           93),
    ('ev_wind_speed_avg_60',          'm/s',    'Pan wind speed',                         100),
    ('ev_wind_speed_accum_86400',     'km/day', 'Pan Wind Run 1 day',                     101),
    ('health_ev_wind_speed',          NULL,     'Health Pan Wind Speed',                  102)
) AS v(code, unit, name, sort);

-- The logger and its 8 sensors [D:DIGI-D1] (PRD v2.5: one 10 m ultrasonic anemometer for speed and direction).
INSERT INTO component (site_id, type_code, sort)
SELECT st.id, v.type_code, v.sort
FROM site st
JOIN system sy ON sy.id = st.system_id AND sy.code = 'DIGI-AWS'
JOIN (VALUES ('LOGGER', 1), ('ATRH', 2), ('BARO', 3), ('ANEM', 4), ('RAIN', 5), ('SOLR', 6),
             ('EVLEVEL', 7), ('EVTEMP', 8), ('EVWIND', 9)) AS v(type_code, sort) ON true;

-- Each sensor reports its mandatory fields (the screens approved on 2026-12-11 show these). The other 51 parameters
-- are stored in aws_minute but not given to a sensor while §9.2.2's grouping of them is still a proposal [P].
INSERT INTO component_field (component_id, system_type_code, field_code)
SELECT c.id, 'AWS', v.field_code
FROM component c
JOIN site st ON st.id = c.site_id
JOIN system sy ON sy.id = st.system_id AND sy.code = 'DIGI-AWS'
JOIN (VALUES
    ('ATRH', 'temperature_avg_60'), ('ATRH', 'humidity_avg_60'),
    ('BARO', 'pressure_avg_60'),
    ('ANEM', 'wind_speed_avg_60'), ('ANEM', 'wind_direction_prevailing_60'),
    ('RAIN', 'precipitation_accum_3600'),
    ('SOLR', 'solar_radiation_avg_60'),
    ('EVLEVEL', 'ev_water_level_avg_60'),
    ('EVTEMP', 'ev_water_temperature_avg_60'),
    ('EVWIND', 'ev_wind_speed_avg_60')
) AS v(type_code, field_code) ON v.type_code = c.type_code;

-- One 1-minute field per measured value [D:DIGI-D3]; kept per system type, so no AWOS rule is shared [D:DIGI-P8].
-- The files have no 1-minute rain field: the rolling 1-hour total stands in. Admin-editable afterwards.
INSERT INTO mandatory_field (system_type_code, component_type_code, field_code) VALUES
    ('AWS', 'ATRH', 'temperature_avg_60'),
    ('AWS', 'ATRH', 'humidity_avg_60'),
    ('AWS', 'BARO', 'pressure_avg_60'),
    ('AWS', 'ANEM', 'wind_speed_avg_60'),
    ('AWS', 'ANEM', 'wind_direction_prevailing_60'),
    ('AWS', 'RAIN', 'precipitation_accum_3600'),
    ('AWS', 'SOLR', 'solar_radiation_avg_60'),
    ('AWS', 'EVLEVEL', 'ev_water_level_avg_60'),
    ('AWS', 'EVTEMP', 'ev_water_temperature_avg_60'),
    ('AWS', 'EVWIND', 'ev_wind_speed_avg_60');

-- One row per minute the server's file has [D:DIGI-P1]: one typed column per parameter, the always-empty ones
-- included [D:G4]. ``all_missing``: no sensor value at all in the row (the logger's own power columns aside): the
-- logger counts as down for that minute, and so do its sensors (PRD §7.3.1, FR-ING-017). The server's data flow
-- goes into cdp_minute_fact like a CDP's.
CREATE TABLE aws_minute (
    time                           timestamptz NOT NULL,
    site_id                        smallint NOT NULL REFERENCES site (id),
    all_missing                    boolean NOT NULL,
    battery_voltage_avg_60         double precision,
    battery_current_avg_60         double precision,
    logger_temperature_avg_60      double precision,
    logger_voltage_avg_60          double precision,
    pv_input_voltage_avg_60        double precision,
    backup_input_voltage_avg_60    double precision,
    temperature_avg_60             double precision,
    humidity_avg_60                double precision,
    temperature_avg_600            double precision,
    temperature_max_600            double precision,
    temperature_min_600            double precision,
    temperature_max_86400          double precision,
    temperature_min_86400          double precision,
    dewpoint_avg_60                double precision,
    wetbulb_avg_60                 double precision,
    health_temperature             double precision,
    health_humidity                double precision,
    pressure_avg_60                double precision,
    qnh_avg_60                     double precision,
    qfe_avg_60                     double precision,
    qff_avg_60                     double precision,
    pressure_diff_10800            double precision,
    pressure_diff_43200            double precision,
    pressure_diff_86400            double precision,
    health_pressure                double precision,
    wind_speed_avg_60              double precision,
    wind_direction_prevailing_60   double precision,
    wind_speed_avg_600             double precision,
    wind_speed_max_60              double precision,
    wind_speed_min_60              double precision,
    wind_speed_max_600             double precision,
    wind_speed_min_600             double precision,
    wind_speed_pick_10             double precision,
    wind_direction_prevailing_600  double precision,
    wind_direction_max_60          double precision,
    wind_direction_min_60          double precision,
    wind_direction_max_600         double precision,
    wind_direction_min_600         double precision,
    wind_direction_pick_10         double precision,
    health_wind_speed              double precision,
    health_wind_direction          double precision,
    precipitation_accum_3600       double precision,
    precipitation_accum_10800      double precision,
    precipitation_accum_21600      double precision,
    precipitation_accum_86400      double precision,
    health_precipitation           double precision,
    solar_radiation_avg_60         double precision,
    solar_radiation_joule_86400    double precision,
    sunshine_duration_accum_86400  double precision,
    health_radiation               double precision,
    ev_water_level_avg_60          double precision,
    ev_water_level_00              double precision,
    evaporation_accum_86400        double precision,
    health_ev_water_level          double precision,
    ev_water_temperature_avg_60    double precision,
    ev_water_temperature_max_86400 double precision,
    ev_water_temperature_min_86400 double precision,
    health_ev_water_temperature    double precision,
    ev_wind_speed_avg_60           double precision,
    ev_wind_speed_accum_86400      double precision,
    health_ev_wind_speed           double precision,
    PRIMARY KEY (site_id, time)
);
SELECT create_hypertable('aws_minute', by_range('time', INTERVAL '7 days'));
ALTER TABLE aws_minute SET (
    timescaledb.compress,
    timescaledb.compress_segmentby = 'site_id',
    timescaledb.compress_orderby = 'time DESC'
);
SELECT add_compression_policy('aws_minute', INTERVAL '7 days');
