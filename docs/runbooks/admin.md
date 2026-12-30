# Runbook: Admin operations (R2.2–R2.5, R3.1–R3.3, R3.7)

PRD FR-ADM-002, FR-ADM-003, FR-REG-003, FR-REG-006, FR-DQ-001..007, FR-REG-004/005; design in
[../design/r2.md](../design/r2.md) §3 and §4.3–4.5. All of this is in
**Admin** (Admins only), every change is in the audit log with before and after, and rule changes recompute the
figures in the background. Accounts and the audit log: [accounts.md](accounts.md).

## Which system you are changing (top of the Admin menu)

SIMOLA monitors several systems: AWOS CAT. III, AWOS CAT.I (Tambelan) and AWS Digi (PRD FR-ADM-001).

- **The system chooser** ("Sistem yang sedang diatur" / "System being edited") at the top of the Admin menu
  shows the system the Admin pages change, with its live status dot. AWS / ARG is listed as *coming soon* and cannot
  be chosen yet.
- **Sections for that system**, in the box under the chooser: review queue, flags, validity rules, jobs (Data
  quality); registry and metadata, calibration, alarm mapping, mandatory fields (Station). Their pages start with a
  highlighted chip naming the system: "changes on this page apply to this system only".
- **Sections for all of SIMOLA**, under *All systems*: settings, users, audit log and system health. Their pages
  start with a "SIMOLA" chip: "applies to every system in SIMOLA".
- **Your browser remembers the choice** (PRD v2.20): opening or reloading an Admin page keeps the system you chose
  last. Another browser or computer starts on AWOS CAT. III. Look at the chip when in doubt.
- **Links open their own system:** a suspect, a flag or a job opened from a system's pages, or *waiting for review* in
  the Problems list, opens the Admin page of that system, whatever was chosen before.

## Jobs (Admin → Jobs)

| Job | Does | When |
|---|---|---|
| Reprocess from CDP files | Reads both CDPs' files again for the chosen UTC days. *1-minute data* replaces the stored minutes and recomputes the figures; *alarms* and *reports* add any alarm row or report line not stored yet and change no figure. All are ticked by default | After a share outage or a corrected file; once after R3.2 is deployed, *reports* only, from 24 December 2025 to today, to load the report history |
| Recompute figures | Recomputes the daily figures from the stored minutes, without reading files | After a rule change (queued automatically) |
| Run validity rules | Checks the whole history with the rules that changed and raises their suspects; changes no figure | After a validity rule is turned on or changed (queued automatically) |
| Count suspects of the agreed rules | Counts what a station's agreed rules would raise; changes nothing | *Check and turn on* on the rules page |

- Jobs run on the system chosen at the top of the Admin menu; the list shows that system's jobs (and any job that
  belongs to no system).
- Days run newest first; the page shows progress, who started the job, its log, and a *Cancel* while it runs.
  Days already done stay done.
- Only one reprocess at a time. A whole history (about 317 days) takes about 21 minutes on staging.
- The command line still works (`simola reprocess [--sources minutes,alarms,reports]`, `simola recompute`,
  [history.md](history.md)); those jobs show "cli" as who started them.
- A reprocess of alarms only takes seconds: an alarm file exists only on days that had an alarm. Reports only:
  three small logs a day per CDP.

## Settings (Admin → Settings)

- **Availability colours:** green from / amber from (display only, not targets).
- **Waiting time for data:** a minute is judged this many minutes after it ends (1–15), so a file written a little
  late is not counted as missing. Past days are not affected.
- **Problems panel:** when each item appears (1–120 minutes).
- **Calibration "due soon":** how many days before its due date a calibration shows as due soon (1–180, default
  30).

Each section saves on its own. Nothing here changes stored minutes.

## Mandatory fields (Admin → Mandatory fields)

A component counts as available in a minute only when all of its mandatory fields have a value. Before saving, the
page shows this month's figure per site now and with the change. Saving:

- applies to **every period** since data began (OPEN-12);
- queues a full recompute (Admin → Jobs);
- is refused if a component would be left without a mandatory field it reports at its site (for example RVR with
  only ALS, which runway 22 does not have): SIMOLA could not load its registry otherwise.

The DCP rule (available when any field of its site has a value) is fixed.

## Components and in-service periods (Admin → Registry)

A component's in-service period (UTC, either end optional) limits its expected minutes: before *from* and after
*until* nothing is expected, so a sensor that is not yet installed, removed or being replaced does not lower
availability. Saving recomputes only the days between the old and the new dates.

## Records (Admin → Registry)

The registry page also holds the records (FR-REG-004):

- **Station:** WMO number (5 digits), airport name, coordinates, elevation, procurement year (1950 to this year),
  notes. Name and ICAO code stay as the registry has them.
- **Each site:** coordinates, elevation, threshold elevation, description.
- **Each sensor:** *Open* leads to the sensor's own page (PRD v2.31): its parts and their history, its calibrations and
  its record. *Edit* beside the details changes the sensor type, installed on (not in the future) and notes, the sensor
  as a whole, and its in-service period.
- **Supporting equipment** (the second list, beside *Sensors*): see below.

Viewers can read a sensor's page too, without the buttons: *Open this sensor's page* under its details on the site page.

Everyone sees these on the site pages, **except part and serial numbers, part notes and who changed them, which
only signed-in users see**. A save replaces the whole record; every change is audited with before and after.
Records never change a figure.

## Supporting equipment (Admin → Registry → Supporting equipment)

Servers, client PCs, radio links and power, per system (PRD v2.31, FR-REG-008). **It is in no count**: adding, ending or
replacing equipment changes no figure, no laik operasi and no problem, and starts no job. Signed-in users only.

- **Add equipment:** name, place (a site, or *Server & Client*), code, since when, notes. The code is proposed from the
  name. After saving, its page opens for the parts.
- **A new unit is a new part**, not new equipment: open the equipment and *Replace* the part. The old unit stays in the
  history.
- **Edit** (beside the details) changes everything about it, its code too (v2.32). Links with an earlier code keep
  opening it, until other equipment of the system takes that code.
- **No longer used:** give it an end date, so its history stays. **Recorded by mistake:** *Delete equipment* under *Edit*
  deletes it with all its part records, after a question. This can't be undone; the audit log keeps every record as it
  was, to type it in again.
- **A part recorded by mistake:** *Delete record*, in the part's *Edit* or beside its line in the history. The part it had
  replaced counts as installed again. A sensor's parts can't be deleted, because its calibrations count by them.
- A computer SIMOLA reads its data from can't be ended or deleted here.
- Every change is in the audit log, under *equipment*, its parts too.

**Loading a list at once:** `simola import-equipment <file.json> --actor <name> [--dry-run]` in the worker container:

```json
{"equipment": [{"system": "WIDN-CAT3", "code": "UPS", "name": "UPS", "place": "server", "notes": "…",
                "parts": [{"role": "Main unit", "manufacturer": "…", "model": "…", "serial_number": "…"}]}]}
```

`place` is a site's code in its page address, or `server`; `cdp` names the CDP when SIMOLA reads from that computer. Equipment that is already
there, under this code or with this code earlier, stays as it is and only its parts are written; what was deleted since
comes back. One refusal stops the import and nothing is written; run it with
`--dry-run` first. Keep the file private: the repository is public and the station's list is not.

## Topology (a system's menu → Topology)

A drawing of the system: what there is and how it is connected (PRD v2.33, FR-REG-010). **Anyone can see the names, the
areas and the lines once a drawing is saved**; signed-in users also the status and details; only Admins the addresses.
Never write a password anywhere in it, nor an address in a name: SIMOLA refuses names that look like one.
A system nobody has drawn yet starts empty, with everything it has in the list on the left.

- **Edit diagram** (on a computer, not on a phone): drag things from the left into the drawing, drag them around, and pull
  the **+** beside a thing to another one to connect them. The kind of line is chosen above: LAN cable,
  wireless LAN, serial, radio, power or cloud network (the internet, a VPN, a provider's network); click a line to
  change it. Cables find their own way: they never join, and go around the boxes between their ends. Drag an
  area's name to move the area with everything in it, and its corner to resize it. *Undo* or Ctrl+Z takes back one step at a time.
- **Nothing is kept before *Save*.** If another Admin saved meanwhile, SIMOLA says who and when, and asks which drawing to
  keep.
- Click a thing for its name, its address, its picture and its connections. **Equipment has one name:** change it here or in
  *Registry and metadata*, and it changes in both; from here once the diagram is saved. Its code, parts and history stay.
- **Addresses:** *Add an address* gives a device more than one, up to 6, such as a computer in two networks. Admins see them at
  once; press *Hide addresses* before you show the drawing to somebody else. A box that has a problem says so first.
- *Add a second end* draws the same equipment in two places, under one name. Two devices, such as the two ends of a radio
  link, are better recorded as two: each then has its own name, parts and serial number.
- **Take out of the diagram** deletes nothing: equipment goes back to the list on the left.
- Things from *Only for drawing* have a dashed border. *Record as equipment* makes one a real item of the list.
- **A dot means that SIMOLA reads its data.** No dot means not monitored, not that all is well.
- Every save is in the audit log, under *topology*: what was added, taken out, renamed and moved. For addresses only how
  many changed.

**Loading a first drawing:** `simola import-topology <file.json|-> --actor <name> [--replace] [--dry-run]` in the worker
container; the file's form is described in `backend/simola/topology_import.py`. A system that has a saved drawing keeps it,
unless `--replace` is given. Keep the file private, like the equipment list.

## Sensor parts (a sensor's page, or an equipment's)

A sensor is made of physical parts, each with its own numbers: the thermohygrometer and its MARS, the barometer and
its quadplate, the ceilometer and its blower, the RVR's transmitters, receivers, logger and (Runway 04) ALS. Each
part has a name, manufacturer, model, part number, serial number, firmware, installation date and notes. Part names
stay in English in both languages.

- **Usual parts:** each sensor type has a list of the parts it usually has. The ones not entered yet show as
  "not recorded yet" with *Add*. Any other part can be added by name.

  | Sensor | Usual parts |
  |---|---|
  | DCP | Data logger, Power supply |
  | ATRH | Thermohygrometer, MARS |
  | BARO | Barometer, Quadplate |
  | ANEM | Wind sensor |
  | RVR | Transmitter 1, Transmitter 2, Receiver 1, Receiver 2, Logger, and ALS where the RVR reports ambient light |
  | CEL | Ceilometer, Blower |
  | PWX | Present weather sensor |
  | RAIN | Rain gauge |
  | SOLR | Pyranometer |
  | LIGH | Lightning detector |

- **Replace** (a physical swap, e.g. the Runway 04 thermohygrometer on 14 October): give the date the old part came
  out and why, then the new part (same name, maker, model and part number filled in; type its serial number). The
  old part keeps its record with the removal date and reason, the new one is linked to it ("replaced S/N …"), and
  one audit entry, *Replaced a part*, holds both. It can be entered after the fact: the part history shows the
  swap date, the audit log when it was entered.
- **Edit** corrects a mistake (a mistyped serial number); it is not a replacement. The audit log keeps before and
  after.
- **Remove** takes a part out without a replacement (e.g. sent for repair). It stays in the history.
- *Replacements* shows the units that followed each other on a time line, and below it every part that came out, with
  its date and reason.
- Parts are never deleted and never change a figure. A part comes out once, on or after its installation date, and
  a replacement goes in on or after that day.

On 2026-11-20 (migration 0012) each sensor's existing details became its first part, named after its main unit
(Data logger, Thermohygrometer, Barometer, Wind sensor, Ceilometer, Present weather sensor, Rain gauge, Pyranometer,
Lightning detector). An RVR's record described the whole visibility sensor, so it became "Visibility sensor":
rename it (*Edit*) to the unit that carries that serial number, and add the others.

## Calibration and laik operasi (Admin → Calibration, or a component's page)

Everything on this page is for signed-in users. The public only sees, on the site pages, whether each component is
calibrated: *calibrated* when it counts as laik operasi (below), *not calibrated* when it does not, or that there is
no record; never a date, a certificate or the reason (PRD v2.16, D:LAIK).

Every component is calibrated, DCPs and loggers included. A record holds the date (UTC, not in the future),
performed by, certificate number, the date the certificate was validated, **the result written on the certificate
(laik or tidak laik)**, notes, and the next due date, given as a date or as an interval of 1–120 months
(31 January + 1 month = 28 or 29 February).

**Laik operasi** is worked out from the **latest** record, for any day:

| Shown as | When | Counts as laik operasi |
|---|---|---|
| laik, certificate validated | in date, the certificate is validated and does not say tidak laik | yes |
| laik, certificate in process | in date, the certificate is not validated yet | yes |
| tidak laik | the certificate says so, from the day it was validated | no |
| overdue | from the day after the due date; also a **minor** Problems item for signed-in users | no |
| no record yet | never calibrated | no |

A component that is not in service that day (Registry) is listed as such and not counted at all (v2.18). A certificate
validated before the results were kept (before v2.15) has no result; it counts as laik. "Due soon"
(the window is in Settings, the due day included) is only a warning: the component still counts.

The page shows the count of the system chosen in the Admin menu, then every component per site with a line from
its calibration to its due date and a mark for today. Click a component for its history.

- **Record a calibration** (*Catat kalibrasi*): choose one component, several, or a whole site. The same date,
  due date, performed by and certificate go to each of them, and nothing is saved if one is refused. A component
  that already has a calibration on that date is refused, so pressing twice adds nothing.
- **Enter certificate results** (*Isi hasil sertifikat*): for calibrations still in process, grouped by date.
  Enter the validation date and, per component, laik or tidak laik as the certificate says; *all laik* fills
  them at once. What stays "in process" is not changed.
- Both forms say what the count becomes before you save.

**Part calibrated** (R3.7): a calibration can name the part its certificate covers (one of the sensor's installed
parts; a new calibration offers the last calibration's part). The status stays per component. Calibrations
recorded before 2026-11-20 name no part, and neither do those recorded for several components at once.

Records can be corrected or removed; a removed record leaves the history (the status falls back to the one before
it) but stays in the database and the audit log (PRD §9.6). Every change is in the audit log.

Signed-in users also see, in the board's component panel and the day view, **what changed this component's
figures** in the period: flags on it, decisions on its detections, mandatory-field and in-service changes, and
reprocess or recompute jobs over the period (FR-AUD-003).

### Loading many records at once

`simola import-records <file.json> --actor <name> [--dry-run]` (in the worker container) loads sensor records,
parts and calibrations from a JSON file, for example what the station already knew before SIMOLA:

```json
{"components":   [{"site": "04", "type": "ATRH", "installed_on": "2025-12-23",
                   "parts": [{"role": "Thermohygrometer", "model": "…", "serial_number": "…"},
                             {"role": "MARS", "serial_number": "…"}]}],
 "calibrations": [{"site": "04", "type": "ATRH", "date": "2025-12-27", "performed_by": "…",
                   "interval_months": 12, "validated_on": "2025-12-31", "result": "laik",
                   "notes": "…", "part": "Thermohygrometer"}]}
```

- Every entry is checked with the same rules as the screens first; one refusal stops the import and nothing is
  written (the command lists every problem). `--dry-run` checks and counts, then writes nothing.
- A component entry changes only the fields it names. A part entry updates the installed part of that name, or
  adds it; replacements are made in the screens. The older form, with `manufacturer`, `model`, `part_number`,
  `serial_number` and `firmware` on the component, fills the sensor's main part.
- A calibration's `part` names an installed part; its `result` (`laik` or `tidak_laik`) needs `validated_on`, and
  is left out when the certificate is in process. A calibration is skipped when the component already has one on
  that date, so running the same file twice adds nothing.
- Every change is in the audit log under `--actor`, like a change made in the screens. Records never change a
  figure, so nothing is recomputed.

## Manual flags (Admin → Flags, sensor charts, minute map)

A flag marks a UTC time range of one or more components as bad data. Flagged minutes count as lost for those
components only: SLA, the CDPs' uptime and the DCPs are never affected.

- **Where:** on a sensor chart (*Flag a range*, then drag across the bad data), in the minute map of a component's
  day (*Flag minutes*, then drag or click the first and last minute), or from scratch in Admin → Flags. Sky,
  weather and lightning views start from the whole chart window; adjust the times in the form.
- **What it needs:** components (never a DCP), from and until in UTC (the *until* minute is not included), a
  reason (sensor fault, maintenance, calibration, environmental, other) and a note of 3–500 characters.
- **Past only:** the range must end by the current minute. Flag work that is still going on once it is finished.
- **What it costs:** before saving, the form shows per component how many valid minutes will count as lost.
  Minutes already lost (no data, a missing field, another flag) keep their cause and are not counted twice; a
  minute under two flags belongs to the older one.
- **After saving:** the days it touches are recalculated (Admin → Jobs, usually well under a minute); the board says
  so until it is done. Charts shade the range with its reason, the minute map shows the minutes as *Flagged*, and
  the outage list shows *Flagged · reason*.
- **Who sees what:** everyone sees the time and the reason; the note and who flagged it are shown to signed-in users
  only.
- **Editing and removing:** both are recalculated and audited. A removed flag stays in the list (*Show removed
  flags*) and in the audit log; its minutes count as they did before.
- **For a long absence** (a sensor removed for weeks) set its in-service period instead; the form suggests it for
  ranges over 31 days.

**Staging until R1 is accepted:** no flags in December 2026 or in the two reference months. The acceptance recount
(`tools/recount.py --daily`) counts the raw files and knows nothing about flags. Test flags (UAT U4) go on another
month and are removed after the test; the recount then matches again.

## Validity rules (Admin → Validity rules)

A rule checks one measured field of a component type, at every site or at one site (a site's rule replaces the
all-sites rule of the same kind there, even when it is off):

| Rule | Suspect when | Parameters |
|---|---|---|
| Range | a value is below the minimum or above the maximum | min and/or max |
| Step | the change between valid minutes is larger than this | largest normal change; within N minutes (1–60) |
| Stuck | the same value lasts this many minutes or more | minutes (5–1440); values allowed to stay (0 for rain); a second field that must be unchanged too |
| Spike | a value jumps away and comes back to where it was | largest normal change; back within N minutes (1–60) |
| Spatial | a site is far from the middle value of the sites | largest normal difference; minutes (5–1440); drift limit |

Until PRD v2.11 the step rule was called "spike"; the update renames the existing rules and detections.
Older audit log entries keep the old word.

Missing values never fire a rule; a missing minute ends a stuck run or a spatial stretch and is never compared by a
step rule. Inside a spike missing minutes don't matter. Text fields (present weather, sky, lightning) and gust events
have no rules. Missing data itself needs no rule: it always counts.

- **Stuck, together with another field:** only minutes in which both stay unchanged are suspect, and a confirmed one
  marks both. Made for wind speed with wind direction: an ultrasonic anemometer that freezes keeps both.
- **Step and spike on one field:** one event is one suspect. The jump away and the jump back belong to the spike.
- **Spatial** works on temperature, dew point, humidity and QNH, where three sites report the field, and always covers
  all sites. Its history box shows how far apart the sites usually are.
- **Drift:** with a drift limit on a spatial rule (temperature, humidity, QNH), a daily average beyond the limit three
  days running raises a Minor problem for signed-in users, until three days running are back within it. It is never a
  suspect and changes no figure: the sensor needs calibrating. *System health* shows a year of daily averages per
  sensor. After an update or a long stop the worker fills missing days, a month at a time.
- **AWOS alarms** raised on the same sensor from an hour before a suspect until its end are shown beside it as
  evidence. An alarm never makes a suspect. An Admin can open a flag from one (AWOS alarms → History → *Flag sensor*):
  the sensor and the start are filled in, the end is not, because the AWOS often doesn't log it.

- **Proposed rules (OPEN-08):** `simola propose-rules` (in the worker container) works out each field's history
  and creates a range and a stuck rule, a step and a spike rule (temperature, dew point, humidity, QNH, density
  altitude) and a spatial rule (temperature, dew point, humidity, QNH with three sites), all **off**. It only adds
  kinds a field doesn't have yet. The rules page shows them in blue. Open one: the history box shows the usual range, the extremes, the
  longest unchanged run and the largest minute-to-minute change; the dry run shows what it would have raised over
  the last 30 days. Adjust, then tick *Approve and turn on*.
- **Turning on the agreed rules together** (AWOS CAT.III and AWOS CAT.I; FR-DQ-010): the bar above the list says how
  many agreed rules are still off, and how many are on with an older limit. *Check and turn on* does it in two steps:
  1. **Count:** a job goes through the whole history, one to two minutes, and changes nothing. You may close the page.
  2. **Check sheet:** how many suspects come, on which days, per sensor and per rule, and how many minutes would become
     unavailable if you confirmed them all. Untick a sensor to leave it out; it stays in the bar for later. *Approve
     and turn on* saves all ticked rules at once, under your name, and checks the history in one job. After that the
     suspects are in the review queue.
  - A rule an Admin saved **after** the agreement, on or off, is left alone and not offered again.
  - A count holds for an hour, and only while no rule changes. After that SIMOLA counts again.
  - Turning off stays one rule at a time.
- **Loading agreed values:** `simola import-rules <file.json> --actor <name> [--dry-run]` (in the worker container; `-` reads
  standard input) fills in a list of rules, so nobody has to type them in. The agreed lists are in
  [backend/simola/dq/agreed_rules](../../backend/simola/dq/agreed_rules/): one file per station, and each names its own station and the
  day it was agreed (`agreed_on`). They ship with SIMOLA, so *Check and turn on* needs no import first.
  - It never turns a rule on. Rules it adds are off and shown as proposed; rules it changes stay off. Approve and turn them on in
    the screens, one by one or together.
  - A rule that is **on** is left alone, and the command says which values the file has for it. Change it in the screens.
  - Rules the file doesn't name stay as they are, and a second run changes nothing.
  - Everything is checked first; one wrong entry stops the import and nothing is written. `--dry-run` only lists what would
    change. Every change is a new version, in the audit log under `--actor`.
- **Every save is a new version, and only the newest is in effect.** The editor lists them newest first: "in
  effect", then "replaced <time>", each with what it changed (values, scope, turned on or off, approved). Saving
  stays disabled until something changes.
- **A new version replaces the old ones.** Their open suspects are withdrawn from the review queue (the editor says
  how many); confirmed and rejected detections keep the version that raised them, and confirmed ones keep counting.
  Turning a rule on, or changing one that is on, re-checks the whole history as a job (Admin → Jobs, *Run validity
  rules*); turning it off withdraws its open suspects too.
- **Deleting:** a rule that never raised anything (made by mistake) can be deleted; one that did can only be turned
  off, because its detections name it. Versions are never deleted.
- **Overlaps:** the editor warns when a site rule replaces the all-sites rule of its kind there (or when sites keep
  their own), and the dry run counts stretches other rules of the field already raised.
- **When rules run:** the worker checks the latest minutes every minute; a reprocess checks its days again.

## Review queue (Admin → Review queue)

A rule's hit is a **suspect**: it changes nothing. Open one to see the field's chart around it, what the rule saw
and what confirming would change; confirm (bad data) or reject (data is fine) with an optional note, or tick
several and decide them together. Decisions can be reversed later; each is in the audit log.

- **Confirmed on a mandatory field:** the component is unavailable for that stretch; the days are recalculated.
  Minutes already lost (no data, a missing field, a flag) are not counted twice; flags come first.
- **Confirmed on an optional field:** the field is marked bad; the figures do not change.
- **Rejected:** not raised again by the same rule version, even when the stretch grows.
- **Who sees what:** confirmed detections are shown to everyone (time and rule); suspects, rejected ones, notes and
  who decided are for signed-in users. Signed-in users also get a Problems item while suspects wait.

**Staging until R1 is accepted:** do not confirm detections in December 2026 or in the two reference months (the
acceptance recount counts the raw files). Rejecting is harmless.

## AWOS alarms (Alarms page; Admin → Alarm mapping)

The worker reads `alarm/091ALARM.<date>.dat` from both CDPs every minute (FR-ING-008): today's, and yesterday's for
the first two hours of the day. Like the report logs, older files are read only by a reprocess job with *alarms*
ticked (FR-ING-010: a deploy or restart never starts one): use it to load the history on a new server, or for days
missed while the worker was down. On staging and production the history since 24 December 2025 is loaded. The
health page shows each CDP's alarm reader.

- **Each change once.** Each CDP runs its own alarm detection, so both usually log the same change, seconds apart
  (once 85 s apart). Rows with the same name, type, state, active flag and message from different CDPs within
  2 minutes of each other are one change, listed with both CDPs. Each CDP's rows are kept as read, so re-reading a
  file adds nothing.
- **Active.** The AWOS logs a raise far more reliably than a clear: an alarm is often raised again with no clear
  in between, and on 6 November 2026, 47 of the 75 alarm names had "active" as their latest change, some since
  December 2025. So an alarm counts as **active** only while its latest change says active and is at most
  **24 hours** old. Older ones are listed under *older alarms with no clear logged* on the Alarms page, and are not
  counted in the Problems panel.
- **Raised** marks a change that raised the alarm; an acknowledgement of an alarm already active is shown as
  *Acknowledged*. The per-day chart and the day view's minute outlines count raises only.
- **Who sees what.** Alarms are for signed-in users only: the "N active AWOS alarms" item in the Problems panel,
  the list, the history, the site pages' alarms and the day view's alarms. The public sees none of them, not even
  the count (Product Owner, 2026-11-13; one AFTN alarm message contains a network address).
- **Mapping.** A name is placed when it is first seen: the 75 names seen up to 6 November 2026 from their name
  (DCPA = Runway 04, DCPB = Middle, DCPC = Runway 22; the rest of the name gives the sensor; GPS, AFTN and the
  barometer-range alarm are the station; `RLS0_Missing` is Runway 04). A name not seen before arrives **not
  assigned** and is listed first under Admin → Alarm mapping. A change there applies to the whole history at once
  and is audited (`alarm_mapping_changed`).
- SIMOLA never acknowledges an alarm; that is done on the AWOS.

## METAR, MET REPORT and TAF (the reports page)

The worker reads `reports/METAR.<date>.log`, `METREPORT.<date>.log` and `TAF.<date>.log` from both CDPs every
minute: today's, and yesterday's for the first two hours of the day (FR-ING-009). It does not read older logs by
itself (FR-ING-010): after the R3.2 deploy, start one reprocess job with only *reports* ticked, from 24 December
2025 to today. The health page shows each CDP's report reader.

- **Each report once.** Each CDP logs the reports it sends, usually both, up to two minutes apart (the widest pair
  seen was 117 s). Lines with the same text from different CDPs within 2 minutes are one report, listed with both
  CDPs. A CDP that logs the same report twice sent it twice: both are kept. Each CDP's lines are kept as read, so
  re-reading a log adds nothing.
- **Different texts are different reports.** On some evenings the CDPs logged different METARs for the same time
  (e.g. 1 November 2026, 21:30–23:30: CDP1 an `AUTO` report, CDP2 another); both are listed, each with its CDP.
- **Never decoded** (FR-RPT-004): the text is shown and copied exactly as issued. The AWOS's notes after the `=`
  (runway in use, why a SPECI or SPECIAL was sent) are shown as labels beside it.
- **For signed-in users only** (PRD v2.17, D:RPT): the latest of each type, a UTC day's archive, and a search over at
  most 31 days. The public sees no report, on the site or through the API. `SIMOLA_REPORTS_OPEN_TO` in Coolify lets
  in an application that read the latest reports before v2.17, by its internet address, until it uses its own key
  ([applications.md](applications.md)); if
  that address changes, the application gets "sign in first" (401) until the setting is changed and redeployed.
- A line still being written (no line end yet), or a TAF without its `=` at the end of the log, is read on the next
  cycle. Lines that cannot be read are counted as parse warnings on the health page.

## Data quality and definitions (public pages)

- **Data quality** shows, for a period of at most 93 days, the minutes manual flags and confirmed detections cost
  each sensor, with their reasons (flag reason, detection rule). The minutes are the outage list's, so they always
  match it: a minute a flag covers that was already lost for another reason stays under that reason. Signed-in
  users also see the suspects waiting for review that overlap the period (D7).
- **Definitions** ("How the figures are calculated", linked from every page's footer) explains each figure, with the
  mandatory fields, the grace and the colour thresholds as they are set now, and the definitions version
  (`simola/kpi/definitions.py`). A change to a formula needs a new version there; exports and the monthly report
  carry it. Changing mandatory fields does not change the version.

## CSV exports (Exports page, Viewers and Admins)

- Four files: **daily availability** (system, CDPs, sites and sensors, one row per UTC day and scope; up to a year),
  **1-minute data** for one site (each sensor's status and merged values per minute; up to 31 days), **alarm
  history** (type and place filters as on the alarm page; up to a year) and **flags and detections** (active flags
  and confirmed detections, or every detection; up to a year).
- Summing a month of the daily file gives the month's figures; the page explains how (UAT U7).
- Every download is in the audit log as "Downloaded an export", with its period and options. A person gets at most
  ten files a minute; the eleventh is refused with a message on the page.
- Files are made on request and never stored. A month of 1-minute data takes a few seconds.

## Monthly report (PDF, Exports page, Viewers and Admins)

- Pick the month and the language (Bahasa Indonesia or English) and press **Download PDF**. Last month is picked
  by default. The report is drawn on the server and takes a few seconds; the button counts the seconds.
- Eight pages: the cover with the month's headline figures and a sign-off box, the KPI summary, sites and
  sensors, the month day by day (chart, table and the colour grid), the longest outages, alarms, data quality,
  calibration, and how the figures are calculated. Every figure is the dashboard's for the same month.
- Calibration is shown as it stood on the month's last day, with how many components were laik operasi on that
  day, so making a past month's report again gives the same pages unless a record was added or corrected since. A month that is still running says up to when it counts; days before the data starts say "no data
  coverage".
- Only one report is drawn at a time on the whole server: a second request in the same seconds is told to try
  again in a minute. Reports and CSV files together count toward the ten files a minute.
- Every report is in the audit log as "Downloaded an export" (monthly-report, with the month and language). Reports
  are made on request and never stored.

## How the rest of SIMOLA follows

- The worker checks for registry changes before every rollup (every 30 s) and reloads the rules; recompute jobs
  always read them fresh.
- Each API process keeps the registry for up to 60 s, so a page may show the old rules for up to a minute.
- Flags are read from the database on every request (no cache): pages show a new flag at once, and its figures
  once the recompute is done.
