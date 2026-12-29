# SIMOLA design: supporting equipment

**Status:** design of 2026-12-29, answered by the Product Owner the same day (§8). Built on 2026-12-29 (PRD v2.31, FR-REG-008 and
FR-REG-009); on staging and production since 2026-12-29 (67b94ef). The list
itself is loaded on staging, and on production since 2026-12-29 15:15 UTC. Codes that can change and items that can be deleted (E3, E5):
on staging and production since the same day (PRD v2.32, 78ad6b7).
**Source:** a request from LOGTEK, the station's logbook application, of 2026-12-29. It says the Product Owner decided
there that SIMOLA becomes the only place where parts are edited for AWOS CAT.III, AWOS CAT.I and AWS Digi, and that
LOGTEK shows them read only and links to SIMOLA.

## 1. What is asked

1. SIMOLA keeps **19 pieces of equipment** it doesn't describe yet (20 with the one the Product Owner added): servers, client PCs, radio links, power. Each has
   the same part records as a sensor, with the history of replacements.
2. LOGTEK **reads them** with the key it already has.
3. **A link** opens one sensor or one piece of equipment, also after signing in, and read only for someone who isn't an
   Admin.

## 2. What SIMOLA has today

- 36 components (WIDN 21, Tambelan 6, AWS Digi 9), each with part records: maker, model, part number, serial number,
  firmware, installed, removed, and what replaced it. LOGTEK already reads the installed ones, for any day.
- Recorded so far: one part for each of WIDN's 21, none for Tambelan and AWS Digi. For 10 of WIDN's, the maker's name
  stands where the model belongs.
- Four of the 19 (WIDN's CDP1 and CDP2, Tambelan's CDP1, AWS Digi's server) are known only as the computers SIMOLA
  reads from: a code, without a maker, model or serial number. The other 15 don't exist in SIMOLA.
- No address opens one component. The records are edited on an Admin page that others can't open.

## 3. Proposal

| # | Topic | Proposal |
|---|---|---|
| E1 | A list of its own | Supporting equipment is kept apart from the sensors and **never counted**: not in SLA, OLA, uptime, availability, validity, laik operasi or the Problems panel. WIDN stays 21 components, Tambelan 6, AWS Digi 9 |
| E2 | What each one has | A code, a name, a place (one of the system's sites, or *Server & Client*), an in-service period, notes, and part records like a sensor's |
| E3 | The code | **Can be changed** (v2.32; it was permanent in v2.31). A link with an earlier code still opens the item, until another item of the system takes that code. LOGTEK's history hangs on the `id` instead, which never changes. The rules in §4 |
| E4 | Replacing | A new UPS is a **new part** of the same equipment. The old one stays in its history, and LOGTEK's history goes on |
| E5 | Admins only | Admins add, change, move, end and delete equipment (deleting since v2.32). One that is no longer used gets an end date, so its history stays; one recorded by mistake is deleted with its part records. One part record can be deleted too: the part it had replaced is installed again. The four that SIMOLA reads from can't be ended or deleted here, because SIMOLA still reads them. Every change is in the audit log, a deletion with the whole record |
| E6 | Where | *Registri dan metadata* gets a second tab, *Peralatan pendukung*, beside the sensors. *Buka* opens the item's own page (E8) |
| E7 | Who sees it | **Signed-in users only**, all of it: a list of the station's servers and links is not for the public. One exception since v2.33: the names in a saved topology (`topology.md`, T1). LOGTEK reads it with its key |
| E8 | One page for one item | Each sensor and each piece of equipment gets a page of its own, which is also the link (§5). An Admin edits there. A Viewer reads the same page: parts and history, for a sensor also its calibrations, without buttons. The page takes the place of today's side panel, with everything it can do, so records are edited in one place |
| E9 | For LOGTEK | A list `equipment` for each system, in the answer it already reads (§6). Nothing in the present answer changes |
| E10 | Start | The 20 are loaded with the names LOGTEK uses, without invented details. Maker, model and serial numbers are filled in by the team, or taken over once from LOGTEK if it has them |

## 4. Codes and part names

The 20 names and their codes are not in this document, because the repository is public and E7 keeps the list behind the
login. The Product Owner gets it separately, and it is loaded once from a private file, not by a migration.

A code is unique within its system: capitals, digits and hyphens, at most 20 characters, and never the code of a sensor
type. Names are the station's own and the same in both languages.

Part names the form offers, any other can be typed: *Main unit* for all; for a PC also *Monitor*; for a UPS *Battery*;
for a radio link *Radio* and *Antenna*; for solar power *Solar panel*, *Battery* and *Charge controller*.

## 5. The links

- A sensor: `/systems/WIDN-CAT3/sites/04/components/ATRH`
- Equipment: `/systems/WIDN-CAT3/equipment/UPS`

LOGTEK builds both from what it already knows. The place isn't in the equipment's address, so the link still works when
the equipment moves, and an earlier code still leads to it. Someone who isn't signed in comes to the sign-in page first and then to the item. An unknown code
says so and links to the system's page.

## 6. For LOGTEK

In `GET /api/integration/v1/laik?on=<day>`, for each system beside `components`:

```json
"equipment": [
  {
    "id": 3, "code": "UPS", "name": "UPS", "place": "server", "place_name": "Server & Client", "cdp": null,
    "in_service": true, "in_service_from": null, "in_service_to": null,
    "parts": [ { "role": "Main unit", "manufacturer": "…", "model": "…", "part_number": null,
                 "serial_number": "…", "firmware": null, "installed_on": "2024-03-12" } ]
  }
]
```

- `id` never changes and is never used again (v2.32): the one field to keep a history under. A deleted item is no longer
  in the list; entered again, it has a new `id`.
- `place` is a site's slug or `server`. `cdp` is the code of the computer SIMOLA reads from, for the four, otherwise
  nothing.
- `parts` are the ones installed at the end of the asked day, as for a component.
- Ended equipment stays in the list with `in_service: false`, as an ended component does.
- Left out, as today: notes, removal reasons and who entered anything.

LOGTEK asks every 15 minutes, so a change in SIMOLA shows there within a quarter of an hour.

## 7. How it is kept

- A new table for the equipment. A part record belongs either to a component or to a piece of equipment, never to both.
  The change only adds: the version before keeps working.
- The figures are counted from the components, and equipment isn't one, so no figure can change. A test compares them
  before and after.
- Later systems (AWS Lagoi, Pekan Arba, the rain gauges) can use the same list.

## 8. The Product Owner's answers (2026-12-29)

1. The drawings, E1 to E10 and the codes stand, with one more entry: a UPS at AWOS CAT.I. That makes 20.
2. **Who edits:** Admins only. All technicians sign in to SIMOLA as Admin, so there is no third role for records.
3. An entry that is a service rather than a device stays in the list, with a note and without parts.
4. After the release, before the list was loaded on production: codes and items must not be permanent, because the list
   exists to follow changes (v2.32). E3 and E5 say how.

## 9. What must be tested

- No figure, no laik operasi count and no problem changes when equipment is added, ended or replaced.
- LOGTEK's present answer stays the same apart from the new list, also for a past day.
- A visitor sees no equipment, on no page and in no answer. A Viewer sees everything and can change nothing.
- Both links for all three systems: signed in as Admin, as Viewer, and signed out. An unknown code.
- A renamed or moved piece of equipment keeps its link and its history, also with another code.
- A deleted one is gone from every list and answer, the audit log has it with its parts, and no figure moves.
