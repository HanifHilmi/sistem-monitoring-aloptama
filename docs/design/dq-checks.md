# SIMOLA design: data-quality checks (FR-DQ revision)

**Status:** D1–D8 decided by the Product Owner, 2026-12-21. PRD v2.11 and the screens approved from mockups the same day, and built that day
(migration 0018). The rule review of §1 resumes once the checks are released.
**Source:** PRD v2.10 §7.5 (FR-DQ-001…008). Facts in §2 and §3 come from read-only queries of production's database
and from SIMOLA's own rule code run over one year of WIDN's minutes (24 Dec 2025, where the data starts, to 21 Dec 2026).

While reviewing WIDN's 30 proposed validity rules (step 1 of 8, the anemometer, 2026-12-21), the Product Owner
brought the usual quality-control set for automatic weather stations: **range, step, persistence (stuck/flat) and
error checks**, plus **spike, missing and neighbour (spatial) consistency checks**. The Product Owner asked to design
these checks first and to continue the rule review afterwards, with the full set.

---

## 1. Why

- The anemometer showed that a rule on one field can't tell a fault from real weather: a steady 1 kt at night is
  real wind, but WIDN's ultrasonic anemometer freezing would freeze speed **and** direction together (§3.3).
- Faults that only show against the other sites are invisible to single-site rules today: Runway 04's humidity
  reading 20 points low, and its barometer drifting for nine months (§3.1).
- The current "spike" rule is a step check: it marks the jump into a bad stretch and the jump out, not the bad
  minutes in between (§3.2). Confirming it takes the wrong minutes out of the figures.
- WIDB and AWS Digi have no rules at all.

## 2. What SIMOLA has today (verified)

| Check | In SIMOLA | How |
|---|---|---|
| Range | Yes | `range` rule: min and/or max |
| Step | Yes, named "spike" (UI: *Lonjakan*) | `spike` rule: change from the minute before (or *window* minutes before) larger than a limit |
| Persistence | Yes | `stuck` rule: unchanged for N minutes, with values to ignore (0 for rain, night-time sun) |
| Missing | Yes, built in, not a rule | A missing **mandatory** field makes the component unavailable for that minute (FR-REG-003); a missing optional field marks the field only; the files' missing tokens (`M`, `N/A`, `---`) count as missing |
| Spike | No | |
| Spatial | No | |
| Error | No | The AWOS alarm files are read and shown (FR-ALM), with a mapping of alarm names to components (Admin → *Pemetaan alarm*), but an alarm never touches validity |

The workflow around the rules stays as it is: a rule runs over the whole history when it is switched on or changed,
then on each new minute; what it finds is a **suspect** with no effect on figures; an Admin confirms or rejects it;
a confirmed detection on a mandatory field makes the component unavailable for its stretch (FR-DQ-004, -005); the
DCP is never affected.

## 3. What a year of WIDN's data shows (verified)

### 3.1 The three sites against each other

How far each site's minute is from the middle value of the three (half a million minutes each):

| Field | Usually (median) | 99 % of minutes within | 99.9 % within |
|---|---|---|---|
| Temperature | 0–0.2 °C | 0.5–1.2 °C | 0.8–1.8 °C |
| Humidity | 0–1 point | 5 (Middle, 22) – 10 (Runway 04) | 7–15 |
| Dew point | 0.1 °C | 1.0–1.1 (Middle, 22) – 2.3 °C (Runway 04) | 1.6–4.0 °C |
| QNH | 0–0.1 hPa | 0.1 (Middle, 22) – 0.5 hPa (Runway 04) | 0.2–0.7 hPa |
| Wind speed | 0 kt | 5 kt | 8–9 kt |

- **Sudden disagreement.** A difference held for 15 minutes or more (temperature 3 °C, humidity 15 points, dew
  point 4 °C, QNH 1 hPa) happened 16 times in the year, 12 of them at Runway 04's humidity and dew point: humidity
  19 points below the others for 34 minutes on 12 Aug and 48 minutes on 8 Oct, dew point 6.7 °C below for 35
  minutes on 12 Oct. Temperature and QNH almost never disagree this way.
- **Slow drift.** Runway 04's QNH, against the other two, averaged −0.03 hPa in January and fell steadily (about
  0.06 hPa a month) to −0.46 hPa on 5 Oct. On 6–7 Oct it returned to +0.03 hPa; SIMOLA's records show all three
  barometers calibrated on 8 Oct 2026. Middle and Runway 22 agreed within 0.02 hPa over the same months. A minute
  check at 1 hPa never fires on this; a daily average at 0.3 hPa would have flagged Runway 04 from July.
- **Drifting again.** Since the 8 Oct calibration, Middle has stayed 0.10 hPa above Runway 22 every week, while
  Runway 04 against Runway 22 has fallen from +0.08 hPa (week of 5 Oct) to −0.07 hPa (week of 21 Dec): about 0.06 hPa
  a month, the same rate as before the calibration.
- **Daily averages of healthy sites are steady.** 99 % of days within 0.10–0.11 hPa (QNH, Middle and 22), 0.14–0.25 °C
  (temperature; Runway 04 0.54, it runs 0.1–0.4 °C warm every month), 2.0–2.3 points (humidity; Runway 04 6.2).
  No temperature or humidity drift over the year: the largest daily average was 1.14 °C and 7.6 points.
- **Wind** differs too much between sites (5 kt in 1 % of minutes) for a useful spatial check.

### 3.2 Spike (away and back) against the step rule

A spike here is a jump of more than the step limit that comes back to within half that limit of the earlier value
within 30 minutes. The spike check marks the stretch away; the step rule marks only the jumps.

| Field | Limit | Spikes | Minutes in them | Step hits | Longest |
|---|---|---|---|---|---|
| Temperature | 3 °C | 14 | 85 | 21 | 29 min at Middle, 27 Dec 2025, about −59 °C from normal |
| Humidity | 14 points | 9 | 76 | 17 | 23 min at Runway 22, 16 Jun 2026 |
| Dew point | 3 °C | 11 | 56 | 26 | 28 min at Runway 22, 16 Jun 2026 |
| QNH | 1 hPa | 3 | 13 | 9 | 7 min at Runway 04, 26 Dec 2025 |
| Density altitude | 200 ft | 7 | 33 | 18 | 6 min |

### 3.3 Speed and direction frozen together (persistence over two fields)

- With any wind, speed and direction were never both unchanged for 10 minutes or more in the year; 5 minutes once
  (21 Aug, Runway 04, 3 kt at 106°).
- In calm the sensor always reports 0 kt at 360° (86,279 calm minutes); calm lasted up to 52 minutes, never an hour.
- The 14 nights of a steady 1 kt had 42–63 different directions each: real light wind.

### 3.4 Fields that must agree with each other (internal consistency)

Per site, in the year at WIDN and WIDB (rechecked 2026-12-21):
- dew point more than 0.5 °C above temperature: 0–3 minutes, all inside faults seen by other checks or single minutes.
  Without the 0.5 °C allowance it is 5,094–9,489 minutes a WIDN site, all but a few of them 0.1 °C of rounding in
  saturated air;
- humidity more than 5 points from what temperature and dew point give: 11–26 minutes at WIDN's sites, 1 at WIDB,
  never more than 3 minutes in a row;
- gust below the mean wind: never (the gust is 0 when there is none);
- calm with a direction other than 360°: 6–9 single, scattered minutes at WIDN's sites, 1 at WIDB.

AWS Digi, whole history: the humidity pair fails for at most 3 minutes in a row. Its thermohygrometer fault (below
15 °C on 16 days, 2,282 minutes) contradicts itself in only 4 of those minutes: temperature, humidity and dew point go
wrong together. A range rule with a 15 °C minimum would catch all 2,282.

### 3.5 The AWOS's own alarms

WIDN: 855 alarm events under 77 names in the year; WIDB: 120; AWS Digi has none (no alarm files). Mapped mostly to
RVR, the present weather sensor, the DCPs, lightning, the ceilometer and the anemometer; none to temperature and
humidity or the barometer. No alarm came during the −30 °C readings of 12 Jul or Runway 04's low humidity of
12 Oct. So alarms and data checks find different faults: alarms report instrument trouble while the values may
still look right (a dirty ceilometer window, an RVR head error); data checks find wrong values the instrument does
not report.

How long an alarm lasted can't be told from the files (checked 2026-12-21, all *Error* alarms mapped to a sensor):
- WIDN: of 68 alarms from first raise to the next logged clear, 20 have no clear, 37 a clear more than 24 hours later
  and 11 one within 24 hours. WIDB's wind sensor failure was raised 35 times and never cleared.
- Readings kept coming during the long ones: WIDN's three long "wind sensor failures" add up to 435 sensor-days, with
  wind in 99.96 % of their minutes.
- Around a raise (10 minutes before to 60 after), 75 of 152 have missing readings, which already make the component
  unavailable: all 35 at WIDB. In the other 77 every reading is there (present weather 37 of 40, RVR 31 of 51).

## 4. Proposed checks

Every check below produces suspects in the review queue, as rules do today, unless a decision says otherwise.

| Check | Status | What it flags | Settings | Applies to |
|---|---|---|---|---|
| **1. Range** | As today | A value outside min–max | min, max | Every numeric field |
| **2. Step** | Today's "spike", renamed | A change from the minute before (or *window* minutes) larger than the limit | max change, window | Fields that change slowly (temperature, humidity, dew point, QNH, density altitude) |
| **3. Persistence** | As today, plus a second field | Unchanged for N minutes; with a second field, both unchanged together | minutes, values to ignore, *together with* (another field of the component) | Every field; first use: wind speed together with wind direction, ignoring calm |
| **4. Spike** | New | A jump away that comes back within K minutes; flags the whole stretch away | max jump, return within K minutes (default 30) | As step |
| **5. Missing** | As today, built in | A missing mandatory field: the component is unavailable for that minute | Admin → mandatory fields | Every component |
| **6. Spatial** | New, WIDN only | A site's value far from the middle value of the sites for N minutes; and a daily average away from the others (drift) | difference, minutes; daily difference | Temperature, humidity, dew point, QNH at WIDN's three sites. Not WIDB or AWS Digi (one site each). Not wind |
| **7. Error** | New, as evidence (D7) | Nothing by itself: the sensor's AWOS alarms are shown beside its suspects, and an alarm can open a flag on its sensor | none | WIDN and WIDB, the sensors their alarms map to |

How each new check attaches to the data:
- **Persistence with a second field** marks both fields (a frozen anemometer is wrong in both).
- **Spatial** marks the field at the site that is away from the others; with only two sites reporting it raises
  nothing (it can't tell which one is wrong).
- **Error** marks nothing by itself; a flag opened from an alarm is an ordinary manual flag (FR-DQ-006).

Starting values come from the history, as for the rules today (OPEN-08), in a second pass after the build, with
the year-long backtest shown for each. From §3, a first idea: spatial 3 °C / 15 points / 4 °C / 1 hPa for 15
minutes; drift 0.3 hPa as a daily average; spike with the step limits and 30 minutes; wind frozen together 15
minutes.

## 5. Decisions for the Product Owner

| # | Question | Proposal |
|---|---|---|
| D1 | The check set | **The seven checks of §4** become FR-DQ-001. *Decided 2026-12-21: as proposed; D7 then made check 7 evidence only.* |
| D2 | Today's "spike" rule | **Renamed "step"** (UI: *Langkah*), its settings unchanged; "spike" (*Lonjakan*) becomes the new away-and-back check. Rules made so far become step rules (production, 21 Dec 2026: five spike rules, all proposals never switched on, no detections). *Decided 2026-12-21: as proposed.* |
| D3 | Persistence over two fields | **A *together with* setting** on the persistence rule; first use: wind speed with wind direction, ignoring calm, replacing the speed-only rule (step 1 of the review). *Decided 2026-12-21: as proposed.* |
| D4 | Spike | **Away and back within K minutes**, marking the stretch away. Refined 2026-12-21 from the year's data: a spike starts at a step jump (more than the limit from one minute to the next); it ends at the first value back within the limit of the value before the jump, within K minutes (default 30); missing minutes inside don't end it (12 Jul: the dew point went blank in the middle of the fault). With no return within K it is no spike and the step hit stands alone (a level shift: 28 Dec 2025 05:51 all three QNH jumped 2.5–3.4 hPa together and stayed, after which they agreed within 0.02 hPa, probably the calibration of 27 Dec being applied). When a field has both rules, one event is one suspect: the step hits at a spike's edges belong to the spike. Year at WIDN: temperature 14 spikes (89 min), humidity 15 (98), dew point 18 (100), QNH 3 (25), density altitude 11 (79); 8 step hits not part of any spike. *Decided 2026-12-21: as refined.* |
| D5 | Missing | **Stays built in** (mandatory fields); no rule. Today: a missing mandatory field makes the component unavailable for the minute (FR-REG-003) and shows in Problems after 5 minutes (FR-DSH-010); no record or a site without data after 2 minutes; the minute strip shows the cause (FR-DSH-009). Checked 2026-12-21, last 365 days: an optional field missing while its sensor reports is rare (dew point 1–37 minutes a site in the year, density altitude 75–229, gust and visibility 0); days with under 75 % of their minutes: 1 per WIDN site, 9 at WIDB, 0 at AWS Digi (3 days between 75 and 99 %, the lowest 1,097 minutes). AWS Digi's daily values have no completeness limit (the day's card shows its minutes); not needed now, to revisit if incomplete days appear. *Decided 2026-12-21: as proposed.* |
| D6 | Spatial | **Minute differences are suspects** like other rules. **Drift is a warning only** (on Health and in the Problems panel, with the offset and since when), not a suspect: a confirmed drift would take months out of the figures, and a slowly drifting sensor still measures, it needs calibrating. Refined 2026-12-21: minute mode on temperature, humidity, dew point and QNH (first idea 3 °C / 15 points / 4 °C / 1 hPa held 15 minutes: 16 events in the year, 12 at Runway 04's humidity and dew point); drift on QNH, temperature and humidity, a daily average beyond a limit on 3 days running (first idea 0.3 hPa, 1 °C, 8 points: in the year only Runway 04's QNH, 18 Jul to 5 Oct 2026, which ends at the calibration; the warning also takes 3 days within the limit to end, or it would have switched off and on again on 22–26 Jul, when the offset sat at 0.29–0.31 hPa); the warning is Minor, like *Calibration overdue*, and names the last calibration of the sensor. Fields all three sites get wrong at once (12 Jul) are left to range and spike. *Decided 2026-12-21: as refined.* |
| D7 | Error | Changed 2026-12-21 after checking the alarms' durations (§3.5) and the pairs (§3.4); the first draft made a component suspect while an *Error* alarm was active, and added four consistency pairs. **(a) Alarms are evidence, not suspects:** the review queue shows the sensor's alarms raised during a suspect or in the hour before it; an alarm in the history can open the flag form with its sensor and start filled in, and the Admin sets the end. FR-ALM-004 stays (no acknowledging or annotating). **(b) No consistency check:** the pairs never fail for more than 3 minutes in a row, and they miss AWS Digi's real fault. This narrows check 7 of D1. *Decided 2026-12-21: as changed.* |
| D8 | Order | **Build all of it, then finish the review** with the full set, sensor by sensor, the new checks' values from a backtest. In order: (1) the PRD revision and the screen mockups, for approval; (2) the build and its tests; (3) commit, staging, production, each on its own approval, none on 30–31 Dec; (4) the backtest of the new checks and the rule review from step 1. New rules arrive switched off, so the release changes no figure. *Decided 2026-12-21: as proposed.* |

## 6. What gets built (sketch)

- **Rules** (`backend/simola/dq/rules.py`): the step type (today's spike, renamed), the new spike, persistence with
  a second field; unit tests for every boundary, as today.
- **Spatial** needs more than one site at a time: a second detection path that reads the minute values of all of a
  system's sites together. Drift is a daily job writing a warning, not a detection.
- **Alarms:** the sensor's alarms beside each suspect, through the existing mapping, and the flag form opened from an
  alarm.
- **Migration:** existing `spike` rules and their detections become `step`; the new types allowed.
- **API and screens:** the rule form, the dry run and the review queue for the new types (the evidence of a spatial
  suspect shows the three sites' values); Health and Problems for drift. Mockups first (UX rule), approved from
  screenshots.
- **PRD:** FR-DQ-001 rewritten as the seven checks; FR-DQ-003 (detection over several sites), FR-DQ-005 (what each
  check marks), the glossary; a new version in §1.1.

## 7. Out of scope

- Comparing AWS Digi with WIDN (Q3 first).
- Checks on WIDB and AWS Digi values against forecasts or satellite data.
- Confirming suspects automatically: every suspect still waits for an Admin (B11).

## 8. Questions for the station (not blocking the decisions)

- **Q1.** Runway 04's humidity read about 20 points below the other two sites on dry afternoons (12 Aug, 8 Oct,
  12 Oct 2026: 20 % against 44–45 % at the same temperature). Is the sensor known to do this?
- **Q2.** Rainfall reaches 300–700 "mm" in heavy rain at all three sites. Is it a running total, since when, and is
  the unit mm or tenths of a mm?
  *Answered from the data on 22 December 2026 (PRD v2.13):* the total since the last full hour, in tenths of a mm.
  So the 300–700 are 30–70 mm in an hour.
- **Q3.** How far is AWS Digi from WIDN's Middle site, and at what height? If close, its temperature and pressure
  could be compared with WIDN's.
- **Q4.** Runway 04's barometer read up to 0.46 hPa low before the 8 Oct calibration. Was the drift known? It has
  been falling again since, at the same rate (−0.07 hPa against Runway 22 in the week of 21 Dec, from +0.08).
