# SIMOLA design: data-quality checks (FR-DQ revision)

**Status:** D1–D8 decided by the Product Owner, 2026-12-21. PRD v2.11 and the screens approved from mockups the same day, and built that day
(migration 0018). The rule review of §1 finished on 2026-12-22: the agreed values are in §10. D9 (turning them on together) was
decided on 2026-12-24, PRD v2.19. Tambelan's values are in §11, AWS Digi's in §12.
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
| D9 | Turning on the agreed rules (2026-12-24) | **One button per station** on the rules page instead of 67 separate saves: count over the whole history first, show it on a check sheet, then turn on the ticked sensors with one check of the history. The two rules that are on with older limits (18 and 29 of §10) get their agreed ones with it. A rule an Admin saved after the agreement is left alone. Counted on production's data on 2026-12-24: 139 suspects on 20 days at WIDN (869 minutes of mandatory fields at most) and one open QNH suspect withdrawn; 2 suspects at Tambelan. *Decided 2026-12-24 from the mockup: as drawn.* |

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
- **Comparing WIDN with WIDB, ever.** The stations are hundreds of kilometres apart, so their numbers say nothing about each other
  (Product Owner, 2026-12-23). Checks between sites stay within one station.
- Checks on WIDB and AWS Digi values against forecasts or satellite data.
- Confirming suspects automatically: every suspect still waits for an Admin (B11).

## 8. Questions for the station (not blocking the decisions)

- **Q1.** Runway 04's humidity read about 20 points below the other two sites on dry afternoons (12 Aug, 8 Oct,
  12 Oct 2026: 20 % against 44–45 % at the same temperature). Is the sensor known to do this?
- **Q2.** Rainfall reaches 300–700 "mm" in heavy rain at all three sites. Is it a running total, since when, and is
  the unit mm or tenths of a mm?
  *Answered from the data on 22 December 2026 (PRD v2.13):* the total since the last full hour, in tenths of a mm.
  So the 300–700 are 30–70 mm in an hour (27 Sep 2026 08:00 UTC: 682 at Middle, 71.0 mm in AWS Digi's gauge).
- **Q3.** How far is AWS Digi from WIDN's Middle site, and at what height? If close, its temperature and pressure
  could be compared with WIDN's.
- **Q4.** Runway 04's barometer read up to 0.46 hPa low before the 8 Oct calibration. Was the drift known? It has
  been falling again since, at the same rate (−0.07 hPa against Runway 22 in the week of 21 Dec, from +0.08).

## 9. Backtest of the new checks (2026-12-22)

The nine rules `simola propose-rules` made on staging (all off) were run with SIMOLA's own rule code over WIDN's
minutes from 24 Dec 2025 to 21 Dec 2026, read-only. They raised **86 hits in 26 events**, 800 field-minutes in all. Each hit
was then judged by hand against the other two sites, the rain, the wind, the AWOS alarms and the calibration
records. The judgement is not a measurement, and the limits come from the same year they were tested on.

| Rule | Limit | Hits | Wrong reading | Weather (false alarm) | Runway 04 dry-air question | Wrong time in the file |
|---|---|---|---|---|---|---|
| Spike, temperature | 1.4 °C | 22 | 20 | 0 | 0 | 2 |
| Spike, humidity | 14 points | 14 | 14 | 0 | 0 | 0 |
| Spike, dew point | 3 °C | 17 | 15 | 1 | 1 | 0 |
| Spike, QNH | 0.4 hPa | 8 | 4 | 1 | 0 | 3 |
| Spike, density altitude | 200 ft | 9 | 9 | 0 | 0 | 0 |
| Spatial, temperature | 3 °C, 15 min | 2 | 2 | 0 | 0 | 0 |
| Spatial, humidity | 15 points, 15 min | 8 | 1 | 3 | 4 | 0 |
| Spatial, dew point | 4 °C, 15 min | 6 | 0 | 0 | 6 | 0 |
| Spatial, QNH | 1 hPa, 15 min | 0 | 0 | 0 | 0 | 0 |
| **All** | | **86** | **65** | **5** | **11** | **5** |

**Recommended:** six rules as proposed, three changes. *Taken by the Product Owner as the values for the rule review,
2026-12-22.*
- **Spike QNH 0.4 → 1 hPa:** 3 hits, all of the barometer fault of 26 Dec 2025, and more of its minutes (25 against 15).
  The squall of 26 Feb (a real rise of 0.7 hPa) and the wrong times of 29 Jun no longer fire.
- **Spatial humidity 15 → 18 points:** 4 hits instead of 8. Two of the three showers that reached one site first go; the
  two Runway 04 hits lost are both on 9 Oct, which the dew point rule also flags.
- **QNH drift 0.3 → 0.2 hPa:** Runway 04's drift would have been reported from 28 May instead of 18 Jul. The only other
  warning is Runway 04 on 24–27 Dec 2025, before the calibration took effect. Healthy sites stay within 0.11 hPa on 99 % of days.

With these: 77 hits, 64 wrong readings, 2 weather, 9 Runway 04, 2 wrong times.

Also tested:
- **Return time:** 45 or 60 minutes instead of 30 finds nothing more, except one long density altitude stretch.
- **Speed and direction frozen together**, 15 minutes, not in calm: no hit in the year; at 5 minutes one (21 Aug).
- **Temperature and humidity drift** at 1 °C and 8 points: no warning, nor at 0.5 °C and 6 points.
- **Overlap:** both spatial temperature hits are also spikes. The rule is the backup for a fault that lasts longer than
  a spike may.

**What the hits show**
- **Probably sensors being handled.** On 16 Jun, 23 Jun and 12 Jul the same fault (temperature down by up to 63 °C, humidity
  to 9 %) moves from site to site, 7 to 48 minutes apart. The faults of 27–28 Dec 2025 fit the calibration recorded for
  27 Dec. SIMOLA has no record for the June and July days, nor for 6 Jun and 14 Oct (Runway 04 only). (Q5)
- **Runway 04 reads low in dry air.** When Middle reads 40–59 %, Runway 04 was 6–7 points lower and Runway 22 only 2
  lower, up to 8 Oct. Since the calibration it agrees at 50–59 %, but at 40–49 % it was 14 lower (164 minutes only). (Q1)
- **Wrong times in the AWOS files.** On 29 Jun 2026 both CDPs' one-minute files go from 14:00 back to 13:01, and from
  13:26 on to 14:27. The readings of 14:01–14:26 were written as 13:01–13:26. Up to v2.11 SIMOLA kept the later line of
  a repeated minute, so the real 13:01–13:26 were replaced. Since v2.12 the first readings stay (E25); 14:01–14:26 count
  as missing either way, at all three sites. On 16 Feb one line
  after 03:31 is dated 03:07. Elsewhere in the year a repeated line is one or a few single minutes: 22 days on CDP1, 19 on CDP2.

- **Q5.** Were the thermohygrometers handled or cleaned on 6, 16 and 23 June, 12 July and 14 October 2026?

## 10. The agreed rules for WIDN (2026-12-22)

The Product Owner went through all eight sensors, one step at a time, and closed each step the same day. The values
are for production, which has this version since 2026-12-22. `#` is the rule's number in production; 34 to 42 were
added there that day with `simola propose-rules`. **Bold** differs from the proposal.
[WIDN-CAT3.json](../../backend/simola/dq/agreed_rules/WIDN-CAT3.json) holds the values for `simola import-rules`; they were loaded on production on 2026-12-23,
except 18 and 29, which are on and get their limits when the agreed rules are turned on together (D9).

| Sensor | Field | # | Check | Agreed | Proposed |
|---|---|---|---|---|---|
| Anemometer | WD | 1 | Range | 0–360° | same |
| | WD | 2 | Stuck | 60 min | same |
| | WS | 3 | Range | **0–40 kt** | 0–21.2 |
| | WS | 4 | Stuck | **15 min, ignoring 0, together with WD** | 60 min, ignoring 0 |
| Temperature, humidity | TEMP | 11 | Range | **18–40 °C** | 19.5–36.4 |
| | TEMP | 13 | Step | 1.4 °C | same |
| | TEMP | 12 | Stuck | 60 min (on already) | same |
| | TEMP | 38 | Spike | 1.4 °C, back within 30 min | same |
| | TEMP | 39 | Spatial | 3 °C for 15 min, drift 1 °C | same |
| | RH | 8 | Range | 26–100 % | same |
| | RH | 10 | Step | 14 points | same |
| | RH | 9 | Stuck | **360 min, ignoring 97, 98, 99, 100** | 360 min |
| | RH | 36 | Spike | 14 points, back within 30 min | same |
| | RH | 37 | Spatial | **18 points** for 15 min, drift 8 points | 15 points |
| | DEWP | 5 | Range | **10–33 °C** | 14.6–32.9 |
| | DEWP | 7 | Step | 3 °C | same |
| | DEWP | 6 | Stuck | **120 min** | 60 min |
| | DEWP | 34 | Spike | 3 °C, back within 30 min | same |
| | DEWP | 35 | Spatial | 4 °C for 15 min, no drift | same |
| Barometer | QNH | 17 | Range | **1000–1020 hPa** | 1001.9–1018.7 |
| | QNH | 19 | Step | **1 hPa** | 0.4 |
| | QNH | 18 | Stuck | **180 min** (on already, at 120) | 120 min |
| | QNH | 41 | Spike | **1 hPa**, back within 30 min | 0.4 |
| | QNH | 42 | Spatial | 1 hPa for 15 min, **drift 0.2 hPa** | drift 0.3 |
| | DA | 14 | Range | 925–3175 ft | same |
| | DA | 16 | Step | 200 ft | same |
| | DA | 15 | Stuck | 810 min | same |
| | DA | 40 | Spike | 200 ft, back within 30 min | same |
| Ceilometer | LR1 | 20 | Range | 0–411 (100 ft) | same |
| | LR1 | 21 | Stuck | **180 min**, ignoring 0 | 540 min |
| Present weather | RA | 22 | Range | **0–100 mm** in an hour (needs v2.13) | 0–334 tenths |
| | RA | 23 | Stuck | **120 min**, ignoring 0 | 1440 min |
| Rain gauge | RA | 24 | Range | **0–100 mm** in an hour (needs v2.13) | 0–298 tenths |
| | RA | 25 | Stuck | **120 min**, ignoring 0 | 1440 min |
| Visibility sensor | RVR | 28 | Range | 0–89854 m | same |
| | RVR | 29 | Stuck | **15 min** (on already, at 60) | 60 min |
| | VIS | 30 | Range | 0–89697 m | same |
| | VIS | 31 | Stuck | 60 min | same |
| | ALS | 26 | Range | **0–50000 cd/m²** | 0–32369 |
| | ALS | 27 | Stuck | **180 min** | 60 min |
| Pyranometer | SOL | 32 | Range | 0–1450 W/m² | same |
| | SOL | 33 | Stuck | **180 min, nothing ignored** | 90 min, ignoring 0 |

**All 42 together** over 24 Dec 2025 to 21 Dec 2026, with SIMOLA's own rule code: **141 suspects in 28 events on 21 days**.
96 are on temperature, humidity and dew point, 20 on the barometer, 4 on the visibility sensor and 21 on the
pyranometer (all on 25 Dec 2025). If every one were confirmed, 871 minutes of a mandatory field would count as
unavailable: 596 of the pyranometer, 188 of the thermohygrometers, 59 of the visibility sensors, 28 of the barometers.

**Why some limits moved**
- **RVR stuck, 15 min:** only three stretches of 10 minutes or more in the year, all faults: Runway 04 on 29 Dec 2025
  04:45 (23 min, a cabinet door alarm 22 minutes earlier), Runway 04 on 7 Oct 2026 02:19 (17 min) and Runway 22 the same day
  04:31 (19 min), both with visibility sensor alarms. Every other stretch is under 10 minutes.
- **Solar stuck, nothing ignored:** at night the value moves between 0 and 2, at most 90 minutes unchanged, so a sensor
  that is dead at 0 can be caught. The same holds for ALS (at most 71 minutes, at 4 cd/m²).
- **Rain stuck:** the total restarts every hour, so 1440 minutes could only fire on a full day frozen; 62 minutes was the longest.

**Not covered:** a ceilometer frozen at 0 looks like a clear sky (up to 1,106 minutes for real), and the two
ceilometers disagree on cloud or no cloud in 18 % of minutes, so comparing them does not help.

## 11. The agreed rules for WIDB, Tambelan (2026-12-23)

**Status:** the Product Owner went through all five sensors, one step at a time, and closed each step on 2026-12-23 with the values
below. They are on staging and production since that day, all switched off until an Admin turns them on. [WIDB-CAT1.json](../../backend/simola/dq/agreed_rules/WIDB-CAT1.json) holds
them for `simola import-rules`.

**Method:** all of WIDB's minutes from 1 May 2025 to 22 Dec 2026 (about 835,000 per field, 597 days with data), read-only, run
through SIMOLA's own rule code. Each limit rests on what Tambelan itself has measured, never on another station's numbers.
There is one site, so no spatial check and no drift.

| Step | Sensor | Field | Check | Value | Seen at Tambelan |
|---|---|---|---|---|---|
| 1 | Anemometer | WD | Range | 0–360° | 1–360 |
| | | WD | Stuck | 60 min | longest 27 min, in calm |
| | | WS | Range | 0–50 kt | highest 36; above 30 kt on 13 days |
| | | WS | Stuck | 15 min, ignoring 0, together with WD | never 10 min |
| 2 | Temperature, humidity | TEMP | Range | 18–40 °C | 23.2–35.6 |
| | | TEMP | Step | 2.2 °C | largest 2.0 |
| | | TEMP | Stuck | 60 min | longest 42 min |
| | | TEMP | Spike | 2.2 °C, back within 30 min | none |
| | | RH | Range | 40–100 % | lowest 52 |
| | | RH | Step | 10 points | largest 8 |
| | | RH | Stuck | 360 min, ignoring 97, 98, 99, 100 | longest 285 min outside those values |
| | | RH | Spike | 10 points, back within 30 min | none |
| | | DEWP | Range | 15–32 °C | 21.2–29.8 |
| | | DEWP | Step | 2 °C | largest real one 1.6 |
| | | DEWP | Stuck | 60 min | longest 36 min |
| | | DEWP | Spike | 2 °C, back within 30 min | none |
| 3 | Barometer | QNH | Range | 1000–1020 hPa | 1003.4–1014.6 |
| | | QNH | Step | 1 hPa | largest 0.4 |
| | | QNH | Stuck | 180 min | longest 115 min |
| | | QNH | Spike | 1 hPa, back within 30 min | none |
| | | DA | Range | 925–3175 ft | 1400–2900 |
| | | DA | Step | 200 ft | largest 100 (the file has whole hundreds) |
| | | DA | Stuck | 1200 min | longest 816 min, at night |
| | | DA | Spike | 200 ft, back within 30 min | none |
| 4 | Rain gauge | RA | Range | 0–100 mm in an hour | highest 49.4 |
| | | RA | Stuck | 120 min, ignoring 0 | longest 86 min |
| 5 | Pyranometer | SOL | Range | 0–1450 W/m² | highest 948, see Q7 |
| | | SOL | Stuck | 180 min, nothing ignored | longest 87 min, at night |

**All 28 together:** 2 suspects in the whole history, both a wrong dew point in the first minute after an outage (25 Nov 2025 05:31,
28.6 °C at an air temperature of 24.9; 25 Apr 2026 10:12, 27.0 at 25.6). The step check marks the minute of the jump, which is the
first right one. Dew point is not a mandatory field, so confirming them changes no availability.

**Notes**
- **Wind sensor failures need no rule.** Of the 35 *wind sensor* error alarms, all 33 whose rain is known came in rain. The readings
  before them look normal, and the wind then goes missing for 1 to 44 minutes, which already counts as unavailable. In all, 406
  minutes have no wind speed while the barometer reports.
- **Temperature jumps are weather.** All ten changes of more than 1.4 °C in a minute go with the sun coming out or going in, or with
  a squall.
- **Humidity and dew point** have tight limits because the sea keeps the air humid, and with one site they are the only check.
- **Rain:** the gauge's driest months (January, March and August 2026: 9, 3 and 20 mm) are also dry in the ERA5 model for
  Tambelan (42, 19 and 9 mm). A blocked gauge reads 0 and looks like dry weather; no rule sees that.
- **Darkness by day is weather, not a dead sensor.** The solar value fell to 10 W/m² or less in full daylight 107 times for 10
  minutes or longer, up to three hours. It never dropped there suddenly, and 96 of the 107 came with rain within an hour. Two of the
  11 dry ones were looked at closely (12 Oct 2025, 7 Jun 2026): both fit a storm passing nearby. The value never stood still for more than 32 minutes between 00:00 and
  08:59 UTC.
- **0 at night is normal, 0 by day is a fault** (Product Owner, 2026-12-23). The rule does both without a day and night setting: at
  night the value keeps moving and never stood still for more than 87 minutes, so 180 minutes never mark a night. Simulated on 103
  days: a sensor dead at 0 from 01:00 to 10:00 UTC was caught on all of them, one dead for the 4 hours around noon on 102, one
  dead for 2 hours on none. With 0 ignored, none would be caught.

**What these rules cannot see** (for the station)
- **Q6. The barometer seems to be falling slowly.** Against the ERA5 model for Tambelan's own position, QNH went from −0.59 hPa
  (May 2025) to −1.30 hPa (Dec 2026). The same month a year later is 0.34 to 0.43 hPa lower every time (May to December), so it is
  not the season. A model is no reference barometer: it shows the trend, not the size of the error. SIMOLA has no calibration
  record for Tambelan.
- **Q7. The pyranometer reads about a third low.** In steady sun around noon it gives 55 to 73 % of the theoretical clear sky at
  Tambelan (Haurwitz model), in every month since the first data in May 2025, and least in September and October 2026. Possible
  causes: a wrong calibration factor, a dirty dome, a tilted sensor. The range stays at 1450, so that a repaired sensor is not marked.

## 12. The agreed rules for AWS Digi (2026-12-27)

**Status:** the Product Owner went through AWS Digi's sensors in seven steps and closed them on 2026-12-27 with the values below.
[DIGI-AWS.json](../../backend/simola/dq/agreed_rules/DIGI-AWS.json) holds the 26 rules of steps 2 to 7. Like the other lists they
stay off until an Admin turns them on (FR-DQ-010).

**Method:** all of AWS Digi's minutes from 8 Aug 2024 to 27 Dec 2026 (about 1.25 million per field), read-only, run through
SIMOLA's own rule code. Each limit rests on what AWS Digi itself has measured. There is one site, so no spatial check and no drift.
The values are SIMOLA's one-minute fields in the units of the logger's files.

| Step | Sensor | Field | Check | Value | Seen at AWS Digi |
|---|---|---|---|---|---|
| 1 | Pan level | `ev_water_level_avg_60` | Range, step | 8–106.5, 40 in a minute: **not in the list** | broken since 9 Apr 2026, see below |
| 2 | Pan water thermometer | `ev_water_temperature_avg_60` | Range | 20–43 °C | 22.9 to just under 43; one day above |
| | | | Step | 1.5 °C | 28 jumps, all at work on the pan |
| | | | Stuck | 240 min | longest 167 min, at night |
| | | | Spike | 1.5 °C, back within 30 min | 14 |
| | Pan wind | `ev_wind_speed_avg_60` | Range | 0–10 m/s | highest 6.17 |
| | | | Stuck | 1200 min, nothing ignored | longest 956 min, at 0 |
| 3 | Temperature, humidity | `temperature_avg_60` | Range | 20–38 °C | 21.8–34.3 outside the faults |
| | | | Step | 1.5 °C | largest 0.83 |
| | | | Stuck | 60 min | longest 38 min |
| | | | Spike | 1.5 °C, back within 30 min | none outside the faults |
| | | `humidity_avg_60` | Range | 35–100 % | lowest 42.85 |
| | | | Step | 10 points | largest 8.2 |
| | | | Stuck | 300 min, nothing ignored | longest 268 min |
| | | | Spike | 10 points, back within 30 min | none outside the faults |
| 4 | Barometer | `pressure_avg_60` | Range | 1000–1018 hPa | 1001.5–1014.8 |
| | | | Step | 1 hPa | largest real one 0.66, in a squall |
| | | | Stuck | 150 min | longest real one 96 min |
| | | | Spike | 1 hPa, back within 30 min | none |
| 5 | Wind at 10 m | `wind_speed_avg_60` | Range | 0–20 m/s | highest 10.75 |
| | | | Stuck | 15 min, ignoring 0, together with the direction | never more than 3 min |
| | | `wind_direction_prevailing_60` | Range | 0–360° | 0–360 |
| | | | Stuck | 60 min | longest 28 min, in calm |
| 6 | Rain gauge | `precipitation_accum_3600` | Range | 0–100 mm in an hour | highest 82.2 |
| | | | Stuck | 150 min, ignoring 0 | longest 114 min, two real showers |
| 7 | Pyranometer | `solar_radiation_avg_60` | Range | 0–1600 W/m² | highest 1463 |
| | | | Stuck | 1200 min, nothing ignored | longest 1032 min, at 0 |

**All 26 together:** 275 suspects on 32 days by SIMOLA's own count (FR-DQ-010) on production's records, 27 Dec 2026: 246 of the
thermohygrometer in its 16 faults, 25 of the water thermometer on 11 days, 4 of the barometer in its three freezes, none of the others.
The step suspects that belong to a spike are counted once, as a detection run does, so the numbers in the table add up to more.
Confirming every one would make 7,926 sensor minutes unavailable.

**Notes**
- **The pan level sensor is broken** since 9 April 2026 01:43 UTC and has no spare part. A flag without an end keeps it out of the
  figures (FR-DQ-006, v2.23). Its two rules would raise suspects every day for nothing, so they wait for the repair and are not in
  the list: loading the list would offer them.
- **The water's jumps are work on the pan.** All but one lie between 07:28 and 10:10 WIB, mostly on days when the pan was emptied; the
  other one is the adjustment of 7 Oct 2026.
- **The thermohygrometer failed 16 times** (29 Oct 2025, then from 16 Jun to 20 Nov 2026): the temperature falls to about −40 °C or
  climbs as high as 53.6, and the humidity often drops to 0 or stands still. It was replaced around 20 November or 4 December 2026.
- **The barometer froze three times in December 2026** for 14 to 19 hours, while the other sensors went on.
- **The 10 m wind sensor (ultrasonic) goes blind in rain:** speed 0 without a direction, 11 times for 46 minutes or longer. The direction is a
  mandatory field, so these minutes already count as unavailable, and a rule for speed stuck at 0 would add nothing.
- **Rain is a total per clock hour** that restarts at 0, so a step or a spike rule would fire after every heavy shower, and a value
  above 0 can stand still for up to about two hours when showers fall on both sides of the hour.
- **0 by day is not a fault here.** The pyranometer shows nothing below about 30 W/m²: every night is exactly 0 for about 12 hours,
  and dark storms read 0 too (2 % of the minutes with the sun 15° or higher). The 180 minutes of Tambelan would mark every night;
  1200 minutes mark a sensor that stays at 0 for a whole day. One stuck rule per field is possible, so a shorter freeze above 0 is
  not seen.
- **Gusts and clouds** change wind and light too quickly for step or spike rules.

**What these rules cannot see** (for the station)
- **Q8. A partly blocked rain gauge** looks like dry weather. Until April 2026 the pan's level confirmed the gauge (0.85 to 0.88 mm of
  level per mm of rain in every half year, which also says that the level is in millimetres); without the level sensor nothing does.
- **Q9. The pan wind is slower from the south** since about April 2026 (1.1–1.2 m/s instead of 1.5–1.6 at 3–4 m/s on the 10 m sensor),
  and unchanged from the north: something south of the pan may shelter it.
- **Q10. The water thermometer** read 1.4–3.5 °C above the air at night until the adjustment of 7 Oct 2026, and about 0 since: earlier
  values are probably about 3 °C too high.
- **Q11. The logger** left no records ten times between 3 and 19 December 2026, for up to almost five hours.
