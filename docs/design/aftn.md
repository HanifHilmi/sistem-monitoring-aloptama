# SIMOLA design: AFTN check (proposed release R3.12)

**Status:** D1–D8 decided by the Product Owner on 2026-11-29 as recommended (§3), and D9 on 2026-11-30 after a run over both CDPs' real logs (§3.1). All written into PRD v1.9. Screens approved on sample data on 2026-11-30, and the D9 changes to them on 2026-12-09.
Screens are drafted on sample data for approval. After that come the build, then staging and production, each
with its own approval.
**Source:** PRD v1.8: §5.4 (roles), §7.4 (FR-ING-009, FR-ING-010), §7.6 (FR-DSH-010), §7.8 (FR-RPT), §7.9
(FR-EXP-001). Facts in §2 come from a read-only study of CDP1's files from 24 December 2025 to 29 November 2026.

SIMOLA shows every report the AWOS **issued** (FR-ING-009, FR-RPT). It does not show whether the AWOS **sent** the
report over AFTN. The AWOS alarms cover only a broken connection to the message switch. This release adds the
missing check: **for each issued report, was it handed to AFTN, when and by which CDP?** It also puts a warning on
the Problems panel when issued reports are not going out. No availability figure changes.

---

## 1. Why

From **2 November 01:57 to 5 November 10:29 UTC (2026)**, CDP1 issued 365 reports that do not appear in its AFTN
log. There is no AFTN file at all for 3 and 4 November. The AWOS raised **no AFTN alarm** in those 3.4 days, and
CDP2's AFTN log is empty for those days too. Nobody looking at SIMOLA, or at the AWOS alarms, could have seen it.
We don't know yet whether the reports went out some other way, for example sent by hand (§6, question Q1).

## 2. What the files show (verified)

**The AFTN log.** Each CDP writes `reports/AFTN.<date>.log`, one file per UTC day of sending, with no header lines.
The control characters are written out as text, so each message looks like this:

```
(0x1)MCA001                        start, channel ID: MCA + a 3-digit number
GG WIDNZTZA                        priority and addressee(s)
280028 WIDNYMYX                    filing time (DDHHMM, UTC, to the minute) and originator
(0x2)SAID32 WIDNYMYX 280030        bulletin heading
METAR WIDN 280030Z VRB02KT 9999 SCT018 28/26 Q1014 NOSIG=
(0xb)(0x3)                         end
```

- **Headings:** METAR and MET REPORT go under `SAID32`, SPECI and SPECIAL under `SPID32`, TAF under `FTID32`. A TAF
  repeats its bulletin heading in the text. 135 routine METARs (about 12 a month) were sent under `SPID32`, the
  SPECI heading. That is an observer's mistake (Q3); such messages are marked since D10.
- **Text:** usually one line. 2.9% of messages run over 2–5 lines. The AWOS's own notes, e.g. `(04)`, are not sent.
- **Addresses:** from 28 December 2025 on, every message from CDP1 has priority `GG`, addressee `WIDNZTZA` (3 went
  to `WIDNYFYA`) and originator `WIDNYMYX`. The first files, 24–26 December 2025, used test addresses (`XXXXXXXX`),
  a different channel ID (`AWI`) and test SYNOPs. They look like commissioning.
- **Channel numbers** restart at 001 every day on most days but are not reliable. On 18 of 338 days they don't
  restart, jump, or repeat a number. So a gap in the numbers can't be the main signal. Matching texts (below) is.
- **CDP2** has an AFTN log on only 6 days. Its messages still carry the test originator `XXXXYYYY` and the channel
  ID `AWI`. If CDP2 ever takes over sending, its messages may go out with a wrong originator (Q4).
- **Timing:** when a report is sent, its filing time is within 2 minutes of the time it was issued, every time. So
  lateness is not the problem. **Not being sent is.**
- **Not shown:** the log records what the AWOS handed to AFTN, not whether the message switch or the recipient got
  it. There are no acknowledgements in it. The `AMHS` folder is empty.

**Matching issued against sent** (texts compared without spaces, notes or the TAF heading; CDP1's report logs):

| | Reports issued | Not found in the AFTN log |
|---|--:|--:|
| All days | 37,835 | 838 (2.2%) |
| 26–28 Dec 2025 (commissioning) | 323 | 323 |
| 2–5 Nov 2026 (the gap in §1) | 365 | 365 |
| All other days | 37,147 | **150 (0.4%)**: 129 of them AUTO; 69 MET REPORT, 48 SPECIAL, 27 METAR, 6 SPECI |

About half of the 150 were issued between midnight and 08:00 WIB. Whether AUTO reports at night are meant to be
sent is a question for the observers (Q2).

**Alarms in SIMOLA:** `AFTNSocketFailedPortConnectionWarning` was raised 10 times (24 Dec 2025 – 8 Oct 2026) and
`AFTNSerialFailedPortConnectionWarning` once. Neither was raised during the November gap.

## 3. Decisions (Product Owner, 2026-11-29)

| # | Question | Decision |
|---|---|---|
| D1 | Which reports are checked | **All five kinds: METAR, SPECI, MET REPORT, SPECIAL, TAF**, AUTO included. AUTO reports that weren't sent are shown as not sent and marked AUTO, so they can be told apart (AUTO reports are meant to go out too: Q2, answered 2026-12-10) |
| D2 | When a report counts as "not sent" | **No matching message 10 minutes after it was issued.** Until then it shows "waiting". The longest delay seen is 2 minutes. If the AFTN log couldn't be read, the status is "unknown", never "not sent" |
| D3 | What counts as a match | **The same text (ignoring spaces), filed by either CDP between 5 minutes before and 30 minutes after the report was issued.** Sending crosses midnight into the next day's file, so the reader checks both days |
| D4 | Problems panel | **Warning (Major):** "*n* reports not sent over AFTN in the last 24 hours", linking to them. **Critical:** "AFTN: nothing sent since *hh:mm*", when two issued reports in a row were not sent and nothing was sent after them. In the November gap the first two unsent reports were issued at 01:57, so this would have shown at about 02:08 |
| D5 | Who sees it | **Viewer and Admin.** The public keeps seeing the reports but not their AFTN status or the Problems item. It's an operational fault, like the alarm count (OPEN-13). Since 2027-01-01 an application with a key for the reports reads the status too, and whether the connection sends (PRD v2.39, FR-INT-006), but not a day's messages |
| D6 | History | **Load all of it** (since 24 Dec 2025) with a reprocess job that an Admin starts on staging and then production. The commissioning days show as they are |
| D7 | Monthly PDF | **Add one line:** "Reports sent over AFTN: *x* of *y* (*p*%), longest gap *from–to*". Could be left out |
| D8 | Order | **R3.12 before Tambelan.** Tambelan is waiting for the sample files and an account anyway. If Tambelan's MetObserver keeps the same log, the same check comes with Tambelan's phase |
| D9 | One CDP sends (2026-11-30) | **AFTN goes out from one CDP only: the default CDP, CDP1.** CDP2 sending anything means something is wrong. So only reports the default CDP logged are checked; a report only CDP2 logged shows "not checked" and is left out of the counts, the Problems panel and the PDF. A message filed by CDP2 is a fault: Major item "*n* AFTN messages sent from CDP2 in the last 24 hours". Only the default CDP's log has to be read for "not sent" (a dead CDP2 share no longer turns reports "unknown") |
| D10 | Wrong headings (Q3, 2026-12-11) | **Marked, still counted as sent.** A message whose heading belongs to another kind of report is marked "wrong heading" on the day's AFTN messages (with a filter, "Only wrong headings") and on its report's AFTN status, for Viewers and Admins. The rule goes by the heading's first two letters, the WMO data type: `SA` for METAR and MET REPORT (`SAID32` here), `SP` for SPECI and SPECIAL (`SPID32`), `FT` or `FC` for TAF (`FTID32`). Other texts, such as the commissioning days' test SYNOPs, are not judged. On production's log up to 10 Dec 2026 this marks the 149 routine METARs under `SPID32` (on 93 days, 3 Jan – 7 Dec 2026) and the commissioning test messages under `ZZZZZZZZ` (24–27 Dec 2025); every SPECI, SPECIAL, MET REPORT and TAF carries its own heading. No Problems item and no PDF line |

### 3.1 What the run over both CDPs showed (2026-11-30)

SIMOLA's own parser and rules over both CDPs' logs, 24 Dec 2025 – 29 Nov 2026 (read-only). The study in §2 read
CDP1's report logs only.

| Reports | Total | Sent | Not sent |
|---|---|---|---|
| Logged by CDP1 (alone or with CDP2) | 38,013 | 37,166 | 847 |
| Logged only by CDP2 | 4,599 | 60 | 4,539 |

CDP2 writes reports of its own (4,373 of them AUTO), and it has an AFTN log on only 6 days: 24–27 Dec 2025 during
commissioning (test addresses), and one message each on 27 May 2026 22:29 (METAR) and 8 Oct 2026 15:58 (MET REPORT),
sent to the real address `WIDNZTZA` under the test originator `XXXXYYYY` while CDP1 was sending too. Counting CDP2's
own reports would show about 13 "not sent" a day. Among the reports CDP1 logged, the longest run not sent is
2 Nov 01:57 – 5 Nov 10:29 UTC (369 reports, counting those both CDPs logged).

## 4. What gets built (sketch)

**Requirements (PRD v1.9; existing IDs stay as they are):**

- **FR-ING-015 · AFTN log ingestion** (new, Must): read `reports/AFTN.<date>.log` from both CDPs on the report
  reader's schedule (today's file, and yesterday's for the first hours of the day). Store each message with its
  CDP, channel ID, priority, addressees, originator, filing time, heading and text, exactly as logged.
- **FR-ING-010 · Reprocess jobs** (changed): a new source, "AFTN".
- **FR-RPT-005 · AFTN status per report** (new, Must): each report in Latest and the daily archive shows "sent
  *hh:mm* · CDP1 · MCA012", "waiting", "not sent" or "unknown". The archive can be filtered to "not sent". A day
  shows "*x* of *y* sent".
- **FR-RPT-006 · AFTN messages of a day** (new, Should): the day's messages as logged, with their headings, and
  any message that matches no issued report.
- **FR-DSH-010 · Problems panel** (changed): the two items in D4.
- **FR-EXP-001 · Monthly PDF** (changed, if D7 is yes): the AFTN line.
- **§5.4 roles:** a new row for the AFTN status (D5).

**Data:** one new table, `aftn_message` (one row per CDP and message, never edited), added by migration 0014.
Nothing existing is dropped (NFR-OPS-002). A match key, the text without spaces or notes, is computed the same way
for reports and messages. The status is worked out when the page asks for it. Nothing is copied into
`report_entry`, so a reprocess or a late file just changes the answer. About 110 messages a day per CDP, so the cost
is small.

**Screens to approve from screenshots before building:** a report row with its AFTN status, a day's summary and
the "not sent" filter, the day's AFTN messages, the Problems panel items, and the PDF line.

## 5. Out of scope

- Delivery or acknowledgement by the message switch or the recipients (not in the files).
- Sending, resending or editing anything: SIMOLA stays read-only towards the AWOS.
- Notifications other than the Problems panel (PRD D1).
- SYNOP, ATIS and the other report files (PRD §6.5).
- Checking channel numbers or addresses for mistakes (§2, Q4). They're shown, not judged. Headings are checked
  since D10 (Q3).

## 6. Questions for the station (not blocking)

- **Q1:** What happened to AFTN from 2 to 5 November? Were reports sent another way?
  **Answered (Product Owner, station staff, 2026-12-10):** a fault in the AWOS's connection to AFTN. The reports
  really didn't go out, so "not sent" is right.
- **Q2:** Should AUTO reports issued at night go out over AFTN? 129 of the 150 unsent reports on normal days were
  AUTO. **Answered (2026-12-10):** yes, AUTO reports are sent over AFTN too. An AUTO report that wasn't sent counts
  as not sent and stays marked AUTO (D1, unchanged).
- **Q3:** Should a routine METAR ever go under the SPECI heading `SPID32`? It happened 135 times.
  **Answered (2026-12-10):** no. It's an observer's mistake when sending, not intended. Such messages are marked
  "wrong heading" since 2026-12-11 (D10).
- **Q4:** CDP2's AFTN settings still have the test originator `XXXXYYYY`. Should a technician correct it? It sent
  two real messages under it (27 May and 8 Oct 2026, §3.1). **Answered (2026-12-10):** CDP2 no longer sends over
  AFTN; for now everything goes out from CDP1 only (as D9). No change now. If CDP2 is ever set to send again, its
  originator has to be corrected first. (The user dates the change to after 5 October; the log's last CDP2
  message is on 8 October.)
