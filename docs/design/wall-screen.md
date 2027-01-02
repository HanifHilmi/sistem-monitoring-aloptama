# SIMOLA design: the wall screen

**Status:** decided, 2027-01-02 [D:WALL]. The Product Owner approved four drawings made with production's figures: all
normal, two faults, a small fault without a sign-in, and the screen without new data. PRD v2.44 (FR-DSH-015).

## What was wrong (production, 2027-01-02)

`/wall` was AWOS CAT.III's board without its menu. On a 1920 × 1080 screen most of its text was 13 to 14 px, a fault was
only a count in a corner, Tambelan and AWS Digi weren't on it, there was no clock, and when the screen lost its
connection the last figures simply stayed.

## Decisions

**One place per system.** A reader learns where each system stands and sees a change before reading a word. So nothing
moves: no carousel, and the order never depends on what is wrong. Up to four systems share one row; five or more take two.

**Colour means "wrong now".** `splitProblems` in `frontend/src/utils/wall.ts` keeps the list of what stays quiet. A
column that is amber for months because of an overdue calibration teaches people to ignore amber. A problem the list
doesn't know counts as wrong now.

| On the screen | Where it comes from |
|---|---|
| State, problems, since when | the Problems of every system, read every 30 s by the app's shell (FR-DSH-010) |
| CDPs, components | the same read's status; a system without contact has hollow marks, as its sensors are unknown and not broken |
| SLA, OLA, days | the systems every minute, the days every 5 minutes |
| METARs, network lines, AFTN | every minute, for signed-in users only |

**The clock is SIMOLA's.** Each answer carries its time, and the screen shows that plus what has passed since. A TV's own
clock may be minutes off.

**Silence is never green.** The screen knows when it last got an answer. After 2 minutes one system's place, or the whole
screen, says so. A lamp at the foot is red only when it is a listed problem, so the foot and the counter agree.

**Sizes.** `html.wall-all` sets 1rem to 1/120 of the screen's width (16 px on 1920), or less when the screen is lower than
16:9, so the drawing scales to any TV. When a place holds more than fits, `useFit` makes its details smaller in steps
to 80 %, and only then its head. An upright screen stacks the systems and shares out its height; a phone scrolls.

**Routine reports come every 30 minutes** at both stations; in three weeks of both only one gap was longer than 40
minutes. So a METAR older than 45 minutes is late.

## Using it

Open `https://<SIMOLA>/wall` in the TV's browser, full screen (F11). For the METARs and the network lines sign in first
with a Viewer's account at `/login?next=/wall`. The screen's own reading keeps that session in use, but every session ends
after 7 days at the latest, and the screen then falls back to the public view until someone signs in again.
`/wall/WIDN-CAT3`, `/wall/WIDB-CAT1` and `/wall/DIGI-AWS` show one system's board of the month.

## The web container's passwords

The same release takes the passwords out of the web container. Coolify passes every variable of the application to every
container, and this container is the one the internet reaches. It only serves files and passes requests on. Its
`environment` in `docker-compose.yml` sets each of them to the word `none`: an empty value would be filled in again by
Coolify, and a fixed word is neither stored nor changed by it. `tools/security_check.py --containers` lists by name what
the container still holds. PRD v2.45 does the same for every other container, each with only what it needs.
