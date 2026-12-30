# SIMOLA design: AWS Digi (Post-MVP B, first part)

**Status:** decided, 2026-12-11. The Product Owner took D1–D10 one by one and P1–P5 as written (§3, §5). PRD v2.3
records them as `[D:DIGI-D1]`…`[D:DIGI-D10]` and `[D:DIGI-P1]`…`[D:DIGI-P5]`; v2.4 adds P6–P8. The screens were approved from screenshots on
2026-12-11, with one anemometer and the AWOS's component codes (PRD v2.5); D11 followed (PRD v2.6). Built on 2026-12-12
(§9), not deployed. Next: staging and production, each with its own approval.
**Source:** PRD v2.2: §7.3 (FR-KPI), §7.4 (FR-ING), §7.6 (FR-DSH), §17.2 (Post-MVP B). Facts in §2 come from
read-only requests to the AWS Digi server's web app on 2026-12-11 (its page and scripts, which need no sign-in), and
from three days of its history files and one partial download that the Product Owner made after signing in (4, 10
and 11 December 2026). v1's collector (`monitoring_aws_digi`) was read as a reference only.

The Product Owner decided on 2026-12-11 that Post-MVP B starts with **AWS Digi only**; AWS Lagoi / Pekan Arba and
the ARG network come later (they need the BMKG MQTT broker, OPEN-02). AWS Digi is an automatic weather station in
two parts: **the logger**, which reads the sensors, and **the AWS Digi server** on the station LAN, which receives
the logger's data, keeps it in daily history files and runs BMKG's "DIGITALISASI BMKG" web app. SIMOLA doesn't
monitor it today; v1 read the server's live feed into Grafana. **SIMOLA would sign in to the server's web app,
download each day's history file, keep a copy and read it**, the way it already fetches Tambelan's files. The address
and the account stay in Coolify's settings, never in this repository.

In SIMOLA's AWOS terms, **the server plays the CDP's part and the logger the DCP's**: the server keeps the files, the
logger produces the values.

---

## 1. Why

- Nobody follows the AWS's data availability day by day, or knows which sensor is failing until someone looks at
  the page.
- When the server stops (as on 4 December, §2), the daily figures in its files start again from zero. Without a
  record of the minutes, the day's rain total and maximum temperature are wrong and nobody can tell.

## 2. What the web app and the files show (verified)

**The server's web app.** A Nuxt app on the AWS Digi server, on the station LAN (the same route as the CDPs' shares).
Software v1.5.22; it last started on 4 December 2026 at 20:34:17 UTC (`/api/info`, which answers without signing
in; the history files don't).

| What | Address (on the server) | Sign-in |
|---|---|---|
| Sign in | `POST /api/login` with username and password; returns an access token and a refresh token | — |
| Refresh the token | `POST /api/refresh_token` | — |
| One day's history | `GET /api/historical/<YYYY-MM-DD>.csv` | access token (401 without) |
| Live values | WebSocket `/ws/realtime`: one item per parameter, `{from: "logger", parameter, value}` | access token |
| Logs and events | `/api/logger_logs`, `/api/sensor_logs`, `/api/station_logs`, `/api/parameter-monitor/events/<parameter>` | access token |
| Version and start time | `GET /api/info` | none |

The same account can also change the server's settings, restart it and manage its users. SIMOLA would only ever
call the first three rows (§4).

**The history files.**

- **One row per minute**, `ts` in epoch seconds (UTC), then 61 parameters. 10 December: 1,440 rows, 00:00–23:59,
  none missing, none duplicated.
- **Today's file is written live:** downloaded at 04:15 UTC, it held every minute up to 04:15. So the server's clock
  is right and the file is as current as the live feed. 10 December's file was last written at 23:59:04 UTC, so a
  minute's row appears a few seconds after the minute it's labelled with.
- **Part of a file can be asked for** (HTTP Range): from byte 400,000, 10 December's file answered
  `206 Partial Content` with exactly the last 21,085 bytes, plus `Accept-Ranges: bytes` and `Last-Modified`. So
  SIMOLA can download only the rows added since its last download, about 290 bytes a minute.
- **History goes back at least to 1 January 2025.** 1 Jan and 1 Jun 2025, 1 Jan, 1 Jun and 1 Nov 2026 all answer
  with a full day (about 420 KB). The earliest file isn't known yet.
- **Parameters:** mostly 1-minute values (`_avg_60`): temperature, humidity, dew point, wet bulb, pressure, QNH, QFE,
  QFF, wind speed and direction, solar radiation, and the evaporation pan's water level, water temperature and wind.
  Also 10-minute values (`_600`), rolling rain totals (1, 3, 6 and 24 hours), pressure differences (3, 12, 24 hours),
  and daily values (`_86400`: rain, evaporation, sunshine, radiation, max/min temperature).
- **Always empty in the three files:** the 10 `health_*` columns (one per sensor group: temperature, humidity,
  pressure, wind speed, wind direction, precipitation, radiation, and the pan's water level, water temperature and
  wind) and the 6 logger power columns (battery voltage and current, logger temperature and voltage, solar panel and
  backup input).
- **Daily values** close in the 00:00 row and start again at 00:01 UTC.

**A stop (4 December).**

- The last row before the stop is 20:15 UTC; nothing for 20:16–20:34 (19 minutes). The server's software started
  again at 20:34:17.
- Then 289 NUL bytes, with the 20:35 row written straight after them: a file cut off mid-write, as by a power cut
  at the server. The 20:35 row is intact once the NUL bytes are removed.
- **The daily values started again from zero with the restart**: the day's rain went from 52.2 mm to 0.00, the day's
  maximum temperature from 30.5 to 25.0 °C. The pressure differences stay empty for 3 hours (3 hours of history are
  needed).
- 4–6 empty cells in each main parameter that day; none on 10 or 11 December.
- Not seen yet: a stop of the logger alone, while the server runs. Whether the server then writes rows with empty
  values or no rows at all decides how such a stop is counted (Q6).

**Odd values.**

- **Pressure differences of about −1008 mb** for a few minutes: 3 on 10 December (15:21–15:51 UTC), 12 on
  4 December. Pressure itself stays normal. Some wind cells are empty around the same minutes.
- **The pan's water level** read about 105.5 most of 4 December, 6.3 by 23:59, and about 6 on 10 December (Q3).

**What 41 days show (1 November – 11 December 2026, downloaded by the Product Owner on 2026-12-11).**

- **Daily values:** on the 37 days without a stop, all six values worked out from the minutes (FR-DSH-014) equal the
  server's own at the day's close. Three more stops besides 4 December: 6 November 05:41–05:55, 3 December
  07:11–07:16 and 11 December 06:04–06:18 UTC. Each was followed by the server's daily values starting again from
  zero, but none left a cut file (no NUL bytes), so what stopped is not known (Q5).
- **Air temperature of −39.9 °C and humidity of 0 %** on 1, 6, 11, 13, 14 and 20 November, for 12 to 69 minutes
  each. The server's daily minimum then reads −39.90 (Q7).
- **The server's daily evaporation** equals the day's rain on wet days, and is 0.0–0.4 mm on dry, sunny days
  (8 December: 10 hours of sunshine, 0.0 mm). It read 104.2 and 99.9 mm on 8 and 15 November, when the pan's level
  jumped from about 6 to 105.7 (Q3).
- **The anemometer** gave no wind direction for 75 minutes on 23 November: a real "mandatory field missing" case.

## 3. Decisions (Product Owner, 2026-12-11)

Each row was taken by the Product Owner on 2026-12-11. All but D9 as Claude proposed them; D1's sensor list is the
station's answer to Q4.

| # | Question | Decision |
|---|---|---|
| D1 | The system | **`DIGI-AWS`, type AWS, one site** (name: Q2), with **one server** (counted like an AWOS CDP) and **one logger** (counted like the DCP), so a server stop and a logger stop show as different causes. **8 sensors**, one per instrument: thermohygrometer (temperature and humidity), barometer, the 10 m ultrasonic anemometer (speed and direction), rain gauge, pyranometer, and the evaporation pan's level sensor, water thermometer and anemometer. *Changed by the Product Owner later on 2026-12-11: the anemometer is one ultrasonic instrument for speed and direction, so there is no separate wind vane (it was 9 sensors)* |
| D2 | Figures | **The same two figures as the AWOS, with AWS names:** "data availability" = % of minutes with a row in the server's file (the SLA formula, PRD §7.3.1, with the server as the only CDP), and "sensor availability" = the mean of the logger's and the sensors' availability by their mandatory fields (the OLA formula; the logger counts as valid in a minute when any sensor value is there, like the DCP). Per-sensor availability, the outage breakdown and the monthly PDF as for WIDB. The engine needs no new formula |
| D3 | Mandatory fields | **One 1-minute field per measured value, the pan included:** `temperature_avg_60` and `humidity_avg_60` (thermohygrometer), `pressure_avg_60`, `wind_speed_avg_60`, `wind_direction_prevailing_60`, `precipitation_accum_3600` (the files have no 1-minute rain field; the rolling 1-hour total stands in), `solar_radiation_avg_60`, `ev_water_level_avg_60`, `ev_water_temperature_avg_60`, `ev_wind_speed_avg_60`. Admin-editable afterwards, as on WIDN |
| D4 | Source | **The server's daily history file, over the station LAN**, signed in with the existing account (the Product Owner can't create a read-only one). Not the WebSocket: the file is already current to the minute, and one reader is simpler |
| D5 | How often | **Every minute, only the new rows:** SIMOLA asks for today's file from where its copy ends (HTTP Range), about 290 bytes a minute, so the newest data is at most about 2 minutes old (the PRD's freshness target is 3). The whole file is downloaded again at the first download of a day, after a gap, when the server answers that the range doesn't fit (the file got shorter or was rewritten), and once for yesterday early each day to check the copy. About 2 MB a day per environment, instead of about 300 MB for whole files every minute |
| D6 | No contact, and gaps | **As WIDB** (FR-ING-017): each period without an answer from the server is logged; when contact returns, the missed files are fetched and each gap minute gets a cause: rows there = "LAN or server's web app unreachable, nothing lost"; no rows and no contact = "power cut or server stopped"; contact but no rows = "logger or its link to the server down"; rows with every value empty = "logger or sensors down" (data availability kept, logger and sensors lowered, as on WIDN) |
| D7 | Warnings | **As WIDB, with the same editable limits:** "AWS Digi: no data since *hh:mm*" Critical after 6 minutes; "ingestion stale" after 8; "no connection since *hh:mm*" shown after 15 minutes, Major after 1 hour, Critical after 24 hours. One pair of limits for every fetched system: AWS Digi gets no separate ones |
| D8 | Daily values | **SIMOLA works out daily figures from the minutes it holds**, never takes the `_86400` columns as they are, because a restart resets them (§2). The method is checked against the files' own totals on days without a restart. *How the totals are worked out was corrected on 2026-12-14 (D12)* |
| D9 | History | **From 1 August 2024** (the Product Owner's choice; Claude had proposed 1 January 2025). About 860 days, about 360 MB, one file at a time with a pause, so the server is never busy. Files back to 1 January 2025 are verified (§2); whether the server has August–December 2024 is checked before the build. Days the server has no file for are listed, not invented |
| D10 | Who sees it | **As WIDN and WIDB**, the public page included |
| D11 | Bad minutes in daily values | **Minutes confirmed as bad are left out of the daily values** (Product Owner, later on 2026-12-11, after the −39.9 °C readings of November, §2). "Confirmed" means a detection an Admin confirmed (PRD FR-DQ-004) or a manual flag (FR-DQ-006); suspect minutes not yet reviewed count as they are. For the maximum and minimum temperature, a left-out minute takes with it every 10-minute extreme whose window holds it. The day's row says how many minutes were left out. For rain, evaporation, sunshine and radiation, which come from the server's running daily totals, a bad minute can't be taken out of the total: if that total's field has a confirmed bad minute in the day, the day's value shows as not available, with the reason (P9, approved by the Product Owner the same day) |
| D12 | How the daily totals are worked out (2026-12-14) | **Radiation and sunshine from the 1-minute solar radiation, rain from the rises of the server's total, evaporation from the pan's level plus the rain**, as proposed (T1, T2) in [aws-digi-daily-totals.md](aws-digi-daily-totals.md), after the whole history showed that the server also restarts without a gap, that its totals sometimes come back, and that its close row holds only the rain as evaporation. Evaporation is "not available" while the pan is nearly empty (under 10 mm) or full (105 mm or more) |
| D13 | Start of the figures (2026-12-14) | **8 August 2024 at 02:23 UTC**, the first sensor reading (T4). It changes D9: the files of 1, 2 and 7 August are blank, and there are none for 3–6 August |
| D14 | Bad minutes in sunshine and radiation (2026-12-14) | **Only the bad minutes are left out**, with the count on the day's row, as for the temperatures (T3). It changes P9 for these two; rain and evaporation stay "not available" |
| D15 | Daily values on screen (2026-12-15) | **Strips under the availability grid, no table**, approved from screenshots of the real history. One strip per value (rain, temperature as the day's range, evaporation, sunshine, radiation) on the grid's own columns, so a day sits under the same day; in a quarter or year the grid's weeks or months, with the rain's total, the temperatures' extremes and the others' mean per day. A row of marks for gaps and for restarts that made the server's figures differ; a hatched cell for a value not available, and one note across a strip with none in the period. A card reads out the day pointed at or selected: its values, the server's own figures under those they differ from, its gaps, and the minutes left out. "The day's row" in D11 and D14 is now this card. Plain tables are for exports (PRD UX-013) |
| D16 | Wind rose (2026-12-30) | **As on the AWOS pages, next to the chart of wind speed or wind direction, with classes in m/s:** below 0.5, 0.5–2, 2–5, 5–10, 10 or more. In the 90 days before, 30 % of the minutes were below 0.5 m/s, 53 % from 0.5 to 2, 17 % from 2 to 5 and 0.1 % above; the AWOS classes in m/s would put 70 % in one. No gust panel: AWS Digi has no gust fields. The pan's anemometer has no direction, so no rose |

## 4. How SIMOLA gets the files

**Every minute:** sign in if there's no valid token (refresh first, sign in again if that fails) → ask for today's
file from the end of the kept copy (HTTP Range, 30 s limit) → append the new bytes to the copy → check the new rows
(P2) → the worker reads them. If the server sends the whole file instead, or says the range doesn't fit, SIMOLA
downloads the whole file instead; one shorter than the kept copy is kept beside it with a warning (P4).

**Only these calls:** `POST /api/login`, `POST /api/refresh_token`, `GET /api/historical/<date>.csv`. The client
refuses any other path or method, and a test proves it. SIMOLA never changes anything on the server or the logger.

**Credentials:** three settings in Coolify per environment, entered by the Product Owner: the server's address, the
username and the password (secret). They are never logged, never shown, and never in the repository. Tokens are kept
in memory only.

**No Tailscale, no new network.** The worker reaches the server through the host's LAN route, the way the host
reaches the CDPs. Before building, one TCP connect from the staging worker confirms that route: done on 2026-12-11,
connected in 35 ms from the staging worker on its own Coolify network, so no new network is needed. The network safety
check runs before every deploy as now.

## 5. Details (approved as written, Product Owner, 2026-12-11)

| # | Question | Proposal |
|---|---|---|
| P1 | Storage | **A new wide table for the AWS type** (PRD decision G4: one wide table per system type) with all 61 parameters, so nothing has to be re-fetched if a sensor or figure is added later. The `health_*` and logger power columns are stored even while empty |
| P2 | Checks on every file | The header must start with `ts,` and name the known parameters (an unknown column is logged, not fatal); **NUL bytes are removed and counted**, with a warning; rows of another day are dropped and counted; a duplicated minute keeps the last row; a value that isn't a number counts as missing |
| P3 | Odd values | The pressure differences of about −1008 mb become **a validity rule** (as on WIDN, FR-DQ-001), proposed off by default for the Product Owner to switch on; they don't touch any mandatory field |
| P4 | The kept copy | **As WIDB (P6 there):** the latest copy of each day stays, a reprocess reads it without downloading again, and a file shorter than the kept copy is kept beside it with a warning |
| P5 | Staging | Fetches too, with its own copy of the settings: two readers on the server, each asking for a few hundred bytes a minute |
| P6 | Probes | **The server is not probed**: its fetch every minute already shows contact, so its reachability shows "not measured" (PRD FR-ING-007) |
| P7 | Refused sign-in | **Counts as no contact**, never as "logger or its link to the server down"; Problems says "AWS Digi: sign-in refused since *hh:mm*" with the no-connection item's severities, so the Product Owner knows to update the password in Coolify (PRD FR-DSH-010, E24) |
| P8 | Sensor types | **AWS Digi's mandatory fields are its own**, so changing them never touches an AWOS (PRD §9.2.2). *Changed by the Product Owner on 2026-12-11, for consistency:* where the instrument is the AWOS's kind, AWS Digi uses the AWOS's component type, code and name: ATRH (Air Temperature & Humidity), BARO, ANEM, RAIN and SOLR (Solar Radiation Sensor); the logger and the pan's three sensors are its own. Mandatory fields are kept per system type, so sharing a type shares no mandatory field |

P6–P8 were added with PRD v2.3 and approved as written by the Product Owner on 2026-12-11 (PRD v2.4).

## 6. What gets built (sketch)

As written into PRD v2.3:

- **FR-ING-018 · Fetch AWS Digi's history files** (new): the server's web app with sign-in, partial downloads and
  the call list in §4; history from 1 August 2024 (8 August since D13).
- **FR-ING-017 · Contact periods and gap causes** (changed): the AWS causes in D6.
- **FR-ING-002 · Parsing** (changed): the AWS CSV (P2).
- **§7.3.1, FR-KPI-003, FR-KPI-009** (changed): the AWS names of the two figures (D2), waiting for data, the causes.
- **FR-DSH-014 · AWS daily values** (new): daily values from the minutes (D8).
- **FR-DSH-001, -003, -010, FR-EXP-001** (changed): the AWS on the Overview, its board, outages and monthly PDF;
  warnings per D7.
- **§9.2.2** (seed): system `DIGI-AWS`, its site, server, logger, 8 sensors and mandatory fields (D1, D3).
- **Data:** a migration with the AWS system type, the wide table (P1) and the registry rows. Nothing existing is
  dropped.

**Screens to approve from screenshots before building**, on the real files: the Overview with three systems, the
AWS board, its outages with causes, the Problems items, and the monthly PDF.

## 7. Out of scope

- The WebSocket, and the server's logs (logger, sensor, station) and parameter events (possible later, like the
  AWOS alarm viewer).
- The `health_*` and logger power columns as figures, while they stay empty (they're stored).
- Anything written to the server or the logger: settings, restarts, users, the password.
- AWS Lagoi / Pekan Arba and the ARG network (MQTT, OPEN-02).

## 8. Questions for the station (not blocking the decisions)

- **Q1:** The address in Coolify's settings is the AWS Digi server, and the logger is a separate device (Product
  Owner, 2026-12-11). How does the logger reach the server: a cable, the LAN, radio? Do both share a power supply or
  a UPS?
- **Q2:** What should SIMOLA call its site on screen (the station's name, the garden, …)?
- **Q3:** The evaporation pan's water level read about 105.5 most of 4 December and about 6 since, and jumped from
  about 6 to 105.7 on 8 and 15 November. A refill, a sensor change, or a unit change? The server's daily
  evaporation equals the day's rain on wet days and stays at 0.0–0.4 mm on dry, sunny days: is that figure known
  to be wrong? *Answered in part from the history (2026-12-14): the figure is wrong because the server moves to the
  new day's level in its 00:00 row. Until 9 April 2026 the pan's level behaved normally; that day at 01:43 UTC it fell
  from about 100 mm to 7 mm in two minutes, and since then it reads only nearly empty or full. What happened to the
  pan or its sensor then?*
- **Q4:** Answered in part (2026-12-11, D1): temperature and humidity are one instrument; wind speed and direction
  are one too, the 10 m ultrasonic anemometer (corrected by the Product Owner the same day). *Sunshine is worked out from radiation: the minutes
  with 120 W/m² or more (found in the files, 2026-12-14).*
- **Q5:** Did something happen on 4 December at 20:15 UTC (03:15 WIB on the 5th)? The server's file looks cut by a
  power cut, and its software restarted at 20:34. 52 mm of rain had fallen that day.
  The same question for 6 November 05:41, 3 December 07:11 and 11 December 06:04 UTC: the rows stop for 5 to 19
  minutes and the server's daily values start again from zero, but the file isn't cut.
- **Q6:** When the logger stops or loses its link while the server keeps running, does the server's file get rows
  with empty values, or no rows? A day when that happened would show it.
- **Q7:** On 1, 6, 11, 13, 14 and 20 November the thermohygrometer read −39.9 °C and 0 % humidity for 12 to 69
  minutes. A known fault (a connector, the cable, the probe)?

## 9. As built (2026-12-12)

*The daily totals and the start of the figures changed on 2026-12-14: D12–D14.*

What the build found or settled, beyond §3 and §5:

- **A day's close is the next day's 00:00 row.** A row is labelled with the minute it ends, so the server's daily
  values close in the 00:00 row of the next day's file, not at 23:59. Day D is the rows from D 00:01 to D+1 00:00.
  On all 37 days without a stop (1 November – 10 December 2026) the six values then equal the server's own in that
  close row, the day's last minute included. The 23:59 row misses it: 0.2 mm of rain on 30 November, about
  1 J/cm² of radiation and 0.02 h of sunshine most days, and the evaporation, which the server works out at 00:00
  (6 November: 0.00 at 23:59, 16.46 in the close row). The screens' sample was rebuilt this way; its figures change
  slightly (30 Nov rain 0.8 mm instead of 0.6, 10 Dec evaporation 0.8 mm instead of 1.2). Data availability still
  counts the minutes labelled 00:00–23:59, as everywhere in SIMOLA.
- **1 November's fault** lasted 01:07–02:07 UTC (61 minutes): the 1-minute means swing between −36.9 and 30 °C and
  humidity drops to 0 %, while the −39.9 °C shows in the 10-minute minimums. With those minutes confirmed as bad
  (D11) the day's minimum is 24.1 °C instead of −39.9.
- **The sensors' fields.** Each sensor reports its mandatory fields, as on the approved screens. The other 51
  parameters are stored in `aws_minute` but given to no sensor until §9.2.2's grouping (still [P]) is approved; the
  pressure-difference rule (P3) needs that grouping, so it comes with it.
- **The logger** is valid in a minute whenever the row has any sensor value (`all_missing` false), as the sample
  counted it. A row with none is "logger or sensors down" (`logger_down`) for the logger and every sensor.
- **Names and units** come from the server's web app (its parameter list): pressure in hPa (the app says mb), the
  pan's water level in mm (no longer "to be confirmed"), the pan's wind run in km/day. The ten mandatory fields keep
  the screens' names.
- **The token refresh** is `POST /api/refresh_token` with `{"refreshToken": …}`, from the app's own auth settings in
  its public scripts (read on 2026-12-12, no sign-in). SIMOLA refreshes two minutes before the access token expires,
  and signs in again if that fails or a file is refused with 401.
- **Timing.** The worker asks at 10 s past each minute, as the server writes a minute's row a few seconds after it.
  "Nothing new" is a 416 answer whose length equals the copy's; any other 416, or a 200, downloads the whole file.
- **A server error page** or anything not starting with `ts,` is a failed fetch and nothing is kept. A day the server
  answers 204 (or 404) for has no file; the history job lists those days, and moves coverage to the first file when the
  first days from the coverage start have none (D9).
- **Finished days' daily values are kept** in `aws_daily` (migration 0017, 2026-12-14). Worked out on every request, the
  year 2026 took 7.7 s on staging, nearly all of it in Python. The recompute that keeps the availability counts keeps
  them too, so new data, a flag or a confirmed detection updates both. Raising `RULE` in `simola/kpi/daily.py` makes
  SIMOLA work the days out again after a rule change.
- **Settings:** `SIMOLA_DIGI_URL`, `SIMOLA_DIGI_USERNAME`, `SIMOLA_DIGI_PASSWORD` (`docs/runbooks/aws-digi.md`).
