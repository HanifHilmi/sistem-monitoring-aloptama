# SIMOLA design: AWOS CAT.I Tambelan, WIDB (Post-MVP A)

**Status:** T1–T11 decided by the Product Owner on 2026-12-10 (§3), and the whole design approved the same day,
P1–P7 (§5) and the no-connection wording included. Written into PRD v2.0. Screens approved the same day, drafted on
WIDB's real minutes and reports (the past periods without connection assumed). Next: the build, staging and
production, each with its own approval.
**Source:** PRD v1.9: §6.3, §7.3 (FR-KPI), §7.4 (FR-ING), §7.6 (FR-DSH-003, FR-DSH-010), §7.8 (FR-RPT), §17.2
(Post-MVP A, decision F4b). Facts in §2 come from read-only requests to the AWOS web page on 2026-12-10, and from
91 days of one-minute files (1 September – 30 November 2026) copied by the Product Owner by Remote Desktop.

Tambelan's AWOS (WIDB) is not in SIMOLA. Its files reach the office only when someone copies them by Remote Desktop.
This phase adds WIDB as a second monitored system, with the same figures as WIDN. Tambelan is a remote island: its
only link is Starlink, and its electricity is unstable. So SIMOLA can't read its files from a mounted share the way it
reads WIDN's: a dead share blocks every call that touches it, and the link will drop often. Instead, **SIMOLA fetches
the files from the AWOS's own web page** over its own Tailscale connection, keeps a copy, and reads the copy.
**When the link is down, nothing is lost**: the AWOS keeps logging, and SIMOLA fills the gap when the link returns.

---

## 1. Why

- WIDB's availability (SLA/OLA) can't be followed day by day. Nobody sees a fault until the files are copied.
- When data is missing, nobody can tell whether the cause was the AWOS, the airport's electricity, or the link.
  SIMOLA can, from the files themselves (§3.1).

## 2. What the page and the files show (verified)

**The link.** The CDP is reached over Tailscale through a relay (about 40 ms, no direct path); Starlink normally
doesn't accept incoming connections. The CDP has a UPS, and the Starlink dish runs from the same power.

**The AWOS web page.** The CDP runs the AWOS software's web page (AWI MetObserver) on port 80. **No login.** It lists
and serves the log files as plain text:

| What | Address (on the CDP) |
|---|---|
| List of one day's files of a log | `awilogs.php?html=true&type=<oneminute\|alarm\|hourly\|daily\|sensor>&filename=` |
| List of a report log's files | `awireportlogs.php?html=true&type=<metar\|metreport\|taf\|…>&filename=` |
| One file, as text | `awilogs.php?type=oneminute&filename=000OneMinute.<YYYYMMDD>.dat` (reports: `awireportlogs.php?type=metar&filename=METAR.<YYYYMMDD>.log`) |

- **Same content as the file.** 30 November as served by the page and as copied by Remote Desktop: the same 1,444
  lines. The page ends lines with LF instead of CR LF and drops trailing spaces, which the parser ignores.
- **Whole file every time.** No length or partial-download support: the page always sends the whole day so far.
  A full day's one-minute file is about 111 KB. Today's file at 02:21 UTC (11 KB) came back in 0.54 s, and its last
  line was 02:19, so the data was 2 minutes old.
- **History.** From 1 May 2025 to 10 December 2026 (589 days): one-minute files on 585 days, and METAR and MET
  REPORT files on the same 585 days. Missing: 21–22 June 2025, 14 June 2026, 12 September 2026. Alarm files exist
  only on days with alarms (69 days). Two TAF files (June and July 2026). The page also lists an AFTN log, but WIDB
  doesn't use AFTN (T2).

**The one-minute file** `000OneMinute.<date>.dat`. The same vendor format as WIDN's: 4 header lines
(`One Minute Report for WIDB`), then one line per minute for one station, `21` (Runway 21), with 11 fields:

```
STN YYYYMMDD GG MM WS   WD   WGS  WGD  TEMP DEWP RH   QNH   DA    RA    SOL
000 20261130 00 00   6  059  ///  ///   290  260  84  10117  2100     0  187
```

- The four wind fields sit where WIDN's Runway 04 has them. TEMP onwards sit elsewhere, so WIDB needs its own field
  positions. Scales are as WIDN's (TEMP 290 = 29.0 °C, QNH 10117 = 1011.7 hPa).
- **No visibility, RVR, cloud or present-weather fields**: this AWOS has no visibility sensor and no ceilometer.
- WIDN has every one of these 11 fields too, rain (RA) and solar radiation (SOL) included.

**The other files** have the same format as WIDN's:
- `METAR.<date>.log` and `METREPORT.<date>.log`: three header lines (`… for WIDB`), then one report per line with
  the AWOS's note `(21)`. On 9 December, all AUTO, every 30 minutes, with `////` for visibility and cloud.
- `000ALARM.<date>.dat`: the same CSV columns. Alarm names start `DCPA_` for DCP 21, for example
  `DCPA_windSensorWarning`.

**What the files show about the station** (one-minute files, 1 September – 30 November 2026):

| | |
|---|---|
| Minutes present | 128,218 of 131,040 (97.85%) |
| Long stop | 11 Sep 04:44 – 13 Sep 03:09 UTC (46.4 h): no lines at all, and no file for 12 September |
| Short gaps | 9, of 1–6 minutes. Four start at 13:30–13:31 UTC (20:30 WIB): 12 Oct, 3 Nov, 16 Nov, 25 Nov (Q1) |
| Lines with every value missing (`///`) | 29 |
| Clock | No repeated, backward or wrong-day times. But one alarm file is named `000ALARM.19700101.dat`: the clock was once reset to 1 January 1970 (Q2) |

## 3. Decisions (Product Owner, 2026-12-10)

| # | Question | Decision |
|---|---|---|
| T1 | The system | **WIDB, AWOS CAT.I: one CDP, one site, Runway 21** (station `21` in the files). Sensors: DCP, Anemometer, Air Temperature & Humidity, Barometer, Rain Gauge, Solar Radiation Sensor. No visibility sensor, no ceilometer |
| T2 | AFTN | **No AFTN check for WIDB.** WIDB doesn't use AFTN: METAR goes out through BMKGsoft over HTTP, and MET REPORT stays local, read by ATC. The AFTN status, the AFTN tab, its Problems items and its PDF line don't appear for WIDB. WIDN's AFTN check is unchanged |
| T3 | Reports | **METAR and MET REPORT as the AWOS logged them**, in Latest and the daily archive, without an AFTN status |
| T4 | Figures | **SLA and OLA as on WIDN** (PRD §7.3.1), with one site. Every sensor counts, rain gauge and solar sensor included, as on WIDN's Runway Middle |
| T5 | Source | **The AWOS web page, over SIMOLA's own Tailscale device.** No file share, no Windows account, nothing changed on the AWOS computer. The Product Owner owns the Tailscale network, and creates the keys and the access rule (§4.1) |
| T6 | How often | **Today's one-minute file every 2 minutes; the alarm and report logs every 10 minutes**; yesterday's files again for the first hours of a new day; every missed day once when contact returns. Data 2–4 minutes old is fine |
| T7 | No contact | **Every period without contact is logged. When contact returns, SIMOLA fetches the missed files and sorts the period** (§3.1): data in the files means the electricity was on and Starlink was down; no data means the airport's electricity was down |
| T8 | Contact, but no data | **The DCP or the sensors were down.** WIDN's rules apply: a minute with no line lowers the SLA; a line whose values are all missing keeps the SLA and lowers the DCP and the sensors (FR-KPI-006, acceptance 4) |
| T9 | Warnings | **Nothing for the first 15 minutes without contact** (Starlink drops out briefly). Then shown on WIDB's screens; **Major after 1 hour; Critical after 24 hours** |
| T10 | History | **From 1 May 2025** |
| T11 | Who sees it | **As WIDN**, the public page included |
| T12 | The causes' names (2026-12-10, after Q1 in §8) | **"Power cut or CDP stopped"** (no contact, no lines) and **"DCP or its connection to the CDP down"** (contact, no lines), instead of "Airport electricity down" and "DCP or sensors down": a CDP that stops can take its web page with it, and a failed sensor still leaves a line. Wording only |

### 3.1 How a gap is sorted

| During the gap | The files fetched afterwards show | Recorded cause | SLA |
|---|---|---|---|
| No contact | lines for those minutes | Starlink down | not lowered: the minutes are there |
| No contact | no lines | Power cut or CDP stopped | lowered |
| Contact | no lines | DCP or its connection to the CDP down | lowered |
| Contact or not | lines, every value missing | DCP or sensors down | not lowered; DCP and sensors lowered |

A period can be split: for example, lines until 05:00 and none after means Starlink went first and the electricity
after it. The causes appear in the outage breakdown (FR-KPI-009) and the monthly PDF. On 11–13 September the files
have no lines for 46 hours, so under T7 that was the airport's electricity, if SIMOLA had no contact at the time.

## 4. How SIMOLA gets the files

**Every 2 minutes:** ask the web page for today's one-minute file (30 s limit) → check it (P7) → keep it as the
day's copy → the worker reads the copy with the same code that reads WIDN's files.

**No answer:** log the start of a period without contact and keep asking every 2 minutes. After 15 minutes,
WIDB's screens show "No connection since *hh:mm*: possibly a power cut or an internet outage at the airport" (P1).
Warnings as in T9.

**Contact back:** read the file lists, fetch every missed day oldest first, then sort the gap (§3.1).

**History:** one job walks the lists from 1 May 2025 (about 590 days of each file type, about 65 MB of one-minute
files), one file at a time with a pause between them, so the station's link is never busy.

### 4.1 One-time setup by the Product Owner

1. In the Tailscale admin: a tag `tag:simola`, and one key per environment (staging, production), tagged, single use.
2. One access rule: `tag:simola` may reach the CDP on port 80, nothing else. Claude writes the rule text.
3. Each key goes into that environment's settings in Coolify as a secret. Claude never sees it.

### 4.2 Infrastructure

- **A Tailscale container in SIMOLA's compose**, deployed by Coolify like the rest. Userspace mode, with a pinned
  image version, and a state folder under the environment's data folder.
  - It **accepts no routes** and advertises none, so no subnet that another device in that network advertises can
    ever reach SIMOLA. No exit node.
  - SIMOLA's worker reaches the web page through this container's proxy. Nothing else uses it.
- **No new Docker network**: the container joins the app's network. The network safety check runs before every
  deploy as now.
- The Tailscale container already running on this server is not used or changed.

## 5. Proposed details (for approval with this design)

| # | Question | Proposal |
|---|---|---|
| P1 | Minutes while there's no contact | **"Waiting for data": counted neither up nor down** until the files arrive. Evaluation stops at the last fetched minute, the way it stops at `now − G` (FR-KPI-003). **WIDB's screens show "No connection since *hh:mm*: possibly a power cut or an internet outage at the airport. The missing data will be filled in when the connection returns."** (Indonesian: "Tidak ada koneksi sejak *hh:mm*: kemungkinan listrik padam atau internet terputus di bandara. Data yang hilang akan diisi setelah koneksi kembali.") Figures show "as of *hh:mm*" and "*n* minutes waiting for data". A monthly PDF made while contact is lost says how many minutes are still waiting |
| P2 | WIDB's Problems items while there is contact | **"WIDB: no data since *hh:mm*, the AWOS answers": Critical after 6 minutes** (the only CDP, like WIDN's "both CDPs" item, plus the 2-minute fetch). "Ingestion stale" after 8 minutes instead of 5. While there's no contact, one item replaces both: "WIDB: no connection since *hh:mm*, possibly a power cut or an internet outage", Major after 1 hour and Critical after 24 hours (T9). The 6 and 8 minutes are Admin-editable in Settings, like WIDN's limits (2026-12-11) |
| P3 | Reachability | **TCP connect to the web page's port through SIMOLA's Tailscale every 15 s**, informational as on WIDN (FR-ING-007). The CDP panel shows "No connection since *hh:mm*" next to it |
| P4 | Storage | **A new system type, AWOS CAT.I, with the SLA/OLA profile.** WIDB's minutes go into the existing AWOS minute tables, because its 11 fields are a subset of WIDN's. The engine, charts and exports need no new table |
| P5 | Staging | **Its own Tailscale device and key, with the same tag**, so the same rule covers it. Both environments fetch: about 40 MB a day each |
| P6 | The kept copy | **The latest copy of each day stays** in the environment's data folder, so a reprocess re-reads it without fetching again. If a fetched file is shorter than the copy already kept (a file cut short by a power cut), both are kept and a warning is logged |
| P7 | Checks on every answer | **The header must say `One Minute Report for WIDB`**; anything else, an error page for example, counts as a failed fetch. Lines dated another day (a clock reset to 1970, say) are dropped and counted, as future times are today (E5) |

## 6. What gets built (sketch)

**Requirements (PRD v2.0; existing IDs stay as they are):**

- **FR-ING-016 · Fetch over HTTP** (new, Must): fetch a remote CDP's files from its web page on the schedule in T6,
  check them (P7), keep the latest copy of each day (P6), and record each attempt. Tailscale in the compose (§4.2).
- **FR-ING-017 · Contact periods and gap causes** (new, Must): log each period without contact. When contact
  returns, fetch the missed days and record the cause of every gap minute (§3.1).
- **FR-ING-002 · Parsing** (changed): WIDB's field positions, the 11 fields of station `21`.
- **FR-ING-001, -007, -013** (changed): for a fetched CDP, "share" means the web page; probes per P3; health shows
  the last fetch, its age and the contact state.
- **FR-ING-008, -009** (changed): the same readers on WIDB's copies. The alarm names `DCPA_…` map to Runway 21.
- **FR-ING-015 · AFTN** (changed): only for systems that use AFTN (T2).
- **FR-KPI-003** (changed): "waiting for data" (P1). **FR-KPI-009** (changed): the gap causes.
- **FR-DSH-003, FR-DSH-010** (changed): contact on the CDP panel; the items in T9 and P2.
- **FR-RPT** (changed): WIDB's reports without AFTN (T3).
- **FR-EXP-001 · Monthly PDF** (changed): WIDB's PDF lists the gaps with their causes, and the minutes still waiting
  (P1).
- **FR-REG** (seed): system `WIDB-CAT1`, site Runway 21, its sensors and mandatory fields as WIDN's (T1, T4).
- **§17.2, H-5, decision F4b** (changed): "AWOS web page over Tailscale" instead of "share over Tailscale/VPN".

**Data:** migration 0015: the system type and WIDB's registry rows, a `cdp_contact` table (one row per period:
CDP, from, to), and the cause of each gap minute. Nothing existing is dropped (NFR-OPS-002).

**Screens to approve from screenshots before building**, on WIDB's real data:
- the Overview with both systems;
- WIDB's dashboard: normal, and "No connection since *hh:mm*: possibly a power cut or an internet outage" with
  minutes waiting;
- the outage breakdown with causes;
- WIDB's Reports without AFTN;
- the Problems items;
- WIDB's monthly PDF.

## 7. Out of scope

- The hourly, daily and sensor logs, and the folders the web page doesn't serve (clicom, FTPTransaction, mitre,
  voice).
- A file share, a Windows account or Remote Desktop for SIMOLA.
- Anything written to the AWOS: SIMOLA stays read-only towards it.
- Starlink's own statistics. The cause of a gap comes from the files only.
- The AFTN log (T2) and TAF: two TAF files exist; TAF is read if present, as on WIDN.

## 8. Questions for the station (not blocking)

- **Q1:** What happens at the station at about 20:30 WIB? Four short gaps of 5–6 minutes started at 13:30–13:31
  UTC: 12 October, 3, 16 and 25 November.
  **Looked at closer (2026-12-10, the Product Owner asked whether the minutes show `////` or are skipped):** the
  lines are skipped. The times jump, e.g. 13:29 to 13:35 UTC, and right after each gap the density altitude (DA)
  shows `/////` for 3–4 minutes while every other field is normal. The same pattern follows 126 of the 137 short
  gaps (1–30 minutes, 481 minutes in all) since 1 May 2025, at many times of day; 9 of them started at about
  20:30 WIB. DA being blank afterwards only shows that data had just come back, not where it stopped.
  **The CDP's own alarm log** (written only on days with alarms: 69 days, the last 13 Oct 2026) splits them. On
  those days, 30 of 57 short gaps came with the CDP itself logging `DCPA_Missing`, "DCP 21 Communication Error -
  check connections", about 3.5 minutes in: the CDP was running and had lost the DCP. The other 27 have no alarm;
  most last 1–3 minutes, shorter than the alarm takes. The 20:30 WIB gap on 12 October lasted 6 minutes with no
  alarm at all: the CDP wrote neither lines nor an alarm, as if it had stopped itself.
  **Product Owner (station staff), 2026-12-10:** "there's a problem with the CDP itself". Still to check at the
  station: the CDP's Windows event log for restarts and scheduled tasks around 13:30 UTC on 12 Oct, 3, 16 and
  25 Nov, and the connection between the DCP and the CDP for the gaps with `DCPA_Missing`.
  **For SIMOLA:** these minutes count as lost either way (no data). Only the cause shown changes. A CDP that stops
  while its web page stays up showed as "DCP or sensors down"; if its web page goes down too, SIMOLA has no contact
  and the minutes showed as "Airport power down", which would be wrong (the CDP's UPS should carry it through a short
  power cut). **Decided (T12, Product Owner, 2026-12-10):** the two causes are reworded, "Power cut or CDP stopped"
  and "DCP or its connection to the CDP down" (ID "Listrik padam atau CDP berhenti", "DCP atau koneksinya ke CDP
  terputus"). Wording only; PRD v2.1.
- **Q2:** Does the CDP's clock reset after a long power cut? One alarm file is dated 1 January 1970 (P7 guards
  against it either way). **Closed (Product Owner, 2026-12-10):** ignore it.
