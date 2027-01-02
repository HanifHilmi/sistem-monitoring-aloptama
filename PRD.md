# Product Requirements Document — Sistem Monitoring ALOPTAMA (SIMOLA)

## 1. Document Control

| Field | Value |
|---|---|
| **Document title** | Product Requirements Document — Sistem Monitoring ALOPTAMA (SIMOLA) |
| **Product name** | SIMOLA (Sistem Monitoring ALOPTAMA) |
| **Version** | 2.46 |
| **Status** | **Approved** by the Product Owner on 2026-11-04 (v1.0). R1 implementation authorized 2026-11-04. v1.1 is a wording-only redaction for the public repository; v1.2 records the dashboard approved on 2026-11-09 (FR-DSH-001); v1.3 records the go decision for the cutover (2026-11-11); v1.4 hides the alarm count from the public and keeps names in English in both languages (2026-11-13); v1.5 adds sensor parts (FR-REG-004, 2026-11-20); v1.6 has the Admin area name the system it changes (FR-ADM-001, 2026-11-20); v1.7 moves the hostnames to `stamet-rhf.com` (2026-11-21); v1.8 writes the on-request backups accepted in v1.3 into the requirements (2026-11-22); v1.9 adds the AFTN check (FR-ING-015, FR-RPT-005, FR-RPT-006, 2026-11-29); v2.0 adds AWOS CAT.I Tambelan, WIDB, with its files fetched over Tailscale (FR-ING-016, FR-ING-017, 2026-12-10); v2.1 rewords WIDB's two gap causes (FR-ING-017, 2026-12-10); v2.2 marks AFTN messages sent under the wrong heading and closes OPEN-16 (FR-RPT-005, FR-RPT-006, 2026-12-11); v2.3 adds AWS Digi, the first part of Post-MVP B (FR-ING-018, FR-DSH-014, 2026-12-11); v2.4 records the approval of three of its details (2026-12-11); v2.5 records AWS Digi's screens, approved from screenshots, with one anemometer and the AWOS's component codes (2026-12-11); v2.6 leaves minutes confirmed as bad out of AWS Digi's daily values (FR-DSH-014, 2026-12-11); v2.7 corrects how AWS Digi's daily totals are worked out and starts its figures on 8 August 2024 (FR-DSH-014, 2026-12-14); v2.8 shows AWS Digi's daily values as strips under the availability grid and keeps plain tables for exports (FR-DSH-014, UX-013, 2026-12-15); v2.9 records the table-free designs of the eleven screens built before UX-013, approved from before/after screenshots (UX-013, 2026-12-15); v2.10 gives a wind direction its own figures, a vector mean and the most frequent sector, in place of an average of degrees (FR-DSH-008, 2026-12-15); v2.11 makes the data-quality checks the usual set for automatic weather stations and adds the drift warning, with screens approved from mockups (FR-DQ-001 to FR-DQ-009, 2026-12-21); v2.12 leaves out the lines an AWOS wrote while its clock was wrong (FR-ING-002, E25, 2026-12-22); v2.13 reads the AWOS rain value in tenths of a millimetre and names it for what it is, the total since the full hour (FR-ING-002, FR-DSH-008, 2026-12-22); v2.14 corrects v2.12's rule, which also left out good lines when a clock was wrong just before it was set right (FR-ING-002, E25, 2026-12-22); v2.15 adds whether each component counts as *laik operasi* (fit for operation), lets DCPs and loggers hold calibrations, and keeps all calibration information behind sign-in, with screens approved from mockups (FR-REG-005, 2026-12-23); v2.16 lets the public see whether each component is calibrated, without dates (FR-REG-005, 2026-12-23); v2.17 keeps METAR, MET REPORT and TAF behind sign-in (FR-RPT, 2026-12-23); v2.18 gives other applications a key of their own and leaves components out of service out of the laik operasi count (FR-INT, FR-REG-005, 2026-12-23); v2.19 lets an Admin check and turn on all of a station's agreed validity rules together (FR-DQ-010, 2026-12-24); v2.20 has the Admin area remember the chosen system, and links into it open their own system (FR-ADM-001, 2026-12-24); v2.21 gives LOGTEK each component's lost minutes and alarms (FR-INT-003, 2026-12-24); v2.22 lets a link open the alarm history on its own days (FR-ALM-002, 2026-12-25); v2.23 lets a flag run without an end while a sensor stays broken (FR-DQ-006, FR-DSH-004, 2026-12-27); v2.24 gives LOGTEK the figures of a shift (FR-INT-004, 2026-12-27); v2.25 makes every screen readable on phones, in the light theme and at a larger text size (NFR-ACC-001, UX-006, 2026-12-27); v2.26 counts a calibration only while the sensor it was done on is installed (FR-REG-005, 2026-12-28); v2.27 adds the page of the station's networks (FR-NET, 2026-12-28); v2.28 gives LOGTEK the station's networks (FR-INT-005, 2026-12-29); v2.29 and v2.30 show pictures of the systems' own web pages (FR-PIC, 2026-12-29); v2.31 adds the supporting equipment and a page for each sensor and each piece of equipment (FR-REG-008, FR-REG-009, 2026-12-29); v2.32 lets the equipment's code change and lets equipment be deleted (FR-REG-008, 2026-12-29); v2.33 adds the topology of each system as a drawing an Admin arranges, and checks one BMKG intranet server every 5 minutes (FR-REG-010, FR-NET-001, 2026-12-30); v2.34 names the kinds of lines in the topology and gives every cable a way of its own (FR-REG-010, 2026-12-30); v2.35 takes cables around the boxes they don't belong to and adds a line for a provider's network (FR-REG-010, 2026-12-30); v2.36 gives equipment one name in the topology and in the registry (FR-REG-010, 2026-12-30); v2.37 lets a device in the topology have several addresses and shows them to an Admin at once (FR-REG-010, 2026-12-30); v2.43 checks the devices of the AWOS's own network from a computer inside it (FR-NET-005 to FR-NET-007, 2027-01-02); v2.44 adds a wall screen for all systems (FR-DSH-015, 2027-01-02); v2.45 gives each container only the passwords and keys it needs (NFR-SEC-002, 2027-01-02); v2.46 gives each system's wall board a layout of its own (FR-DSH-015) and writes "Kat." in the Indonesian names (FR-L10N-001, 2027-01-02) |
| **Date** | 2027-01-02 |
| **Product Owner** | Station technician who owns and operates the platform (sole operator) |
| **Supersedes** | `monitoring-aloptama-v2/PRD.md` v2.1 (legacy; kept unchanged for reference) |
| **Related documents** | `ASSESSMENT.md` (existing-system assessment; private, not in the public repository) · [`QUESTIONS.md`](QUESTIONS.md) (Stage 3 decisions) |

### 1.1 Revision history

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-11-04 | Claude (drafted with the Product Owner) | First draft, built from the assessment of v2 and the Stage 3 decisions |
| 0.2 | 2026-11-04 | Claude (with the Product Owner) | Resolved 15 of 18 open items at PRD review. Main changes: cutover moved to after R1; alarm viewer limited to logged-in users; component in-service periods became Must; legacy reachability import added to R1; public repository rules (NFR-SEC-010); targets confirmed; staging hostname; Tambelan is the first post-MVP system; free/existing services only |
| 1.0 | 2026-11-04 | Product Owner | **Approved.** v0.2 content accepted as the requirements baseline; no content changes. All [P] items approved as written (§1.2). Later changes go through a revision with a new version number |
| 1.1 | 2026-11-04 | Claude (requested by the Product Owner) | Public-release redaction (NFR-SEC-010): details of open weaknesses in the legacy system and host mount paths replaced by references to the private assessment. **No requirement changes** |
| 1.2 | 2026-11-09 | Claude (approved by the Product Owner) | FR-DSH-001: the overview's content as approved from screenshots on 2026-11-09 (a panel per system and cards across systems). No other requirement changes |
| 1.3 | 2026-11-11 | Product Owner (recorded by Claude) | **Go/no-go for the cutover (§14.5): GO.** UAT U1–U5 and U7–U10 passed on staging; production recount exact for every month and day since coverage start. Changes accepted with it: backups run only on request (replaces the nightly backup of NFR-BAK-001 and SM-5); the v2 figure comparison of §14.5 is dropped, v2 is a reference only; the one-month parallel run of §14.5 is waived: the switch follows as soon as production checks out, and v2 is stopped (not removed) after it; U6: the Product Owner reviews the monthly PDF instead of the station head; the CDP shares are read-only at the source; load-test margins on this host as recorded in the testing runbook. No requirement IDs change |
| 1.4 | 2026-11-13 | Product Owner (recorded by Claude) | Cutover done on 2026-11-11: SIMOLA production is public at `simola.hilmihanif.my.id`, v2 is stopped (not removed) with its auto-deploy off; the old hostname's redirect (§14.6) is deferred. **OPEN-13 changed:** the public sees no AWOS alarm information at all, not even the active-alarm count (§5.4, FR-DSH-010, FR-ALM-001, U10). **FR-L10N-001:** system, site, sensor and parameter names and aviation weather terms stay in English in the Indonesian interface. OPEN-01 (off-host backups) deferred by the Product Owner. No requirement IDs change |
| 1.5 | 2026-11-20 | Product Owner (recorded by Claude) | **FR-REG-004: sensor parts** (screens approved 2026-11-20). A sensor (component) has several physical parts (the thermohygrometer and its MARS, the barometer and its quadplate, the RVR's transmitters and receivers), each with its own manufacturer, model, part number, serial number, firmware and installation date. Replacing a part keeps the old one as history with its removal date and reason. A calibration may name the part it covered; calibration status stays per sensor (option A). New entity: Component part (§9.1, §9.3). No requirement IDs change |
| 1.6 | 2026-11-20 | Product Owner (recorded by Claude) | **FR-ADM-001: the Admin area names the system it changes** (screens approved 2026-11-20). A chooser at the top of the Admin menu picks the monitored system. The sections that belong to one system (review queue, flags, validity rules, jobs, registry and metadata, calibration, alarm mapping, mandatory fields) work on it, and each of their pages names it; settings, users, the audit log and system health are for all of SIMOLA and say so. AWOS CAT.I, AWS Digi and AWS / ARG are listed as coming soon: AWOS CAT. III stays the only choice until a second system is added. No requirement IDs change |
| 1.7 | 2026-11-21 | Product Owner (recorded by Claude) | **Hostnames moved to `stamet-rhf.com`** (A5, OPEN-15, §12.1, §12.4, §14.6): production is `simola.stamet-rhf.com` and staging `simola-staging.stamet-rhf.com`, still behind Cloudflare Access with the same email allow-list. The new domain has its own Cloudflare account with its own tunnel and Access setup; a second `cloudflared` host service connects it. The old `hilmihanif.my.id` names get permanent redirects: each SIMOLA name to its new name, and `rhf-monitoring` to production (the deferred §14.6 step 4). No requirement IDs change |
| 1.8 | 2026-11-22 | Product Owner (recorded by Claude) | **Backups on request** written into the requirements, as accepted with v1.3 (decided 2026-11-04): NFR-BAK-001, NFR-BAK-002, NFR-BAK-004, SM-5, PG-5, §9.6, §11.9, §12.8. A backup is made only when the Product Owner asks, with no schedule, and every backup is kept until removed by hand; the RPO target and the 7/4/12 retention go, the quarterly restore drill and RTO ≤ 4 h stay. Off-host copy still open (OPEN-01). No requirement IDs change |
| 1.9 | 2026-11-29 | Product Owner (recorded by Claude) | **AFTN check** (release R3.12, before Tambelan). For each issued report, SIMOLA shows whether the AWOS handed it to AFTN, when and by which CDP, and the Problems panel warns when reports are not going out. A read-only study of CDP1's files found 365 reports issued from 2 to 5 November 2026 that were never sent, with no AWOS alarm. New: FR-ING-015, FR-RPT-005, FR-RPT-006, E16, E17. Changed: FR-ING-010 (source "AFTN"), FR-DSH-010 (two items), FR-EXP-001 (item 9), §5.4 (one row), §17.2 (order). `[D:AFTN-D1]`…`[D:AFTN-D8]` are the decisions in `docs/design/aftn.md` §3, taken as recommended on 2026-11-29; `[D:AFTN-D9]` (2026-11-30): AFTN goes out from the default CDP only, so only its reports are checked and a message from another CDP is a fault. No existing requirement ID changes |
| 2.0 | 2026-12-10 | Product Owner (recorded by Claude) | **AWOS CAT.I Tambelan, WIDB** (Post-MVP A). Tambelan is a remote island on Starlink with unstable electricity, so SIMOLA doesn't mount its share: it fetches WIDB's files from the AWOS's own web page over its own Tailscale device every 2 minutes, keeps a copy and reads it. Nothing is lost when the link drops; when contact returns, the missed files are fetched and each gap gets its cause from the files (Starlink down, airport power down, DCP or sensors down). Same SLA/OLA as WIDN with one site, no AFTN check. New: FR-ING-016, FR-ING-017, §9.2.1, E18–E20. Changed: §7.3.1 (`M(P)`), FR-KPI-003, FR-KPI-009, FR-ING-001, -002, -007, -008, -009, -013, -015, FR-DSH-003, FR-DSH-010 (three items), FR-RPT-005, FR-EXP-001 (items 9 and 10), §6.3, §11.7, §12.9 (H-5), §16.2, §17.2, F4b, glossary. `[D:WIDB-T1]`…`[D:WIDB-T11]` are the Product Owner's decisions and `[D:WIDB-P1]`…`[D:WIDB-P7]` the details approved with them, in `docs/design/tambelan.md` §3 and §5 (2026-12-10). No existing requirement ID changes |
| 2.1 | 2026-12-10 | Product Owner (recorded by Claude) | **WIDB's gap causes reworded** [D:WIDB-T12]. The CDP's own alarm log shows that some short gaps happen while the CDP is running but has lost the DCP, and others look like the CDP itself stopping. So "airport power down" becomes **"power cut or CDP stopped"** (no contact and no lines) and "DCP or sensors down" becomes **"DCP or its connection to the CDP down"** (contact but no lines; a failed sensor still leaves a line, counted against that sensor). Wording only: how causes are decided, the figures and the data are unchanged. Changed: §7.3 (the cause list), FR-ING-017 |
| 2.2 | 2026-12-11 | Product Owner (recorded by Claude) | **Wrong AFTN headings marked; the monthly PDF signed off** [D:AFTN-D10]. The station confirmed that a routine METAR sent under the SPECI heading `SPID32` is an observer's mistake (149 times from January to December 2026). A message under the heading of another kind of report is now marked "wrong heading" on the day's AFTN messages, which can be filtered to them, and on its report's AFTN status; it still counts as sent. **OPEN-16 closed:** the Product Owner signed off the monthly PDF layout (2026-12-10, on WIDB's September 2026 PDF from staging). OPEN-01 stays deferred (2026-12-11). Also, WIDB's two Problems thresholds (6 and 8 minutes) became Admin-editable in Settings, as FR-DSH-010 and FR-ADM-003 already require. Changed: FR-RPT-005, FR-RPT-006, §18. No requirement ID changes |
| 2.3 | 2026-12-11 | Product Owner (recorded by Claude) | **AWS Digi** (Post-MVP B, first part; AWS Lagoi / Pekan Arba and the ARG network come later). AWS Digi is two devices: a logger that reads the sensors, and the AWS Digi server on the station LAN, which keeps the logger's data in daily history files and runs BMKG's web app. SIMOLA signs in to the server's web app with the existing account, downloads only the rows added to the day's file every minute, keeps a copy and reads it; history from 1 August 2024. The server is counted like an AWOS CDP and the logger like the DCP, so the AWOS formulas apply under AWS names: "data availability" (SLA) and "sensor availability" (OLA). Gaps get causes as on WIDB; daily values are worked out from the minutes, because a server restart sets the server's own daily values back to zero. New: FR-ING-018, FR-DSH-014, §9.2.2, E21–E24, H-6, RK-14, RK-15. Changed: §6.3, §7.3.1, FR-KPI-003, FR-KPI-009, FR-ING-001, -002, -007, -013, -017, FR-DQ-001, FR-DSH-001, -003, -010, FR-EXP-001, §9.1, §9.4, §11.7, §12.9, §16, §17.2, §18, glossary. `[D:DIGI-D1]`…`[D:DIGI-D10]` are the Product Owner's decisions and `[D:DIGI-P1]`…`[D:DIGI-P5]` the details approved with them, in `docs/design/aws-digi.md` §3 and §5 (2026-12-11). Three details are marked [P], awaiting approval: the server is not probed (FR-ING-007), a refused sign-in has its own Problems wording (E24), and the AWS component types are AWS Digi's own (§9.2.2). No existing requirement ID changes |
| 2.4 | 2026-12-11 | Product Owner (recorded by Claude) | **The three [P] details of v2.3 approved as written**, now `[D:DIGI-P6]`…`[D:DIGI-P8]` (`docs/design/aws-digi.md` §5): AWS Digi's server is not probed, so its reachability shows "not measured" (FR-ING-007); a refused sign-in counts as no contact and Problems says "sign-in refused" (FR-DSH-010, E24); the AWS component types are AWS Digi's own (§9.2.2). The grouping of §9.2.2's other fields by column name stays [P]. No requirement changes |
| 2.5 | 2026-12-11 | Product Owner (recorded by Claude) | **AWS Digi's screens approved** from screenshots of 41 days of the server's files (`docs/design/aws-digi.md`). Two corrections came with them. The anemometer is one 10 m ultrasonic instrument for wind speed and direction, so there is no wind vane and AWS Digi has 8 sensors [D:DIGI-D1] (§7.3.1, §9.2.2, §17.2). Where the instrument is the AWOS's kind, AWS Digi uses the AWOS's component type, with its code and name (ATRH, BARO, ANEM, RAIN, SOLR); its mandatory fields stay its own, per system type [D:DIGI-P8] (§9.2.2). FR-DSH-014 gains the units and the note for a day whose rows stop. No requirement ID changes |
| 2.6 | 2026-12-11 | Product Owner (recorded by Claude) | **Minutes confirmed as bad are left out of AWS Digi's daily values** (FR-DSH-014, FR-DQ-005) [D:DIGI-D11], after the −39.9 °C readings found in November's files. A left-out temperature minute takes the 10-minute extremes whose window holds it; the day's row says how many minutes were left out. Rain, evaporation, sunshine and radiation come from the server's running totals, so a day whose total has a confirmed bad minute shows that value as not available [D:DIGI-P9]. No requirement ID changes |
| 2.7 | 2026-12-14 | Product Owner (recorded by Claude) | **AWS Digi's daily totals corrected** (FR-DSH-014, E23) [D:DIGI-D12], after the whole history was loaded on staging: the server restarts without a gap as well, its totals sometimes come back after one, and its close row holds only the rain as evaporation. Radiation and sunshine now come from the 1-minute solar radiation, rain from the rises of the server's total, and evaporation from the fall of the pan's level plus the rain; evaporation is not available while the pan is nearly empty or full. Checked on 858 days: rain, sunshine or radiation changes on 83 of them (`docs/design/aws-digi-daily-totals.md`). Minutes confirmed as bad are left out of sunshine and radiation too; rain and evaporation stay not available with one [D:DIGI-D14] (changes [D:DIGI-P9]). AWS Digi's figures start with its first sensor reading, 8 August 2024 at 02:23 UTC [D:DIGI-D13] (§9.2.2). A row with the six columns the server added on 15 April 2026 is read under that day's old header (FR-ING-018). No requirement ID changes |
| 2.8 | 2026-12-15 | Product Owner (recorded by Claude) | **No plain tables on screens** (UX-013): plain row-and-column tables are for exports; screens show values as strips, bars, ranges and marks, with a read-out of the item pointed at. AWS Digi's daily values, a table until now, are drawn as one strip per value under the availability grid, on its own columns, with a card for the day pointed at or selected, approved from screenshots [D:DIGI-D15] (FR-DSH-014). Screens built before the rule that still use tables are reworked when the Product Owner decides. No requirement ID changes |
| 2.9 | 2026-12-15 | Product Owner (recorded by Claude) | **The screens built before UX-013 lose their tables**, approved from before/after screenshots (`docs/design/ux-013.md`) [D:UX-U1]…[D:UX-U4]. Data over time [D:UX-U1]: the day's lost minutes as lanes per cause on a 24-hour axis (FR-DSH-009); a sensor's fields as tiles with the trend, lowest, highest and mean, the chart opening under them, the anemometer keeping its wind rose (FR-DSH-008); gust events as bars on the window's time axis (FR-DSH-008); Health's feeds as strips of the time since their newest record, on a log scale (FR-ADM-004). Lists of records as cards [D:UX-U2]: the alarm history as a log by UTC day on a time spine (FR-ALM-002), accounts as cards (FR-AUTH-007), an audit entry's changes as before → after (FR-AUD-002). Reference text as chips in cards [D:UX-U3]: the mandatory fields on the definitions page (FR-KPI-010), an export's columns as a ribbon in file order (FR-EXP-002). Settings forms as before / after marks [D:UX-U4]: a flag's effect as a bar per component (FR-DQ-006), a mandatory-field change as now and after dots on one % scale (FR-REG-003). Every one reads out the item pointed at or selected. No requirement ID changes |
| 2.10 | 2026-12-15 | Product Owner (recorded by Claude) | **A wind direction's figures are a direction** [D:UX-U5] (FR-DSH-008): its tile showed the minimum, mean and maximum of the degrees, which mean nothing for a direction (on staging, 161° for a day whose wind came from 18° NNE). It now shows the vector mean (none when the directions cancel out) and the most frequent of 16 compass sectors with its share of the minutes, worked out on the server from every minute of the window; its trend is dots on a scale centred on the mean, and the latest value has its compass point. Fields charted as dots are dots in their tile too. Approved from before/after screenshots of real and sample data (`docs/design/ux-013.md`, U5). No requirement ID changes |
| 2.11 | 2026-12-21 | Product Owner (recorded by Claude) | **The data-quality checks become the usual set for automatic weather stations** [D:DQ-D1]…[D:DQ-D8], after a year of WIDN's data was checked (`docs/design/dq-checks.md`). Today's spike rule is what is commonly called a step check and gets that name; spike is now a jump away that comes back, and marks the whole stretch away. A stuck rule can name a second field that must be unchanged at the same time (a frozen ultrasonic anemometer). Spatial, new, compares WIDN's three sites with each other (FR-DQ-001, -003, -005). A slow drift between the sites is a warning on Health and in the Problems panel, never a suspect (FR-DQ-009, new; FR-DSH-010, FR-ADM-004). AWOS alarms are shown beside a suspect, and an Admin can open a flag from one (FR-DQ-004, FR-DQ-006, FR-ALM-002); an alarm never raises a suspect, because the AWOS often doesn't log its end. Missing data stays built in. Screens approved from mockups on 2026-12-21. One new requirement ID: FR-DQ-009 |
| 2.12 | 2026-12-22 | Product Owner (recorded by Claude) | **Lines written while the AWOS clock was wrong are left out** [D:CLK] (FR-ING-002, FR-ING-013, new E25). On 29 June 2026 both CDPs' clocks went back an hour at 14:00 for 26 minutes, so 14:01–14:26 were written as a second 13:01–13:26. The later line of a repeated minute counted, so they replaced the real 13:01–13:26. Now the first readings stay when the time jumps back more than 5 minutes onto minutes already read. The minutes the lines belong to stay missing: SIMOLA never changes a time in the file. Repeats of up to 5 minutes keep their later line, as before. In the year of files to 21 December 2026 it changes two days, 16 February and 29 June, and none of their figures. No requirement ID changes |
| 2.13 | 2026-12-22 | Product Owner (recorded by Claude) | **The AWOS rain value `RA` is in tenths of a millimetre** [D:RA] (FR-REG-002, FR-ING-002, FR-DSH-008). SIMOLA read it as whole millimetres, as v2 did, so rain showed 10 times too high at WIDN and WIDB, on the sensor tiles and charts, in the 1-minute export and in the rule limits. Over 8,650 hours AWS Digi's rain gauge measured a ninth to a twelfth of WIDN's numbers (27 September 2026, 08:00 UTC, Middle: 682 against 71.0 mm), and the AWOS's own hourly and daily files write every value in tenths. WIDB has no second gauge to compare with; read as millimetres its year would be 18,011 mm. `RA` is also a running total that starts again at minute 01, so its name changes from "Rainfall" to "Rain since the full hour". The stored history is corrected by reading the CDP files again, not by dividing what is stored. The limits of the `RA` range rules are divided by 10. A reread of the minutes now also clears the stored rule statistics (FR-ING-010). No availability figure changes: they count whether a value is present. No requirement ID changes |
| 2.14 | 2026-12-22 | Product Owner (recorded by Claude) | **A wrong AWOS clock no longer costs good lines once it is set right** [D:CLK] (FR-ING-002, E25). On 23 September 2025 WIDB's clock ran about seven hours ahead: 09:04–13:08 were written as 16:02–20:08. Then came one line dated 01:08, and from 13:09 the times were right again. v2.12's rule waited for the time to pass 20:08, so with the stray line it also left out 418 good lines and kept the wrong readings of 16:02–20:08 (1,019 minutes instead of 1,191). Now the wrong clock also ends when the time jumps ahead more than 5 minutes onto a minute not read yet. A shorter jump doesn't end it, because a line can be missing among the wrong ones. That day now loses only the stray line. Checked on every file up to 22 December 2026 (364 days of each WIDN CDP, 597 of WIDB): no other day changes. Unchanged: the first readings stay and no line is moved. v2.12 was never released. No requirement ID changes |
| 2.15 | 2026-12-23 | Product Owner (recorded by Claude) | **Laik operasi: whether each component is fit for operation** [D:LAIK] (FR-REG-005). The calibration certificate says *laik* (fit) or *tidak laik* (not fit) for each component, so the result belongs to the calibration record and an Admin copies it from the certificate. A component counts as laik operasi while its latest calibration is in date and its certificate does not say tidak laik; it counts from the calibration day, also while the certificate is in process. **DCPs and loggers have calibrations too**, like every other component (until now SIMOLA refused them), so WIDN counts 21 components and AWS Digi 9. **All calibration information is for signed-in users only**: dates, due dates, certificates, results and counts, and the overdue items of the Problems panel, which the public saw until now. The calibration page is a board per site in place of a list; results of many certificates and calibrations of several components are entered at once; screens approved from mockups on 2026-12-23. LOGTEK will read the status with its own key (§11.7); how the two apps are connected is decided later. Changed: FR-REG-005, FR-DSH-001, FR-DSH-010, FR-EXP-001 (item 8), §5.4, §9.5, §11.7, U5. No requirement ID changes |
| 2.16 | 2026-12-23 | Product Owner (recorded by Claude) | **The public sees whether each component is calibrated, without dates** [D:LAIK] (FR-REG-005 point 6). The site pages say *calibrated*, *not calibrated* or *no calibration on record* for each component, its DCP included, by the same rule as laik operasi; dates, due dates, certificates, results, counts and the reason stay for signed-in users. Changed: FR-REG-005, FR-DSH-007, §5.4. No requirement ID changes |
| 2.17 | 2026-12-23 | Product Owner (recorded by Claude) | **METAR, MET REPORT and TAF are for signed-in users** [D:RPT] (FR-RPT-001 to FR-RPT-003). Until now the public could read and fetch them. The reports page asks for a sign-in, the system menu lists it only for signed-in users, and the public dashboard no longer shows the latest METAR; the API refuses all three report routes without a sign-in, on AWOS CAT.III and CAT.I. One application of another owner on the station's server reads the latest reports: it keeps working, let in by its internet address, until it has a key of its own (§11.7). Changed: FR-DSH-001, FR-RPT-001 to FR-RPT-003, FR-RPT-005, §5.1, §5.4, §11.7. No requirement ID changes |
| 2.18 | 2026-12-23 | Product Owner (recorded by Claude) | **Other applications read SIMOLA with a key of their own** [D:KEY] (new module FR-INT, screens approved from drawings on 2026-12-23). An Admin makes a key on *Kunci aplikasi* and chooses what it reads: the components' calibrations and records, only inside the server, or the latest METAR, MET REPORT and TAF, through the public address. The key is shown once, is never stored, only reads, and can be turned off at once. LOGTEK gets its answer (FR-INT-002), now with each component's sensor type and installed parts, serial and part numbers included (Product Owner, 2026-12-23), and AWOS CAT.I. **Components out of service are not counted** for laik operasi (FR-REG-005 point 8), so 27 to 31 December 2025 becomes 18 of 18. Changed: FR-REG-005, FR-DSH-010, FR-RPT-001, FR-EXP-001, FR-ADM-001, §5.4, §7.1, §9.1, §11.7, NFR-SEC-001, DOC-02 |
| 2.19 | 2026-12-24 | Product Owner (recorded by Claude) | **An Admin turns on a station's agreed validity rules together** [D:DQ-D9] (screens approved from a mockup on 2026-12-24). The values agreed with the Product Owner for AWOS CAT.III and AWOS CAT.I ship with SIMOLA. The rules page says how many of them are still off or use an older limit, counts what they would raise over the whole history before anything changes, and then turns on the sensors the Admin leaves ticked, with one check of the history. A rule an Admin has changed or turned off since the agreement is left alone. New: FR-DQ-010. Changed: FR-DQ-002, FR-ADM-002, §9.1 (Job) |
| 2.20 | 2026-12-24 | Product Owner (recorded by Claude) | **The Admin area remembers the chosen system.** It went back to AWOS CAT. III whenever a page was opened or reloaded, so Tambelan's rules looked finished while they were still off. The browser now keeps the choice, and a link into the Admin area from a system's pages or the Problems list opens that system. Changed: FR-ADM-001 |
| 2.21 | 2026-12-24 | Product Owner (recorded by Claude) | **LOGTEK also reads each component's lost minutes and AWOS alarms** [D:EVT], for its page of each equipment's history (new FR-INT-003). A day's lost minutes are split into the ones a sensor shares with its DCP or logger and its own, so a power cut doesn't look like a fault of every sensor. Alarms come with their text and with how they ended: ended, active, or no end logged, because the AWOS often logs no end. Only alarms placed on a component. LOGTEK's present key reads it, so a key for the components now reads their calibrations, records, lost minutes and alarms, and *Kunci aplikasi* says so. LOGTEK shows them to signed-in users only and never prints them. Changed: FR-INT-001, FR-ALM-001, §11.7 |
| 2.22 | 2026-12-25 | Product Owner (recorded by Claude) | **A link can open the alarm history on its own days.** LOGTEK's equipment history links each alarm to SIMOLA, but the alarm page always started on the last 30 days, so an older alarm wasn't in view. The page now takes the first and last day from the link, and its address follows the days and the place chosen on it, so a view can be passed on. Changed: FR-ALM-002 |
| 2.23 | 2026-12-27 | Product Owner (recorded by Claude) | **A flag can run without an end while a sensor stays broken** [D:MARK] (screens approved from drawings on 2026-12-27). AWS Digi's pan level sensor has read only about 6 mm or 105.8 mm since 9 April 2026 and has no spare part, at the station or centrally, so nobody can say when it will be good again. Until now a flag needed an end in the past, so every new minute of a broken sensor counted as valid again. An Admin can now leave the end open: every new minute counts as lost until the Admin ends the flag. The dashboard and the site page say *Flagged* with the reason, and since when, instead of *Valid*; a sensor known to be broken raises no problem of its own. Changed: FR-DQ-006, FR-DSH-001, FR-DSH-004, FR-DSH-010, FR-EXP-002, §8.3. No requirement ID changes |
| 2.24 | 2026-12-27 | Product Owner (recorded by Claude) | **LOGTEK also reads the figures of a shift** [D:SHIFT], so its daily checklist can be prepared from SIMOLA (new FR-INT-004). For any period of at most 48 hours: each component's and CDP's valid and expected minutes with the gaps and their causes, the AWOS alarms raised, and how many reports were sent over AFTN. The numbers and causes are the dashboard's own. Two things come along because complete data isn't always good data: how many suspects of a component still wait for review, and the reason of a flag behind a gap. A technician always checks and sends the checklist. LOGTEK's present key reads it. Changed: FR-INT-001, §11.7 |
| 2.25 | 2026-12-27 | Product Owner (recorded by Claude) | **Readable on phones, in the light theme, and with larger text** [D:READ] (approved from before/after drawings on 2026-12-27, `docs/design/readability.md`). On a phone, most of the board's texts were smaller than 11 px and each day was a button about 7 px wide; in the light theme, amber figures had a contrast of 1.9:1 on white. The base text size goes from 14 to 16 px on every screen, and nothing is smaller than 11 px. On phones the board has one large row per component, with its full name, percentage and minutes lost; components at the good level fold into one line per site; a row opens its calendar, and a day its minutes. In the light theme, coloured text has its own darker shades, while the cells keep their colours. Also corrected: AWS Digi's daily values, for a whole month without a value, now give the minutes confirmed as bad instead of 0. Changed: NFR-ACC-001, UX-006, FR-DSH-001, FR-DSH-014 |
| 2.26 | 2026-12-28 | Product Owner (recorded by Claude) | **A calibration counts only while the sensor it was done on is installed** [D:SWAP]. Runway 04's thermohygrometer was calibrated on 8 October 2026 and replaced on the 14th, and the component would have stayed laik operasi on the old sensor's certificate until October 2027. From the day a sensor is replaced, only a calibration of the new one counts; until that is entered the component is shown as *sensor replaced, no calibration yet* and doesn't count, and the public sees *not calibrated*. The days before stay as they were, and the old sensor's calibrations stay in the history. A new part beside the sensor, such as a radiation shield, changes nothing. Changed: FR-REG-004, FR-REG-005, FR-EXP-001 (item 8), FR-INT-002 |
| 2.27 | 2026-12-28 | Product Owner (recorded by Claude) | **A page for the station's networks** [D:NET]: internet over the WLAN (Indibiz) and over the LAN (Astinet), the BMKG intranet, and AFTN (screens approved from drawings on 2026-12-28, design in `docs/design/network.md`). Every minute SIMOLA checks whether each line reaches the internet and, when it doesn't, whether the router still answers, so a fault at the provider can be told from one at the station. Every 30 minutes it measures the speed of both internet lines. It also notices when the LAN leaves through the other line. AFTN is followed through the AWOS's own files only: the messages decide, not the AWOS alarm, which has stayed open since 8 October 2026 while messages kept going out. For signed-in users only, and no part of SLA or OLA. The checks run in a small container of their own on the server's own network, because the other containers can only use the LAN. Which intranet servers to check is still open (OPEN-19). New: FR-NET-001 to FR-NET-004. Changed: §5.4, FR-DSH-010, NFR-SEC-001, §9.4, §11.7, §11.9, DOC-01, DOC-02, H-7, §13.1 |
| 2.28 | 2026-12-29 | Product Owner (recorded by Claude) | **LOGTEK also reads the station's networks** [D:NETAPP], so a technician fills in its daily network form only when something is wrong (new FR-INT-005). For any period of at most 48 hours: how long the internet over the LAN and over the WLAN was checked and up, each interruption with its cause and whether SIMOLA calls it a problem, the speed tests' middle values, the minutes a line left over another line than usual, and the AFTN counts with every stop of two reports in a row or more. Minutes that weren't checked are told apart from minutes without a problem. **LOGTEK may print the internet speeds**; the rest stays on its screens, behind its login. LOGTEK's present key reads it. Changed: FR-INT-001, §11.7 |
| 2.29 | 2026-12-29 | Product Owner (recorded by Claude) | **Pictures of the systems' own web pages on the System page** [D:PIC] (drawings approved on 2026-12-29, design in `docs/design/screen-pictures.md`). SIMOLA takes a real picture of the AWOS's web page at WIDN and at Tambelan and of AWS Digi's TV display: a new one every 5 minutes, of which only the newest is kept, and **one a day at 00:00 UTC that stays**. Nothing is installed on the AWOS or on a client PC, and SIMOLA signs in nowhere for them. Viewers and Admins only, because the pages show the METAR [D:RPT]. No daily PDF. New: §7.16 (FR-PIC-001 to 003), the service `pictures`, two tables, RK-17, RK-18. Changed: §5.4, §10, NFR-SEC-001, §11, §12, §13 |
| 2.30 | 2026-12-29 | Product Owner (recorded by Claude) | **The large view of a picture shows the picture alone** (FR-PIC-003): the line that names a broken sensor stands on the card only, no longer under the large picture. |
| 2.31 | 2026-12-29 | Product Owner (recorded by Claude) | **Supporting equipment, and a page of its own for every sensor and every piece of equipment** [D:EQUIP] (drawings approved on 2026-12-29, design in `docs/design/equipment.md`). LOGTEK asked for it: SIMOLA is the only place where parts are edited, and LOGTEK shows them read only and links to SIMOLA. The servers, client PCs, links and power of a system get the same part records as a sensor, with the history of replacements, and are **never counted** in any figure. Admins edit; all technicians sign in as Admin, so there is no third role. Viewers read; the public sees nothing of it. The page takes the place of the side panel on the registry and calibration pages. The list itself is not in the public repository. New: FR-REG-008, FR-REG-009, the table `equipment`. Changed: FR-REG-004, FR-INT-002, §5.4, §9 |
| 2.32 | 2026-12-29 | Product Owner (recorded by Claude) | **Everything about supporting equipment can be changed, and it can be deleted** [D:EQUIP]. The Product Owner looked at the list before it was loaded on production: the code must not be permanent, because the list exists to follow changes. An Admin can change the code; links with an earlier code keep opening the item. An item recorded by mistake is deleted with its part records, and so is a single part record of an item; the audit log keeps what they were. A computer SIMOLA reads from is neither ended nor deleted. Other applications go by a new field `id`, which never changes and is never used again. A sensor's parts still can't be deleted, because its calibrations count by them [D:SWAP]. Changed: FR-REG-008, FR-REG-009, FR-INT-002, §9; the column `equipment.former_codes` |
| 2.33 | 2026-12-30 | Product Owner (recorded by Claude) | **The topology of each system, as a drawing an Admin arranges by dragging** [D:TOPO] (a working mockup approved on 2026-12-30, design in `docs/design/topology.md`), in place of a plain list of the supporting equipment. It stands in each system's menu. The public sees the names, areas and lines of the saved drawing and nothing else; Viewers also the status and details; only Admins the addresses. A name that holds an address is refused, because names are public. Only what SIMOLA already reads has a status, everything else reads *not monitored*. **One BMKG intranet server is checked every 5 minutes**, from production only [D:NET]: the Product Owner allowed this single address in a range that otherwise stays off limits, which answers OPEN-19. New: FR-REG-010, the table `topology`, the setting `SIMOLA_NET_ALLOWED`. Changed: FR-REG-008, FR-NET-001, FR-DSH-010, FR-INT-005, §5.4, §9, §11 |
| 2.34 | 2026-12-30 | Product Owner (recorded by Claude) | **Lines in the topology that say what they are and never look joined** [D:TOPO] (FR-REG-010, after the Product Owner used the page): the kinds are a LAN cable, a wireless LAN, a serial cable, a data radio and a power cable; a cable is an unbroken line, power too. Every cable has a way of its own: its own place on a box, its own track, and a small bridge where it has to cross another. The card of a chosen area no longer lies on the corner that resizes it. |
| 2.35 | 2026-12-30 | Product Owner (recorded by Claude) | **Cables go around boxes, and a line for the cloud** [D:TOPO] (FR-REG-010). The Product Owner drew two systems themself. In both, some cables ran behind a box between their two ends and looked connected to it; now a cable goes around such a box. A sixth kind of line, the cloud network, is for a way through a provider's network, such as the internet, a VPN or BMKG's intranet, which is neither a LAN cable nor a wireless LAN of the station. Saved drawings stay as they are. |
| 2.36 | 2026-12-30 | Product Owner (recorded by Claude) | **One name for equipment, in the topology and in the registry** [D:TOPO] (FR-REG-010). A name typed in the drawing was only a label there, so the registry kept another one. Now recorded equipment has one name: renaming it in either place renames it in both. Two boxes of one piece of equipment share its name; two devices are two records. Things that are only drawn, and what isn't equipment, keep their name in the drawing. |
| 2.37 | 2026-12-30 | Product Owner (recorded by Claude) | **Several addresses for one device, and shown at once** [D:TOPO] (FR-REG-010). A computer in two networks has two addresses: a device in the topology can have up to 6. A signed-in Admin sees them without asking first, and can hide them; a box with a problem still says the problem first. Who sees addresses doesn't change: Admins only. |
| 2.38 | 2026-12-30 | Product Owner (recorded by Claude) | **AWS Digi's anemometer has a wind rose too** (FR-DSH-008). The rose was drawn only for the AWOS field names, so AWS Digi's anemometer, which records speed and direction every minute, had none. Its classes are in its own unit: below 0.5, 0.5–2, 2–5, 5–10 and 10 m/s or more; those of the AWOS systems stay in knots. AWS Digi has no gust fields, so no gust statistics. |
| 2.39 | 2027-01-01 | Product Owner (recorded by Claude) | **An application with a key for the reports reads all of them, and whether AFTN sends** [D:RPTAPP] (new FR-INT-006). Such a key opened only the latest reports. It now also opens a day's reports, the search over up to 31 days and each report's AFTN status, the same answers a signed-in user gets, and a new small answer for monitoring: whether the AFTN connection sends, since when it stopped, when the last message went out, and how many reports of the last 24 hours were sent or not. A day's AFTN messages with their addressees, and the station's network lines, stay for signed-in users. Keys made before this read it too; an application let in by its address still gets the latest reports only, without AFTN status. |
| 2.40 | 2027-01-01 | Product Owner (recorded by Claude) | **The temporary access to the reports by internet address is closed** [D:RPTSHUT]. It let in the one application that read the latest reports before v2.17, until it had its own key (§11.7). Every request of it has come with the key since v2.39 was released, so the setting is empty in production and the reports are for signed-in users and applications with a key only. Also, no build gets a password or key any more: they are settings of the running containers only (`docs/runbooks/deploy.md`). No change in the program. |
| 2.41 | 2027-01-01 | Product Owner (recorded by Claude) | **Every system's menu starts with that system's own brief** (FR-DSH-003): each CDP's state, the components valid now and the last data minute. Until now only the menu of the system on screen had it, so on AWOS CAT.I's pages AWOS CAT.III's menu said nothing, and on the Dashboard only AWOS CAT.III's had it. Also in the menu on phones. No existing requirement ID changes |
| 2.42 | 2027-01-01 | Product Owner (recorded by Claude) | **The Problems panel lists every system's problems** (FR-DSH-010), each under its system's name, and the button counts them all, on every page and the Dashboard. Until now it held the system on screen's only, and AWOS CAT.III's on the Dashboard, so a lost connection at Tambelan didn't show there. **Overdue calibrations are one line per system**, so a new fault stands out: Tambelan's six were six lines. A system whose problems can't be read is named, and the button never says "all clear" then. No existing requirement ID changes |
| 2.43 | 2027-01-02 | Product Owner (recorded by Claude) | **The AWOS's own network, checked from a computer inside it** [D:AWOSNET] (new FR-NET-005 to FR-NET-007; approved from drawings after a trial by hand; design in `docs/design/awos-network.md`). Until now nobody was told when a radio link or a camera failed, and when SIMOLA couldn't reach a CDP it couldn't say whether the CDP was off or only the way to it broken. A small program on the technicians' PC pings the devices an Admin ticks in the topology once a minute and hands the results in with a key of its own, the first kind of key that doesn't only read (FR-INT-001). The system's topology and the Problems panel show them to signed-in users. AWOS CAT.I's client PC, which stands in another network, shows as online or offline, read from SIMOLA's own Tailscale. Nothing is installed or opened on a CDP. No change to SLA, OLA, reports or any other application's answer |
| 2.44 | 2027-01-02 | Product Owner (recorded by Claude) | **A wall screen for all systems** [D:WALL] (new FR-DSH-015; approved from drawings, design in `docs/design/wall-screen.md`). The wall screen showed AWOS CAT.III's board only, in text made for a desk, with a fault as no more than a count and no sign when the screen itself got no new data. Now `/wall` shows every system in a place of its own with a large UTC clock; only what is wrong now has colour, with the time it started and how long it has lasted. It needs no sign-in; for a signed-in user the newest METARs and the station's network lines stand at the foot. Each system's board is a wall screen of its own at `/wall/<system>`, AWOS CAT.III's included. Also, the web container, the one that faces the internet, no longer receives the application's passwords and keys (NFR-SEC-002). No change to SLA, OLA, reports or any other application's answer |
| 2.45 | 2027-01-02 | Product Owner (recorded by Claude) | **Each container gets only the passwords and keys it needs** (NFR-SEC-002, asked for by the Product Owner). v2.44 took them from the web container; the other eight still received all four. Now each holds only its own: the API and the worker the everyday database account, the worker AWS Digi's password too, the database and the backup the owner's account, the one-time migration both database accounts, Tailscale its key, and the network checks, the picture service and the web server none. A fault in one container can no longer give away the others' passwords. A unit test and the check after every deploy compare what each container gets with what it needs. Nothing changes on the screens, no password changes, and no change to SLA, OLA, reports or any other application's answer |
| 2.46 | 2027-01-02 | Product Owner (recorded by Claude) | **Wall boards of one system, and "Kat. III" in Indonesian** (FR-DSH-015, FR-L10N-001; the boards approved from drawings). `/wall/<system>` was the desk's board without its menu: text of 13 to 14 px on a full HD screen, and Tambelan and AWS Digi used little more than half of its height. Now it has a layout of its own: the month's two figures and SIMOLA's clock at the top, a band that says whether something is wrong now, and one line per CDP, site and component over the full width, with its state now, its days and its figure. Text is 22 px or larger, and up to 34 px for a system with few components. The comparison with last month and the list of the largest losses stay on the normal board. On the Indonesian screens the two AWOS now read "AWOS Kat. III" and "AWOS Kat. I", as the Product Owner asked; English keeps "AWOS CAT.III" and "AWOS CAT.I", and every other name stays the same in both languages. The systems' codes don't change. No change to SLA, OLA or reports |

### 1.2 How to read this document

Every requirement and design statement carries a provenance tag. **This document was approved as v1.0 on 2026-11-04. With that approval, every [P] item is approved as written**; the tag stays only to show where the item came from. [O:nn] items remain open until resolved in a later revision.

| Tag | Meaning |
|---|---|
| **[D:xx]** | **Decided** by the Product Owner in Stage 3. `xx` is the decision ID in `QUESTIONS.md` (e.g. `[D:B2]`). |
| **[P]** | **Proposed** in this draft. A design or target I recommend that has not been explicitly decided. Each one is approved, changed or rejected during review. |
| **[O:nn]** | **Open**. Unresolved; listed in §18.2 as `OPEN-nn`. |
| **[V]** | **Verified fact** about the existing system or environment (source: `ASSESSMENT.md`). |
| **[I]** | **Inferred**: well-evidenced, but needs confirmation. |

Requirement keywords: **shall** = mandatory for the stated priority; **should** = recommended; **may** = optional.
Priorities use MoSCoW: **Must**, **Should**, **Could**, **Won't (now)**.
Release tags (**R1**, **R2**, **R3**) refer to the proposed internal MVP releases in §17 [P].

---

## 2. Executive Summary

### 2.1 Product overview

SIMOLA is a self-hosted web platform for monitoring the ALOPTAMA weather observing systems that the station maintains. The first system is the **AWOS CAT.III at Raja Haji Fisabilillah Airport (ICAO `WIDN`), Tanjungpinang**:
- two redundant CDP (central data processing) nodes;
- three runway sites (RWY 04, Middle, RWY 22);
- 21 monitored components.

SIMOLA measures:
- whether the AWOS is producing data;
- whether every sensor component delivers valid data;
- whether that data is plausible.

It also shows the instrument's own alarms and the meteorological reports it issues. The platform is designed to grow to include the CAT.I AWOS at Tambelan, AWS Digi, AWS Lagoi and Pekan Arba, and the ARG rain-gauge network **[D:A2]**.

### 2.2 Problem statement

The predecessor, *Monitoring Aloptama V2*, proved that the approach works, but its outputs cannot be trusted or safely operated **[V]**:
- **Headline figures are unreliable:**
  - CDP uptime was double-counted for three months.
  - Live sampling under-counts by up to about 0.7 % a day.
  - Historical CDP uptime was copied from one file to both nodes.
  - The history chart always shows 100 % OLA.
- **Data is lost:** the last minute of every day is dropped, and the redundant CDP's data is ignored.
- **Operational and security gaps** in the current production deployment. Details stay in the private assessment until the legacy system is fixed or retired.
- **Key operational needs are missing:** data-quality control, alarm visibility, report viewing, asset and calibration records, access control, and monthly reporting.

### 2.3 Proposed solution

A rebuild on the **same, proven technology stack** **[D:G1]**: PostgreSQL + TimescaleDB, Python/FastAPI, and Vue 3 (TypeScript **[D:G2]**). It runs on Docker Compose under Coolify behind a Cloudflare Tunnel, in a **new repository** that deliberately reuses v2's proven parts **[D:A4]**. SIMOLA:
1. **Defines** every availability figure as an explicit, minute-level business rule. It computes all figures through **one engine** used by every screen and report.
2. **Ingests both CDPs**, merges them per minute, and re-scans recent files, so data is not lost **[D:B5]**.
3. **Measures** CDP service by *data flow* (did the CDP produce AWOS data?). Network reachability is recorded alongside **[D:B2]** **[D:B3]**.
4. Adds **data-quality control**: automatic plausibility rules that raise *suspect* intervals for an Admin to confirm, plus manual flags. The DCP component is exempt **[D:A3]** **[D:B11]** **[D:B12]**.
5. Adds an **AWOS alarm viewer**, a **METAR/METREPORT/TAF viewer**, an **asset and calibration registry**, and **monthly PDF / CSV exports** **[D:A1]** **[D:D2]** **[D:E3]**.
6. Keeps dashboards **public with infrastructure details hidden**. Administration is behind **local accounts** with **Viewer / Admin** roles **[D:C2]** **[D:C3]** **[D:C4]**.
7. Is **operable by one person**: backups on request, CI-gated deploys, a staging environment and documented procedures **[D:F3]** **[D:F5]**.

### 2.4 Product vision

> *One trustworthy place where the station can see, explain and report the health of every ALOPTAMA system it maintains, minute by minute, with figures anyone can reproduce from the source data.*

---

## 3. Product Context

### 3.1 Business background

The station maintains automated meteorological systems ("ALOPTAMA") that serve aviation and public weather services:
- **AWOS CAT.III WIDN:**
  - Each runway site has a DCP (data collection platform) that collects sensor data.
  - Two Windows-based CDP nodes in active/passive redundancy process it.
  - Each CDP writes daily log files (1-minute observations, alarms, issued reports) to an SMB share **[V]**.
- **Other systems** the station is responsible for **[D:A2]**:
  - AWOS CAT.I at Tambelan: one CDP, one site, on a remote island.
  - AWS Digi in the meteorological garden.
  - AWS Lagoi and AWS Pekan Arba (Campbell CR6 loggers).
  - ARG rain gauges: Tembeling, Setokok, and legacy units at Tanjung Balai Karimun, Bintan Timur and Singkep.

There is **no official external definition** of the SLA/OLA figures **[D:B1]**. This PRD's definitions (§7.3) therefore become the station's authoritative rules once approved.

### 3.2 Existing system overview

| Generation | Period | Technology | Status |
|---|---|---|---|
| v1 | 2025 | Python Prometheus exporters + Grafana. Covered AWOS (web UI scraping), AWS Digi (HTTP/WebSocket), AWS and ARG (BMKG MQTT) | Retired [V] |
| Test | 2026 | InfluxDB 3 + Grafana prototype for CAT.III | Abandoned [V] |
| v2 | Aug 2026 – present | FastAPI + Vue 3 + TimescaleDB on Coolify; CAT.III only; public at `rhf-monitoring.hilmihanif.my.id` | In production [V] |

See `ASSESSMENT.md` §3–§6 for v2's architecture, data model and features.

### 3.3 Problems and limitations of the existing application

| # | Problem | Reference |
|---|---|---|
| L1 | SLA/CDP uptime inflated (Aug–Oct) or deflated (live sampling). Jan–Jul history fabricated for CDP2 | ASSESSMENT D-01–D-04 |
| L2 | Data loss: day-rollover minute dropped; redundant CDP ignored; late minutes never ingested | D-05–D-07 |
| L3 | Inconsistent figures between screens; wrong history chart; inclusive period end | D-09–D-11 |
| L4 | Access-control and exposure gaps (details in the private assessment) | ASSESSMENT §2 |
| L5 | Resilience gaps, including backups (details in the private assessment) | ASSESSMENT §2 |
| L6 | No data-quality judgement beyond "value present" | Legacy PRD §4.6 (unbuilt) |
| L7 | Alarms, reports, metadata and calibration not available | Legacy PRD §4.8–4.11 (unbuilt) |
| L8 | Telemetry deleted after 2 years, while the UI offers 5-year views | D-12 |
| L9 | No CI gate, no staging, minimal tests on business logic; single operator | ASSESSMENT §3, §4 |
| L10 | Partial responsiveness and an English-only UI | ASSESSMENT §7 (UI) |

### 3.4 Business objectives

| ID | Objective |
|---|---|
| **BO-1** | **Trustworthy figures.** Availability figures are correct, explainable down to the minute, and reproducible from the CDP source files. |
| **BO-2** | **Faster fault detection and diagnosis.** Technicians see what is wrong (CDP, DCP, sensor, data quality, instrument alarm) without opening the CDP machines. |
| **BO-3** | **One platform for all ALOPTAMA systems.** New systems are added by configuration and an ingestion adapter, without redesign. |
| **BO-4** | **Secure and recoverable operation.** No unauthenticated changes, no exposed infrastructure, and tested recovery from loss. |
| **BO-5** | **Low effort for a single operator.** Routine work (monthly reporting, recovery, deployment) is automated or one action. |

### 3.5 Expected outcomes

- Monthly SLA/OLA can be reported from SIMOLA without manual correction, and each figure can be traced to its minutes.
- Instrument faults, communication losses and implausible data are visible on one screen within minutes.
- The station keeps its full observation history (from 2025-12-24 onward) indefinitely, with a tested off-host backup.
- v2 is retired after a parallel run confirms SIMOLA's figures.

---

## 4. Goals and Success Metrics

### 4.1 Business goals

| ID | Goal | Objective |
|---|---|---|
| BG-1 | Report monthly AWOS availability from SIMOLA as the official station figure | BO-1, BO-5 |
| BG-2 | Shorten the time from an AWOS fault to a technician noticing it | BO-2 |
| BG-3 | Eliminate unauthenticated modification of data and configuration | BO-4 |
| BG-4 | Prepare the platform to onboard the remaining systems in [D:A2] | BO-3 |

### 4.2 Product goals

| ID | Goal | Objective |
|---|---|---|
| PG-1 | One availability engine with documented, minute-level definitions | BO-1 |
| PG-2 | Lossless ingestion from both CDPs, re-processable from source files | BO-1 |
| PG-3 | Data-quality workflow: suspect, then confirm or reject, plus manual flags, with an audit trail | BO-1, BO-2 |
| PG-4 | Status, alarm and problem views that point straight to the faulty component | BO-2 |
| PG-5 | Role-based access, hardened deployment, backups on request | BO-4 |
| PG-6 | One-click monthly PDF report and CSV exports | BO-5 |
| PG-7 | Registry-driven model for systems, sites and components | BO-3 |

### 4.3 Measurable success criteria

Targets marked [D:OPEN-14] were confirmed at PRD review. Any remaining [P] target is approved together with the PRD.

| ID | Criterion | Target | Measured by | Goal |
|---|---|---|---|---|
| SM-1 | KPI correctness | 100 % agreement (exact minute counts) between SIMOLA and an independent recount from source files, for at least 3 reference months | Verification script (§15.6) | PG-1 |
| SM-2 | Ingestion completeness | For every completed UTC day, stored minutes = union of minutes present in either CDP file | Daily reconciliation check | PG-2 |
| SM-3 | Data freshness | A minute written to a CDP file is visible on the dashboard within **3 min** (p95) [D:OPEN-14] | Ingestion-lag metric | PG-4 |
| SM-4 | Fault visibility | A CDP that stops producing data, or a component with missing mandatory fields, appears in the Problems panel within **5 min** [D:OPEN-14] | Staging fault-injection test | PG-4 |
| SM-5 | Recoverability | Every backup the Product Owner asks for succeeds and reads back; full restore drill passes each quarter; RTO ≤ 4 h [D:OPEN-14]. No RPO target: backups run only on request (v1.3) | Backup logs, restore drill record | PG-5 |
| SM-6 | Security | 0 state-changing endpoints reachable without Admin authentication; 0 infrastructure details in anonymous responses; DB not network-published | Automated security tests (§15.4) | PG-5 |
| SM-7 | Reporting effort | Monthly PDF report generated in ≤ 1 action and ≤ 60 s [P] | Manual check at UAT | PG-6 |
| SM-8 | Extensibility | A new site or component of an existing system type is added by configuration only (no code change) | Acceptance test | PG-7 |

### 4.4 Key performance indicators (product KPIs)

These are the figures SIMOLA **computes and displays**. Their formal definitions are in §7.3. There are **no official targets** **[D:B7]**. Colour thresholds are display settings only.

| KPI | Short definition | Decision |
|---|---|---|
| **SLA — System availability** | % of minutes in which **at least one CDP produced AWOS data** | [D:B2] [D:B3] |
| **Per-node uptime** | % of minutes in which a given CDP produced AWOS data | [D:B3] |
| **Network reachability** (informational) | % of probed minutes in which a CDP answered a network probe | [D:B2] |
| **Component availability** | % of minutes in which all *mandatory* fields of a component were valid and not invalidated by a confirmed flag or detection | [D:B4] [D:B4a] [D:B11] |
| **Site availability** | Pooled component availability over a site's components (including DCP) | Retained from v2 [P] |
| **OLA** | Mean of the site availabilities of a system | Retained from v2 [P] |
| **Pooled component availability** ("OLA-21") | Valid component-minutes ÷ expected component-minutes over all sites | Retained from v2 [P] |

### 4.5 Traceability overview

| Objective | Product goals | Requirement groups | Verification |
|---|---|---|---|
| BO-1 | PG-1, PG-2, PG-3 | FR-KPI, FR-ING, FR-DQ, FR-DSH-009 | SM-1, SM-2, §15.6 |
| BO-2 | PG-3, PG-4 | FR-DSH, FR-ALM, FR-DQ | SM-3, SM-4, E2E journeys J2/J3 |
| BO-3 | PG-7 | FR-REG, FR-ING-012 | SM-8 |
| BO-4 | PG-5 | FR-AUTH, FR-AUD, NFR-SEC, NFR-BAK | SM-5, SM-6 |
| BO-5 | PG-6 | FR-EXP, FR-ADM, NFR-OPS | SM-5, SM-7 |

Each functional requirement in §7 lists the objectives it traces to.

---

## 5. Stakeholders and User Personas

### 5.1 Stakeholder groups

| Stakeholder | Interest | Source |
|---|---|---|
| **Product Owner / Operator** (station technician) | Owns requirements; builds, deploys and operates SIMOLA alone | [D:F5] |
| **Station technicians** | Diagnose faults, judge data quality, maintain asset records, produce reports | [D:C1] |
| **Station head** | Reads availability summaries and monthly reports | [D:C1] |
| **Anonymous public** | May view public dashboards (C2). Not a confirmed user group; no requirements are derived from their needs beyond read access | [D:C2] |

The following were **not** confirmed as users and are therefore **not** design targets: observers/forecasters as a distinct group, BMKG regional/HQ staff, and the AWOS vendor. They can still use the public dashboards.

### 5.2 User types and responsibilities

| User type | Role in SIMOLA | Responsibilities | Status |
|---|---|---|---|
| Technician | **Admin** | Triage problems; review suspect detections; flag bad data; maintain registry, metadata and calibration; run reprocess jobs; manage users; export reports | [D:OPEN-03] |
| Station head | **Viewer** | Read dashboards, alarms and infrastructure details; download monthly reports and CSV exports | [D:OPEN-03] |
| Public | *(anonymous)* | Read public dashboards. No AWOS alarms, not even their count; no METAR, MET REPORT or TAF (v2.17) | [D:C2] [D:OPEN-13] [D:RPT] |

Expected user count: fewer than 10 accounts [D:OPEN-03].

### 5.3 User needs

| ID | Need | User |
|---|---|---|
| UN-1 | See at a glance whether the AWOS is producing data and which component is failing | Technician, Station head |
| UN-2 | Understand *why* a figure is below 100 % (which minutes, which component, which cause) | Technician, Station head |
| UN-3 | Mark data that is present but wrong, so availability reflects reality | Technician |
| UN-4 | Know when sensors are due for calibration | Technician |
| UN-5 | Get a monthly report without assembling it by hand | Technician, Station head |
| UN-6 | See what the AWOS itself reported (alarms) and issued (METAR, METREPORT, TAF) | Technician |
| UN-7 | Use the system in Indonesian or English | All [D:C5] |
| UN-8 | Trust that nobody outside the team can change data or configuration | Product Owner |

### 5.4 Roles and permissions

Decided roles: **Viewer** and **Admin** **[D:C3]**, plus the anonymous public **[D:C2]**. The permission matrix below applies those decisions. Rows marked [P] are my detailing and need confirmation.

| Capability | Public | Viewer | Admin |
|---|:-:|:-:|:-:|
| View dashboards, KPIs, charts, status, Problems panel | ✓ | ✓ | ✓ |
| View confirmed flags and confirmed detections as chart overlays [P] | ✓ | ✓ | ✓ |
| See the number of active AWOS alarms (Problems panel) [D:OPEN-13] | – | ✓ | ✓ |
| View AWOS alarm list and history (time, name, type, state, site/component) [D:OPEN-13] | – | ✓ | ✓ |
| View AWOS alarm **message text** [D:OPEN-13] | – | ✓ | ✓ |
| View infrastructure details (IP addresses, share paths, health internals, ingestion diagnostics) | – | ✓ | ✓ |
| View METAR / METREPORT / TAF (v2.17) [D:RPT] | – | ✓ | ✓ |
| See whether each report was sent over AFTN, and a day's AFTN messages [D:AFTN-D5] | – | ✓ | ✓ |
| View asset metadata: names, types, parts [P] | ✓ | ✓ | ✓ |
| View the station's networks: internet, intranet and AFTN (v2.27) [D:NET] | – | ✓ | ✓ |
| View pictures of the systems' own web pages, and download them (v2.29) [D:PIC] | – | ✓ | ✓ |
| View the station's supporting equipment and its parts, and one sensor's own page (v2.31) [D:EQUIP] | – | ✓ | ✓ |
| View a system's topology: names, areas and lines of the saved drawing (v2.33) [D:TOPO] | ✓ | ✓ | ✓ |
| See the status and details of what stands in the topology (v2.33) [D:TOPO], and what the checks inside the AWOS's network found (v2.43) [D:AWOSNET] | – | ✓ | ✓ |
| Arrange the topology; see and type the addresses in it (v2.33) [D:TOPO]; choose what is checked every minute (v2.43) [D:AWOSNET] | – | – | ✓ |
| See whether each component is calibrated, without dates or the reason (v2.16) [D:LAIK] | ✓ | ✓ | ✓ |
| View calibration information: dates, due dates, certificates, laik operasi and its count [D:LAIK] | – | ✓ | ✓ |
| View serial and part numbers [D:OPEN-13] | – | ✓ | ✓ |
| View suspect detections (unconfirmed) [D:OPEN-13] | – | ✓ | ✓ |
| Export monthly PDF and CSV | – | ✓ | ✓ |
| Confirm/reject detections; create/remove manual flags | – | – | ✓ |
| Edit validity rules, mandatory fields, thresholds, settings | – | – | ✓ |
| Edit registry, metadata, supporting equipment, parts, calibration records | – | – | ✓ |
| Start reprocess / recompute jobs | – | – | ✓ |
| Make and turn off keys of other applications (v2.18) [D:KEY] | – | – | ✓ |
| Manage user accounts | – | – | ✓ |
| View audit log [P] | – | – | ✓ |

---

## 6. Scope

### 6.1 In scope (overall product)

- Monitoring of the AWOS CAT.III WIDN (MVP), then the systems in [D:A2].
- Minute-level availability measurement, data-quality control, alarm and report viewing, asset and calibration registry, exports, access control, administration, bilingual UI.
- Deployment, backup, staging and transition from v2.

### 6.2 MVP scope

The MVP is **AWOS CAT.III WIDN** with everything below **[D:A1]** **[D:A3]**:

| Area | MVP content | Decisions |
|---|---|---|
| Ingestion | Both CDPs; per-minute merge; re-scan; network probes; alarm and report files; historical load from 2025-12-24 | B5, B8, B2 |
| KPIs | SLA (system availability), per-node uptime, reachability, component/site availability, OLA; UTC periods | B2–B6 |
| Data quality | Validity rules (range, step, stuck, spike, spatial), suspect → confirm/reject, drift warnings, manual flags, DCP exempt | A3, B11, B12, DQ |
| Registry | Systems, sites, CDPs, components, mandatory fields, station/site/sensor metadata, calibration | A3, B4a |
| Dashboards | Overview, system dashboard, site pages, Problems panel (on-screen alerts only) | D1 |
| Alarms | AWOS ALARM viewer, display only | D2 |
| Reports | METAR (incl. SPECI) / METREPORT / TAF raw viewer and archive | A1 |
| Exports | Monthly PDF report; CSV exports | E3 |
| Access | Public dashboards with hidden details; local accounts; Viewer / Admin | C2–C4 |
| Platform | Bilingual ID/EN UI; audit log; staging; CI; backups; parallel run and cutover | C5, F3, G5 |

### 6.3 Out of scope for the MVP (planned later)

| Item | Planned phase | Decision |
|---|---|---|
| AWOS CAT.I Tambelan, WIDB | Post-MVP A: design approved 2026-12-10 (`docs/design/tambelan.md`) | [D:A2] [D:F4b] |
| AWS Digi | Post-MVP B, first part: design decided 2026-12-11 (`docs/design/aws-digi.md`) | [D:A2] [D:DIGI-D4] |
| AWS Lagoi / Pekan Arba, ARG rain gauges | Post-MVP B, after AWS Digi | [D:A2]; data source [O:02] |
| Push notifications (Telegram, email, etc.) | Later phase | [D:D1] |
| Maintenance/incident log and "adjusted" KPIs | Later phase | [D:B10] |
| Acknowledging AWOS alarms inside SIMOLA | Not planned | [D:D2] |

### 6.4 Out of scope (Won't, now)

- SYNOP and ATIS viewing (files exist; not selected) [D:A3].
- Parsing reports into structured fields or charts (raw viewer only) — carried over from the legacy PRD [P].
- Self-registration, single sign-on, external identity providers [D:C4].
- Multi-host or high-availability deployment, Kubernetes, microservices [D:F1] [D:G1].
- Writing to, controlling or configuring any AWOS/CDP equipment. SIMOLA is strictly read-only towards instruments [P].
- Light theme (Could; see UX-004).

### 6.5 Potential future enhancements

Notification channels with escalation; maintenance-window exclusions; SYNOP/ATIS viewer; structured METAR decoding and trends; alarm-to-outage correlation; a public status page; mobile-friendly PWA; an external API for other BMKG systems.

---

## 7. Functional Requirements

### 7.1 Module overview

| Module | Prefix | Purpose | MVP release [P] |
|---|---|---|---|
| Registry and assets | FR-REG | Systems, sites, CDPs, components, fields, metadata, calibration, supporting equipment (v2.31) | R1 / R2 |
| Availability engine | FR-KPI | Formal KPI definitions and their computation | R1 / R2 |
| Ingestion | FR-ING | Reading, parsing, merging and health of all data sources | R1 / R3 |
| Data quality | FR-DQ | Validity rules, suspect review, drift warnings, manual flags | R2; the checks of v2.11 after Post-MVP B's first part |
| Dashboards | FR-DSH | Overview, system dashboard, site pages, Problems panel | R1 / R2 |
| Alarms | FR-ALM | AWOS ALARM viewer | R3 |
| Reports | FR-RPT | METAR/SPECI, METREPORT, TAF viewer | R3 |
| Exports | FR-EXP | Monthly PDF report, CSV exports | R3 |
| Access | FR-AUTH | Accounts, sessions, roles, public response shaping | R1 / R2 |
| Administration | FR-ADM | Admin area, jobs, settings, system health | R1 / R2 |
| Other applications | FR-INT | Keys, and what other applications read with them | v2.18 |
| Network | FR-NET | Whether the station's internet, intranet and AFTN work | v2.27 |
| Pictures | FR-PIC | What the systems' own web pages show, now and at 00:00 UTC of each day | v2.29 |
| Audit | FR-AUD | Append-only audit trail | R2 |
| Localization | FR-L10N | Indonesian / English | R1 / R3 |

Requirement format: **ID · Title** — `Priority · Release · Traces · Source`, then description and numbered acceptance criteria (AC).

---

### 7.2 Registry and assets (FR-REG)

**FR-REG-001 · Registry-driven model** — `Must · R1 · BO-3 · [D:G4]`
The system shall keep a registry of system types, systems, sites, CDP nodes, components and metric fields. Ingestion, the availability engine and the UI shall take their lists of sites, components and fields from the registry, not from hard-coded lists in business logic.
1. The registry is seeded for AWOS CAT.III WIDN: 1 system, 2 CDP nodes, 3 sites, 21 components (7 per site including DCP), as listed in §9.2.
2. Adding a component of an existing type to an existing site makes it appear in dashboards and KPIs without a code change (SM-8).
3. Every registry entity has a stable code, and a display name in Indonesian and English.

**FR-REG-002 · Metric field definitions and source mapping** — `Must · R1 · BO-1 · [V]`
Each metric field shall define: code, display name (ID/EN), unit, type (numeric or text), scale factor, the component it belongs to, and the fixed-width source slice for each site. Source mappings live in version-controlled configuration and are not editable in the UI [P].
1. All 20 CAT.III fields reproduce the slices proven in production by v2 (`monitoring-aloptama-v2/backend/app/ingestion/parsers.py`, `_SLICES`) [V].
2. Golden-file tests with real CDP files pass for every field (§15.1).
3. The one-minute files write temperature, dew point, QNH and rain (`RA`) in tenths: their scale factor is 0.1 at WIDN and WIDB [V] [D:RA]. v2 read `RA` as whole millimetres.

**FR-REG-003 · Mandatory fields per component** — `Must · R2 · BO-1 · [D:B4] [D:B4a]`
Each component shall have a set of mandatory fields that decides minute validity (§7.3). Defaults:

| Component | Mandatory | Optional |
|---|---|---|
| ATRH | TEMP, RH | DEWP |
| BARO | QNH | DA |
| ANEM | WS, WD | WGS, WGD |
| RVR (RVR+ALS at RWY 04) | RVR | VIS, ALS, D/N, RLS |
| CEL | LR1 | SKY |
| PWX (Present Weather) | PW | RA |
| RAIN | RA | — |
| SOLR | SOL | — |
| LIGH | LTX | — |
| DCP | *(special rule, §7.3)* | — |

1. The defaults above are seeded.
2. An Admin can change a component type's mandatory fields. Each change is audited with before/after values (FR-AUD-001).
3. A change applies to **all periods**, past and future, and triggers recomputation (FR-KPI-008) [D:OPEN-12]. The audit entry records when the rule changed.
4. At least one mandatory field is always required. The DCP rule is not editable.

**FR-REG-004 · Station, site and component metadata** — `Must · R2 · BO-2 · [D:A3]`
Admins shall maintain metadata at three levels. Fields carried over from the legacy PRD are marked (L); the others are [P].

| Level | Fields |
|---|---|
| Station / system | Name (L), ICAO code (L), WMO station number (L), airport name (L), coordinates (lat/lon/elevation) (L), procurement year (L), notes |
| Site | Name, code, coordinates (L), elevation / threshold elevation (L), description |
| Component (sensor) | Sensor type (L), installation date (L: year), notes |
| Component part (v1.5) | Part name (e.g. Thermohygrometer, MARS, Receiver 2), manufacturer, model, part number (L), serial number (L), firmware/version, installation date, removal date and reason, notes |

A sensor has several physical parts, each with its own numbers (Product Owner, 2026-11-20). Each sensor type has a
usual list of parts that the screens offer (for example ATRH: Thermohygrometer, MARS; RVR: Transmitter 1 and 2,
Receiver 1 and 2, Logger, and ALS where the RVR reports ambient light); any other part can be added by name. Part
names stay in English in both languages (FR-L10N-001).

1. Admin can create and edit all fields. Every change is audited.
2. Validation: latitude −90..90, longitude −180..180, dates not in the future, ICAO code 4 letters; a part is
   removed on or after its installation date, once, and its replacement is installed on or after that date.
3. Public and Viewer visibility follows §5.4. Serial and part numbers are hidden from the public, and so are part
   notes and who changed them.
4. Replacing a part is a dated event: the old part keeps its record with the removal date and reason, the new part
   is linked to it, and one audit entry holds both. Correcting a mistyped field is an edit, not a replacement.
   Parts never change a figure. Replacing the sensor itself ends the count of its calibrations (FR-REG-005)
   [D:SWAP].

**FR-REG-005 · Calibration records, status and laik operasi** — `Must · R2, revised in v2.15 and v2.26 · BO-2 · [D:A3] [D:LAIK] [D:SWAP]`
Each component, DCPs and loggers included, shall have a calibration history: date, performed by, reference/certificate number, next due date (or interval), the date its certificate was validated, the certificate's result, notes, and optionally the part the certificate names (v1.5). Calibration status is derived from the due date: **OK** (shown as "in date" since v2.15, because a component in date can still be tidak laik), **Due soon** (≤ 30 days to due, configurable [P]), **Overdue**, **Unknown** (no record).

**Laik operasi** (fit for operation) [D:LAIK]. The calibration certificate says *laik* or *tidak laik* (not fit) for each component; an Admin copies that result, with the certificate's validation date. On a day `D`, the component's latest calibration dated on or before `D`, of the sensor installed on `D` (point 9), decides:

| On day `D` | Shown as | Counts as laik operasi |
|---|---|:-:|
| No calibration | no record | – |
| Only calibrations of a sensor that was taken out (v2.26) | sensor replaced, no calibration yet | – |
| Its certificate, validated on or before `D`, says tidak laik | tidak laik | – |
| `D` is after its due date | overdue | – |
| Its certificate is not validated yet | laik, certificate in process | ✓ |
| Otherwise | laik | ✓ |

1. Status is shown on site pages and in the registry list. The list can be filtered by status.
2. Overdue components appear in the Problems panel (FR-DSH-010).
3. Status uses UTC dates.
4. A result needs the certificate's validation date. A validated certificate without a recorded result (those entered before v2.15) counts, because it does not say tidak laik.
5. Tidak laik stops the count from the validation date; earlier days stay as they were. The next calibration counts again from its own day.
6. All of this is for signed-in users only, or an app with its own key (§11.7), except one thing (v2.16): the public sees whether each component is calibrated. It is *calibrated* when it counts as laik operasi today, *not calibrated* when it does not, and *no calibration on record* without one. No public page or public API answer holds a calibration date, certificate, result, count or the reason why a component is not calibrated.
7. The calibration page shows how many of a system's components count today and each site's components with their dates. Results of many certificates, and one calibration of several components, can be entered at once: either all are saved or none.
8. A component that was not in service at any moment of day `D` (FR-REG-006) is listed as not in service and left out of the count, of both "how many" and "of how many"; its calibration raises no problem (v2.18).
9. **A calibration belongs to the sensor it was done on** (v2.26) [D:SWAP]: the part it names, or without one the sensor that was installed on the calibration date. It counts from the day that sensor goes in until the day before it comes out, so a sensor calibrated before it was sent counts from its installation once its calibration names it. *The sensor* is the component's main part (the thermohygrometer, not its MARS shield): replacing another part changes nothing, unless the calibration names that part. Where the parts aren't on record, a calibration counts as before. The history marks each calibration whose sensor was taken out, with the date, and the form warns when a calibration's date is before the present sensor went in.

**FR-REG-006 · Component in-service periods** — `Must · R2 · BO-1 · [D:OPEN-17]`
An Admin may set an in-service start and end for a component, for example when a sensor is removed, not yet installed, or being replaced. Minutes outside that window are excluded from its expected minutes, and its status shows "not in service".
1. A component decommissioned on day D has no expected minutes after D, and site availability excludes it from D onward.

**FR-REG-007 · Data coverage start** — `Must · R1 · BO-1 · [P]`
Each system shall have a data coverage start. Minutes before it are excluded from expected minutes, and the UI shows "no data coverage" instead of a percentage. For CAT.III WIDN it is the first record in the earliest available CDP file (2025-12-24) [V].
1. A period entirely before coverage start shows "—" with a "no coverage" note, never 0 % or 100 %.

**FR-REG-008 · Supporting equipment** — `Must · v2.31 · BO-2 · [D:EQUIP]`
Each system has a list of the equipment that supports it: servers, client PCs, radio links, power. It is kept apart from the components.
1. **It is never counted**: not in SLA, OLA, uptime, availability, validity, laik operasi, reports or the Problems panel. Adding, ending or replacing equipment changes no figure and starts no recompute.
2. A piece of equipment has a code, a name, a place (one of the system's sites, or *Server & Client*), an in-service period and notes. Its parts are kept like a sensor's (FR-REG-004): what is installed, what it replaced, when and why. A new unit is a new part of the same equipment.
3. The code is unique within the system, has capitals, digits and hyphens, at most 20 characters, and is never the code of a sensor type. An Admin can change it (v2.32). An earlier code still leads to the equipment, until other equipment in the system takes that code.
4. Admins add equipment, change its code, name, place, period and notes, and record its parts. Equipment no longer used gets an end, so its history stays. Equipment recorded by mistake is deleted with all its part records, after a question (v2.32). One part record can be deleted too: the part it had replaced is installed again, or was replaced by the one that came after. The computers SIMOLA reads its data from can't be ended or deleted here. Every change is audited, a deletion with the whole record.
5. Signed-in users only. The public sees nothing of it, on no page and in no answer, with one exception (v2.33): the name of equipment that stands in a saved topology (FR-REG-010).
6. An equipment's name is the station's own, the same in both languages. A name that holds a network address is refused (v2.33), because names can be public.

**FR-REG-009 · A page for each sensor and each piece of equipment** — `Must · v2.31 · BO-2 · [D:EQUIP]`
1. Its address is `/systems/<system>/sites/<site>/components/<type>` for a sensor and `/systems/<system>/equipment/<code>` for equipment. Other applications link to these, so they keep working: the equipment's place is not in its address, and an address with an earlier code goes on to the present one (v2.32).
2. It shows the parts installed now, a timeline of the units that followed each other with their serial numbers, and each replacement with its date and reason. For a sensor also its calibrations (FR-REG-005), and for both the record itself.
3. An Admin changes everything there. A Viewer sees the same page without buttons. Someone who isn't signed in signs in first and then comes to the item.
4. The registry and the calibration page open it, and for signed-in users the sensor's details on its site page. An unknown address says so and leads back to the system.

**FR-REG-010 · The topology of a system** — `Must · v2.33 · BO-2 · [D:TOPO]`
Each system has a page *Topologi* in its menu, after its sites: a drawing of what the system consists of and how it is connected. Design: `docs/design/topology.md`.
1. In it stand the system's supporting equipment (FR-REG-008), its sites, AFTN and the checked intranet server (FR-NET-001), and things that are only drawn, with a dashed border. One item can stand in more than one place, under the same name (v2.36). Areas group them; a runway is a plain strip, and the sites stand beside it. Lines are a LAN cable, a wireless LAN, a serial cable, a data radio, a power cable (v2.34) or a way through a provider's network (v2.35): a cable is an unbroken line, what goes through the air or a provider's network is dashed. No two cables share a piece of their way, so nothing looks like a joint that isn't there; where one has to cross another it goes over it with a small bridge. A cable goes around a box that stands between its two ends (v2.35), because one that passes behind a box looks connected to it.
2. An Admin arranges it on the page: drags things from the tray, moves, connects, names and groups them, takes them out, and undoes each step, with the pointer or the keyboard. Nothing is kept before *Save*. Equipment taken out goes back to the tray and is never deleted. When somebody else saved meanwhile, the later save is refused with that person's name and time, and nothing is lost on the screen. **Recorded equipment has one name** (v2.36): renaming it in the drawing renames it in the registry when the drawing is saved, and renaming it in the registry renames its box; its code, parts and history stay. Sites, AFTN and the intranet server can still be called something else in the drawing. Every save is audited; an address is never written into the audit log.
3. **The public sees the names, areas and lines of the saved drawing, and nothing else**: no address, status, detail, code or number, nothing that opens, and nothing that still waits in the tray. Before an Admin has saved a drawing, the public sees nothing and has no such page in the menu.
4. A Viewer also sees each thing's status and details, and opens its page. Only an Admin sees the addresses, at once, and can hide them (v2.37); a box with a problem says the problem first. A thing can have up to 6 addresses (v2.37). Only an Admin types them. The server builds each role's answer from what that role may see.
5. A status is shown only for what SIMOLA already reads: the sites, the computers it reads from, AFTN and the checked intranet server, and since v2.43 the devices an Admin ticked there to be checked every minute (FR-NET-005). Everything else reads *not monitored*, never *normal*. When a site's data stops, its lines turn red up to the first thing others use too; the page says that SIMOLA can't tell the cause. The drawing itself never contacts anything. The lines behind a device that doesn't answer turn red too, except to a site whose data comes (v2.43).
6. A name that holds a network address is refused, here and for equipment, because names are public.
7. The same content is there as a list, by area, with what each thing is connected to. On phones the page is for looking only.
8. A system nobody has drawn starts with an empty diagram, and everything it has waits in the tray; until a drawing is saved, signed-in users find the equipment in the list. A drawing can also be loaded from a private file.
9. It is in no figure, count or report, and in no other application's answer. Its lines say which device stands on the way to which, and so which of several silent ones is the fault (FR-NET-006, v2.43).

---

### 7.3 Availability definitions and engine (FR-KPI)

#### 7.3.1 Formal definitions

All times are UTC, at **minute resolution**. A minute `m` stands for the interval `[m, m + 60 s)`.

| Symbol | Definition | Decision |
|---|---|---|
| `P = [t₀, t₁)` | Reporting period: **start-inclusive, end-exclusive**, UTC boundaries | [D:B6] |
| `G` | Freshness grace, default **3 minutes**, Admin-configurable | [P] |
| `M(P)` | Evaluated minutes: `t₀ ≤ m < min(t₁, now − G)`, and `m ≥ coverage_start`, and the component is in service. For a system whose CDP files are fetched (FR-ING-016, FR-ING-018), also `m` ≤ the last minute fetched before an open period without contact: later minutes are *waiting for data* | [P] [D:WIDB-P1] |
| `N` | `|M(P)|`: expected minutes | — |
| `DF(c, m)` | **Data flow.** 1 if CDP `c`'s 1-minute file contains a parseable record for minute `m`, else 0. A record whose fields are all missing still counts as data flow (0–3 such minutes per month observed [V]) | [D:B2] [D:OPEN-06] |
| `PING(c, m)` | **Reachability.** 1 if ≥ 1 probe of `c` succeeded during `m`; 0 if probes ran and all failed; *no sample* if no probe ran | [D:B2] |
| `REC(s, m)` | **Merged record** for site `s` and minute `m`, built from whichever CDP records exist (FR-ING-005) | [D:B5] |
| `V(f, s, m)` | **Field valid.** `REC(s, m)` exists and field `f` is not *missing* (FR-ING-002) | [V] contract |
| `INV(k, s, m)` | **Invalidated.** Minute `m` of component `k` at site `s` is covered by a **confirmed** detection on a mandatory field, or by a manual flag | [D:B11] |
| `CV(k, s, m)` | **Component valid** = `REC(s, m)` exists ∧ every mandatory field `f` of `k` has `V(f, s, m)` ∧ ¬`INV(k, s, m)` | [D:B4] |
| `DV(s, m)` | **DCP valid** = `REC(s, m)` exists ∧ some field of a non-DCP component at `s` is valid. Never affected by flags or detections | [D:B4a] [D:B12] |

| KPI | Formula | Decision |
|---|---|---|
| **SLA (system availability)** | `Σ_m max_c DF(c, m) / N × 100` | [D:B3] |
| **Per-node uptime** `U_c` | `Σ_m DF(c, m) / N × 100` | [D:B3] |
| **Network reachability** `R_c` | `Σ_m [PING(c, m) = 1] / Σ_m [PING(c, m) has a sample] × 100`, shown with **probe coverage** = `Σ_m [has sample] / N` | [D:B2] |
| **Component availability** `A_k(s)` | `Σ_m CV(k, s, m) / N × 100` (DCP uses `DV`) | [D:B4] |
| **Site availability** `A_s` | `Σ_k Σ_m CV(k, s, m) / (|K(s)| × N) × 100`, where `K(s)` = the site's components including DCP | v2 rule [P] |
| **OLA** | Arithmetic mean of `A_s` over the system's sites | v2 rule [P] |
| **Pooled component availability** | `Σ_s Σ_k Σ_m CV / Σ_s |K(s)| × N × 100` | v2 rule [P] |

**AWS (v2.3).** AWS Digi uses these formulas unchanged, under AWS names [D:DIGI-D2]. **Data availability** is the SLA, with the AWS Digi server as the system's only CDP: `DF` is 1 when the server's history file has a row for the minute. **Sensor availability** is the OLA of its one site, with the logger in the DCP's place (`DV`: some sensor value is valid in the minute) and the 8 sensors as its components (§9.2.2). Per-node uptime equals data availability, as there is one server; reachability is not measured (FR-ING-007).

#### 7.3.2 Requirements

**FR-KPI-001 · Single availability engine** — `Must · R1 · BO-1 · [V] D-11`
Every figure on dashboards, history charts, site pages, PDF and CSV exports, and API responses shall come from one engine that implements §7.3.1.
1. An automated test computes one period through every surface (system dashboard, site page, history, PDF data, CSV) and finds identical values.

**FR-KPI-002 · Periods** — `Must · R1 · BO-1 · [D:B6]`
Supported periods: UTC day, ISO week (Monday–Sunday) [P], calendar month, quarter, year, and a custom range with minute precision. The current period is shown "so far".
1. September 2026 has exactly 43,200 expected minutes, and no minute belongs to two adjacent months (fixes D-09).
2. A custom range with start ≥ end is rejected with a validation message.

**FR-KPI-003 · Expected minutes and grace** — `Must · R1 · BO-1 · [P]`
For periods that include the present, evaluation shall stop at `now − G`. Every figure for an open period shows its "as of" time.
For a system whose files are fetched (FR-ING-016, FR-ING-018), evaluation also stops at the last minute fetched before an open period without contact. The minutes after it are **waiting for data**: counted neither up nor down until the files arrive, when they are evaluated like any other minute. Every figure that has them shows how many [D:WIDB-P1].
1. At 10:30:00 UTC with G = 3, today's expected minutes are 627 (00:00–10:26).
2. Changing G (Admin setting) is audited and affects only open periods.
3. WIDB, last minute fetched 03:11 UTC and no contact since: at 10:30:00 UTC (G = 3) the day's figures cover 00:00–03:11 (192 minutes) and show 435 minutes waiting for data.

**FR-KPI-004 · SLA (system availability)** — `Must · R1 · BO-1 · [D:B2] [D:B3]`
SLA shall be computed per §7.3.1. A minute counts as up when **at least one** CDP produced data.
1. Fixture: CDP1 lacks minutes {a, b, c}, CDP2 lacks {c, d}. SLA counts only `c` as down; CDP1 uptime has N−3 up minutes and CDP2 has N−2.
2. Network probe results never change SLA.

**FR-KPI-005 · Per-node uptime and reachability** — `Must · R1 · BO-1, BO-2 · [D:B2] [D:B3]`
Per-node uptime and network reachability shall be computed and shown separately. Reachability is labelled informational and always shown with its probe coverage.
1. A day with probes in every minute and no failures shows 100.00 % reachability (fixes D-02).
2. Periods with no probe data show reachability "not measured". Periods covered by imported v2 samples are labelled "legacy (v2)" (FR-ING-014).

**FR-KPI-006 · Component, DCP, site, OLA and pooled availability** — `Must · R1 (flags/detections: R2) · BO-1 · [D:B4] [D:B11] [D:B12]`
Computed per §7.3.1.
1. A minute with TEMP valid and RH missing makes ATRH invalid (default mandatory fields).
2. A confirmed flag on BARO from 10:00 to 11:00 makes BARO invalid for 60 minutes, and DCP is unaffected.
3. An unconfirmed (suspect) detection has no effect on any figure.
4. A minute whose merged record exists but has every field missing counts as SLA up and DCP invalid.

**FR-KPI-007 · Precision, rounding, no capping** — `Must · R1 · BO-1 · [P]`
Calculations shall use integer minute counts. Percentages are displayed to 2 decimals (round half up). Raw counts (valid, expected, missing) are available everywhere a percentage is shown. Results above 100 % are impossible by construction; the engine asserts this and a test covers it (no capping, unlike v2). When `N = 0` the figure shows "—".
1. Property-based tests over random fixtures never produce values outside 0–100 %.
2. Every KPI tooltip or detail shows "valid / expected minutes".

**FR-KPI-008 · Live recalculation with traceability** — `Must · R2 · BO-1 · [D:B9]`
When underlying data or rules change, every affected period shall reflect the change within the target in NFR-PERF-005. Such changes include: reprocessing, a flag added/edited/removed, a detection confirmed or rejected, a mandatory-field change, or a validity rule change. Each change is recorded in the audit log with its cause and scope.
1. After an Admin flags 60 minutes of last month, that month's component, site and OLA figures change within the target, and the audit log shows the flag as the cause.
2. Exported reports carry "generated at (UTC)" and the definitions version.

**FR-KPI-009 · Outage breakdown** — `Should · R1 · BO-1, BO-2 · [P]`
For any scope (system, CDP, site, component) and period, the engine shall list contiguous invalid intervals with start, end, duration and cause:
- no record;
- mandatory field missing;
- flagged;
- confirmed detection;
- CDP not producing data. For a fetched CDP, this cause is the one FR-ING-017 records: power cut or CDP stopped, or DCP or its connection to the CDP down [D:WIDB-T7] [D:WIDB-T8] [D:WIDB-T12].

For a fetched CDP, periods without contact whose data arrived later are listed too, as "Starlink down", with no minutes lost.

For AWS Digi the causes are its own (FR-ING-017): power cut or server stopped; logger or its link to the server down; logger or sensors down. Periods without contact whose data arrived later are listed as "LAN or server's web app unreachable, nothing lost" [D:DIGI-D6].
1. Interval durations for a period add up exactly to its missing minutes.

**FR-KPI-010 · Definitions page** — `Should · R3 · BO-1 · [P]`
A public page shall explain each KPI in Indonesian and English, including current mandatory fields and the definitions version.

---

### 7.4 Ingestion (FR-ING)

**FR-ING-001 · Read both CDPs independently (read-only)** — `Must · R1 · BO-1 · [D:B5]`
In each cycle (≤ 60 s), the worker shall read the current-day 1-minute file from **each** CDP share independently. A failure on one CDP shall not delay or block the other. Shares are mounted read-only (NFR-SEC-006). A CDP whose files are fetched over HTTP (FR-ING-016) is read from the copy SIMOLA keeps; the copy takes the share's place here and in FR-ING-006, FR-ING-008, FR-ING-009 and FR-ING-013 [D:WIDB-T5]. AWS Digi's server is read the same way, from SIMOLA's copy of its history files (FR-ING-018) [D:DIGI-D4].
1. With CDP1's share unavailable, CDP2's data is still ingested, and CDP1 shows "source unavailable" in the Problems panel.
2. The ingestion process has no write access to the shares (verified in deployment tests).

**FR-ING-002 · Parsing contract** — `Must · R1 · BO-1 · [V] [P]`
The WIDN 1-minute parser shall:
- skip the 4 header lines;
- read the timestamp from the fixed date/hour/minute columns as **UTC**;
- extract fields using the slices in FR-REG-002 and apply scale factors.

Token rules:
- A run of `/` characters means **missing** [V].
- `M`, `MM`, `N/A`, `---` also mean **missing** [P]. These were never observed in 10 months of data [V].
- Empty or whitespace means **present and healthy** (numeric 0, text empty) [V].
- An unparseable numeric value is **missing** and counted as a parse warning.
- The gust rule is kept [V]: if WS/WD is missing, gust is missing; otherwise a missing gust becomes 0.

Lines with an unparseable timestamp are skipped and counted.

A minute that appears twice keeps its later line. The exception is a wrong AWOS clock (E25) [D:CLK]: when the time jumps back more than 5 minutes onto a minute already read, the lines are left out and counted until the time passes the point it jumped back from, or jumps ahead more than 5 minutes onto a minute not read yet. They are never moved to another minute, so the minutes they belong to stay missing. A jump back onto a minute not read yet is a late line (FR-ING-006), or a clock that ran ahead being set right, and is read as usual.

`RA` is the rain since the last full hour [V] [D:RA]: a running total in tenths of a millimetre that starts again at minute 01, so the reading at minute 00 is the whole hour's rain. SIMOLA stores it in millimetres. The file's heading says `mm`, but the numbers are tenths.

WIDB's file has the same format with one station, `21`, and 11 fields at its own positions: WS, WD, WGS, WGD, TEMP, DEWP, RH, QNH, DA, RA, SOL (§9.2.1) [V]. A line dated a day other than the file's (a clock reset to 1970, say) is dropped and counted, like a future time (E5) [D:WIDB-P7].

AWS Digi's history file is CSV [V] [D:DIGI-P2]: a header row that starts with `ts`, then one row per minute, with `ts` in epoch seconds (UTC) and 61 parameters (§9.2.2). Columns are read by name from the header; an unknown column is logged, not fatal, and a known column that is absent is missing in every row. An empty cell, or a value that isn't a number, is missing. NUL bytes (left by a write cut off by a power cut) are removed and counted with a warning, and the row after them is read (E21). Rows of another day are dropped and counted (E20); a minute that appears twice keeps its last row.
1. Golden-file tests with at least 3 real daily files pass (including the 2026-11-03 files with gaps).
2. For every rule kept from v2, the output is identical to v2's parser on the same files, except `RA`, which v2 gave 10 times too high [D:RA].
3. Golden-file tests with AWS Digi's files of 4 and 10 December 2026 pass: 1,440 minutes on the 10th; on the 4th, no rows for 20:16–20:34, and the 20:35 row read after the NUL bytes.
4. Golden-file tests with CDP1's files of 16 February and 29 June 2026 pass: on 29 June the first 13:01–13:26 are kept, 26 lines are left out and 14:01–14:26 are missing; on 16 February the one line dated 03:07 after 03:31 is left out. While the file of 29 June grows, no reading already stored changes. With the times of WIDB's file of 23 September 2025, only the line dated 01:08 after 20:08 is left out, and 1,191 minutes are read.
5. In CDP1's file of 16 February 2026, 06:00 UTC reads 5.1, 2.4 and 1.7 mm at Runway 04, Middle and Runway 22, and 06:01 reads 0.1, 0.1 and 0 mm.

**FR-ING-003 · Per-CDP source records** — `Must · R1 · BO-1 · [D:B5] [D:B8]`
Parsed records shall be stored per CDP, so that merging and data flow can be recomputed at any time without re-reading files.
1. Rebuilding the merged table from stored per-CDP records gives the same result as fresh ingestion.

**FR-ING-004 · Data-flow facts** — `Must · R1 · BO-1 · [D:B2]`
For every CDP and minute, the system shall record `DF(c, m)` as defined in §7.3.1, derived from the stored per-CDP records.
1. For 2026-11-03, CDP1 shows 10 minutes and CDP2 shows 7 minutes without data flow, matching the source files [V].

**FR-ING-005 · Per-minute merge** — `Must · R1 · BO-1 · [D:B5]`
For each site and minute, the merged record shall be the **preferred CDP's** record when present, otherwise the other CDP's. The preferred CDP is CDP1 [D:OPEN-07]. If the preferred record has every field missing and the other CDP's record has valid fields, the other record is used [P]. The merged record stores which CDP supplied it. When both CDPs have a record and any field differs, a disagreement counter is incremented (diagnostic only).
1. For 2026-11-03, the merged data is missing exactly 4 minutes (00:30, 10:50, 10:51, 10:52): the overlap of both CDPs' gaps [V].

**FR-ING-006 · Re-scan and day rollover** — `Must · R1 · BO-1 · [V] D-05, D-07`
Each cycle shall re-read the whole current-day file, and the previous day's file during the first 2 hours after 00:00 UTC [P]. It inserts minutes not yet stored and updates changed ones idempotently. Ingestion shall not depend on "only minutes after the latest stored minute".
1. A 23:59 record written after midnight is ingested.
2. A minute earlier than the latest stored minute that appears late is ingested.
3. Running a cycle twice in a row changes nothing.

**FR-ING-007 · Network probes** — `Must · R1 · BO-2 · [D:B2]`
The worker shall probe each CDP every 15 s [P] using an explicitly configured method. Default: TCP connect to the SMB port 445, which is the service SIMOLA depends on [P]. ICMP is optional and needs a ping binary plus the `NET_RAW` capability. (v2 claimed "ICMP first", but its image has no `ping` binary, so every v2 probe was a TCP connect to ports 80/443/22/2049 [V].)

For each CDP and minute it stores: probes attempted, probes succeeded, minimum round-trip time, method, and last error. Probes never feed SLA. For a fetched CDP (FR-ING-016) the probe is a TCP connect to the web page's port through SIMOLA's Tailscale, every 15 s [D:WIDB-P3]. AWS Digi's server is not probed: its fetch every minute already shows contact (FR-ING-017), so its reachability shows "not measured" [D:DIGI-P6].
1. A healthy minute has about 4 attempts and 4 successes.
2. A worker outage leaves "no sample" minutes, which are not counted as failures.
3. The configured probe method is shown on the health page (Viewer+).

**FR-ING-008 · AWOS alarm file ingestion** — `Must · R3 · BO-2 · [D:A1] [D:D2]`
The worker shall read `alarm/091ALARM.<YYYYMMDD>.dat` from both CDPs. The file is CSV with a header row: `DD/MM/YYYY HH:MM:SS, Site Identifier, Alarm Name, Type, State, Active, Message`.
- Fields are trimmed, including trailing tabs [V].
- Timestamps are treated as **UTC** [I] [O:11].
- Identical rows from both CDPs are stored once, recording which CDPs reported them.
- Alarms are mapped to a site/component through an Admin-editable table. Seed mapping from the AWOS message text [I]: `DCPA*` → RWY 04, `DCPB*` → Middle, `DCPC*` → RWY 22. WIDB: `000ALARM.<date>.dat` with the same columns, `DCPA*` → Runway 21 [V].
1. Re-reading a file creates no duplicates.
2. The 2026-11-03 `DCP*_Missing` alarms (10:43 UTC) appear next to the 10:38–10:54 data gap on the timeline.

**FR-ING-009 · Report file ingestion** — `Must · R3 · BO-2 · [D:A1]`
The worker shall read, from both CDPs:
- `reports/METAR.<date>.log` (contains METAR and SPECI);
- `reports/METREPORT.<date>.log`;
- `reports/TAF.<date>.log`.

It skips header lines and stores each issued report with its log timestamp (UTC), type, raw text and source CDP(s). Duplicates across CDPs are stored once. WIDB's METAR and MET REPORT logs have the same format [V] [D:WIDB-T3].
1. Every METAR line in a reference day's file appears exactly once.

**FR-ING-010 · Reprocess jobs** — `Must · R1 (command line) / R2 (Admin UI) · BO-1, BO-5 · [V] D-15`
An Admin shall be able to re-ingest a UTC date range for chosen sources (1-minute, alarm, report, AFTN) from the CDP files.
- Jobs are persisted and run in the worker.
- They are idempotent, report progress, and can be cancelled.
- Only one reprocess job per source runs at a time.
- Each job is audited.
- Deployments and restarts never start a reprocess automatically.
- A reprocess of the minutes clears the system's stored rule statistics (FR-DQ-001): they are worked out again from the new minutes when next asked for [D:RA].
1. Reprocessing a day that is already complete changes nothing.
2. Restarting the API during a job does not lose the job's state.

**FR-ING-011 · Historical load** — `Must · R1 · BO-1 · [D:B8] [D:E2]`
Before go-live, all available CDP files from 2025-12-24 onward shall be loaded through FR-ING-010. A daily reconciliation report (per-CDP minutes, merged minutes, gaps) is produced.
1. Every completed day satisfies SM-2.
2. Reachability before SIMOLA probing began shows "not measured".

**FR-ING-012 · Source adapter framework** — `Should · R1 (framework) / post-MVP (more adapters) · BO-3 · [D:A2] [P]`
Ingestion shall be structured as adapters behind one interface (discover → fetch → parse → store facts → report health), so file-share, MQTT and HTTP/WebSocket sources can be added for future systems.
1. CAT.III ingestion is implemented as an adapter.
2. A test adapter with synthetic data can be added without changing the KPI engine.

**FR-ING-013 · Ingestion health** — `Must · R1 · BO-2 · [P]`
For each source, the system shall track:
- last successful read and last record time;
- lag behind now;
- parse warnings;
- share availability; for a fetched CDP, the last successful fetch, its age and the contact state (FR-ING-016, FR-ING-017, FR-ING-018).

These feed the Problems panel and the health page.
1. Unmounting a share raises "source unavailable" within 2 cycles.

**FR-ING-014 · Legacy reachability import** — `Must · R1 · BO-1 · [D:OPEN-04]`
At cutover, v2's live probe samples (2026-08-14 → cutover) shall be imported as *legacy reachability*:
- clearly labelled as measured by v2 (TCP probes, ASSESSMENT D-17);
- aggregated to minutes, with SIMOLA's probe coverage rules applied;
- never affecting SLA.

v2's backfill rows (minute-aligned, derived from file presence) are excluded, because they are not probe results (ASSESSMENT D-03).
1. Reachability for September 2026 shows a "legacy (v2)" label and its probe coverage.
2. No imported row has a minute-aligned original timestamp.

**FR-ING-015 · AFTN log ingestion** — `Must · R3.12 · BO-2 · [D:AFTN-D3] [D:AFTN-D6]`
The worker shall read `reports/AFTN.<date>.log` from both CDPs on the report reader's schedule: today's file, and yesterday's for the first hours of the day. It stores each message as logged, never edited:
- source CDP and file day;
- channel ID (e.g. `MCA012`), priority and addressees;
- filing time (UTC, to the minute) and originator;
- bulletin heading and text.

A message the AWOS has not finished writing is read again in the next cycle. The history is loaded by a reprocess job with the source "AFTN" (FR-ING-010). Only for systems that send AFTN (WIDN): WIDB doesn't use AFTN, and its AFTN log is not read [D:WIDB-T2].
1. Every message in a reference day's file is stored exactly once per CDP.
2. A message filed just after midnight is matched to a report issued just before it (FR-RPT-005).

**FR-ING-016 · Fetch a CDP's files over HTTP** — `Must · Post-MVP A · BO-1, BO-2 · [D:F4b] [D:WIDB-T5] [D:WIDB-T6] [D:WIDB-P5] [D:WIDB-P6] [D:WIDB-P7]`
For a CDP whose share can't be mounted (WIDB's: a remote island on Starlink, with unstable electricity), the worker shall fetch the files from the AWOS's own web page through SIMOLA's own Tailscale device, keep a copy, and read the copy:
- today's 1-minute file every 2 minutes; the alarm, METAR and MET REPORT logs every 10 minutes; yesterday's files again for the first hours of a new day (FR-ING-006);
- each request has a 30 s limit, requests to one CDP never overlap, and a slow answer never delays another system;
- an answer counts only if it is the expected file: a 1-minute file's header must name the station (`One Minute Report for WIDB`). Anything else, an error page for example, is a failed fetch;
- the latest copy of each day is kept in the environment's data folder, so a reprocess reads it without fetching again. If a newly fetched file is shorter than the kept copy, both are kept and a warning is logged;
- the Tailscale device accepts no routes and advertises none, and an access rule lets it reach only the CDP's web page (port 80). Each environment has its own device and key, entered by the Product Owner (H-5);
- the history is fetched by a job that walks the web page's file lists from 1 May 2025, one file at a time with a pause between them [D:WIDB-T10].
1. With the web page unreachable, the worker keeps running and WIDN's ingestion is not delayed.
2. A fetched file and the same file copied from the CDP give the same stored minutes.
3. An answer that is not a 1-minute file stores nothing and counts as a failed fetch.

**FR-ING-017 · Contact periods and gap causes** — `Must · Post-MVP A (AWS Digi: Post-MVP B) · BO-1, BO-2 · [D:WIDB-T7] [D:WIDB-T8] [D:DIGI-D6]`
For a fetched CDP, the system shall log every period without contact: from the last successful fetch to the next one. When contact returns, the worker fetches every missed day, oldest first, from the web page's file lists, and records the cause of each minute without data:
- no contact, and the files have lines for those minutes: **Starlink down**. The minutes count as data; the SLA is not lowered;
- no contact, and no lines: **power cut or CDP stopped**. The SLA is lowered;
- contact, and no lines: **DCP or its connection to the CDP down**. The SLA is lowered;
- a line whose values are all missing keeps its meaning from §7.3.1: SLA up, DCP and sensors down.

A period can be split where the lines stop: lines until 05:00 and none after means Starlink went first and the electricity after it.

**AWS Digi** [D:DIGI-D6]: the server plays the CDP's part and the logger the DCP's. The same rules give its own causes:
- no contact, and the server's file has rows for those minutes: **LAN or server's web app unreachable, nothing lost**. Data availability is not lowered;
- no contact, and no rows: **power cut or server stopped**. Data availability is lowered;
- contact, and no rows: **logger or its link to the server down**. Data availability is lowered;
- a row whose values are all empty: **logger or sensors down**. Data availability is kept; the logger and the sensors are down (§7.3.1).

A refused sign-in counts as no contact: SIMOLA could not read the server's files, whatever the logger did (E24).
1. A 3-hour period without contact, whose files have lines for the first hour only, shows 1 hour "Starlink down" and 2 hours "power cut or CDP stopped", and the SLA loses 2 hours.
2. Fetching the missed days twice changes nothing.
3. AWS Digi: a 30-minute period without contact, whose file has rows for the first 10 minutes only, shows 10 minutes "LAN or server's web app unreachable, nothing lost" and 20 minutes "power cut or server stopped", and data availability loses 20 minutes.

**FR-ING-018 · Fetch AWS Digi's history files** — `Must · Post-MVP B · BO-1, BO-2 · [D:DIGI-D4] [D:DIGI-D5] [D:DIGI-D9] [D:DIGI-P4] [D:DIGI-P5]`
The worker shall sign in to the AWS Digi server's web app over the station LAN, download the day's history file, keep a copy and read the copy:
- every minute, only the rows added since the last download: today's file is asked for from where the kept copy ends (HTTP Range), about 290 bytes a minute. The whole file is downloaded at the day's first download, after a period without contact, when the server sends the whole file or answers that the range doesn't fit, and once for yesterday early each day to check the copy;
- only three calls are allowed: sign in (`POST /api/login`), refresh the token (`POST /api/refresh_token`) and one day's file (`GET /api/historical/<date>.csv`). The client refuses any other path or method. SIMOLA never changes anything on the server or the logger;
- each request has a 30 s limit, requests to the server never overlap, and a slow answer never delays another system;
- an answer counts only if it is a history file: its header starts with `ts,`. Anything else, a sign-in page or an error page for example, is a failed fetch;
- the latest copy of each day is kept as for WIDB (FR-ING-016): a reprocess reads it without downloading again, and a file shorter than the kept copy is kept beside it with a warning;
- the server's address, the username and the password are settings of each environment, entered in Coolify by the Product Owner, the password as a secret (H-6). They are never logged, shown or kept in the repository, and the tokens are kept in memory only. SIMOLA uses the existing account; the Product Owner can't create a read-only one;
- no Tailscale and no new network: the worker reaches the server through the host's LAN route, the way the host reaches the CDPs;
- staging fetches too, with its own settings;
- the history is fetched by a job from the coverage start (8 August 2024, §9.2.2), one file at a time with a pause between them. Days the server has no file for are listed, never invented (E23);
- on 15 April 2026 at 00:33 UTC the server began to write six more columns at the end of its rows, under that day's old header: those rows are read with the new columns' names (v2.7).
1. A request to any path or with any method outside the three calls is refused before it is sent, and a test proves it.
2. With the server unreachable, the worker keeps running and WIDN's and WIDB's ingestion is not delayed.
3. A day downloaded in parts, minute by minute, and the same day downloaded whole give the same stored minutes.
4. An answer that is not a history file stores nothing and counts as a failed fetch.
5. The password and the tokens appear in no log, API response or audit entry.

---

### 7.5 Data quality (FR-DQ)

**FR-DQ-001 · Data-quality checks** — `Must · R2, revised in v2.11 · BO-1 · [D:A3] [D:DQ-D1]`
SIMOLA checks the data in seven ways. Five are rules an Admin sets per metric field, scoped to a component type with optional per-site override:

| Rule | Detects | Parameters |
|---|---|---|
| **Range** | Physically implausible values | min, max |
| **Step** (called "spike" until v2.11) [D:DQ-D2] | An implausible change between consecutive valid minutes | maximum absolute change, optional minute window |
| **Stuck** (persistence) [D:DQ-D3] | A value unchanged for too long | minimum consecutive minutes; optional values to ignore (e.g. 0 for rainfall or night-time solar); optionally a second field of the same component that must be unchanged in the same minutes |
| **Spike** [D:DQ-D4] | A value that jumps away and comes back | maximum absolute change from one minute to the next; the minutes within which it must be back (default 30) |
| **Spatial** [D:DQ-D6] | A site away from the system's other sites | largest normal difference from the middle value of the sites, minimum consecutive minutes; optionally a drift limit (FR-DQ-009) |

The other two are not rules:
- **Missing** is built in [D:DQ-D5]: a missing mandatory field makes the component unavailable for that minute (FR-REG-003, §7.3).
- **Error** is evidence [D:DQ-D7]: the AWOS's own alarms are shown beside a suspect (FR-DQ-004). They raise no suspect, because the AWOS often doesn't log when an alarm ends.

How the rules work:
- **Stuck with a second field** counts a minute only when both fields are unchanged. The values to ignore are the first field's: wind speed with wind direction, ignoring 0 kt, leaves calm out. It makes one suspect for both fields.
- **A spike** starts at a change larger than the limit from one minute to the next. It ends at the first value back within the limit of the value before the jump. When no value is back within the set minutes, there is no spike.
- **Spatial** works on temperature, humidity, dew point and QNH of a system with three sites or more: today, WIDN. It applies to all of them together (no per-site override). The middle value is taken minute by minute; a minute in which fewer than three sites report the field is not compared.

Starting values are **proposed from the historical data** (10+ months) and instrument norms, then reviewed by the Product Owner. Rules stay **disabled** until approved [D:OPEN-08]. For AWS Digi, a range rule on the pressure differences (`pressure_diff_*`) is proposed for the values of about −1008 mb seen in its files; like every rule it starts disabled, and it touches no mandatory field [D:DIGI-P3].
1. Missing values never trigger a rule. A missing minute breaks a step, stuck or spatial sequence. Inside a spike it does not: on 12 July 2026 Middle's dew point went blank in the middle of a fault that began and ended with a jump, and the whole stretch is one spike.
2. Each rule type has unit tests for its boundary values.
3. The QNH jump of 2.5 to 3.4 hPa at all three sites on 28 December 2025 at 05:51 UTC, which never came back, is a step and not a spike.
4. A night of steady 1 kt wind with a changing direction raises nothing under the wind rule with two fields.

**FR-DQ-002 · Rule management** — `Must · R2 · BO-1 · [D:A3]`
Admins shall create, edit, enable and disable rules. Rules are versioned, and every change is audited with before/after values and triggers re-evaluation (FR-DQ-003). The agreed rules of a station can also be turned on together (FR-DQ-010).

**FR-DQ-003 · Detection runs** — `Must · R2 · BO-1 · [P]`
Detection shall run incrementally after each ingestion cycle on new minutes. On a rule change or a reprocess, it re-runs over the affected range (default: full history [P]). Results are merged into intervals (component, field, rule, rule version, parameter snapshot, start, end).

A spatial rule reads the field at all of the system's sites, so new or changed minutes of one site re-check the others. When a field has both a step and a spike rule, one event is one suspect: the step hits at a spike's ends and inside it belong to the spike. A step suspect raised before the value came back is replaced by the spike, unless an Admin has already decided it [D:DQ-D4] [P].
1. The same data with the same rules always produces the same detections.
2. A 10-minute spike on a field with both rules leaves one suspect in the queue, not three.

**FR-DQ-004 · Suspect review** — `Must · R2 · BO-1, BO-2 · [D:B11]`
New detections are **Suspect** and have no effect on figures. Admins review a queue (filterable by system, site, component, rule and date) with chart context. They **confirm** or **reject**, singly or in bulk, with an optional note.
- A rejected detection is not raised again for the same interval and rule version.
- An Admin can reverse a decision; this is audited.
- A suspect shows the AWOS alarms of the same sensor raised from one hour before it until its end, as reported [D:DQ-D7].
- A spatial suspect's chart shows all of the system's sites; a suspect of two fields shows both.
1. Confirming a detection updates the figures (FR-KPI-008). Rejecting one leaves them unchanged.

**FR-DQ-005 · Effect of confirmed detections** — `Must · R2 · BO-1 · [D:B11] [D:B12]`
A confirmed detection on a **mandatory** field invalidates the component for its interval. A confirmed detection on an **optional** field marks the field only, with no KPI effect [P]. DCP is never affected. Which fields a detection marks: a stuck rule with a second field marks both; a spatial rule marks the field at the site that is away from the others; every other rule marks its own field. For AWS Digi, minutes confirmed as bad are also left out of the daily values (FR-DSH-014) [D:DIGI-D11].

**FR-DQ-006 · Manual flags** — `Must · R2 · BO-1 · [D:A3] [D:B12]`
Admins shall create flags on one or more components for a UTC time range (minute precision). Each flag has a reason category (sensor fault, maintenance, calibration, environmental, other [P]) and a note.
- A flag covers the past. For a sensor that is broken and can't be repaired yet, the Admin can leave the end open [D:MARK]: the flag then keeps running, and every new minute counts as lost, until an Admin ends it. An end that is simply missing is refused, never taken as an open one.
- Flags still running stand first in the list, with since when and for how long. Ending one asks only from when the sensor is good again (now, unless the Admin sets an earlier time) and for the note. Only the days from that time on are recalculated.
- Flags may overlap; the union applies [P].
- Flags are editable and removable (soft delete) and audited.
- Flags take effect through FR-KPI-008.
- DCP cannot be flagged.
- From an alarm in the history (FR-ALM-002), an Admin can open a new flag with the alarm's sensor and time filled in as component and start. The end stays empty for the Admin to set, because the AWOS often doesn't log it [D:DQ-D7].
1. Removing a flag restores the previous figures and leaves an audit entry.
2. A flag without an end on data from yesterday also lowers today's figure and the next days'; after it is ended, the minutes from its end on count as before [D:MARK].

**FR-DQ-007 · Overlays** — `Must · R2 · BO-1, BO-2 · [P]`
Confirmed flags and detections shall be drawn as shaded intervals on sensor charts and in the minute drill-down, with their reason. Suspect detections are visible to Viewers and Admins only.

**FR-DQ-008 · Data-quality summary** — `Should · R3 · BO-1, BO-5 · [P]`
For a period, show minutes and counts of confirmed detections and flags by component and reason, plus the number of pending suspects. Included in the monthly PDF.

**FR-DQ-009 · Drift between sites** — `Must · v2.11 · BO-1, BO-2 · [D:DQ-D6]`
Where a spatial rule has a drift limit, SIMOLA shall compare each site's daily average with the others once a UTC day is complete: the average, over the day's compared minutes, of the site's difference from the middle value of the sites. When it is beyond the limit **3 days running**, SIMOLA warns that the sensor is drifting, from the first of the 3 days. The warning ends after 3 days running back within the limit, so an offset near the limit doesn't switch it on and off [P]. It applies to temperature, humidity and QNH.
- The warning gives the sensor, the offset, since when, and the sensor's last calibration. It appears in the Problems panel (FR-DSH-010) and on the Health page (FR-ADM-004).
- It is never a suspect and changes no figure: confirming one would take months out of the figures, and a slowly drifting sensor still measures; it needs calibrating.
- Minutes flagged or confirmed as bad are left out of the averages. A day with fewer than 720 compared minutes is skipped: it neither counts towards the 3 days nor interrupts them [P].
1. With a limit of 0.3 hPa, WIDN's history gives one drift: Runway 04's QNH, from 18 July to 5 October 2026 (shown from 20 July, once the third day was complete), although 22 and 23 July were just within the limit.
2. One day of large differences (Runway 04's barometer on 26 December 2025) gives no drift warning.

**FR-DQ-010 · Turning on the agreed rules together** — `Must · v2.19 · BO-1 · [D:DQ-D9]`
The rule values agreed with the Product Owner ship with SIMOLA, one list per station. On the rules page of a station with a list, an Admin shall be able to check and turn on all of its waiting rules at once, instead of saving them one by one.
- **Waiting** are the agreed rules that are missing or still proposed, and those that are on since before the agreement with another limit. A rule an Admin has saved since the agreement, on or off, is that Admin's decision: it is left alone and not offered again.
- **Count first.** A job counts the suspects the waiting rules would raise over the whole history, with the same code as a detection run (FR-DQ-003). It changes nothing.
- **The check sheet** then shows how many rules are turned on, how many suspects go to the review queue and on how many days, how many open suspects of older limits are withdrawn, and at most how many minutes would become unavailable if every suspect were confirmed. Per sensor it shows when the suspects lie, and each rule with its count.
- **Leaving out:** the Admin can leave out whole sensors; their rules stay waiting. Not single rules, because a step and a spike rule of one field are counted together.
- **Turning on** saves every chosen rule as a new version under the Admin's name, each with its own audit entry, all of them or none, and starts one detection run over the whole history. When a rule changed after the count, nothing is saved and the Admin is asked to count again.
1. After the detection run, the review queue holds as many suspects of these rules as the count said, on the same data.
2. No availability figure changes until a suspect is confirmed (FR-DQ-004).

---

### 7.6 Dashboards (FR-DSH)

**FR-DSH-001 · Overview** — `Must · R1 · BO-2, BO-3 · [P]`
The overview lists configured systems with headline status: SLA today and month-to-date, OLA month-to-date, and active problem count. It shows only configured systems, with no "coming soon" placeholders.
Since v1.2 (dashboard approved by the Product Owner on 2026-11-09), each system has a panel with its current problems, its CDPs' data flow, the last data minute, the latest METAR (Viewers and Admins only since v2.17) [D:RPT], the month so far day by day (each day opens the system dashboard on that day; on phones the strip is one link to the dashboard [D:READ]) and every site's component status. Cards under the panels cover every system: the largest outages of the last 7 days for everyone; calibration status with the laik operasi count (v2.15) [D:LAIK], active AWOS alarms and last month's report for Viewers and Admins. A new system adds a panel and its share of each card. AWS Digi's panel (v2.3) shows its two figures under the AWS names (§7.3.1), its server's data flow and contact, and its sensors' status; it has no reports or alarms [D:DIGI-D2] [D:DIGI-D10]. Its screens were approved from screenshots on 2026-12-11 (v2.5).
Since v2.23 a panel also names the sensors under a flag that is still running, with the reason, and counts them. They don't change the panel's own status: a sensor known to be broken is nothing new to look into [D:MARK].

**FR-DSH-002 · System dashboard** — `Must · R1 · BO-1, BO-2 · [D:B3]`
For the selected period, the dashboard shows SLA, per-node uptime, reachability (informational), OLA and pooled availability. Each figure can show its valid / expected / missing minutes. One period selector controls the whole page [P] (v2 had three independent pickers).
1. Displayed values equal the engine's values.
2. The period label shows the exact UTC range and the "as of" time.

**FR-DSH-003 · CDP panel** — `Must · R1 · BO-2 · [D:B2] [D:C2]`
For each CDP, show:
- current data-flow status (producing data / not producing / unknown);
- last data minute;
- current reachability;
- per-node uptime and reachability for the period;
- for a fetched CDP: the contact state, "No connection since *hh:mm*" when there is none (FR-ING-017) [D:WIDB-P1] [D:WIDB-P3].

IP addresses and share paths are shown to Viewers and Admins only. AWS Digi's server is shown here as its system's CDP, with a fetched CDP's contact state [D:DIGI-D1].

Each system's menu starts with a brief of that system, whichever system is on screen: each CDP's data-flow status, the number of components valid now out of all, the last data minute, and "No connection since *hh:mm*" for a fetched CDP without contact. A system whose status can't be read says so.

**FR-DSH-004 · Site cards** — `Must · R1 · BO-2`
For each site, show availability for the period and component status chips (vocabulary in UX-002). Each card links to its site page.
A component under a flag that is still running shows *Flagged* with the flag's reason (and since when on its site page), instead of *Valid* or *Field missing*, and doesn't count as valid. *Not in service*, *Unknown*, *Stale* and *No data* come before it, because they are about more than that sensor. The note stays for signed-in users [D:MARK].

**FR-DSH-005 · Availability calendar** — `Must · R1 · BO-1 · [P]`
A yearly calendar heatmap shows one daily value: SLA, per-node uptime (choose CDP) or OLA. Hover shows minutes; clicking opens that day's outage breakdown (FR-KPI-009). Days without coverage look distinct.
1. CDP1 and CDP2 calendars differ wherever their source files differ.

**FR-DSH-006 · Availability history chart** — `Must · R1 · BO-1 · [V] D-10`
SLA and OLA for day, week, month, quarter or year buckets over a selected range.
1. The chosen bucket is respected (fixes D-10).
2. Each monthly bar equals that month's engine figure.

**FR-DSH-007 · Site page** — `Must · R1 · BO-2`
The site page has:
- a header (site name, last data minute, components online x/y);
- a DCP section;
- per-component availability for the selected period, with missing minutes;
- sensor cards (FR-DSH-008);
- active alarms for the site (FR-ALM-003, R3; Viewer and Admin only);
- calibration status and laik operasi (R2; Viewer and Admin only since v2.15; the public sees calibrated or not, v2.16 [D:LAIK]).

**FR-DSH-008 · Sensor cards and charts** — `Must · R1 · BO-2 · [V]`
Each component's fields are charted for a selectable window: presets from 1 h to 31 days, and custom ranges up to 31 days [P].
- Numeric series show gaps as breaks.
- Text fields (PW, SKY, D/N, LTX) show as a state timeline and value histogram.
- The anemometer card shows a wind rose, with speed classes in the anemometer's own unit, and gust statistics where the system reports gusts (v2.38). A sensor that measures only speed, such as the evaporation pan's, has neither.
- A direction's figures are its vector mean and its most frequent 16-point sector with that sector's share of the minutes, worked out from every minute of the window, never the minimum, mean or maximum of the degrees; its trend is dots on a scale centred on the mean [D:UX-U5].
- The AWOS rain value is shown as "Rain since the full hour", and its chart says that it starts again at minute 01 [D:RA].
- Each card shows availability for its window.
- Windows over 1 day are downsampled on the server (LTTB, as in v2).
1. A 31-day chart meets NFR-PERF-002.
2. Axes and tooltips show UTC.

**FR-DSH-009 · Minute drill-down** — `Should · R2 · BO-1 · [P]`
For a component (or CDP) and a UTC day, show a minute-by-minute strip. Each minute is marked valid, mandatory field missing, no record, flagged, confirmed detection, or suspect. Hover shows the cause, with links to the flag or detection.
1. Valid minutes in the strip add up to the KPI's valid minutes for that day.

**FR-DSH-010 · Problems panel (on-screen alerts)** — `Must · R1 (data-quality and calibration items: R2) · BO-2 · [D:D1]`
An always-visible panel lists the current problems of every system by severity, each under its system's name, whichever page is open; its button in the top bar counts them all. Thresholds are Admin-configurable and defaults are [P]:

| Problem | Default condition | Severity |
|---|---|---|
| Both CDPs not producing data | > 2 min | Critical |
| One CDP not producing data | > 2 min | Major |
| CDP unreachable | ≥ 2 consecutive failed minutes | Major |
| Site / DCP no data | > 2 min | Major |
| Component mandatory field missing, unless a flag on it is still running [D:MARK] | > 5 min | Minor |
| Ingestion stale or source share unavailable | lag > 5 min | Major |
| Active AWOS alarms (Viewer/Admin) | ≥ 1: count, linking to the alarm list [D:OPEN-13] | Info / by type |
| Pending suspect detections (Viewer/Admin) | ≥ 1 | Info |
| Reports not sent over AFTN (Viewer/Admin) [D:AFTN-D4] | ≥ 1 report "not sent" (FR-RPT-005) in the last 24 h: count, linking to them | Major |
| AFTN not sending (Viewer/Admin) [D:AFTN-D4] | the last 2 or more issued reports "not sent", and nothing sent since: "nothing sent since *hh:mm*" | Critical |
| AFTN sent from another CDP (Viewer/Admin) [D:AFTN-D9] | ≥ 1 AFTN message filed by a CDP other than the default CDP in the last 24 h: count, linking to the day's messages | Major |
| No connection with a fetched CDP (WIDB, AWS Digi) [D:WIDB-T9] [D:DIGI-D7] | no successful fetch: "WIDB: no connection since *hh:mm*, possibly a power cut or an internet outage"; "AWS Digi: no connection since *hh:mm*, possibly a power cut at the server or a fault on the station LAN". From 15 min on, the system's screens say so (E18, E22) | Major after 1 h, Critical after 24 h |
| Fetched CDP not producing data while it answers (WIDB, AWS Digi) [D:WIDB-P2] [D:DIGI-D7] | > 6 min: "WIDB: no data since *hh:mm*, the AWOS answers"; "AWS Digi: no data since *hh:mm*, the server answers" | Critical |
| Fetched CDP ingestion stale (WIDB, AWS Digi) [D:WIDB-P2] [D:DIGI-D7] | lag > 8 min | Major |
| Calibration overdue, component in service (Viewer/Admin) [D:LAIK] | any: one line per system, "RWY 21 · BARO: calibration overdue since *date*", or of several "6 calibrations overdue, the earliest since *date*", linking to the site of the earliest | Minor |
| Sensor drifting (Viewer/Admin) [D:DQ-D6] | FR-DQ-009: "RWY 04 QNH drifting: *−0.42 hPa* against the other sites", since the first of the 3 days; none while a flag on the sensor is still running [D:MARK] | Minor |
| Internet over the LAN down (Viewer/Admin) [D:NET] | the last 3 checked minutes failed: "No internet over the LAN", since *hh:mm* | Critical |
| Intranet down (Viewer/Admin) [D:NET] | the last 2 checks failed, one every 5 minutes (v2.33) | Critical |
| Internet over the WLAN down (Viewer/Admin) [D:NET] | the last 5 checked minutes failed | Major |
| A device of the AWOS's network doesn't answer (Viewer/Admin) [D:AWOSNET] | 5 checked minutes in a row, for a device ticked to be shown here: "*device* doesn't answer", with the names of those cut off behind it, which are no problems of their own. For a CDP that SIMOLA still reads: "*CDP* doesn't answer *PC* on the AWOS network" | Major |
| No device of the AWOS's network answers (Viewer/Admin) [D:AWOSNET] | the same 5 minutes: one item, which names the cable of the computer that checks | Major |
| The computer that checks the AWOS's network doesn't report (Viewer/Admin) [D:AWOSNET] | 10 min; none before its first report | Minor |

For WIDB, the first of its three items replaces the CDP and ingestion items while there is no connection; the second replaces "Both CDPs not producing data", and the third "Ingestion stale", because its data comes every 2 minutes. The same holds for AWS Digi, with the same 6 and 8 minutes: one pair of limits for every fetched system [D:DIGI-D7]. While the server refuses SIMOLA's sign-in, the first item reads "AWS Digi: sign-in refused since *hh:mm*", with the same severities (E24) [D:DIGI-P7].

The network items belong to no system: they stand in the panel under *Jaringan*, and link to that page (FR-NET-004). A minute that wasn't checked raises nothing. Those of an AWOS's own network stand under their system and link to its topology (v2.43). While SIMOLA can't reach a CDP that the computer inside does or doesn't reach either, the item about that CDP says so for signed-in users, with the same severity (FR-NET-006).

Each item links to its detail. Resolved items disappear automatically. There are no push notifications [D:D1]. When a system's problems can't be read, the panel names it, keeps what was known of it, and the button doesn't say that all is normal.
1. In staging, an injected fault appears within the SM-4 target.

**FR-DSH-011 · Live refresh** — `Must · R1 · BO-2 · [P]`
Status and Problems refresh at least every 30 s. Charts whose window ends now refresh at least every 60 s. Refresh pauses while the browser tab is hidden. The page never reloads or resets the user's selections, except the wall screen, which has none (FR-DSH-015).

**FR-DSH-012 · Colour thresholds** — `Must · R2 · BO-1 · [D:B7]`
Availability colours follow Admin-configurable thresholds (defaults: ≥ 99 % good, ≥ 95 % warning, < 95 % bad). They are labelled as display thresholds, not targets. Colour is never the only indicator (UX-005).

**FR-DSH-013 · Shareable links** — `Should · R1 · BO-2 · [P]`
The view state (system, site, period, chart window) is kept in the URL, so a link reopens the same view.

**FR-DSH-014 · AWS daily values** — `Must · Post-MVP B · BO-1, BO-2 · [D:DIGI-D8] [D:DIGI-D11] [D:DIGI-D12]`
For each UTC day, SIMOLA shall work out AWS Digi's daily values (rain, maximum and minimum temperature, evaporation, sunshine duration and radiation) from the minutes it holds, and show them on AWS Digi's board, under the availability grid and on its columns, so a day sits under the same day of the grid [D:DIGI-D15] (UX-013); on phones, where the grid is one button per row (UX-006), the strips keep columns of their own and the card has buttons for the day before and after [D:READ]. Each value is a strip: rain and the other totals as bars, the temperatures as the day's range from minimum to maximum, a value not available hatched. A row of marks shows the days with a gap and the days on which a server restart made the server's own figures differ. A card reads out the day pointed at or selected; in a quarter or a year the columns are the grid's weeks or months, with the rain's total, the temperatures' extremes and the other values' mean per day. The period's own figures stand at the end of each strip. No table: exact daily figures belong in an export. It never takes the server's daily (`_86400`) columns as they are: a server restart sets them back to zero, with or without a gap in the rows (E23). The units are mm, °C, mm, hours and J/cm². A day runs from 00:01 to 00:00 the next day, as a row is labelled with the minute it ends.

How each value is worked out [D:DIGI-D12] (v2.7; the study behind it is in `docs/design/aws-digi-daily-totals.md`):
- **radiation:** the sum of the 1-minute means of solar radiation;
- **sunshine:** the minutes with 120 W/m² or more, as the server counts them;
- **rain:** the sum of the minute-to-minute rises of the server's running total. A fall is a restart and takes nothing away. A rise of more than 5 mm a minute is not rain and is left out, unless it brings the server's total back to SIMOLA's;
- **evaporation:** the fall of the pan's level from 00:00 to the next 00:00, plus the rain. A change of more than 3 mm in 5 minutes beyond the rain is the pan being filled or drained, and is left out; a result below zero shows as 0.0. It is **not available** when the pan was nearly empty (under 10 mm) or full (105 mm or more) that day, or has no level at either 00:00;
- **maximum and minimum temperature:** from the 10-minute extremes, and the 1-minute means of the day's first 9 minutes.

A minute without a row adds nothing: nothing is estimated. A day's card shows how many minutes it has, and when the rows stopped. A day on which the server restarted says when, and shows the server's own figures under the values they differ from. One note says on how many days the pan gave no evaporation; when it gave none on any day of the period, the note is written across the evaporation strip.

Minutes confirmed as bad (a detection an Admin confirmed, FR-DQ-004, or a manual flag, FR-DQ-006) are left out; suspect minutes not yet reviewed count as they are. For the maximum and minimum temperature, a left-out minute takes with it every 10-minute extreme whose window holds it. Sunshine and radiation lose only the bad minutes [D:DIGI-D14]. The day's card says how many minutes were left out [D:DIGI-D11]. Rain and evaporation come from readings that run on, so a bad minute can't be taken out of them: with one in the day, they show as not available, with the reason [D:DIGI-P9].
1. On ordinary days the rain equals the server's own at the day's close, the sunshine is within 0.2 hours of it and the radiation within 5%: checked on every such day from 8 August 2024 to 13 December 2026 (776 for the rain, 740 for the other two).
2. On 4 December 2026, the day's rain is the 52.6 mm that fell before the server's restart at 20:34 UTC.
3. With the −39.9 °C minutes of 1 November 2026 confirmed as bad, that day's minimum temperature is the lowest of the other minutes, and the day's card says how many minutes were left out.
4. On 20 September 2024, when the server restarted at 14:21 without a gap, the day shows 9.8 hours of sunshine, not the server's 0.0.
5. On 2 March 2025, with three gaps after which the server's totals came back, the day shows 9.1 hours of sunshine, not 21.2.
6. On 10 July 2025, a dry day, the evaporation is 4.4 mm, not the server's 0.0. On 10 December 2026, with the pan nearly empty, it is not available.
7. With 30 sunny minutes of the solar radiation sensor confirmed as bad, the day's sunshine falls by half an hour and the card says that 30 minutes were left out.

**FR-DSH-015 · Wall screen** — `Should · v2.44, v2.46 · BO-2 · [D:WALL]`
`/wall` shows every system on one screen that is read from across a room and that nobody operates.

1. Each system keeps a place of its own, in the registry's order: its state, its CDPs or server, each site's components (UX-002), the month's SLA and OLA with a strip of days, and the time of its last data. A UTC clock stands above, set by SIMOLA's time and not by the screen's own.
2. Only what is wrong **now** has colour. Such a problem (FR-DSH-010) fills the head of its system's place: the worst one in words, with the time it started and how long it has lasted, up to two more by name and the rest as a number. A counter at the top counts them over all systems and network lines. What is over or is paperwork stays a small line at the foot of its place and isn't counted: overdue calibrations, suspects to review, sensors drifting, reports not sent or sent from the other CDP, active AWOS alarms, an overdue backup.
3. Nothing old passes for new. A system not read for more than 2 minutes is grey and says since when, never "normal". When nothing is read, a banner says since when, everything turns grey, and the screen keeps trying by itself. Once every 12 hours the page starts afresh, only after SIMOLA has answered, so a new release reaches it too.
4. It needs no sign-in and then shows what the public may see (§5.4). Signed in, the newest METAR of each station stands at the foot, in amber with its time once it is more than 45 minutes old, with the network lines and AFTN (FR-NET-002). When the sign-in runs out, the public view comes back.
5. Everything fits one screen, lying or upright; on a phone it scrolls. On 1920 × 1080, text is 22 px or larger while all is well. With more to tell, the details get smaller before the problem does.
6. `/wall/<system>` is one system's board of the current month as a wall screen, for each system (v2.46). Its head has the month's two figures (FR-KPI) and the same clock. A band below says what is wrong now, by rule 2, or "normal" with the time of the last data. One line for SLA, OLA, each CDP, each site and each component shows its state now (UX-002), a cell per day, its figure and its minutes lost. Every line stands on one screen, lying or upright, without scrolling, and rule 3 holds here too. It needs no sign-in and has no foot.

---

### 7.7 Alarms (FR-ALM)

**FR-ALM-001 · Active alarms** — `Must · R3 · BO-2 · [D:D2]`
The whole alarm viewer (FR-ALM-001…003) is available to **Viewers and Admins only** [D:OPEN-13]. The public sees no alarm information, not even the active-alarm count (changed 2026-11-13; v1.0 showed the public the count). Besides them, only an application with a key for the components reads the alarms placed on a component (FR-INT-003), inside the server.

List alarms whose latest state is active. Columns: first-raised time, latest AWOS state (pending/acknowledged, shown as reported), type (warning/error), mapped site/component, reporting CDPs, and message text.

**FR-ALM-002 · Alarm history** — `Must · R3 · BO-2`
Filterable by date range, type, site/component, alarm name and active state. Paginated and sortable, with a per-day count chart [P]. For an alarm raised on a sensor, Admins have a "Flag sensor" action that opens a new flag (FR-DQ-006) [D:DQ-D7].
1. Filtering 2026-11-03 by type "error" includes the three `DCP*_Missing` alarms raised at 10:43 UTC.
2. A link may name the days as `from` and `to` (UTC days, both included) and the place as `scope`, as LOGTEK's do. A last day after today becomes today. Days that can't be shown (not real days, the wrong way round, only after today, more than 366) give the last 30 days, as without a link. The address follows the days and the place chosen on the page. Whoever isn't signed in signs in first and then sees the same view.

**FR-ALM-003 · Alarms in context** — `Should · R3 · BO-2 · [P]`
Site pages list active alarms for the site. Sensor charts may show alarm markers.

**FR-ALM-004 · Display only** — `Must · R3 · [D:D2]`
SIMOLA offers no acknowledge or annotate actions on alarms. A flag opened from an alarm belongs to the sensor; the alarm stays as reported.

---

### 7.8 Reports viewer (FR-RPT)

Since v2.17 the reports are for Viewers and Admins only [D:RPT]: no public page or public API answer holds a METAR, SPECI, MET REPORT, SPECIAL or TAF. Besides them, only an application with a key for the reports (FR-INT-006) reads them; the temporary access by internet address is closed since v2.40 [D:RPTSHUT].

**FR-RPT-001 · Latest reports** — `Must · R3 · BO-2 · [D:A1]`
Show the latest METAR/SPECI, METREPORT and TAF for WIDN with issue time, as copyable monospace text.

**FR-RPT-002 · Daily archive** — `Must · R3 · BO-2`
Browse a UTC day's reports by type, with previous/next day navigation and the source CDPs.

**FR-RPT-003 · Search** — `Should · R3 · BO-2 · [P]`
Text search within a type and date range (e.g. `SPECI`, `TS`).

**FR-RPT-004 · Decoding** — `Won't (now)`
No decoding of reports into structured fields.

**FR-RPT-005 · AFTN status per report** — `Must · R3.12 · BO-2 · [D:AFTN-D1] [D:AFTN-D2] [D:AFTN-D3] [D:AFTN-D5] [D:AFTN-D9] [D:AFTN-D10]`
For Viewers and Admins, every report in Latest, the daily archive and search shows whether the AWOS sent it over AFTN. This covers METAR, SPECI, MET REPORT, SPECIAL and TAF, AUTO reports included:
- **sent**: either CDP filed a message with the same text between 5 min before and 30 min after the report was issued. Spaces, the AWOS's notes and the TAF bulletin heading are ignored. The filing time, the CDP and the channel ID are shown, and "wrong heading" when the message went out under the heading of another kind of report (see FR-RPT-006).
- **waiting**: no such message yet, and the report is less than 10 min old.
- **not sent**: no such message 10 min after it was issued. AUTO reports are marked AUTO.
- **unknown**: no CDP shows it sent, and the default CDP's AFTN log for that time could not be read.
- **not checked**: only a CDP other than the default CDP (CDP1) logged the report. AFTN goes out from the default CDP only [D:AFTN-D9], so these reports are not counted anywhere.

The archive shows "*x* of *y* sent" for the day (reports not checked left out) and can be filtered to "not sent". The status is worked out when it is shown, so a reprocess or a late file changes it without editing any report. An application with a key for the reports gets it too (FR-INT-006). SIMOLA cannot see whether the message switch or the recipients received a message. Only for systems that send AFTN: WIDB's reports show no AFTN status [D:WIDB-T2] [D:WIDB-T3].
1. On 3 November 2026 no report shows "sent".
2. With CDP1's share unavailable, a report from that time shows "unknown" unless CDP2 shows it sent; with CDP2's share unavailable, statuses are unchanged.
3. A report only CDP2 logged shows "not checked".

**FR-RPT-006 · AFTN messages of a day** — `Should · R3.12 · BO-2 · [D:AFTN-D5] [D:AFTN-D10]`
Viewers and Admins can list a UTC day's AFTN messages per CDP, as logged: channel ID, priority, addressees, filing time, originator, heading and text, with the report each one matches. Messages that match no issued report are marked. Channel numbers and addresses are shown, not judged. A heading is marked "wrong heading" when it belongs to another kind of report, by its first two letters: SA… for METAR and MET REPORT, SP… for SPECI and SPECIAL, FT… or FC… for TAF; other texts (test SYNOPs) are not judged. The list can be filtered to messages without a report and to wrong headings.
1. The list has as many messages per CDP as that day's file.
2. A routine METAR sent under `SPID32` is marked on the message and on its report's AFTN status, and still counts as sent.

---

### 7.9 Exports (FR-EXP)

**FR-EXP-001 · Monthly PDF report** — `Must · R3 · BO-1, BO-5 · [D:E3]`
For a system and a UTC calendar month, generate a PDF in Indonesian or English (chosen at generation) containing [P]:
1. Cover: station, system, month, "generated at (UTC)", definitions version, data coverage note.
2. KPI summary: SLA, per-node uptime, reachability with probe coverage, OLA, pooled availability.
3. Site and component table: availability %, valid/expected and missing minutes.
4. Daily SLA/OLA chart.
5. Top outages: at least 10 longest intervals, with cause (FR-KPI-009).
6. Alarm summary: counts by type, most frequent alarm names.
7. Data-quality summary (FR-DQ-008).
8. Calibration status table, with each component's laik operasi and how many count [D:LAIK]; a sensor replaced since its last calibration is named as such [D:SWAP]. Components out of service on the report's last day are listed as such and not counted (v2.18).
9. AFTN, for systems that send AFTN: reports sent over AFTN, *x* of *y* (*p* %), and the longest run not sent (FR-RPT-005) [D:AFTN-D7]; messages sent from another CDP, if any [D:AFTN-D9].
10. For a fetched CDP (WIDB, and AWS Digi's server): the periods without connection with their causes (FR-ING-017), and the minutes still waiting for data, if any [D:WIDB-P1] [D:DIGI-D6].

For AWS Digi (v2.3) the figures carry the AWS names (§7.3.1), and there is no alarm summary and no AFTN [D:DIGI-D2].

Acceptance:
- Every figure equals the dashboard for the same month.
- Generation takes ≤ 60 s (SM-7).
- File name: `SIMOLA_<system>_<YYYY-MM>_<lang>.pdf`.
- Available to Viewers and Admins only.

**FR-EXP-002 · CSV exports** — `Must · R3 · BO-5 · [D:E3]`
Exports:
- (a) daily availability per CDP, site and component for a period;
- (b) merged 1-minute data for a site and period (up to 31 days per file [P]);
- (c) alarm history;
- (d) flags and detections. A flag still running has an empty end, and its minutes count up to when the file was made [D:MARK].

Format: UTF-8, comma-separated, header row, ISO-8601 UTC timestamps, units in column headers, `.` as decimal separator.
1. Re-importing export (a) and recomputing gives the same monthly figures as the PDF.

**FR-EXP-003 · Export access and logging** — `Must · R3 · BO-4 · [D:C3] [P]`
Exports are available to Viewers and Admins only. Each export is recorded in the audit log.

---

### 7.10 Access (FR-AUTH)

**FR-AUTH-001 · Local accounts** — `Must · R2 · BO-4 · [D:C4]`
An account has a username, display name, optional email, role (Viewer or Admin) and active flag. Only Admins create accounts; there is no self-registration. The first Admin is created with a one-time command-line bootstrap.

**FR-AUTH-002 · Sessions** — `Must · R2 · BO-4 · [P]`
Login uses a password and server-side sessions stored in the database. The cookie is HttpOnly, Secure and SameSite=Lax. Idle timeout is 8 h and absolute lifetime 7 days [P]. Logout invalidates the session. State-changing requests require CSRF protection.
1. A copied session cookie stops working after logout.

**FR-AUTH-003 · Password handling** — `Must · R2 · BO-4 · [P]`
- Passwords are hashed with Argon2id.
- Minimum length is 12 characters [P], and common passwords are rejected.
- An Admin reset sets a temporary password that must be changed at next login.
- Users can change their own password.

**FR-AUTH-004 · Brute-force protection** — `Must · R2 · BO-4 · [P]`
After 5 failed logins for an account within 15 minutes, the account is locked for 15 minutes [P]. There is also a per-IP rate limit. Error messages do not reveal whether the username exists.

**FR-AUTH-005 · Server-side authorization** — `Must · R2 · BO-4 · [D:C3]`
Every endpoint enforces §5.4 on the server. The UI hides actions the user cannot perform, but security never relies on that.
1. An automated test calls every endpoint as Public, Viewer and Admin and checks each response against §5.4.

**FR-AUTH-006 · Public response shaping** — `Must · R1 · BO-4 · [D:C2]`
Anonymous API responses shall never contain IP addresses, hostnames, share paths, health internals, alarm message text or serial/part numbers. Filtering happens on the server.
1. A security test scans all anonymous responses for IPv4 patterns and path fragments and finds none.

**FR-AUTH-007 · Account management** — `Must · R2 · BO-4`
Admins can list, create, change roles, deactivate (accounts are never deleted, to keep the audit trail) and reset passwords. The last active Admin cannot be deactivated.

---

### 7.11 Administration (FR-ADM)

**FR-ADM-001 · Admin area** — `Must · R2 · BO-4, BO-5`
An Admin-only area with sections for:
- Data quality (review queue, rules, flags)
- Registry and metadata
- Calibration
- Settings
- Jobs
- Users
- Keys of other applications (FR-INT-001, v2.18)
- Audit log
- System health

Most sections belong to one monitored system: the review queue, flags, validity rules, jobs, registry and metadata, calibration, alarm mapping and mandatory fields. They work on the system chosen at the top of the Admin menu, and each of their pages names that system. Settings, users, application keys, the audit log and system health are for all of SIMOLA, and their pages say so. Systems not yet in SIMOLA are listed in the chooser as coming soon. *(Screens approved 2026-11-20, v1.6.)*

The browser remembers the chosen system, so opening or reloading an Admin page keeps it; AWOS CAT. III is the choice until another one is made. A link into the Admin area from a system's own pages or from the Problems list opens with that system chosen, whatever was chosen before. *(v2.20)*

**FR-ADM-002 · Jobs** — `Must · R2 · BO-5 · [V] D-15`
Admins can start reprocess (FR-ING-010) and recompute jobs. The job list shows status, progress, duration and who started it, with a log view and a cancel action. Jobs are persisted and survive API restarts. Saving a rule starts a detection run (FR-DQ-003), and the rules page starts a count of the agreed rules (FR-DQ-010); both are in the list.

**FR-ADM-003 · Settings** — `Must · R2 · BO-5 · [P]`
Admin-editable, validated and audited settings:
- colour thresholds;
- freshness grace `G`;
- Problems-panel thresholds;
- calibration "due soon" window;
- alarm mapping table.

**FR-ADM-004 · System health page** — `Must · R1 · BO-2, BO-4 · [P]`
For Viewers and Admins, show:
- API, database and worker status;
- per-source ingestion lag and share availability;
- for a system with drift limits, each sensor's daily offset from the other sites, with the limit and the calibrations (FR-DQ-009);
- last backup result and age;
- database disk usage;
- running version (git commit).

Until accounts exist (R2), the page is protected by a path-based Cloudflare Access policy, including after the R1 cutover (§12.4).

---

### 7.12 Audit (FR-AUD)

**FR-AUD-001 · Audit log** — `Must · R2 · BO-1, BO-4 · [D:B9]`
An append-only record of:
- login successes and failures;
- user management;
- changes to settings, rules and mandatory fields (with before/after);
- flag creation, edits and removal;
- detection confirmations, rejections and reversals;
- registry, metadata and calibration edits;
- jobs started or cancelled;
- exports.

Each entry records: UTC time, actor, action, entity type and ID, before/after (JSON) and source IP [P]. No UI or API can modify or delete entries.

**FR-AUD-002 · Audit viewer** — `Must · R2 · BO-4`
Admins filter by date, actor, action and entity, and can export the result to CSV.

**FR-AUD-003 · Figure change trace** — `Should · R2 · BO-1 · [P]`
For a component and period, list the audit events that changed its figures.

---

### 7.13 Localization (FR-L10N)

**FR-L10N-001 · Bilingual interface** — `Must · R1 onward · BO-5 · [D:C5]`
All interface text exists in Indonesian and English, with Indonesian as default. Each release ships complete Indonesian and English text for the screens it delivers [P], so the public UI is bilingual from the R1 cutover. The language toggle is remembered per browser, and per account for logged-in users [P]. Technical codes stay untranslated (METAR, RVR, QNH, CDP, DCP, component codes). System, site, sensor and parameter names stay in English in both languages ("Runway 04", "Present Weather Sensor", "Density altitude"), and so do aviation weather terms (gust, ceiling, wind rose, cloud amounts, the METAR weather words): word-for-word translations confused the technicians (Product Owner, 2026-11-13). One exception: the category of an AWOS reads "AWOS Kat. III" and "AWOS Kat. I" in Indonesian, "AWOS CAT.III" and "AWOS CAT.I" in English (Product Owner, 2027-01-02, v2.46).
1. A build-time check finds no hard-coded UI strings, and both language catalogues are complete.

**FR-L10N-002 · Date, time and number formats** — `Must · R1 · BO-1 · [V] [P]`
Times are always UTC in 24-hour format with an explicit "UTC" label. The UI uses the selected language's decimal separator [P]. CSV files always use `.` (FR-EXP-002).

### 7.14 Other applications (FR-INT)

**FR-INT-001 · Keys of other applications** — `Must · v2.18 · BO-4 · [D:KEY]`
Another application reads SIMOLA with a key of its own, never with a person's account. An Admin makes keys, sees them and turns them off on *Kunci aplikasi* (Admin, for all of SIMOLA).
1. A key has a name (the application) and reads one thing, chosen when it is made and never changed: **component data** (calibrations and metadata, FR-INT-002; since v2.21 also lost minutes and alarms, FR-INT-003, since v2.24 the figures of a shift, FR-INT-004, and since v2.28 the station's networks, FR-INT-005), only inside the server; **the reports** of each system (METAR, MET REPORT and TAF) and whether AFTN sends them (FR-INT-006; until v2.39 only the latest reports), through the public address; or **checking the AWOS's network** (v2.43, FR-NET-005), through the public address.
2. The key is shown once, when it is made. SIMOLA stores only a fingerprint (SHA-256) of it, so it can't be read back, only replaced. Two keys of one application may be in use at the same time under different names, so it can change over without a gap.
3. A key only reads, with one exception: the key for checking the AWOS's network hands in those results, and reads nothing but the list of devices to check with their addresses (v2.43). A key is not a session: it opens no other route, no page and no change, and a person's session does not open a key's own route.
4. Turning a key off works from the next request and can't be undone. Its record stays in the list.
5. The list shows for each key: what it reads, who made it and when, when it was last used (to the minute), and who turned it off and when. The page also says while some address may still read the latest reports without a key (§11.7).
6. Making a key and turning it off are in the audit log, without the key itself.
7. A request with a SIMOLA key is judged by that key alone: a wrong or turned-off one gets 401, one for something else 403, also from an address that is let in.

**FR-INT-002 · Components on a day, for another application** — `Must · v2.18 · BO-2 · [D:LAIK] [D:KEY]`
`GET /api/integration/v1/laik?on=<UTC day>` answers for one day up to today, for every system SIMOLA monitors, from its records as they are now.
1. Per system: its code, name, how many components count as laik operasi and of how many (FR-REG-005). Systems are never added together.
2. Per component: site, type, name, whether it was in service that day and its in-service period, the latest calibration's date and due date (of the sensor installed that day, so nothing after a replacement until the new one's is entered, v2.26), what the certificate says (laik, tidak laik, in process, or nothing), whether it counts as laik operasi, sensor type, installation date, and the parts installed at the end of that day with maker, model, part number, serial number, firmware and installation date.
   Per system also its supporting equipment (v2.31) [D:EQUIP]: its id, which never changes and is never used again (v2.32), code, name, place, the CDP when SIMOLA reads from it, whether it was in service that day and its period, and its parts in the same way. It is in no count. An application may link to an item's page (FR-REG-009).
3. Left out: notes, certificate numbers, removal reasons, who performed a calibration, and who entered anything.
4. A day after today is refused.

**FR-INT-003 · Lost minutes and alarms of each component, for another application** — `Must · v2.21 · BO-2 · [D:EVT] [D:KEY]`
`GET /api/integration/v1/events?from=<UTC day>&to=<UTC day>` answers for at most 31 days up to today, both included, for every system SIMOLA monitors, from its records as they are now. Same key and same way in as FR-INT-002.
1. Per system: its code, name, the first day of its history, up to which minute it is counted, and whether it logs alarms at all (AWS Digi doesn't, so an empty list says nothing there). Systems are never added together or compared.
2. **Lost minutes** per component and day: the minutes expected, and the lost ones in two parts that add up to expected minus valid (FR-KPI-006). *Shared*: for a sensor, the minutes its DCP or logger lost too; for a DCP or logger, the minutes the whole system had no data. *Own*: the rest. Lost means no valid data, so minutes confirmed as bad count too. Days without a lost minute and components out of service are left out.
3. **Alarms**: every raise in those days of an alarm placed on a component (FR-ING-008), with name, text, error or warning, and the time it was raised. Alarms of the station, of a whole site and not yet assigned ones are left out. Moving an alarm name in the alarm mapping moves its whole history.
4. How an alarm ended: *ended* with the time, when the AWOS logged its end before raising it again; *active* while its latest change is at most 24 hours old, as in FR-ALM-001; otherwise *no end logged*.
5. An alarm text that holds a network address is left out; the alarm itself is not.
6. Past days can change: a confirmed suspect, a late file, a recount or a new mapping. The application asks for older days again (LOGTEK: every night).
7. The application shows this to its signed-in users only, never in print or in public [D:OPEN-13].
8. A day after today, a first day after the last, and more than 31 days are refused.

**FR-INT-004 · Figures of a shift, for another application** — `Must · v2.24 · BO-2 · [D:SHIFT] [D:KEY]`
`GET /api/integration/v1/figures?from=<UTC time>&to=<UTC time>` answers for a period of at most 48 hours, `from` included and `to` not, for every system SIMOLA monitors, from its records as they are now. Same key and same way in as FR-INT-002. `to` may lie ahead: a running shift is counted as far as SIMOLA counts (FR-KPI-003).
1. Per system: its code, name, up to which minute it is counted (nothing when no minute of the period is counted yet), the minutes that wait for data while there is no contact (FR-ING-017), and whether it logs alarms at all. Systems are never added together or compared.
2. Per component and per CDP: the valid and expected minutes, as the dashboard shows them for the same period (FR-KPI-005, FR-KPI-006), and for a component whether it was in service in any part of the period.
3. **Gaps** of a component or CDP that lost minutes: from, to, minutes and the cause, as in the outage breakdown (FR-KPI-009); the ten longest, longest first. Periods without contact whose data arrived later lose no minute and are left out. A gap under a flag also carries the flag's reason, never its note or who made it (FR-DQ-006).
4. **Suspects**: how many suspects of a component still wait for review and touch the period (FR-DQ-004). A number only.
5. **Alarms**: every raise in the period of an alarm placed on a component, as in FR-INT-003.
6. **AFTN**, for a system that uses it: how many reports were issued in the period, and how many of those were sent, wait, were not sent or are unknown (FR-RPT-005). Reports only another CDP logged aren't checked, so they are counted apart.
7. Nothing about calibrations is in the answer.
8. The figures of a period can change later: a late file, a flag, a reviewed suspect.
9. The application shows this to its signed-in users only, never in print or in public [D:OPEN-13].
10. A period that begins in the future, one of which the end isn't after the beginning, and more than 48 hours are refused.

**FR-INT-005 · The station's networks over a period, for another application** — `Must · v2.28 · BO-2 · [D:NETAPP] [D:NET] [D:KEY]`
`GET /api/integration/v1/network?from=<UTC time>&to=<UTC time>` answers for a period of at most 48 hours, `from` included and `to` not, from SIMOLA's records as they are now. Same key and same way in as FR-INT-002. `to` may lie ahead: a running period is answered as far as the lines are checked, and the answer says up to which minute that is (nothing when no minute of it is checked yet).
1. **Lines**: the internet over the LAN and over the WLAN, and the intranet where its server is checked. Per line: the minutes checked and the minutes up (FR-NET-001). A check of the intranet stands for its 5 minutes (v2.33). A minute that wasn't checked is in neither, so the application can tell "no problem" from "not known".
2. **Interruptions** per line: from, to, minutes and the cause, cut to the period; those that are a problem first, then the longest, at most 200. A minute that wasn't checked cuts one in two entries.
3. **A problem** is what the Problems panel calls one (FR-DSH-010): 3 checked minutes down with none up in between, for the WLAN 5, for the intranet 2 checks. It is judged whole, also the part before or after the period, so the edge of a shift never hides one.
4. **Speed**, for the internet lines: how many tests ran and failed, and the middle value down and up of those that worked (FR-NET-002).
5. **Detours**, for the internet lines: how many minutes the line left over the other line or an address not seen before (FR-NET-003). The internet works then, so it is no problem. Nothing when it can't be told.
6. **AFTN**: the counts of FR-INT-004 item 6, and every stop, two or more reports in a row not sent (FR-NET-004), that has a report issued in the period: when its first report was issued, when the next one was sent (nothing while none was), and how many reports it had, also those outside the period. A single report not sent is in the counts only.
7. No address, fingerprint or provider's name is in the answer.
8. The application shows this to its signed-in users only, never in public. It may print the speeds of item 4, and nothing else of this answer [D:NETAPP].
9. A period that begins in the future, one of which the end isn't after the beginning, and more than 48 hours are refused.

**FR-INT-006 · The reports and the AFTN connection, for another application** — `Must · v2.39 · BO-2 · [D:RPTAPP] [D:RPT] [D:KEY] [D:AFTN-D5]`
With a key for the reports (FR-INT-001), through the public address, the same answers a signed-in user gets:
1. **The latest reports**, `GET /api/v1/systems/<system>/reports/latest`: the newest six of each type (FR-RPT-001).
2. **A day's reports**, `GET /api/v1/systems/<system>/reports?day=<UTC day>&type=<metar, metreport or taf>` (FR-RPT-002).
3. **The search**, `GET /api/v1/systems/<system>/reports/search?from=<UTC day>&to=<UTC day>&type=<type>&q=<text>`, over at most 31 days and at most 200 reports an answer (FR-RPT-003).
4. Each report of a system that uses AFTN has its AFTN status, and a day its counts (FR-RPT-005).
5. **The AFTN connection**, `GET /api/v1/systems/<system>/aftn/status`: **sending**, **stopped** (two or more reports in a row not sent and nothing sent since, with the time of the first of them) or **unknown** (no message for two hours and no such run, for example while CDP1's log can't be read), when the last message went out, when SIMOLA last read the log, and how many reports of the last 24 hours were sent, waiting, not sent, unknown and not checked. It says the same as the page *Jaringan* (FR-NET-004). A system without AFTN answers 404 `no_aftn`.
6. A day's AFTN messages (FR-RPT-006), the station's network lines and every other route stay closed to this key.

### 7.15 Network (FR-NET)

The station has two ways to the internet, the WLAN (Indibiz) and the LAN (Astinet, which also carries the BMKG intranet), and AFTN. SIMOLA's server is connected to both lines. Design and findings: `docs/design/network.md`.

**FR-NET-001 · The regular check** — `Must · v2.27 · BO-2 · [D:NET]`
Once a minute SIMOLA checks the internet over each line, and every 5 minutes the intranet (v2.33), and keeps every result forever:
1. **Internet, over the LAN and over the WLAN separately.** A connection to three well-known internet servers. The line is up when at least one answers. When none answers, the check is repeated within the same minute before the minute counts as down.
2. **The cause of a minute down:** *link* (the cable or the Wi-Fi isn't connected), *router* (it is, but the station's router doesn't answer), or *provider* (the router answers, the internet doesn't).
3. **The response time**, the middle one of the servers that answered, and whether looking up a name works. A failed name lookup is shown but never makes a line down.
4. **Intranet, over the LAN, every 5 minutes:** the one BMKG server the Product Owner named on 2026-12-30, on production only. It is up when it answers, a refused connection included, because only a working server refuses. Between two checks the last result stands. Where no server is set up, as on staging, the page says so.
5. A minute without a check, because the server or SIMOLA was off, is *not measured*. It never counts as down and is left out of the share of time up.
6. A check only opens a connection and closes it. It signs in nowhere. Addresses in the ranges that are off limits for this server are never contacted, except the single address the Product Owner allowed by name (v2.33): `SIMOLA_NET_ALLOWED` takes single addresses only, never a range or a name, and lets only the intranet check reach them, on the port of that check.

**FR-NET-002 · Speed test** — `Must · v2.27 · BO-2 · [D:NET]`
Every 30 minutes SIMOLA measures the download and upload speed of the LAN and of the WLAN, one after the other, with Cloudflare's speed test: at minutes 10 and 40 over the LAN, and at 11 and 41 over the WLAN, after that minute's check. Each direction takes at most 10 seconds, and at most 25 MB down and 10 MB up, so at most about 1.7 GB a day per line. No speed test on the intranet. A test that fails is kept as failed. A setting turns the tests off; staging runs without them, so the lines aren't tested twice.

**FR-NET-003 · The line the LAN uses** — `Should · v2.27 · BO-2 · [D:NET]`
The LAN is meant to leave through Astinet. With each check SIMOLA compares the public address each line leaves from with the ones before, so the page can say when the LAN left through the WLAN's line or through an address not seen before, and for how long. The internet still counts as up. Addresses are never shown, logged or stored: only a fingerprint made with a secret of that environment is.

**FR-NET-004 · The page *Jaringan*** — `Must · v2.27 · BO-2 · [D:NET]`
For Viewers and Admins only. Periods: the last 24 hours, 7 days and 30 days.
1. *Now*: a map from the server through each router to the internet, the intranet and AFTN, that shows where a break is, and since when.
2. Per line: its state, the share of the measured time it was up, a strip of its minutes (30 days: one cell per day), the response time beside what is usual in the last 7 days, and the speed tests (7 days: the middle value of 4 hours; 30 days: of a day).
3. AFTN, from the AWOS's files only (FR-RPT-005): *messages are going out*, with the time of the last one, or *not going out* by the rule of FR-DSH-010, and how many of the period's reports were sent. An open AWOS alarm about AFTN is named beside it and never decides.
4. The interruptions of the period, newest first, each with its length and cause, together with the times SIMOLA didn't measure and the times the LAN used another line.
5. These figures are no part of SLA or OLA. No internet or network address is on the page or in its answer.

**FR-NET-005 · The AWOS's own network, checked from inside** — `Must · v2.43 · BO-2 · [D:AWOSNET]`
SIMOLA reads the files of the CDPs and sees nothing else of the network they stand in. A computer inside that network, on which the Product Owner may install software, checks the other devices. Design and findings: `docs/design/awos-network.md`; installation: `docs/runbooks/awos-network.md`.
1. **What is checked** is what an Admin ticks in the system's topology, at its address there, at most 60 devices. One computer in the drawing is marked as the one that checks. For each device the Admin also chooses whether it is a problem when it doesn't answer; for a client PC, which may be switched off, it isn't.
2. **How:** once a minute one ping per device; without an answer two more within the same minute; then whether the device is there at all, because some ignore pings. No sign-in, no file and no other port, on the CDPs as well. Nothing is installed or opened on any of them.
3. **The program** is one readable script run by Windows's own task scheduler under an account with few rights. It only calls out, encrypted, to SIMOLA's public address; nothing can connect to it. SIMOLA's answer holds the list of devices and the time, and the program takes no commands and doesn't update itself. It pings addresses inside the one network chosen at its installation only, whatever the list says. One command removes it with everything it kept.
4. **SIMOLA gives out** private addresses only, and none from the ranges that are off limits.
5. **Times follow SIMOLA's clock**: the program says how long ago each round was, so a wrong clock there does no harm. Without a connection it goes on checking, keeps the last 7 days and sends them later. Only devices on the list and minutes of the last 7 days are taken, and a stored minute is never changed.
6. A minute without a result is *not measured*. It never counts as a device being down. Every minute is kept.
7. These results are in no SLA, OLA, count or report, and in no other application's answer.
8. **A device in another network that is on SIMOLA's own Tailscale**, such as AWOS CAT.I's client PC, shows as *online* or *offline* instead, read once a minute from the list SIMOLA's Tailscale keeps by itself. Nothing is asked of the device. It says that the device is on and connected, not that its programs work, and it is never a problem. The computer that checks doesn't check Tambelan's or AWS Digi's servers: SIMOLA does that itself, and the networks stay apart.

**FR-NET-006 · Which device is the fault** — `Must · v2.43 · BO-2 · [D:AWOSNET]`
1. The way from the computer that checks to each device follows the drawing's LAN cables and wireless LAN lines; serial cables, data radios and power cables don't carry this network. Of several silent devices on one way, the first is the fault; those behind it are *cut off with it*. When a device has more than one way, it is cut off only when no way is left.
2. When nothing answers, the connection of the computer itself is named, and no single device.
3. The cause is worked out when a result arrives, by the drawing of that moment, and kept.
4. **A CDP is seen from two sides:** SIMOLA over the station LAN, and the computer over the AWOS's network. Only the computer reaches it: the CDP is on and the way to SIMOLA is broken. Neither does: it is off or its connection is broken. Only SIMOLA does: the fault is on the side of the AWOS's network. An answer shows that the CDP is on, not that the AWOS program works.

**FR-NET-007 · Where it is shown** — `Must · v2.43 · BO-2 · [D:AWOSNET]`
For Viewers and Admins only; the public's topology stays as it is.
1. In the system's topology, a dot on each checked device, with its figures of the last 24 hours in its details. The line that leads to a fault is red, and what was only cut off with it is a fainter red. When nothing answers, the computer's own line is red. A CDP's dot keeps showing what SIMOLA itself sees, so a red cable at a green CDP means that only the side of the AWOS's network is out.
2. Under that drawing a section *Jaringan AWOS*, for the last 24 hours, 7 days or 30 days: what is wrong now in one sentence, each device in the order of the drawing with its strip of minutes, the share of the measured time it answered, its response time beside what is usual, and the CDPs from two sides. No address is in it or in its answer. It isn't shown while the drawing is being arranged, and the page *Jaringan* has nothing of it: that page is about the station's own lines (Product Owner, 2027-01-02).
3. In the Problems panel (FR-DSH-010).

### 7.16 Pictures of the systems' own pages (FR-PIC)

What a system shows on its own web page, as a real picture taken by a browser and not drawn by SIMOLA. Design and findings: `docs/design/screen-pictures.md`.

**FR-PIC-001 · Taking a picture** — `Must · v2.29 · BO-2 · [D:PIC]`
1. **The pages**, all without a sign-in: the AWOS's live web page (WIDN), the AWOS's plain-text page (Tambelan, whose live page leaves out temperature, dew point and QNH), and the TV display `tv1` (AWS Digi). They show less than the systems' full screens.
2. **When:** every 5 minutes for each system. Staging takes one an hour, so the pages aren't asked twice as often.
3. **Which CDP:** CDP1. If it doesn't answer, or its page isn't up to date, CDP2.
4. **Up to date** means that the time the page itself shows is at most 5 minutes from SIMOLA's.
5. **Reading only.** A page gets only the files listed for it, read with GET, and AWS Digi's public live values. Everything else it asks for is refused: sign-in pages, settings, other addresses, sending anything. SIMOLA uses no account here; AWS Digi's account keeps its three calls [D:DIGI-D4]. Nothing is installed on the systems.
6. The browser runs in a container without any network. The worker reads the page's files for it, over the connections it already has, and passes them on.

**FR-PIC-002 · What is kept** — `Must · v2.29 · BO-2 · [D:PIC]`
1. **The newest picture** of each system. It replaces the one before; there is never more than one.
2. **One picture a day, of 00:00 UTC, forever.** It is the first good picture from 00:00 to 01:00 UTC whose page shows the new day, tried once a minute, and it keeps its own time. A day without one stays without: no older or later picture takes its place.
3. When a page doesn't answer, the newest picture stays with its own time. A picture of a page that isn't up to date is shown with that mark and never saved for the day.
4. Pictures are kept exactly as the page showed them. Nothing is written over them.

**FR-PIC-003 · On the System page** — `Must · v2.29 · BO-2 · [D:PIC] [D:RPT]`
For Viewers and Admins only; not on the wall display.
1. A card at the top of the right-hand column, on a phone below the grid, with the newest picture, when it was taken, from which page and CDP, and how often it is renewed.
2. *No answer, last picture*, *the page's time isn't the current time* or *the picture hasn't been renewed* stand above a dimmed picture when that is so.
3. A sensor that is marked as broken with no end in sight [D:MARK] is named on the card, under the small picture: what the page shows of it can't be used. The large view doesn't repeat it (v2.30).
4. The picture opens large, with a box for each day of the chosen month (of the last month in a longer period). A dashed box is a day without a picture. Each picture can be downloaded.

---

## 8. User Workflows and Use Cases

### 8.1 Primary user journeys

| ID | Journey | Actor | Steps (happy path) | Requirements |
|---|---|---|---|---|
| **J1** | Daily status check | Technician, Station head | Open Overview → CAT.III dashboard → check SLA/OLA and the Problems panel → open a site → inspect a component chart | FR-DSH-001…008, 010 |
| **J2** | Investigate a fault | Technician (Admin) | Problems item "RWY 22 ATRH mandatory field missing" → site page → ATRH chart → minute drill-down → related active alarms → (if data is wrong) create a flag, from the chart or from the alarm | FR-DSH-009/010, FR-ALM, FR-DQ-006 |
| **J3** | Review suspect detections | Admin | Admin → Data quality → review queue → open chart context, with the other sites and the sensor's alarms → confirm or reject (single or bulk) → figures update | FR-DQ-003/004, FR-KPI-008 |
| **J4** | Produce the monthly report | Viewer, Admin | Dashboard → Export → choose system, month, language → download PDF (and CSV if needed) | FR-EXP-001/002 |
| **J5** | Record a calibration | Admin | Registry → component's page → add calibration record → status becomes OK; due date set | FR-REG-005 |
| **J6** | Recover after an ingestion outage | Admin | Health page shows a gap → Jobs → reprocess the date range → monitor progress → reconciliation shows complete | FR-ING-010, FR-ADM-002 |
| **J7** | Onboard a colleague | Admin | Users → create account (Viewer/Admin) → share temporary password → colleague sets their own password at first login | FR-AUTH-001/003/007 |

### 8.2 Ingestion and measurement workflow

```mermaid
flowchart TD
  subgraph CDPs["CDP shares (read-only)"]
    F1["CDP1: oneminute/091OneMinute.<date>.dat"]
    F2["CDP2: oneminute/091OneMinute.<date>.dat"]
  end
  P["Probe CDP1/CDP2 every 15 s"] --> PF[("Reachability per CDP per minute")]
  F1 --> R1["Parse (FR-ING-002)"] --> S1[("CDP1 source records")]
  F2 --> R2["Parse (FR-ING-002)"] --> S2[("CDP2 source records")]
  S1 --> DF[("Data flow per CDP per minute")]
  S2 --> DF
  S1 --> M["Merge per minute (FR-ING-005)"]
  S2 --> M
  M --> MR[("Merged 1-minute records")]
  MR --> DQ["Validity rules (FR-DQ-003)"] --> DET[("Detections: suspect / confirmed / rejected")]
  FL[("Manual flags")] --> ENG
  DET --> ENG["Availability engine (§7.3)"]
  MR --> ENG
  DF --> ENG
  PF --> ENG
  ENG --> UI["Dashboards · Problems · Exports"]
```

Each cycle re-reads today's file, and yesterday's during the first 2 h after midnight (FR-ING-006). All writes are idempotent upserts.

### 8.3 Data-quality lifecycle

```mermaid
stateDiagram-v2
  [*] --> Suspect: rule hit (FR-DQ-003)
  Suspect --> Confirmed: Admin confirms
  Suspect --> Rejected: Admin rejects
  Confirmed --> Rejected: Admin reverses (audited)
  Rejected --> Confirmed: Admin reverses (audited)
  Confirmed --> [*]: rule version retired and Admin revokes
  note right of Suspect: No KPI effect
  note right of Confirmed: Invalidates component if field is mandatory, never DCP
```

Manual flags skip the suspect stage. They take effect when created and stop when removed; one without an end runs until an Admin ends it [D:MARK]. Every one of these actions is audited.

### 8.4 Recalculation after a change

```mermaid
sequenceDiagram
  actor A as Admin
  participant API
  participant DB as Database
  participant W as Worker (job runner)
  A->>API: Create flag (BARO, RWY 22, 2026-10-05 10:00–11:00)
  API->>DB: Insert flag + audit entry (same transaction)
  API->>DB: Enqueue recompute job (scope: RWY 22 BARO, 2026-10-05)
  API-->>A: 201 Created (figures update shortly)
  W->>DB: Claim job (FOR UPDATE SKIP LOCKED)
  W->>DB: Recompute daily rollups for the affected scope
  W->>DB: Mark job done
  Note over A,DB: Dashboards show "recalculating" for that scope until the job completes (≤ NFR-PERF-005)
```

### 8.5 Monthly report

```mermaid
sequenceDiagram
  actor U as Viewer/Admin
  participant UI
  participant API
  participant ENG as Availability engine
  U->>UI: Export → CAT.III, 2026-11, Bahasa Indonesia
  UI->>API: POST /api/v1/exports/monthly-report
  API->>ENG: Figures, outages, DQ summary, alarms, calibration for [2026-11-01, 2026-12-01)
  ENG-->>API: Data (definitions version, generated_at)
  API->>API: Render PDF
  API-->>UI: PDF file (≤ 60 s)
  API->>API: Audit "export"
```

### 8.6 Alternative flows, errors and exceptions

| # | Scenario | Required behaviour | Requirements |
|---|---|---|---|
| E1 | One CDP share unavailable | Keep ingesting the other CDP. Problems panel: "CDP1 source unavailable". Per-node uptime for that CDP is computed once its files are readable again (re-scan / reprocess) | FR-ING-001/013 |
| E2 | Both shares unavailable | Problems panel: critical "no data source". When the shares return, re-scan or reprocess fills the gap. Figures for affected minutes show as missing until filled | FR-ING-006/010 |
| E3 | Malformed or truncated line | Skip the line and count a parse warning. A truncated last line is re-read in the next cycle | FR-ING-002/006 |
| E4 | New day's file not yet created just after 00:00 | Treat as no data yet (no error) within the grace period. Keep re-scanning yesterday's file for 2 h | FR-ING-006 |
| E5 | Record timestamp more than 2 minutes in the future | Ignore it and log a warning (clock skew). It is not stored | FR-ING-002 [P] |
| E6 | Database unavailable | Worker retries with back-off. API returns HTTP 503 with an error body. UI shows a "data may be stale" banner and keeps the last values | NFR-AVL-003 |
| E7 | Recompute running while ingestion continues | Jobs for the same scope run one at a time. Affected figures show "recalculating". No partial results are shown | FR-KPI-008 |
| E8 | Rule edited while suspects are under review | Existing suspects keep their rule-version snapshot. Re-evaluation creates new suspects only for the new version | FR-DQ-002/003 |
| E9 | Flag overlaps a confirmed detection | The union applies; a minute is never counted as invalid twice | FR-DQ-006, §7.3.1 |
| E10 | Repeated failed logins | Lockout per FR-AUTH-004, with a generic message. The audit log records the attempts | FR-AUTH-004 |
| E11 | Export for a month without coverage | The PDF is still generated, stating "no data coverage" for the affected days | FR-EXP-001 |
| E12 | Alarm name with an unknown prefix | Stored as "unmapped" and listed in Admin → alarm mapping for assignment | FR-ING-008 |
| E13 | Deploy or restart during a job | The job state is persisted. An interrupted job is marked "interrupted" and the Admin can resume it (idempotent) | FR-ING-010, FR-ADM-002 |
| E14 | Admin attempts to flag DCP | Rejected with an explanation (DCP is exempt) | FR-DQ-006 |
| E15 | Last Admin attempts self-deactivation | Rejected | FR-AUTH-007 |
| E16 | No AFTN log for a day, while the report logs are there | The day's reports show "not sent", and the day's AFTN messages say "no AFTN log for this day" | FR-RPT-005, FR-RPT-006 |
| E17 | A CDP's AFTN log can't be read | The default CDP's: reports from that time show "unknown" unless the other CDP sent them. Another CDP's: statuses are unchanged. Ingestion health shows the source unavailable | FR-ING-013, FR-RPT-005 |
| E18 | No connection with a fetched CDP (WIDB) | Minutes after the last one fetched are "waiting for data". After 15 min, WIDB's screens say: "No connection since *hh:mm*: possibly a power cut or an internet outage at the airport. The missing data will be filled in when the connection returns." (Indonesian: "Tidak ada koneksi sejak *hh:mm*: kemungkinan listrik padam atau internet terputus di bandara. Data yang hilang akan diisi setelah koneksi kembali.") When contact returns, the missed days are fetched and each gap gets its cause | FR-ING-016, FR-ING-017, FR-KPI-003, FR-DSH-010 [D:WIDB-P1] |
| E19 | A fetched file is shorter than the copy kept (cut short by a power cut, say) | Both are kept, a warning is logged, and the minutes already stored stay | FR-ING-016 [D:WIDB-P6] |
| E20 | Lines dated a day other than the file's (clock reset) | Dropped and counted as parse warnings | FR-ING-002 [D:WIDB-P7] |
| E21 | AWS Digi's history file has NUL bytes (a write cut off by a power cut at the server) | The NUL bytes are removed and counted with a warning; the row after them is read | FR-ING-002 [D:DIGI-P2] |
| E22 | No connection with AWS Digi's server | As E18: minutes after the last one fetched are "waiting for data". After 15 min, AWS Digi's screens say: "No connection since *hh:mm*: possibly a power cut at the AWS Digi server or a fault on the station LAN. The missing data will be filled in when the connection returns, if the server kept it." (Indonesian: "Tidak ada koneksi sejak *hh:mm*: kemungkinan listrik padam di server AWS Digi atau gangguan LAN stasiun. Data yang hilang akan diisi setelah koneksi kembali, jika server menyimpannya.") When contact returns, the missed rows are fetched and each gap gets its cause | FR-ING-017, FR-ING-018, FR-DSH-010 [D:DIGI-D6] [D:DIGI-D7] |
| E23 | AWS Digi's server restarts during a day, or has no file for a day | After a restart the server's daily values start again from zero, with or without a gap, and may come back later; SIMOLA's don't follow them, as they're worked out from the minutes. A day without a file is listed by the history job and its minutes have no data; nothing is invented | FR-DSH-014, FR-ING-018 [D:DIGI-D8] [D:DIGI-D9] |
| E24 | AWS Digi's server refuses SIMOLA's sign-in (the password was changed, say) | No file is read, so it counts as no contact (FR-ING-017), never as "logger or its link down". Problems says "sign-in refused" [D:DIGI-P7]; the Product Owner updates the password in Coolify | FR-ING-018, FR-DSH-010 |
| E25 | The AWOS clock is wrong for a while: the times in the file jump back more than 5 minutes onto minutes already read, then forward again | The first readings stay. The lines written meanwhile are left out, logged and counted as parse warnings, and the minutes they belong to count as missing. Lines are read as dated again once the time passes the minute it jumped back from, or jumps ahead more than 5 minutes onto a minute not read yet | FR-ING-002, FR-ING-013 [D:CLK] |

---

## 9. Data Requirements

### 9.1 Core business entities

"Confirmed" means the entity follows directly from a Stage 3 decision or the verified legacy system. "Proposed" means it is my design to satisfy the requirements.

| Entity | Purpose | Key attributes | Status |
|---|---|---|---|
| System type | Kind of system (AWOS CAT.III, AWOS CAT.I, AWS, ARG) | code, name, KPI profile (SLA/OLA; AWS uses it under AWS names [D:DIGI-D2]; ARG's is decided with ARG) | Confirmed [D:A2] [D:G4] |
| System | A monitored installation (e.g. AWOS CAT.III WIDN) | code, type, station metadata, coverage start | Confirmed |
| CDP node | Processing node of an AWOS; for AWS Digi, its server [D:DIGI-D1] | code (CDP1/CDP2), preferred order, address and share (deployment config only) | Confirmed [V] |
| Site | Measurement site (runway site) | code, WIDN station code (`04`/`M`/`22`), metadata | Confirmed [V] |
| Component | Monitored unit at a site (DCP, ATRH…) | code, type, site, in-service period, metadata | Confirmed [V]; in-service period proposed |
| Metric field | A measured value of a component | code, unit, type, scale, source slice per site | Confirmed [V] |
| Mandatory-field rule | Which fields decide component validity | component type, field set, changed_by/at | Confirmed [D:B4a] |
| Supporting equipment | A server, PC, link or power supply that supports a system (v2.31) | system, code and earlier codes, name, place, CDP it is, in-service period, notes | Confirmed [D:EQUIP] |
| Component part | A physical unit of a component or of supporting equipment (probe, transmitter, blower …), v1.5 | component or equipment, name, manufacturer, model, part number, serial number, firmware, installed on, removed on and reason, replaces | Confirmed (Product Owner, 2026-11-20) |
| Calibration record | Calibration history | component, date, performer, reference, next due, validated on, result (laik / tidak laik), part (optional; it decides which sensor the calibration belongs to [D:SWAP]) | Confirmed [D:A3] [D:LAIK]; fields proposed |
| Application key | Another application's way in (v2.18) | name, what it reads, fingerprint, made by/at, last used, turned off by/at | Confirmed [D:KEY] |
| CDP source record | One parsed minute from one CDP's file, per site | time, cdp, site, field values | Proposed (needed for [D:B5]) |
| Merged minute record | The minute used for KPIs and charts | time, site, field values, source CDP, disagreement flag | Proposed |
| CDP minute fact | Data flow and reachability per CDP per minute | time, cdp, data_flow, probes_attempted, probes_ok, rtt_min, last_error | Proposed (needed for [D:B2]) |
| Validity rule | Plausibility rule definition | field, scope, type, parameters, enabled, version | Confirmed [D:A3]; shape proposed |
| Detection | Rule hit interval | component, field, rule + version + parameters, start, end, state, reviewer, note | Confirmed [D:B11]; shape proposed |
| Flag | Manual invalidation | components, start, end, reason, note, created_by, removed_at/by | Confirmed [D:A3] |
| Alarm event | Parsed AWOS alarm row | time, alarm name, type, state, active, message, site/component mapping, reporting CDPs | Confirmed [D:D2] |
| Report entry | Issued METAR/SPECI/METREPORT/TAF | type, log time, raw text, source CDPs | Confirmed [D:A1] |
| Daily availability rollup | Precomputed daily counts per scope | day, scope (system/CDP/site/component), valid, expected, computed_at | Proposed (performance) |
| Job | Reprocess, recompute, fetch, detection run or rule count (v2.19) | type, parameters, status, progress, created_by, timestamps, log, result (of a count) | Proposed |
| User / Session | Accounts and server-side sessions | username, display name, email, role, active, password hash / token hash, expiry | Confirmed [D:C3] [D:C4] |
| Audit entry | Append-only change log | time, actor, action, entity, before/after, IP | Confirmed [D:B9] |
| Setting | Admin-configurable parameters | key, value, changed_by/at | Proposed |

### 9.2 Confirmed seed data: AWOS CAT.III WIDN [V]

| Site (code / WIDN station) | Components (7) | Fields |
|---|---|---|
| RWY 04 (`RWY04` / `04`) | DCP, ATRH, BARO, ANEM, RVR (RVR+ALS), CEL, PWX | ATRH: TEMP, DEWP, RH · BARO: QNH, DA · ANEM: WS, WD, WGS, WGD · RVR: RVR, VIS, ALS, D/N, RLS · CEL: LR1, SKY · PWX: PW, RA |
| RWY 22 (`RWY22` / `22`) | DCP, ATRH, BARO, ANEM, RVR, CEL, PWX | Same as RWY 04, but RVR has RVR, VIS, RLS only |
| Middle (`RWYMID` / `M`) | DCP, ATRH, BARO, ANEM, RAIN, SOLR, LIGH | ATRH, BARO, ANEM as above · RAIN: RA · SOLR: SOL · LIGH: LTX |

CDP nodes: CDP1 (preferred [D:OPEN-07]) and CDP2. Their addresses and share paths are deployment configuration, not product data.
Alarm prefix mapping seed [I]: `DCPA` → RWY 04, `DCPB` → Middle, `DCPC` → RWY 22. **Note:** v2's `sites.file_prefixes` has DCPB/DCPC the other way round. The AWOS alarm text is taken as authoritative [I] (ASSESSMENT D-14).

#### 9.2.1 Seed data: AWOS CAT.I WIDB (Post-MVP A) [V] [D:WIDB-T1]

| Site (code / WIDB station) | Components (6) | Fields |
|---|---|---|
| Runway 21 (`RWY21` / `21`) | DCP, ATRH, BARO, ANEM, RAIN, SOLR | ATRH: TEMP, DEWP, RH · BARO: QNH, DA · ANEM: WS, WD, WGS, WGD · RAIN: RA · SOLR: SOL |

System `WIDB-CAT1`, a new system type AWOS CAT.I with the SLA/OLA profile. Its minutes go into the same tables as WIDN's, whose columns include all 11 of its fields [D:WIDB-P4]. Mandatory fields as WIDN's defaults; every component counts [D:WIDB-T4]. No visibility sensor, ceilometer or present-weather sensor [V]. One CDP, CDP1; its address is deployment configuration. Alarm prefix: `DCPA` → Runway 21 [V]. Coverage starts on 1 May 2025 [D:WIDB-T10].

#### 9.2.2 Seed data: AWS Digi (Post-MVP B) [V] [D:DIGI-D1] [D:DIGI-D3]

System `DIGI-AWS`, a new system type AWS with the SLA/OLA profile under AWS names (§7.3.1). One server, counted as the system's CDP; its address is deployment configuration. One site; its name is the station's answer to Q2 in `docs/design/aws-digi.md` (until then "AWS Digi"). Coverage starts with the first sensor reading, 8 August 2024 at 02:23 UTC [D:DIGI-D13]: the files before it are blank or missing (v2.7; until then 1 August 2024 [D:DIGI-D9]). Where the instrument is the AWOS's kind, AWS Digi uses the AWOS's component type, with its code and name (ATRH, BARO, ANEM, RAIN, SOLR); the logger and the evaporation pan's three sensors are types of its own. Mandatory fields are kept per system type, so changing AWS Digi's never touches an AWOS [D:DIGI-P8] (v2.5). The other fields are grouped by the files' column names [P]; all 61 are stored [D:DIGI-P1]. No AWOS alarms and no reports.

| Component (9) | Mandatory field | Other fields |
|---|---|---|
| Logger (`LOGGER`) | *(DCP rule, §7.3)* | `battery_voltage_avg_60`, `battery_current_avg_60`, `logger_temperature_avg_60`, `logger_voltage_avg_60`, `pv_input_voltage_avg_60`, `backup_input_voltage_avg_60` |
| Air Temperature & Humidity (`ATRH`) | `temperature_avg_60`, `humidity_avg_60` | `temperature_avg_600`, `temperature_max_600`, `temperature_min_600`, `temperature_max_86400`, `temperature_min_86400`, `dewpoint_avg_60`, `wetbulb_avg_60`, `health_temperature`, `health_humidity` |
| Barometer (`BARO`) | `pressure_avg_60` | `qnh_avg_60`, `qfe_avg_60`, `qff_avg_60`, `pressure_diff_10800`, `pressure_diff_43200`, `pressure_diff_86400`, `health_pressure` |
| Anemometer (`ANEM`), one 10 m ultrasonic instrument (v2.5) | `wind_speed_avg_60`, `wind_direction_prevailing_60` | `wind_speed_avg_600`, `wind_speed_max_60`, `wind_speed_min_60`, `wind_speed_max_600`, `wind_speed_min_600`, `wind_speed_pick_10`, `wind_direction_prevailing_600`, `wind_direction_max_60`, `wind_direction_min_60`, `wind_direction_max_600`, `wind_direction_min_600`, `wind_direction_pick_10`, `health_wind_speed`, `health_wind_direction` |
| Rain Gauge (`RAIN`) | `precipitation_accum_3600` (the files have no 1-minute rain field; the rolling 1-hour total stands in) | `precipitation_accum_10800`, `precipitation_accum_21600`, `precipitation_accum_86400`, `health_precipitation` |
| Solar Radiation Sensor (`SOLR`) | `solar_radiation_avg_60` | `solar_radiation_joule_86400`, `sunshine_duration_accum_86400` (measured or worked out from radiation: Q4 in the design note), `health_radiation` |
| Evaporation Pan Level Sensor (`EVLEVEL`) | `ev_water_level_avg_60` | `ev_water_level_00`, `evaporation_accum_86400`, `health_ev_water_level` |
| Evaporation Pan Water Thermometer (`EVTEMP`) | `ev_water_temperature_avg_60` | `ev_water_temperature_max_86400`, `ev_water_temperature_min_86400`, `health_ev_water_temperature` |
| Evaporation Pan Anemometer (`EVWIND`) | `ev_wind_speed_avg_60` | `ev_wind_speed_accum_86400`, `health_ev_wind_speed` |

The `health_*` and logger power fields were empty in every file read so far; they are stored, and are not figures while they stay empty.

### 9.3 Entity relationships [P]

```mermaid
erDiagram
  SYSTEM_TYPE ||--o{ SYSTEM : classifies
  SYSTEM ||--o{ CDP_NODE : has
  SYSTEM ||--o{ SITE : has
  SITE ||--o{ COMPONENT : has
  COMPONENT_TYPE ||--o{ COMPONENT : classifies
  COMPONENT_TYPE ||--o{ METRIC_FIELD : defines
  COMPONENT_TYPE ||--|| MANDATORY_RULE : "validity rule"
  COMPONENT ||--o{ CALIBRATION_RECORD : has
  COMPONENT |o--o{ COMPONENT_PART : "made of"
  SYSTEM ||--o{ EQUIPMENT : "supported by"
  EQUIPMENT |o--o{ COMPONENT_PART : "made of"
  COMPONENT_PART |o--o{ CALIBRATION_RECORD : "named on certificate"
  COMPONENT_PART |o--o| COMPONENT_PART : replaces
  CDP_NODE ||--o{ CDP_SOURCE_RECORD : produced
  SITE ||--o{ CDP_SOURCE_RECORD : "for site"
  SITE ||--o{ MERGED_MINUTE : "for site"
  CDP_NODE ||--o{ CDP_MINUTE_FACT : "data flow and probes"
  METRIC_FIELD ||--o{ VALIDITY_RULE : "checked by"
  VALIDITY_RULE ||--o{ DETECTION : raises
  COMPONENT ||--o{ DETECTION : "concerns"
  COMPONENT }o--o{ FLAG : "invalidated by"
  SYSTEM ||--o{ ALARM_EVENT : reports
  SITE |o--o{ ALARM_EVENT : "mapped to"
  SYSTEM ||--o{ REPORT_ENTRY : issues
  USER ||--o{ AUDIT_ENTRY : performs
  USER ||--o{ FLAG : creates
  USER ||--o{ JOB : starts
```

### 9.4 Proposed storage design [P]

| Table group | Design | Rationale |
|---|---|---|
| Registry, metadata, users, rules, flags, audit | Normal relational tables with foreign keys, `CHECK` constraints and `created_at/updated_at` | Integrity |
| `awos_cat3_source_minute` | Timescale hypertable. Primary key `(time, cdp_id, site_id)`. One typed column per field (wide, as in v2 [D:G4]) | Lets the merge be recomputed; per-CDP data flow |
| `awos_cat3_minute` | Hypertable. Primary key `(time, site_id)`. Typed columns plus `source_cdp_id` and `cdp_disagree` | Fast KPI and chart queries |
| `cdp_minute_fact` | Hypertable. Primary key `(time, cdp_id)`. Minute-aligned; `data_flow`, `probes_attempted`, `probes_ok`, `rtt_min_ms`, `last_error` | Fixes D-01–D-04. Written by two independent processes into separate columns |
| `alarm_event`, `report_entry` | Hypertables keyed by `(time, natural key)` | Idempotent re-reads |
| `availability_daily` | Regular table keyed by `(day, scope_type, scope_id)` with `valid_minutes`, `expected_minutes`, `computed_at`. Maintained by recompute jobs. The current day is computed live | Consistent, fast history. Explicit recompute fits flags and rules |
| Compression | Hypertable chunks compressed after 7 days. **No retention policy** [D:E1] | Storage ≈ a few MB per month per system |
| `aws_minute` (v2.3) | Hypertable. Primary key `(time, site_id)`. One typed column per AWS parameter, all 61, the empty ones included [D:G4] [D:DIGI-P1]. The server's data flow goes into `cdp_minute_fact` like a CDP's | Nothing has to be fetched again when a sensor or figure is added |
| `aws_daily` (v2.7) | Regular table keyed by `(system_id, day)`: a finished day's values (FR-DSH-014) as the API gives them, with the version of the rules they were worked out by. Maintained by the same recompute as `availability_daily`; today, and a day without a row, are worked out from the minutes | A year's table is half a million minutes: read once per day, not per page view (NFR-PERF-001) |
| `network_minute` (v2.27) | Hypertable. Primary key `(line, time)`: up or not, the cause, response time, name lookup and the fingerprint of the public address, per line and minute (FR-NET-001) | Every minute is kept, about 1.6 million rows a year |
| `network_speed` (v2.27) | Regular table keyed by `(line, time)`: megabits per second down and up, or why it failed (FR-NET-002) | About 35,000 rows a year |
| `awos_minute` (v2.43) | Hypertable. Primary key `(equipment_id, time)`: whether a device of an AWOS's network answered, how fast, and if not, why: itself, a device on the way to it, or nothing answered at all (FR-NET-005, FR-NET-006) | About 14,000 small rows a day, all kept |
| `picture_latest` (v2.29) | One row per system: when a picture was last tried and with what result, and the newest picture with its time, the page's time and the CDP (FR-PIC-002) | Never more than one picture per system |
| `picture_daily` (v2.29) | Regular table keyed by `(system_id, day)`: the saved picture of a UTC day, with the same facts (FR-PIC-002) | JPEG, about 110 MB a year for the three systems |
| `topology` (v2.33) | One row per system: the drawing as JSON (areas, things, lines, places on the page, addresses), its version, who saved it and when (FR-REG-010). Equipment and sites are named by their ids. Beside it, which equipment is checked every minute (v2.43, FR-NET-005) | A new name shows at once, and deleted equipment leaves the drawing |
| `equipment` (v2.31) | Regular table keyed by its id, unique by `(system_id, code)`; its earlier codes are kept beside it (v2.32). A row of `component_part` belongs to one component or to one piece of equipment, never to both (`CHECK`) | One history of parts, with the same rules and screens for both |
| Future system types | One wide table per type (e.g. `arg_minute`) registered through the registry [D:G4] | Typed and fast. The engine is driven by registry metadata |

### 9.5 Data validation requirements

| Data | Rule |
|---|---|
| Timestamps | Stored as `timestamptz` in UTC, minute-aligned for minute data. Future timestamps more than 2 min ahead are rejected (E5) |
| Numeric fields | Scaled per definition. Non-finite values are rejected. The range plausibility check lives in FR-DQ, not in ingestion, so raw facts are always kept |
| Text fields | Trimmed. A missing token becomes NULL. An empty value stays empty (healthy) |
| Flags | `start < end`. Minute-aligned. At least one component. DCP not allowed. Reason required |
| Validity rules | Parameters validated per type (e.g. min < max, stuck minutes ≥ 5, step, spike and spatial limits > 0, spike return 1–60 min; a second field from the same component; spatial only for a field three or more sites report) |
| Calibration | Date not in the future. Next due date after the calibration date. Certificate validated between the calibration date and today. A result (laik / tidak laik) needs the validation date [D:LAIK] |
| Users | Unique username (case-insensitive). Role ∈ {Viewer, Admin} |
| Settings | Typed and range-checked (e.g. grace 0–30 min, thresholds 0–100 with good ≥ warning) |

### 9.6 Data lifecycle and retention

| Data | Retention | Decision |
|---|---|---|
| 1-minute source and merged records, CDP minute facts, network minutes and speed tests | **Forever** | [D:E1] [D:NET] |
| The picture of a day | **Forever**; the newest picture only until the next one | [D:PIC] |
| Daily rollups | Forever (recomputable) | [D:E1] |
| Alarms, reports | Forever | [P] (follows [D:E1]) |
| Flags, detections, rules (all versions), calibration, metadata | Forever | [P] (needed for reproducibility) |
| Audit log | Forever | [P] |
| Sessions | Deleted 30 days after expiry | [P] |
| Job logs | 1 year | [P] |
| Application logs (container) | Rotated, about 50 MB per service | [P] |
| Backups | Kept until removed by hand; none are deleted automatically | v1.3 (NFR-BAK-001) |

### 9.7 Historical data considerations

- **The CDP files are the source of record** for observations and data flow, and they are kept indefinitely **[D:E2]**. SIMOLA's history can always be rebuilt from them (FR-ING-010/011).
- **Not reproducible from files:** network reachability, flags, detection decisions, rules, mandatory-field changes, metadata, calibration, users, audit. These depend entirely on database backups (NFR-BAK-003).
- **Live recalculation** [D:B9] means a past month's figures can change. The audit log and the "generated at" stamp on reports make every change traceable.
- **v2's history is not imported** as figures. Only v2's live probe samples are imported, as legacy reachability (FR-ING-014) [D:OPEN-04].

### 9.8 Data migration requirements

| # | Requirement | Decision |
|---|---|---|
| DM-1 | Load all CDP 1-minute files from 2025-12-24 to go-live into SIMOLA's new database (FR-ING-011) | [D:B8] [D:E2] [D:G5] |
| DM-2 | Load alarm and report files for the same range | [P] |
| DM-3 | Produce a reconciliation report per day: CDP1 minutes, CDP2 minutes, merged minutes, data-flow minutes, parse warnings | [P] |
| DM-4 | Do not modify or delete v2's database during migration or the parallel run. v2 data is read-only to SIMOLA | Constraint |
| DM-5 | Archive a final `pg_dump` of v2's database at decommissioning | [P] |
| DM-6 | At cutover, import v2 live probe rows (non-minute-aligned rows from 2026-08-14; backfill rows excluded) as legacy reachability (FR-ING-014) | [D:OPEN-04] |

---

## 10. Non-Functional Requirements

Targets marked [D:OPEN-14] were confirmed at PRD review. Other [P] targets are approved together with the PRD. Load assumptions: ≤ 20 concurrent viewers [P] on the current 4 vCPU / 7.6 GiB shared host [V].

### 10.1 Performance

| ID | Requirement | Target |
|---|---|---|
| NFR-PERF-001 | KPI summary and status API response time | p95 ≤ 1.0 s for periods up to 1 year [D:OPEN-14]; ≤ 2.0 s up to 5 years [P] |
| NFR-PERF-002 | Sensor chart API (31-day window, one component) | p95 ≤ 1.5 s; response ≤ 500 KB [P] |
| NFR-PERF-003 | First page load (desktop, broadband) | Largest contentful paint ≤ 2.5 s; initial JS ≤ 400 KB gzip [P] |
| NFR-PERF-004 | Ingestion cycle | Each cycle ≤ 60 s; freshness per SM-3 |
| NFR-PERF-005 | Recalculation after a change | Scopes ≤ 1 month reflected in ≤ 5 min; full-history recompute ≤ 30 min [P] |
| NFR-PERF-006 | Historical load | Full history (≈ 11 months, both CDPs) in ≤ 2 h [P] |
| NFR-PERF-007 | Monthly PDF generation | ≤ 60 s (SM-7) |

### 10.2 Scalability

| ID | Requirement |
|---|---|
| NFR-SCL-001 | The design supports at least 10 systems, 50 sites, 500 components and 20 years of 1-minute data on one host without architectural change [P]. Growth is added through the registry and new adapters (FR-REG-001, FR-ING-012) |
| NFR-SCL-002 | 20 concurrent dashboard viewers while meeting NFR-PERF-001 [P] |

### 10.3 Availability and reliability

| ID | Requirement |
|---|---|
| NFR-AVL-001 | SIMOLA web/API availability ≥ 99.0 % per month, excluding announced maintenance [D:OPEN-14]. A single host without high availability is accepted [D:F1] |
| NFR-AVL-002 | No permanent data loss from SIMOLA outages while the CDP files exist. Re-scan and reprocess recover all gaps |
| NFR-AVL-003 | Graceful degradation: one CDP down → continue; database down → API returns 503 and the UI shows a stale-data banner; worker down → Problems panel shows "ingestion stale" |
| NFR-AVL-004 | Services restart automatically (`restart: unless-stopped`) and become ready without manual steps |

### 10.4 Security

| ID | Requirement |
|---|---|
| NFR-SEC-001 | The database is never published on a host port. All services except the web server use an internal network only, and `netcheck` (v2.27), which must choose between the server's two lines and so runs on the server's own network: it has no open port, no Linux capability and a read-only file system, doesn't use the database, and only writes its results to a folder the worker reads. Coolify passes every container all of the application's variables; `netcheck` is given a word in place of the passwords (v2.45) and starts itself again with only its own settings before it opens a connection. `pictures` (v2.29), which runs the scripts of the systems' web pages in a browser, has no network at all, not even the internal one; it too has no capability and a read-only file system and starts itself again without the variables, and it only shares a socket file with the worker (FR-PIC-001). External access only through Cloudflare Tunnel → Traefik. Since v2.18 Traefik also passes `/api/integration/` to the API, under a name that exists only inside the server and only for callers from Docker's own networks (§11.7); the public web server answers 404 there |
| NFR-SEC-002 | No secrets in the repository; a secret scanner runs in CI. Secrets are injected through Coolify. Each container holds only the secrets it needs (v2.45); the web container, which faces the internet, holds none (v2.44). Coolify hands every container all of them, so `docker-compose.yml` puts a fixed word in place of each one a container doesn't need; a unit test checks the file, and `tools/security_check.py` every container after every deploy. A rotation runbook exists |
| NFR-SEC-003 | HTTPS at the Cloudflare edge. Security headers: HSTS, Content-Security-Policy, `X-Content-Type-Options: nosniff`, `frame-ancestors 'none'`, `Referrer-Policy: strict-origin-when-cross-origin` |
| NFR-SEC-004 | OWASP ASVS 4.0 Level 1 as the baseline [P]. Dependency vulnerability scanning in CI (pip-audit, npm audit). No unaddressed high/critical findings at release |
| NFR-SEC-005 | Containers run as non-root. Images pinned to exact versions. Read-only root filesystem where feasible |
| NFR-SEC-006 | CDP shares mounted **read-only** on the host and in containers |
| NFR-SEC-007 | Errors never expose stack traces or internal details. Error format is RFC 9457 `application/problem+json` |
| NFR-SEC-008 | Staging uses no production credentials and is protected by Cloudflare Access [D:OPEN-15] |
| NFR-SEC-009 | SIMOLA never writes to, controls or configures AWOS equipment or CDP shares |
| NFR-SEC-010 | **Public repository rules** [D:OPEN-09]: no secrets, credentials, internal IP addresses, internal hostnames, share names or account names in the repository or its history. Example config uses placeholders only. A secret scanner runs as a pre-commit hook and as a blocking CI check. Security-sensitive documents (e.g. `ASSESSMENT.md`, runbooks with host details) are kept outside the public repository. `main` is branch-protected. CI jobs triggered from forks receive no secrets |

### 10.5 Privacy

| ID | Requirement |
|---|---|
| NFR-PRV-001 | Personal data is limited to account data (username, display name, optional email) and IP addresses in the audit log |
| NFR-PRV-002 | No analytics, trackers or third-party runtime resources (fonts, scripts) [P] |
| NFR-PRV-003 | Access logs kept ≤ 90 days [P] |

### 10.6 Maintainability

| ID | Requirement |
|---|---|
| NFR-MNT-001 | Modular codebase following the module boundaries in §11.2. Type-checked Python (mypy, strict on core modules [P]) and TypeScript `strict` |
| NFR-MNT-002 | Test coverage ≥ 90 % (lines) for parsers and the availability engine; ≥ 70 % for the backend overall [P] |
| NFR-MNT-003 | Linting and formatting enforced in CI (ruff; ESLint + Prettier) [P] |
| NFR-MNT-004 | OpenAPI specification generated by the backend. TypeScript API client generated from it. CI fails if the client is out of date |
| NFR-MNT-005 | Documentation: README, architecture decision records (ADRs), and runbooks for deploy, rollback, backup/restore, secret rotation, adding a component, reprocess, user bootstrap |
| NFR-MNT-006 | Dependency updates through Renovate. Major upgrades reviewed separately. The database image is upgraded only as planned maintenance |

### 10.7 Accessibility and usability

| ID | Requirement |
|---|---|
| NFR-ACC-001 | WCAG 2.1 AA for colour contrast, in both themes, keyboard operation and focus visibility [P]. No text is smaller than 11 px, except on wall screens, whose text follows the screen's size (v2.25) [D:READ] |
| NFR-ACC-002 | Colour is never the only carrier of meaning (status chips have text or icons; charts have tooltips/values) |
| NFR-USA-001 | A first-time Viewer completes J1 and J4 without help (checked in UAT) [P] |

### 10.8 Compatibility

| ID | Requirement |
|---|---|
| NFR-CMP-001 | Latest two major versions of Chrome, Edge and Firefox; Safari 16+ [P]. Usable from 360 px width up |
| NFR-CMP-002 | Supports the WIDN 1-minute, alarm and report file formats as observed in 2025–2026 [V]. A format change shows up as parse warnings and Problems-panel items, not as silent data loss |

### 10.9 Backup and disaster recovery

| ID | Requirement |
|---|---|
| NFR-BAK-001 | Logical backup of the SIMOLA production database, made **only when the Product Owner asks** (decided 2026-11-04, accepted in v1.3; replaces the nightly backup). There is no schedule and no backup on start. Each backup is checked to read back and is recorded. Backups are kept until removed by hand. A copy goes off-host to a free or already-owned destination [D:AS-6], to be chosen [O:01], encrypted at the destination [P] |
| NFR-BAK-002 | Restore drill into staging each quarter, documented. RTO ≤ 4 h [D:OPEN-14]. Data that cannot be rebuilt from files can be lost back to the last backup the Product Owner asked for |
| NFR-BAK-003 | Data that cannot be rebuilt from files (§9.7) is included in every backup. Observation history can additionally be rebuilt from the CDP files |
| NFR-BAK-004 | Recent backup runs, failed ones included, appear on the health page. The "backup overdue" problem (> 26 h) in the Problems panel is off while backups run only on request |

### 10.10 Observability

| ID | Requirement |
|---|---|
| NFR-OBS-001 | Structured JSON logs (time, level, module, request ID, job ID). Container log rotation configured |
| NFR-OBS-002 | `/health` (liveness) and `/ready` (database reachable, migrations current). Internal metrics endpoint in Prometheus format [Could] |
| NFR-OBS-003 | External uptime check of the public URL (e.g. Cloudflare health check or a free external monitor) [P] |
| NFR-OBS-004 | Ingestion lag, parse warnings, job durations and backup age are recorded and shown on the health page |

### 10.11 Operability

| ID | Requirement |
|---|---|
| NFR-OPS-001 | Every routine operation (deploy, rollback, restore, add user, reprocess, add component) is either one documented command or an Admin UI action. No hand-written SQL in routine work [D:F5] |
| NFR-OPS-002 | Deploys go out automatically after CI passes. Rollback = redeploy the previous version. Database migrations are backward-compatible for one release (expand/contract) [P] |
| NFR-OPS-003 | Container resource limits set. Production footprint ≤ 2.5 GB RAM, staging ≤ 1 GB [P] [D:F1] |

---

## 11. Technical and Architectural Requirements

This section reflects the agreed direction: keep the stack [D:G1], TypeScript frontend [D:G2], one wide table per system type [D:G4], new database run in parallel [D:G5], new repository [D:A4]. Versions and supporting libraries are [P].

### 11.1 Approved technology stack

| Layer | Technology | Status | Version policy [P] |
|---|---|---|---|
| Database | PostgreSQL + TimescaleDB | **Decided** [D:G1] | New instance [D:G5] on a current supported release (PostgreSQL 17 + current TimescaleDB 2.x). Exact image tag pinned at implementation; upgrades as planned maintenance |
| Backend | Python, FastAPI, SQLAlchemy 2 (async) + asyncpg, Pydantic v2, Uvicorn | **Decided** [D:G1] | Python 3.13 [P]; dependencies pinned by lock file |
| Frontend | Vue 3, **TypeScript**, Vite, Tailwind CSS, Apache ECharts, Vue Router | **Decided** [D:G1] [D:G2] | Current majors at project start [P] |
| Frontend libraries | Pinia (shared state), vue-i18n (ID/EN) | [P] | — |
| PDF rendering | WeasyPrint (HTML/CSS → PDF, server side) | [P] | Alternative: headless Chromium (heavier image) |
| Migrations | Ordered plain-SQL files with an improved runner | **Decided** [D:OPEN-05] | See §11.5 |
| Build | Node.js current LTS (24) for frontend builds | [P] | Node 20 is end of life [V] |
| Containers | Docker Compose, deployed by Coolify | **Decided** [D:G1] | Images pinned by exact tag |
| Edge | Cloudflare Tunnel → Traefik (Coolify proxy) | **Decided** [D:G1] | — |
| CI | GitHub Actions | [P] | — |
| Tests | pytest, Vitest, Playwright | [P] | — |

### 11.2 Application architecture

A **modular monolith**: one backend codebase deployed as two processes (API and worker) sharing the database. There are no microservices, message brokers or caches in the MVP [D:G1]. The PostgreSQL job table (§11.9) replaces a queue.

```mermaid
flowchart LR
  subgraph Browser
    SPA["Vue 3 + TypeScript SPA"]
  end
  subgraph Compose["Docker Compose (per environment)"]
    WEB["web: nginx\nstatic SPA + /api proxy + security headers"]
    API["api: FastAPI\nREST /api/v1, auth, exports"]
    WRK["worker: ingestion adapters, probes,\ndetection, job runner, schedules"]
    MIG["migrate (one-shot)"]
    BAK["backup (on request)"]
    NET["netcheck: checks the LAN and WLAN\n(the server's own network)"]
    PIC["pictures: draws the systems' web pages\n(no network)"]
    DB[("db: PostgreSQL + TimescaleDB\ninternal network only")]
  end
  SHARES[/"CDP shares (read-only mounts)"/]
  SPA --> WEB --> API --> DB
  WRK --> DB
  MIG --> DB
  BAK --> DB
  SHARES --> WRK
  WRK <-- "socket file" --> PIC
  NET -->|results as files| WRK
```

**Backend modules** and their responsibilities [P]:

| Module | Responsibility | Depends on |
|---|---|---|
| `core` | Settings, database sessions, logging, error model, time utilities (UTC, minute alignment) | — |
| `registry` | Systems, sites, CDPs, components, fields, mandatory rules, metadata, calibration | core |
| `ingestion` | Adapter interface; `awos_cat3_files` adapter (1-minute, alarm, report); probe adapter; merge; reconciliation | core, registry |
| `kpi` | §7.3 engine: minute validity, aggregates, rollups, outage breakdown | core, registry |
| `quality` | Validity rules, detection runs, review states, flags | core, registry, kpi (triggers recompute) |
| `alarms`, `reports` | Read models for alarm and report viewers | core, registry |
| `exports` | PDF and CSV generation | kpi, quality, alarms, registry |
| `auth` | Users, sessions, password hashing, authorization policy, response shaping | core |
| `admin` | Settings, jobs API, health | all read-only + jobs |
| `audit` | Append-only audit writes (same transaction as the change) | core |

Rules: modules call each other only through their public service functions. The KPI engine is deterministic: same inputs, same outputs. HTTP routers contain no business logic.

### 11.3 Frontend and backend responsibilities

| Concern | Backend | Frontend |
|---|---|---|
| KPI and availability calculations | **All** | None (display and format only) |
| Authorization and response shaping | **All** | Hides unavailable actions (cosmetic only) |
| Time handling | Stores and computes in UTC; validates ranges | Builds UTC ranges; displays UTC with label |
| Downsampling | LTTB and SQL decimation | Renders points as delivered |
| Localization | Report text (PDF) in ID/EN; error codes | UI text catalogues |
| View state | — | Periods, windows, selections, URL state |

### 11.4 API requirements

| ID | Requirement |
|---|---|
| API-01 | REST + JSON under `/api/v1`. Resource-oriented paths, plural nouns |
| API-02 | OpenAPI 3.1 specification generated by FastAPI. The interactive docs UI is available to Admins only [P] |
| API-03 | Timestamps in ISO-8601 UTC with `Z`. Periods are `from`/`to`, half-open |
| API-04 | Lists support pagination (`limit`, cursor or `offset`), sorting and documented filters |
| API-05 | Errors use RFC 9457 `application/problem+json` with stable `type` codes that the UI translates |
| API-06 | Authorization on every route (FR-AUTH-005). Anonymous responses shaped per FR-AUTH-006 |
| API-07 | State-changing requests require a session plus a CSRF token. Repeating a PUT/DELETE has no further effect |
| API-08 | Long-running work (reprocess, recompute, PDF over 60 s) runs as jobs with status endpoints. Server-Sent Events may stream job progress [P] |
| API-09 | Breaking changes require `/api/v2`. Additive changes are allowed in v1 |
| API-10 | Rate limits on authentication endpoints (FR-AUTH-004) and exports [P] |

Indicative resource groups [P]:
- **Public reads:** `/systems`, `/systems/{id}/kpis`, `/systems/{id}/calendar`, `/systems/{id}/history`, `/sites/{id}`, `/components/{id}/series`, `/components/{id}/minutes`, `/problems`, `/alarms`, `/reports`
- **Exports:** `/exports/*` (Viewer+)
- **Auth:** `/auth/login`, `/auth/logout`, `/auth/me`
- **Admin:** `/admin/users|rules|detections|flags|registry|calibration|settings|jobs|audit`
- **Health:** `/health`, `/ready`

### 11.5 Database requirements

| ID | Requirement |
|---|---|
| DB-01 | A new database instance for SIMOLA [D:G5]. Session time zone fixed to UTC |
| DB-02 | Time-series tables are hypertables with compression after 7 days and **no retention policy** [D:E1] |
| DB-03 | Referential integrity through foreign keys. Domain rules through `CHECK` constraints (e.g. `start < end`, role values) |
| DB-04 | Migrations: ordered, immutable SQL files; checksum stored and verified; PostgreSQL advisory lock against concurrent runs; each file applied in a transaction (non-transactional statements marked explicitly); run by a one-shot `migrate` service before the API starts [D:OPEN-05] |
| DB-05 | No code path drops or resets the schema in production. A development reset exists only as a CLI command that refuses to run when `ENVIRONMENT=production` |
| DB-06 | Least privilege: the application uses a non-owner role with DML rights only; migrations use the owner role [P] |
| DB-07 | Schema changes follow expand/contract so the previous release keeps working during deploy and rollback [P] |

### 11.6 Authentication and authorization

Implements FR-AUTH-001…007. The mechanism [P]:
- Server-side sessions in a `session` table (only a hash of the token is stored).
- Session cookie `simola_session` (HttpOnly, Secure, SameSite=Lax).
- CSRF protection with the double-submit token pattern.
- Argon2id password hashing (`argon2-cffi`).
- Role checks through a dependency on every router.
- Shared response serializers that apply the public/Viewer/Admin field policy.

### 11.7 External integrations

| Integration | Direction | Protocol | Phase | Status |
|---|---|---|---|---|
| AWOS CAT.III CDP1/CDP2 shares | Read | SMB 3 via host CIFS mount, read-only | MVP | [V] existing mounts; ro change [P] |
| CDP network probes | Outbound | TCP connect (445) [P]; ICMP optional | MVP | [D:B2] |
| Cloudflare Tunnel / Access | Inbound edge | HTTPS | MVP | [D:G1]; Access for staging [P] |
| Off-host backup destination | Outbound | Depends on choice (S3 API, rclone remote, SSH) | MVP | [O:01] |
| AWOS CAT.I Tambelan (WIDB) CDP | Read | HTTP GET from the AWOS web page, over SIMOLA's own Tailscale device (FR-ING-016) | Post-MVP A | [D:F4b] [D:WIDB-T5] |
| AWS Digi server | Read | HTTP sign-in and GET of the day's history file from the server's web app over the station LAN, only the new bytes each minute (HTTP Range) (FR-ING-018). Not the WebSocket v1 used | Post-MVP B | [D:DIGI-D4] [D:DIGI-D5] |
| Internet servers and Cloudflare's speed test | Outbound | TCP connects to three public name servers and one small HTTPS request a minute per line; the speed test over HTTPS every 30 minutes (FR-NET-001, FR-NET-002). Nothing about the station is sent | v2.27 | [D:NET] |
| One BMKG intranet server | Outbound | One TCP connect every 5 minutes over the LAN, production only (FR-NET-001). Nothing is sent | v2.33 | [D:NET] |
| A computer inside the AWOS's network | Inbound, through the public address | HTTPS, once a minute, with a key of its own: which devices answered; SIMOLA answers with the devices to check and the time (FR-NET-005). Nothing connects to that computer | v2.43 | [D:AWOSNET] |
| SIMOLA's own Tailscale | Read | Its local socket file, once a minute, without the right to change anything: which ticked devices are online (FR-NET-005). Nothing goes over the network for it | v2.43 | [D:AWOSNET] |
| The systems' own web pages: the AWOS CDPs and the AWS Digi server | Outbound | HTTP, reading only (GET), every 5 minutes: the few files of one page per system, and AWS Digi's public live values (WebSocket) for some seconds. WIDN and AWS Digi over the LAN, Tambelan through SIMOLA's Tailscale. No sign-in (FR-PIC-001) | v2.29 | [D:PIC] |
| AWS Lagoi / Pekan Arba, ARG | Subscribe | MQTT (BMKG broker, as in v1) | Post-MVP B, after AWS Digi | [O:02] |
| LOGTEK (the technicians' checklist app) | Read by LOGTEK | HTTP inside the server through Coolify's proxy, under a name that exists only there, with LOGTEK's own key (FR-INT-001); not reachable from the internet, and the public web server answers 404 on the path. Always from production, never from staging (Product Owner, 2026-12-23). For a day up to today: each component's calibration, laik operasi and records, serial and part numbers included, worked out by SIMOLA (FR-INT-002). For up to 31 days: each component's lost minutes and AWOS alarms (FR-INT-003). For a shift, at most 48 hours: each component's and CDP's figures, gaps and alarms, and the AFTN counts (FR-INT-004), to prepare the daily checklist. LOGTEK shows both to signed-in users only and never prints them. For a period, at most 48 hours: the station's networks (FR-INT-005), shown to signed-in users only; of these LOGTEK may print the internet speeds | v2.18, v2.21, v2.24, v2.28 | [D:LAIK] [D:KEY] [D:EVT] [D:SHIFT] [D:NETAPP] |
| Another application on the station's server | Read by it | HTTPS, the public address, with a key of its own (FR-INT-001): the METAR, MET REPORT and TAF of a system with their AFTN status, and whether the AFTN connection sends (FR-INT-006); before v2.39 only the latest ones (`reports/latest`). Until it used its key, SIMOLA also let it in by its internet address (`SIMOLA_REPORTS_OPEN_TO`, deployment configuration), for the latest reports only; that access is closed since v2.40 [D:RPTSHUT] | v2.17, key v2.18, all reports v2.39 | [D:RPT] [D:KEY] [D:RPTAPP] |

### 11.8 File and asset storage

- No user file uploads in the MVP. Calibration certificates are stored as reference numbers [P]. Attachments may be added later (Could).
- PDFs and CSVs are generated on demand and not stored [P].
- Frontend assets are served by nginx with content-hashed names and long cache lifetimes. No external CDNs at runtime (NFR-PRV-002).

### 11.9 Background processing

| Task | Schedule | Notes |
|---|---|---|
| 1-minute ingestion (both CDPs) | Every ≤ 60 s | FR-ING-001…006 |
| Network probes | Every 15 s | FR-ING-007 |
| Alarm and report ingestion | Every 60 s [P] | FR-ING-008/009 |
| Network checks | Every minute, at second 5, the intranet every 5 minutes; speed tests at minutes 10 and 40 (LAN), 11 and 41 (WLAN) | FR-NET-001, FR-NET-002. In `netcheck`, not in the worker; the worker reads the results every 15 s, and catches up after it was off |
| Pictures of the systems' own pages | Every 5 minutes, on staging every hour; from 00:00 to 01:00 UTC every minute until the day's picture is there | FR-PIC-001, FR-PIC-002 |
| Incremental detection | After each ingestion cycle | FR-DQ-003 |
| Job runner | Continuous | Reprocess and recompute jobs; claims with `FOR UPDATE SKIP LOCKED` |
| Daily rollup finalisation and reconciliation | 00:10 UTC [P] | FR-ING-011, §9.4 |
| Housekeeping (sessions, job logs) | Daily | §9.6 |
| Backup | Only when the Product Owner asks (`backup-now`); no schedule | NFR-BAK-001 |

Only one worker instance runs ingestion at a time. A PostgreSQL advisory lock enforces this, so two workers briefly overlapping during a deploy cannot double-ingest [P].

### 11.10 Logging and monitoring

Implements NFR-OBS-001…004.
- Logs go to stdout in JSON and are collected by Docker with rotation.
- The health page (FR-ADM-004) is the operator's monitoring view.
- An external uptime check watches the public URL.
- Push notifications are out of scope [D:D1].

---

## 12. Infrastructure and Deployment Requirements

### 12.1 Deployment architecture

```mermaid
flowchart TB
  U(("Users")) --> CF["Cloudflare edge\n(TLS, Access for staging)"]
  CF --> TUN["cloudflared (host service)"]
  TUN --> TR["Traefik (Coolify proxy)"]
  TR -->|"simola.stamet-rhf.com"| PROD["Coolify app: simola-production\nweb · api · worker · db · migrate · backup"]
  TR -->|"simola-staging.stamet-rhf.com"| STG["Coolify app: simola-staging\nweb · api · worker · db · migrate"]
  TR -->|"rhf-monitoring… (until cutover)"| V2["v2 (unchanged)"]
  SH[/"Host CIFS mounts of the CDP1/CDP2 log shares (read-only)"/] --> PROD
  SH --> STG
  PROD --> BK[("Off-host backup [O:01]")]
```

All environments share one host [D:F1].

### 12.2 Docker requirements

| ID | Requirement |
|---|---|
| DOC-01 | Services: `web` (nginx), `api`, `worker`, `db`, `migrate` (one-shot), `backup` (production only) [P], `netcheck` (v2.27, FR-NET), `pictures` (v2.29, FR-PIC) |
| DOC-02 | Only `web` is attached to the proxy network; the proxy reaches `api` for `/api/integration/` alone, inside the server (v2.18, §11.7). `db` has no `ports:` mapping (NFR-SEC-001). `netcheck` is on the server's own network and on no Docker network (v2.27). `pictures` is on no network at all (v2.29) |
| DOC-03 | Images built in multiple stages. Runtime images exclude build and test tooling. Non-root users. Pinned base images |
| DOC-04 | CDP shares mounted `:ro` into `worker` only. The API does not need them [P] |
| DOC-05 | Health checks: `api` → `/ready`; `worker` → heartbeat recorded in the database within 2 min; `netcheck` → a finished check within 3 min; `pictures` → ready within the last 90 s; `db` → `pg_isready` |
| DOC-06 | Startup order: `db` healthy → `migrate` completed successfully → `api`, `worker` |
| DOC-07 | Resource limits [P]: production db 1.5 GB, api 384 MB, worker 512 MB, web 64 MB, `pictures` 768 MB (used only for the few seconds a picture takes); staging about half |
| DOC-08 | Log rotation: json-file, 10 MB × 5 |

### 12.3 Coolify integration

- Two Coolify applications from the SIMOLA repository: **simola-production** and **simola-staging** [D:F3]. Both use the Docker Compose build pack.
- Environment variables are defined per application. Production and staging never share credentials.
- **Deployment trigger [P]:**
  - A push to the staging branch deploys staging after CI passes.
  - A release tag (or merge to `main`) deploys production after CI passes.
  - Coolify's direct "deploy on every push" webhook is replaced by a deploy call from CI, so untested code cannot reach production.
- Persistent data uses host bind mounts (as v2 did [V]): `/var/lib/simola/production/pg` and `/var/lib/simola/staging/pg` [P].

### 12.4 Cloudflare Tunnel integration

- New public hostname **`simola.stamet-rhf.com`** [D:A5] routed by a remote-managed tunnel to Traefik. Until 2026-11-21 it was `simola.hilmihanif.my.id`; the `stamet-rhf.com` domain has its own Cloudflare account, tunnel and Access setup.
- During the parallel run before the R1 cutover, the production hostname is protected by Cloudflare Access, so only the Product Owner and invited testers can see it [P].
- After the R1 cutover and until accounts exist (R2), Viewer-level pages and API routes (health page, diagnostics) stay behind a path-based Cloudflare Access policy [P].
- The staging hostname **`simola-staging.stamet-rhf.com`** (until 2026-11-21 `simola-staging.hilmihanif.my.id`) is always behind Cloudflare Access, with an email allow-list (NFR-SEC-008) [D:OPEN-15].
- At cutover, `rhf-monitoring.hilmihanif.my.id` gets a **permanent redirect** to the production hostname, preserving paths where a mapping exists (§14.4) [D:A5]. After the move to `stamet-rhf.com`, the old SIMOLA hostnames also redirect permanently to their new names.

### 12.5 Environment management

| Environment | Purpose | Data | Access |
|---|---|---|---|
| Development (local) | Building and testing | Fixture files (real anonymised samples) + local TimescaleDB; no CDP access needed | Developer |
| Staging | Pre-production verification, restore drills, E2E tests | Own small database; read-only CDP mounts; limited history (e.g. last 30 days) [P] | Cloudflare Access |
| Production | Live service | Full history | Public dashboards; login for Viewer/Admin |

Configuration is read from environment variables into typed settings that are validated at startup (fail fast). A documented `.env.example` lists every variable without secret values.

### 12.6 CI/CD

| Stage | Contents | Gate |
|---|---|---|
| Static checks | ruff, mypy, ESLint, Prettier, `vue-tsc`, secret scan, OpenAPI client freshness | Must pass |
| Tests | Backend unit + integration (TimescaleDB service container); frontend unit (Vitest) | Must pass; coverage per NFR-MNT-002 |
| Security | pip-audit, npm audit | No unaddressed high/critical |
| Build | Docker images | Must build |
| Deploy staging | Coolify deploy call | Automatic |
| Staging verification | Smoke tests + Playwright E2E (§15.3) | Must pass before production deploy |
| Deploy production | Coolify deploy call on release | Product Owner triggers (tag) [P] |

The repository is **public** [D:OPEN-09], so NFR-SEC-010 applies:
- no secrets, internal addresses or credentials in the repository or its history;
- the secret scan blocks merges;
- security-sensitive documents (such as `ASSESSMENT.md`) stay outside the public repository.

### 12.7 Database persistence

- Bind-mounted data directory per environment (§12.3). The application never resets data (DB-05).
- Migrations run only through the `migrate` service (DB-04).
- Database image upgrades are planned maintenance: take a backup, upgrade staging first, then production.

### 12.8 Backup and recovery

| Item | Requirement |
|---|---|
| Method | `pg_dump` custom format of the production database, made by `backup-now` in the `backup` service when the Product Owner asks (TimescaleDB-aware: pre/post restore procedures documented) |
| Off-host copy | To a free or already-owned destination [D:AS-6] chosen in OPEN-01, encrypted [P]. Candidates: Cloudflare R2 free tier (10 GB), Google Drive via rclone, or a machine on the station LAN |
| Retention | Every backup is kept until removed by hand; none are deleted automatically |
| Monitoring | Recent runs and their results on the health page (NFR-BAK-004) |
| Restore drill | Quarterly into staging, following the runbook; result recorded (NFR-BAK-002) |
| Secondary path | Observation history can be rebuilt from CDP files (FR-ING-010). Non-reproducible data needs the backup (§9.7) |

### 12.9 Host prerequisites (change requests to the operator)

These are host-level changes that SIMOLA depends on. They are **not** performed by the application. The Product Owner carries them out per runbook after approval.

| # | Change | Reason |
|---|---|---|
| H-1 | Mount the CDP shares read-only (`ro` in `/etc/fstab`) | NFR-SEC-006 |
| H-2 | Create bind-mount directories for SIMOLA databases | §12.3 |
| H-3 | Add Cloudflare Tunnel public hostnames and Access policies | §12.4 |
| H-4 | Configure the off-host backup destination credentials | OPEN-01 |
| H-5 | (Post-MVP A) Tailscale for WIDB, done by the Product Owner in the Tailscale admin: a tag for SIMOLA, one single-use key per environment entered in Coolify as a secret, and an access rule letting that tag reach only WIDB's CDP web page (port 80) | [D:F4b] [D:WIDB-T5] |
| H-6 | (Post-MVP B) AWS Digi, done by the Product Owner in Coolify: the server's address, the username and the password (as a secret) for each environment. No Tailscale and no new network; before building, one TCP connect from the staging worker confirms the LAN route | [D:DIGI-D4] |
| H-7 | (v2.27) The networks, in Coolify for each environment: the names of the server's LAN and WLAN connections, the intranet server (production only), the address ranges that are off limits with the one address allowed in them (`SIMOLA_NET_ALLOWED`, v2.33), and whether the speed test runs. Without the names nothing is checked | [D:NET] |

---

## 13. UX/UI Requirements

### 13.1 Application navigation

```
SIMOLA
├── Overview                      (all systems)
├── AWOS CAT.III WIDN
│   ├── System dashboard          (SLA, OLA, CDPs, sites, calendar, history)
│   ├── Runway 04 · Middle · Runway 22   (site pages)
│   ├── Alarms                    (active + history)            R3
│   └── Reports                   (METAR/SPECI, METREPORT, TAF)  R3
├── Definitions                   (KPI formulas)                 R3
├── Export                        (Viewer/Admin)                 R3
├── Network                       (Viewer/Admin)                 v2.27
├── Admin                         (Admin only)                   R2
│   ├── Data quality · Registry & metadata · Calibration
│   └── Settings · Jobs · Users · Audit log · System health
└── [Language ID/EN] · [Sign in / account menu]
```

The Problems panel is reachable from every page: a header badge with a count that opens the panel [P].

### 13.2 Dashboard requirements

Dashboards are specified in FR-DSH-001…013. The following UX rules apply across them.

| ID | Requirement | Priority |
|---|---|---|
| UX-001 | **Design tokens**: colours, spacing, typography and radii defined once (Tailwind theme / CSS variables). No hard-coded colours in components or chart options | Must |
| UX-002 | **Status vocabulary**, used identically everywhere, each with colour **and** icon/text: *Valid*, *Field missing*, *No data*, *Stale*, *Suspect*, *Flagged*, *Not in service*, *No coverage*, *Unknown* | Must |
| UX-003 | Units always shown. Every time shows "UTC". Percentages show "valid / expected minutes" on hover or tap | Must |
| UX-004 | Theme: dark by default (continuity with v2). A light theme is optional | Could |
| UX-005 | Colour is never the only indicator (NFR-ACC-002) | Must |
| UX-006 | **Responsive** from 360 px: navigation collapses to a menu; cards stack in one column; the calendar heatmap switches to a month view on narrow screens; no horizontal page scrolling (fixes v2 header overflow [V]). On phones (narrower than 640 px) the availability grid is one button per row, with the component's full name, its days as a strip, its percentage and its minutes lost. A site's components at the good level or better fold into one line that says so; one without a figure is never folded. A row opens its days as a calendar (its weeks or months in a longer period), with the minutes lost in each square; a day opens its minutes. Buttons and links that stand alone are tall enough for a finger; theme and language are in the ☰ menu (v2.25) [D:READ] | Must |
| UX-007 | **Interface states** for every data view: loading (skeleton), empty (with explanation), error (message + retry), stale data (banner with last update time), recalculating (badge), no coverage, open period ("so far, as of HH:mm UTC") | Must |
| UX-008 | Sign-in entry is always visible. When signed in, the header shows the user and role | Must |
| UX-009 | **Explainability**: every percentage links to its minutes (FR-DSH-009) or outage breakdown (FR-KPI-009) | Should |
| UX-010 | Destructive admin actions (remove flag, bulk reject, deactivate user) use in-page confirmation dialogs, never browser-native alerts | Must |
| UX-011 | Charts: UTC time axis; tooltips with value, unit and time; gaps shown as breaks; a "downsampled" indicator when applicable; consistent series colours per field | Must |
| UX-012 | Language toggle switches all text instantly without losing view state | Must |
| UX-013 | **No plain tables on screens** (Product Owner, 2026-12-15): values are shown as strips, bars, ranges and marks, with a read-out of the item pointed at or selected; plain row-and-column tables are for exports (FR-EXP-001). The screens built before this rule were reworked to designs approved on 2026-12-15 (`docs/design/ux-013.md`) [D:UX-U1]…[D:UX-U4] | Must |

### 13.3 Accessibility considerations

See NFR-ACC-001/002. In addition [P]:
- All interactive elements are reachable by keyboard and show a visible focus outline.
- Charts have accessible titles, and their key values are available as text (a tooltip or a read-out).
- Text contrast ≥ 4.5:1, including on the dark theme.

---

## 14. Migration and Transition Strategy

### 14.1 Starting point

v2 stays in production **unchanged** until the R1 cutover [D:A4] [D:G5] [D:OPEN-18]. Its assessed defects and risks are documented in `ASSESSMENT.md`. The urgent v2 security fixes (ASSESSMENT §2) are a **separate track**: recommended now, independent of SIMOLA, and executed only with the Product Owner's approval.

### 14.2 Data migration

Follows DM-1…DM-6 (§9.8). Steps:
1. Deploy SIMOLA production (Access-protected) with an empty database.
2. Run the historical load from the CDP files (2025-12-24 → now), followed by live ingestion.
3. Review the reconciliation report (SM-2) and the KPI verification (SM-1, §15.6).
4. At cutover, import v2's live probe samples as legacy reachability (FR-ING-014) [D:OPEN-04].

### 14.3 Feature transition

| v2 feature | SIMOLA equivalent | Change |
|---|---|---|
| SLA (mean of CDP pings) | SLA = system availability by data flow; per-node uptime; reachability (informational) | Definition changed [D:B2] [D:B3] |
| OLA (any field present) | OLA with mandatory fields, confirmed detections and flags | Definition changed [D:B4] [D:B11] |
| CDP uptime cards | CDP panel (data flow + reachability) | Extended |
| Sites availability cards | Site cards with status vocabulary | Extended |
| Downtime map | Availability calendar (SLA / per node / OLA) | Extended, corrected |
| SLA/OLA history chart | History with working buckets | Fixed (D-10) |
| Runway pages and sensor cards | Site pages, sensor cards, overlays, drill-down | Extended |
| Settings → Backfill (public) | Admin → Jobs → Reprocess (Admin only) | Secured, persistent |
| Health dot | Health page (Viewer+) + Problems panel | Extended |
| EN/ID nav toggle | Full bilingual UI | Extended |
| METAR placeholder | Reports viewer | New |
| — | Alarms, data quality, registry/calibration, exports, users, audit | New |

### 14.4 Compatibility concerns

- **Figures will differ from v2** by design. The parallel-run comparison must explain every difference by cause (e.g. D-01 double counting, D-02 sampling, D-05 rollover, B2/B3/B4 definition changes).
- **URLs:** after cutover, old paths redirect to their equivalents: `/cat3/system` → system dashboard, `/cat3/runway/{04|middle|22}` → site pages, `/cat3/metar` → reports. Unknown paths go to the Overview [P].
- **API consumers:** none known besides v2's own frontend [I]. v2's API is not kept.

### 14.5 Parallel run and acceptance

| Item | Requirement [P] |
|---|---|
| Duration | At least one full calendar month of SIMOLA live ingestion alongside v2 |
| Comparison | Daily and monthly comparison of SIMOLA and v2 figures, with every difference classified by cause |
| Verification | SM-1 (independent recount) and SM-2 (completeness) pass for the comparison month and two historical months |
| UAT | R1 scenarios in §15.7 (U1, U2, U8, U10) signed off by the Product Owner. The remaining scenarios are accepted at R2 and R3 |
| Go/no-go | Product Owner decision recorded in the revision history |

### 14.6 Cutover

Cutover happens **after R1 is accepted**, including §14.5 [D:OPEN-18]. R2 and R3 are then delivered straight to production after staging verification.

1. Confirm the latest successful backup and restore drill.
2. Import v2's live probe samples as legacy reachability (FR-ING-014).
3. Remove Cloudflare Access from the production hostname, but keep the path-based policy on Viewer-level pages until R2 (§12.4).
4. Enable the redirect from `rhf-monitoring.hilmihanif.my.id` to the production hostname (§12.4).
5. Announce the change to users.
6. Stop v2's public exposure (redirect in place). Keep v2 containers running but not publicly reachable [P].

### 14.7 Rollback

- **Trigger:** a critical defect in SIMOLA figures or availability within 30 days of cutover [P].
- **Action:** remove the redirect so v2 is served again. SIMOLA keeps ingesting in the background, so no data is lost.
- v2 is kept runnable for 30 days after cutover [P].

### 14.8 Decommissioning v2

After 30 stable days [P], and only with the Product Owner's explicit approval:
1. Take a final `pg_dump` of v2's database and archive it off-host (DM-5).
2. Stop and remove v2 in Coolify.
3. Retire the old hostname's redirect after a further notice period [P].
4. Delete v2's host data directory only after the archive has been verified restorable.

---

## 15. Testing and Acceptance Strategy

### 15.1 Unit testing

| Area | Approach |
|---|---|
| Parsers (1-minute, alarm, report) | Golden-file tests with real CDP files: at least 3 days, including 2026-11-03 (gaps on both CDPs) and a day with alarms. Edge cases for every token rule (FR-ING-002) |
| Merge and data flow | Fixtures with differing per-CDP gaps; expected merged minutes and DF values (FR-ING-004/005) |
| Availability engine | Hand-computed fixtures for every formula in §7.3.1. Property-based tests (e.g. Hypothesis [P]) for invariants: 0 ≤ value ≤ 100, valid ≤ expected, period additivity (sum of days = month) |
| Validity rules | Boundary tests per rule type; gaps break step, stuck and spatial sequences but not a spike; step and spike on one event give one detection; drift: 3 days, a skipped day, the end |
| Authorization policy | Policy matrix tests for every capability in §5.4 |
| Frontend | Vitest for formatting, period construction (UTC, half-open) and status mapping |

### 15.2 Integration testing

- API and worker against a real TimescaleDB (CI service container): migrations from empty, ingestion idempotency (two identical cycles change nothing), reprocess, recompute after flag/rule changes, job persistence across restarts.
- Consistency test (FR-KPI-001): one period through every API surface and the export data, with identical results.
- Response-shaping test: anonymous responses contain no restricted fields (FR-AUTH-006).

### 15.3 End-to-end testing

Playwright against staging, at desktop (1440 px) and mobile (390 px) widths, in both languages [P]:
- J1 daily check
- J2 investigate a fault
- J3 review suspects
- J4 monthly report
- J5 calibration
- J6 reprocess
- J7 onboard a user

E2E tests must pass before a production deploy (§12.6).

### 15.4 Security testing

| Test | Pass criterion |
|---|---|
| Authorization matrix (all endpoints × Public/Viewer/Admin) | Matches §5.4 exactly |
| Anonymous response scan | No IPs, paths, serials or alarm message text (SM-6) |
| CSRF, session fixation, logout invalidation | Attacks fail |
| Brute-force lockout | Lock after the configured attempts |
| Dependency audit, secret scan | No unaddressed high/critical; no secrets |
| OWASP ZAP baseline scan against staging [P] | No high-risk findings |
| Host exposure check | SIMOLA database not listening on any host interface |

### 15.5 Performance testing

A scripted load test (k6 or Locust [P]) against staging loaded with full history: 20 virtual users running J1-style navigation. NFR-PERF-001…003 must be met. Historical load time (NFR-PERF-006), recompute time (NFR-PERF-005) and PDF generation time (NFR-PERF-007) are timed on staging.

### 15.6 Data verification

- **Independent recount** (SM-1): a separate, deliberately simple script reads the CDP files directly and shares no code with SIMOLA's engine. It computes per-CDP data-flow minutes, merged minutes, and per-component valid minutes under the mandatory-field rule, for **2026-09, 2026-10 and the parallel-run month**. SIMOLA's figures must match **exactly**.
- **Completeness** (SM-2): daily reconciliation report for the whole history.
- **Fault injection** (SM-4) in staging: make a share unavailable, stop the worker, use a fixture with missing mandatory fields. The Problems panel reacts within targets.

### 15.7 User acceptance testing

| ID | Scenario | Actor | Pass criterion |
|---|---|---|---|
| U1 | Daily status check on desktop and phone | Station head | Status understood without help (NFR-USA-001) |
| U2 | Explain a dip in last month's OLA | Technician | Cause found through drill-down/outage list in ≤ 5 min [P] |
| U3 | Review and confirm/reject suspects | Technician | Figures update; audit entry present |
| U4 | Flag a maintenance period | Technician | Component figures reduced by exactly the flagged minutes |
| U5 | Record calibration; see due/overdue status and laik operasi | Technician | Status and count correct |
| U6 | Generate the monthly PDF (ID and EN) | Station head | Content complete and acceptable to the station head |
| U7 | CSV exports | Technician | Opens in a spreadsheet; figures match |
| U8 | Reprocess a day | Technician | Completes; no duplicates |
| U9 | Switch language | Any | All visible text switches |
| U10 | Public view hides details | Anonymous | No IPs, paths, serials, suspect detections or alarms (not even their count) visible |

### 15.8 Release acceptance criteria

A release (R1, R2, R3) is accepted when:
1. Every **Must** requirement tagged for the release is implemented, and its acceptance criteria pass (automated where stated).
2. CI is green: static checks, tests, coverage thresholds, security scans.
3. No open critical or high defects. Known medium defects are documented with a plan.
4. Applicable NFR targets are met, or explicitly waived by the Product Owner in writing (revision history).
5. Runbooks and the `.env.example` are updated.
6. From R1 onward, a production backup and a staging restore have been verified.

**R1 acceptance** additionally requires §14.5 (parallel run, SM-1, SM-2, R1 UAT sign-off), and leads to cutover [D:OPEN-18].
**MVP acceptance** follows R3 acceptance, including UAT U3–U7 and U9 and the station head's review of the monthly PDF.

---

## 16. Risks, Dependencies and Constraints

### 16.1 Risks

| ID | Risk | Type | Likelihood | Impact | Mitigation |
|---|---|---|---|---|---|
| RK-01 | The MVP (now including data quality, registry and exports) is too large for a single operator, which delays the replacement of a defective production system | Business | High | High | Internal releases R1–R3 (§17), each usable on its own. Cutover right after R1 [D:OPEN-18] retires v2 early. Should/Could items can be deferred. v2 hotfix track in parallel |
| RK-02 | KPI definitions are disputed later (there is no official definition [D:B1]) | Business | Medium | High | Definitions page and version (FR-KPI-010); Product Owner sign-off; station-head review at UAT |
| RK-03 | AWOS vendor changes a file format or layout | Technical | Low | High | Golden-file tests; parse-warning alerts in the Problems panel; slices in versioned configuration |
| RK-04 | SMB share instability (soft mounts, Windows updates, credential expiry) | Operational | Medium | Medium | Per-CDP independence, re-scan, reprocess, health alerts |
| RK-05 | Host failure (disk, hardware) on the single shared host | Operational | Low | High | Off-host backups [O:01]; observation history rebuildable from CDP files; restore drills |
| RK-06 | Resource contention with other apps on the host | Operational | Medium | Medium | Container limits (DOC-07); health page shows disk and DB size |
| RK-07 | Validity rules generate many false positives | Technical | Medium | Medium | Suspect → confirm workflow [D:B11]; rules disabled until tuned; bulk review |
| RK-08 | Live recalculation changes figures after a report was shared | Business | Medium | Medium | "Generated at" stamp, audit trail, figure change trace (FR-AUD-003). Option of freezing closed months later |
| RK-09 | Single operator (bus factor 1) | Operational | High | High | Runbooks, ADRs, automation (NFR-OPS-001), simple architecture |
| RK-10 | Public repository exposes infrastructure details or secrets | Security | Medium | High | Public repository under NFR-SEC-010 [D:OPEN-09]: blocking secret scan, no internal addresses, sensitive documents kept private |
| RK-11 | Alarm timestamps turn out not to be UTC | Technical | Low | Medium | Verification in R3 [O:11]; timezone offset configurable per source [P] |
| RK-12 | Coolify or Cloudflare changes break deploys or access | Operational | Low | Medium | Pinned Coolify version; staging first; documented manual deploy fallback |
| RK-13 | AWS Lagoi / Pekan Arba and ARG data source (MQTT) no longer available | External | Unknown | Medium (post-MVP) | Confirm before that phase [O:02]; adapter framework allows another source |
| RK-14 | SIMOLA holds the password of an AWS Digi account that can also change the server's settings, restart it and manage its users (there is no read-only account) | Security | Low | High | Only three calls allowed, refused in the client otherwise and tested (FR-ING-018); the password is a Coolify secret, never logged or shown; tokens in memory only |
| RK-15 | A software update on the AWS Digi server changes its history file or its web app | Technical | Medium | Medium | Header checks and golden-file tests (FR-ING-002); a changed answer is a failed fetch that Problems shows; the kept copies allow a reprocess once the reader is fixed |
| RK-16 | `netcheck` runs on the server's own network, so a fault in it could reach what the server can reach | Security | Low | Medium | No special rights and no open port; it gets none of the application's passwords (v2.45), connects only to a few fixed internet servers, the station's routers and the intranet server in its settings, and refuses the ranges that are off limits, except one single address the Product Owner allowed (FR-NET-001, NFR-SEC-001) |
| RK-17 | A script in a system's web page harms SIMOLA through the browser that draws it, or the page asks for more than its own files | Security | Low | Medium | The browser has no network, no secret, no special rights and a read-only file system; the worker reads only listed files with GET and refuses the rest (FR-PIC-001, NFR-SEC-001) |
| RK-18 | A software update changes a system's web page | Technical | Low | Low | No picture is taken of a page without its values or its time, and the card says how old the last one is; the KPI figures don't use the pages |

### 16.2 External dependencies

| Dependency | Used for | Owner |
|---|---|---|
| AWOS CDP1/CDP2 SMB shares and their file formats | All CAT.III data | AWOS installation (station / vendor) |
| Station LAN between host and CDPs, and to the AWS Digi server | Ingestion, probes | Station |
| AWS Digi server's web app and history files | AWS Digi (Post-MVP B) | Station (BMKG's software on the server) |
| Cloudflare (Tunnel, Access, DNS) | Public access, staging protection, redirect | Product Owner's account |
| Coolify on the host | Deployment | Product Owner |
| GitHub (repository, Actions) | Source, CI | Product Owner |
| Off-host backup destination | Backups | Free or already-owned [D:AS-6]; to be chosen [O:01] |
| BMKG MQTT broker | AWS Lagoi / Pekan Arba, ARG (Post-MVP B) | BMKG [O:02] |
| Tailscale to WIDB's CDP; the station's Starlink and electricity | CAT.I (Post-MVP A) | Tailscale: Product Owner [D:F4b]; Starlink and electricity: station |
| The station's internet lines (Indibiz, Astinet) and Cloudflare's speed test | The network page (FR-NET) | Station; Cloudflare |

### 16.3 Known constraints

| Constraint | Source |
|---|---|
| One shared host: 4 vCPU, 7.6 GiB RAM, 98 GB disk (≈ 55 GB free) | [V] [D:F1] |
| One person builds and operates the platform | [D:F5] |
| Existing technology stack retained | [D:G1] |
| v2 remains unchanged and running until cutover; v2 data is never modified by SIMOLA | [D:A4] [D:G5] |
| SIMOLA is read-only towards AWOS equipment and CDP shares | NFR-SEC-009 |
| No changes to production systems without explicit Product Owner approval | Project rule |
| All timestamps and reporting periods in UTC | [D:B6] |

---

## 17. Product Roadmap

No calendar dates are given yet. Durations will be estimated after the PRD is approved, based on the approved scope.

### 17.1 MVP: internal releases [P] [D:OPEN-18]

| Release | Theme | Content | Exit criteria |
|---|---|---|---|
| **R1** | Foundation and trustworthy figures | Repository, CI, staging, Access-protected production; database, migrations, registry seed; ingestion from both CDPs with merge, re-scan and probes; historical load; availability engine (without data-quality effects); overview, system dashboard, site pages, calendar, history; Problems panel (data items); health page; public response shaping; backups; ID/EN for R1 screens; legacy reachability import and URL redirects at cutover | §15.8; SM-1 and SM-2 pass; one-month parallel run (§14.5); backup and restore verified → **cutover** [D:OPEN-18] |
| **R2** | Access and data quality | Auth and roles, admin area, users, audit; settings and jobs UI; registry, metadata, calibration; mandatory-field configuration; validity rules, detections, review, flags; recompute; overlays; minute drill-down; colour thresholds | §15.8; security tests pass |
| **R3** | Alarms, reports, exports, completion | Alarm and report ingestion and viewers; monthly PDF and CSV exports; data-quality summary; definitions page; ID/EN for R3 screens; performance and security testing; MVP UAT | §15.8 → **MVP accepted** |

Cutover happens after R1 is accepted [D:OPEN-18]. R2 and R3 then go to production after staging verification.

### 17.2 Subsequent phases

Order decided: **the AFTN check first**, then **Tambelan CAT.I**, then AWS/ARG [D:OPEN-10] [D:AFTN-D8]. Post-MVP B starts with **AWS Digi only** (Product Owner, 2026-12-11).

| Phase | Scope | Notes |
|---|---|---|
| R3.12 | **AFTN check** for AWOS CAT.III | FR-ING-015, FR-RPT-005, FR-RPT-006. Design: `docs/design/aftn.md` |
| Post-MVP A | **AWOS CAT.I Tambelan, WIDB** (1 CDP, 1 site) | FR-ING-016, FR-ING-017. Files fetched from the AWOS web page over Tailscale [D:F4b], read by the AWOS file readers with a CAT.I profile. Design: `docs/design/tambelan.md` |
| Post-MVP B, first part | **AWS Digi** (1 server, 1 logger, 8 sensors, 1 site) | FR-ING-018, FR-DSH-014. The server's history files fetched over the station LAN; the AWOS formulas under AWS names [D:DIGI-D2]. Design: `docs/design/aws-digi.md` |
| Post-MVP B, after AWS Digi | **AWS Lagoi / Pekan Arba**, **ARG** network | MQTT adapter [O:02]. The KPI profile for ARG (e.g. uptime + validity instead of SLA/OLA) is decided at the start of that part [P] |

### 17.3 Future enhancements (unscheduled)

Push notifications [D:D1] · maintenance/incident log with adjusted KPIs [D:B10] · SYNOP/ATIS viewer · light theme · freezing closed months · calibration certificate attachments · public status page.

---

## 18. Open Questions and Decisions

### 18.1 Decision log (Stage 3 and PRD review, 2026-11-04)

Full detail in [`QUESTIONS.md`](QUESTIONS.md).

| ID | Decision |
|---|---|
| A1 / A3 | MVP = CAT.III corrected KPIs + auth + security/ops + AWOS ALARM viewer + METAR/METREPORT/TAF viewer + validity rules + manual flags + metadata & calibration. SYNOP/ATIS excluded |
| A2 | Long-term scope: CAT.I Tambelan, AWS Digi, AWS Lagoi/Pekan Arba, ARG network |
| A4 / G5 | New repository; new database run in parallel with v2 |
| A5 | Permanent hostname `simola.hilmihanif.my.id`, moved to `simola.stamet-rhf.com` on 2026-11-21 (v1.7); old URLs redirect after cutover |
| B1 | No official SLA/OLA definition; this PRD defines it |
| B2 / B3 | SLA = minutes where ≥ 1 CDP produced data; per-node uptime and reachability shown alongside |
| B4 / B4a | Component validity by mandatory fields (defaults in FR-REG-003), Admin-editable |
| B5 | Merge both CDPs per minute |
| B6 | UTC reporting periods |
| B7 | Colour thresholds are display only, configurable |
| B8 / E2 | Recompute history from CDP files (kept indefinitely) |
| B9 | Live recalculation with an audit log |
| B10 | No maintenance exclusions in the MVP |
| B11 / B12 | Detections are suspect until an Admin confirms; DCP exempt |
| C1–C5 | Users: technicians and station head; public dashboards with hidden details; Viewer/Admin; local accounts; ID + EN |
| D1 / D2 | Dashboard-only alerts in the MVP; alarms display only |
| E1 / E3 | Keep all data forever; monthly PDF + CSV exports |
| F1 / F3 / F5 | Single shared host; staging on the same host; single operator |
| F4b | Tambelan via Tailscale: the AWOS web page, fetched over SIMOLA's own Tailscale device (detailed 2026-12-10, `docs/design/tambelan.md`) |
| DIGI | AWS Digi first in Post-MVP B: its server's history files over the station LAN, the server counted like a CDP and the logger like the DCP (decided 2026-12-11, `docs/design/aws-digi.md`) |
| G1 / G2 / G4 | Keep stack; TypeScript; one wide table per system type |
| OPEN-03 | Technicians = Admin, station head = Viewer; fewer than 10 accounts |
| OPEN-04 | Import v2 live probe samples as legacy reachability at cutover |
| OPEN-05 | Improved plain-SQL migration runner (chosen on recommendation; Product Owner confirmed) |
| OPEN-06 | A CDP record with all fields missing counts as data flow (SLA up) |
| OPEN-07 | CDP1 preferred when both CDPs have a minute |
| DQ | The data-quality checks: seven, of which five are rules; drift is a warning; alarms are evidence (decided 2026-12-21, D1–D8 in `docs/design/dq-checks.md`); the agreed rules of a station are counted and turned on together (decided 2026-12-24, D9 there) |
| NET | A page for the station's networks: internet over the WLAN and the LAN checked every minute with a speed test every 30 minutes, the BMKG intranet, and AFTN through the AWOS's files (decided 2026-12-28, N1–N11 in `docs/design/network.md`); the intranet server is named and checked every 5 minutes (decided 2026-12-30, N12) |
| EQUIP | Supporting equipment in a list of its own, never counted, with a page for each item; Admins edit, signed-in users read, LOGTEK reads it with its key and links to it (decided 2026-12-29, E1–E10 in `docs/design/equipment.md`); codes can change and items can be deleted (the same day, E3 and E5) |
| TOPO | The topology of each system as a drawing Admins arrange; the public sees names, areas and lines only, Viewers no addresses (decided 2026-12-29, approved 2026-12-30, T1–T13 in `docs/design/topology.md`) |
| CLK | Lines written while the AWOS clock was wrong are left out and the first readings stay; SIMOLA doesn't move them to the minutes they belong to (decided 2026-12-22, v2.12) |
| RA | The AWOS rain value is tenths of a millimetre and a total since the full hour. The history is corrected by reading the files again, not by dividing what is stored (decided 2026-12-22, v2.13) |
| OPEN-08 | Validity rule starting values proposed from historical data; Product Owner reviews before enabling |
| OPEN-09 | Public repository with strict rules (NFR-SEC-010) |
| OPEN-10 | Post-MVP order: Tambelan CAT.I first, then AWS/ARG |
| OPEN-12 | Mandatory-field changes apply to all history |
| OPEN-13 | Logged-in only: whole alarm viewer (incl. message text), serial/part numbers, suspect detections. The public sees no alarm information, not even the active-alarm count (changed 2026-11-13) |
| OPEN-14 | Targets confirmed: freshness ≤ 3 min, fault visible ≤ 5 min, KPI pages ≤ 1 s up to 1 year, availability ≥ 99 %, RPO 24 h, RTO 4 h, quarterly drills, 7/4/12 retention. The backup schedule, RPO and retention were replaced in v1.3: backups on request, kept until removed by hand |
| OPEN-15 | Staging at `simola-staging.stamet-rhf.com` (until 2026-11-21 `simola-staging.hilmihanif.my.id`) behind Cloudflare Access |
| OPEN-17 | Component in-service periods: Must |
| OPEN-18 | Cutover after R1 acceptance (the one-month parallel run was waived in v1.3; cutover done 2026-11-11) |
| OPEN-16 | Monthly PDF layout signed off by the Product Owner (2026-12-10, on WIDB's September 2026 PDF from staging; recorded in v2.2) |
| OPEN-19 | One BMKG intranet server, named by the Product Owner on 2026-12-30, may be checked every 5 minutes, from production only. Its address is in Coolify, not in this repository |
| AS-6 | Free or already-owned services only |

### 18.2 Open items

15 of the 18 items raised in v0.1 were resolved at PRD review (§18.1). The items below remain open. None of them blocks PRD approval.

| ID | Open item | Current proposal | Needed by |
|---|---|---|---|
| OPEN-01 | Which free or already-owned off-host backup destination? [D:AS-6] | Cloudflare R2 free tier (10 GB, S3 API), Google Drive via rclone, or a station LAN machine. Expected backup set is well under 10 GB | Deferred by the Product Owner (2026-11-13, again 2026-12-11); needed before v2 is removed (its final dump goes off-host first) |
| OPEN-02 | Is the BMKG MQTT broker still available, with credentials? | — | Before AWS Lagoi / Pekan Arba and ARG; AWS Digi doesn't need it |
| OPEN-11 | Are alarm file timestamps UTC? | Yes, per evidence (ASSESSMENT §9). Verify against data gaps in R3 | During R3 |

**Resolved items** (kept for traceability): OPEN-03, 04, 05, 06, 07, 08, 09, 10, 12, 13, 14, 15, 16, 17, 18, 19. See §18.1.
For OPEN-08, the process is decided. The proposed rule values themselves are delivered in R2 for review.

### 18.3 Proposals awaiting approval

All remaining items tagged **[P]** are approved, changed or rejected together with this PRD. The most consequential:
1. **KPI details:** freshness grace G = 3 min; site availability and OLA formulas kept from v2; no capping; ISO weeks; coverage start.
2. **Ingestion:** re-scan of yesterday's file for 2 h after midnight; TCP 445 probe every 15 s; extra missing tokens (`M`, `N/A`, `---`); future-timestamp rejection; using the non-preferred CDP's record when the preferred one is all-missing.
3. **Data quality:** confirmed detections on optional fields have no KPI effect; flags may overlap; flag reason categories.
4. **Security:**
   - session lifetimes (8 h idle, 7 days absolute);
   - password policy (Argon2id, at least 12 characters);
   - lockout (5 failures in 15 min);
   - pre-cutover production behind Cloudflare Access, and path-based Access for Viewer-level pages between the R1 cutover and R2.
5. **Operations:** release-tag production deploys after CI and staging E2E; nightly backup at 18:00 UTC (replaced in v1.3 by backups on request); resource limits; bind-mount paths; one-month parallel run; 30-day rollback window.
6. **Technology details:** PostgreSQL 17 + current TimescaleDB, Python 3.13, Node 24, Pinia, vue-i18n, WeasyPrint, GitHub Actions, Playwright.
7. **Process:** internal releases R1–R3, with each release shipping complete ID/EN text for its screens.

### 18.4 Assumptions requiring validation

| ID | Assumption | Status |
|---|---|---|
| AS-1 | Technicians are Admins and the station head is a Viewer | **Confirmed** [D:OPEN-03] |
| AS-2 | Fewer than 10 user accounts | **Confirmed** [D:OPEN-03] |
| AS-3 | Alarm file timestamps are UTC | Open (OPEN-11) |
| AS-4 | `DCPA` = RWY 04, `DCPB` = Middle, `DCPC` = RWY 22 (from AWOS alarm text) | To check against AWOS documentation or on-site labels in R3 |
| AS-5 | No external system consumes v2's API | To be confirmed by the Product Owner before cutover |
| AS-6 | Free tiers or already-owned services only (no paid SaaS) | **Confirmed** [D:AS-6] |
| AS-7 | CDP files are never deleted automatically by the AWOS software | Decided [D:E2]; verify periodically (oldest file date shown on the health page [P]) |
| AS-8 | The shared host has capacity for SIMOLA production + staging + v2 during the parallel run | Held: all three ran together until v2 stopped on 2026-11-11 (NFR-OPS-003) |

---

## 19. Glossary

| Term | Definition |
|---|---|
| **ALOPTAMA** | *Alat Operasional Utama*: BMKG's term for main operational observation equipment [I] |
| **AWOS** | Automated Weather Observing System for aerodromes |
| **CAT.III / CAT.I** | AWOS categories matching the precision approach category of the runway they serve |
| **WIDN** | ICAO code of Raja Haji Fisabilillah Airport, Tanjungpinang |
| **CDP** | Central Data Processing node of the AWOS. WIDN has two (CDP1, CDP2), active/passive |
| **DCP** | Data Collection Platform at a runway site; collects that site's sensor data. Monitored as a component |
| **Site** | A measurement location of a system (RWY 04, Middle, RWY 22) |
| **Component** | A monitored unit at a site (DCP, ATRH, BARO, ANEM, RVR, CEL, PWX, RAIN, SOLR, LIGH) |
| **ATRH** | Air temperature and relative humidity sensor (fields TEMP, DEWP, RH) |
| **BARO** | Barometer (QNH; DA, likely density altitude [I]) |
| **ANEM** | Anemometer (WS wind speed, WD wind direction, WGS/WGD gust speed/direction) |
| **RVR** | Runway Visual Range (fields RVR, VIS visibility, ALS ambient light, D/N day/night, RLS runway light setting [I]) |
| **CEL** | Ceilometer (LR1 lowest cloud base in 100 ft, SKY sky condition text) |
| **PWX / PW** | Present weather sensor / present-weather code (e.g. `BR`, `TS`, `-RA`) |
| **RA** | Rain since the last full hour (mm; the AWOS files write tenths of a millimetre) |
| **SOLR / SOL** | Solar radiation sensor / value (W/m²) |
| **LIGH / LTX** | Lightning detector / lightning text (e.g. `LTG DSNT W`) |
| **1-minute file** | `oneminute/091OneMinute.<YYYYMMDD>.dat`: daily fixed-width file with one record per minute for all sites, written by each CDP |
| **METAR / SPECI** | Routine / special aerodrome weather report |
| **METREPORT** | Local routine meteorological report (MET REPORT) for the aerodrome |
| **TAF** | Terminal Aerodrome Forecast |
| **SYNOP / ATIS** | Synoptic surface observation / Automatic Terminal Information Service (out of MVP scope) |
| **AWS** | Automatic Weather Station |
| **ARG** | Automatic Rain Gauge |
| **AWS Digi server** | The computer on the station LAN that receives AWS Digi's data from its logger, keeps it in daily history files and runs BMKG's "DIGITALISASI BMKG" web app. SIMOLA counts it as the system's CDP |
| **Logger** | The AWS device that reads the sensors and passes their values to the server. SIMOLA counts it like a DCP |
| **Data availability / sensor availability** | The names of SLA and OLA for an AWS (§7.3.1) |
| **HTTP Range** | Asking a web server for part of a file; SIMOLA asks AWS Digi's server only for the bytes added since its last download |
| **SLA (in SIMOLA)** | System availability: % of minutes in which at least one CDP produced AWOS data (§7.3.1) |
| **OLA (in SIMOLA)** | Mean site data availability of a system (§7.3.1) |
| **Data flow** | A CDP produced a parseable 1-minute record for a given minute |
| **Reachability** | A CDP answered a network probe in a given minute (informational) |
| **Mandatory field** | A field that must be valid for its component's minute to count as available |
| **Suspect / Confirmed / Rejected** | States of an automatic validity detection (§8.3) |
| **Step** | A change between two consecutive minutes larger than the sensor can plausibly show (FR-DQ-001). Called "spike" in SIMOLA until v2.11 |
| **Spike** | A value that jumps away and comes back within a set time (FR-DQ-001) |
| **Stuck (persistence)** | A value, or two fields together, unchanged for longer than is plausible (FR-DQ-001) |
| **Spatial check** | Comparing a site with the system's other sites, minute by minute (FR-DQ-001) |
| **Drift** | A slow, growing offset of one site from the others, seen in daily averages (FR-DQ-009) |
| **Flag** | Manual invalidation of a component's data over a time range |
| **Coverage start** | First minute for which a system has source data. Earlier minutes are not counted |
| **Freshness grace (G)** | Most recent minutes excluded from open-period figures because data has not arrived yet |
| **Reprocess** | Re-ingesting a date range from CDP files (replaces v2's "backfill") |
| **Recompute** | Recalculating stored rollups after data or rule changes |
| **Hypertable** | TimescaleDB table partitioned by time |
| **LTTB** | Largest-Triangle-Three-Buckets downsampling algorithm for charts |
| **UTC / WIB** | Coordinated Universal Time / Western Indonesia Time (UTC+7) |
| **Coolify** | Self-hosted deployment platform used on the host |
| **Cloudflare Tunnel / Access** | Outbound-only tunnel publishing the site / identity-based access gate |
| **Tailscale** | Mesh VPN; SIMOLA's path to the web page of the Tambelan (WIDB) CDP |
| **Indibiz / Astinet** | Telkom's ordinary business internet line, here behind the WLAN / its dedicated line, here behind the LAN |
| **Argon2id** | Password hashing algorithm |
| **MoSCoW** | Prioritisation: Must, Should, Could, Won't (now) |

---

*End of document. PRD v1.1 (approved baseline v1.0 of 2026-11-04, redacted for public release). Release R1 implementation authorized 2026-11-04; later releases need their own authorization.*
