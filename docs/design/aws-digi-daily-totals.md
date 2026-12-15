# AWS Digi: a corrected rule for the daily totals

**Approved by the Product Owner on 14 December 2026, all four decisions as recommended (section 5).** Recorded as D12–D14
in [aws-digi.md](aws-digi.md) and in FR-DSH-014 of the PRD (v2.7). "Shown now" below means before this change.

## 1. The problem

SIMOLA takes a day's rain, sunshine, radiation and evaporation from the server's own running totals. The rule was
checked on 41 days of November and December 2026. With the whole history loaded (858 days with sensor readings,
8 August 2024 to 13 December 2026), three of its assumptions turn out to be wrong:

| What the rule assumes | What the server does | Effect |
|---|---|---|
| After a gap of more than 5 minutes, the totals start again from zero | Sometimes they carry on, or come back a few minutes later | Part of the day is counted twice: 21.2 hours of sunshine on 2 March 2025 |
| Without such a gap, the totals never start again | Sometimes the server restarts in under 5 minutes, or without losing a minute | Everything before the restart is lost: 0.0 hours of sunshine on 20 September 2024, when there were 9.8 |
| The 00:00 row holds the whole day's evaporation | In that row the server has already moved to the new day's starting level, so only the rain is left | Evaporation is wrong on nearly every day: 0.0 mm on 2 January 2025, when it was 4.3 |

**Rain, sunshine or radiation changes on 83 of the 858 days, and 44 of those are clearly wrong today** (by 1 mm,
1 hour or 20% or more). The minute data, the availability figures and the maximum and minimum temperatures are not
affected.

## 2. The proposed rule

The day stays the same: from 00:01 to 00:00 the next day, UTC.

| Value | Rule | Agreement with the server on ordinary days |
|---|---|---|
| **Radiation** | The sum of the 1-minute solar radiation readings | 95% of days within 0.25%, the largest difference 4.3% |
| **Sunshine** | The number of minutes with 120 W/m² or more. This is how the server counts it too | 95% of days within 0.04 hours, the largest difference 0.14 |
| **Rain** | The sum of the minute-to-minute rises of the server's total. A fall is a restart and takes nothing away. A rise of more than 5 mm a minute isn't rain and is left out, unless it brings the server's total back to SIMOLA's | Equal on every ordinary day |
| **Evaporation** | The fall of the pan's level from 00:00 to the next 00:00, plus the rain. A change of more than 3 mm in 5 minutes beyond the rain means the pan was filled or drained, and is left out. A result below zero shows as 0.0, as on the server | Not comparable, as the server's own closing value is wrong |

**Evaporation shows as "not available"** when the pan is nearly empty (under 10 mm) or full (105 mm or more) at any
time that day, or when there is no level reading at either 00:00.

**Missing minutes add nothing.** A gap makes radiation and sunshine slightly low, and the day's row already says how
many minutes are missing. Nothing is estimated.

## 3. Evaporation stops on 9 April 2026

Until 8 April 2026 the new rule gives a value on 561 of 609 days, with a median of 4.1 mm a day, which is normal for
a pan in this climate. A single day is accurate to about 1 or 2 mm, because the level reading itself wavers by that
much, and less on days of heavy rain.

**From 9 April 2026 there is no usable value on any day.** Until then the level was between 10 and 100 mm 97% of the
time. Since 10 April it has been there 0.1% of the time: it reads under 10 mm, or over 100 mm, and jumps from one to
the other within minutes. The change came at 01:43 UTC on 9 April, when the level fell from about 100 mm to 7 mm in two
minutes. What SIMOLA shows for those days is mostly the rain: 20.6 mm of "evaporation" on
9 December 2026 is that day's 20.6 mm of rain. This needs a look at the pan and its level sensor (question Q3 in
aws-digi.md).

| Month | Median shown now (mm/day) | Median with the new rule | Days not available |
|---|---|---|---|
| 2024-08 | 2.4 | 4.0 | 3 of 24 |
| 2024-09 | 0.4 | 4.0 | 1 of 30 |
| 2024-10 | 1.9 | 3.8 | 0 of 31 |
| 2024-11 | 6.8 | 3.5 | 4 of 30 |
| 2024-12 | 0.1 | 3.7 | 0 of 31 |
| 2025-01 | 1.0 | 4.0 | 4 of 31 |
| 2025-02 | 0.1 | 4.3 | 2 of 28 |
| 2025-03 | 4.0 | 4.1 | 6 of 31 |
| 2025-04 | 1.5 | 4.1 | 2 of 30 |
| 2025-05 | 1.8 | 3.9 | 2 of 31 |
| 2025-06 | 0.2 | 4.3 | 1 of 30 |
| 2025-07 | 0.0 | 4.3 | 1 of 31 |
| 2025-08 | 0.2 | 4.3 | 0 of 31 |
| 2025-09 | 2.0 | 3.6 | 2 of 30 |
| 2025-10 | 3.0 | 4.0 | 4 of 31 |
| 2025-11 | 3.2 | 3.8 | 5 of 30 |
| 2025-12 | 0.6 | 3.9 | 4 of 31 |
| 2026-01 | 0.0 | 4.8 | 1 of 31 |
| 2026-02 | 0.0 | 4.3 | 3 of 28 |
| 2026-03 | 0.0 | 5.0 | 2 of 31 |
| 2026-04 | 6.0 | 3.6 | 23 of 30 |
| 2026-05 | 9.2 | not available | 31 of 31 |
| 2026-06 | 1.6 | not available | 30 of 30 |
| 2026-07 | 0.2 | not available | 31 of 31 |
| 2026-08 | 0.0 | not available | 31 of 31 |
| 2026-09 | 0.0 | not available | 30 of 30 |
| 2026-10 | 0.0 | not available | 31 of 31 |
| 2026-11 | 6.4 | not available | 30 of 30 |
| 2026-12 | 0.1 | not available | 13 of 13 |

## 4. Two fixes that go with it

- **15 April 2026:** the server added six columns at the end of its rows at 00:33 UTC, under the old header. SIMOLA
  skipped the 1,407 longer rows. It would read the columns it knows from such a row, and the day becomes complete
  (1,440 of 1,440 minutes). It is the only such day in the history.
- **Start of AWS Digi's figures:** the first sensor reading is on 8 August 2024 at 02:23 UTC. Before that, the files
  are blank or don't exist. Starting the figures there, instead of on 1 August, removes a week that counts as missing.

## 5. Decisions

| # | Question | Decision (as recommended) |
|---|---|---|
| T1 | Use the rules in section 2 for rain, sunshine and radiation? | Yes |
| T2 | Use the evaporation rule, with "not available" for a pan that is nearly empty or full? | Yes. Otherwise the board keeps showing rain as evaporation |
| T3 | Minutes confirmed as bad: today one bad minute makes the whole day's total "not available" (P9). Radiation and sunshine can now leave out just those minutes, as the temperatures do | Leave them out and show how many. Rain and evaporation stay "not available" |
| T4 | Start AWS Digi's figures on 8 August 2024 at 02:23 UTC? | Yes |

## 6. How it was checked, and what wasn't

- The rules ran on every minute of the server's files, with a reader that shares no code with SIMOLA.
- **Sunshine** was worked out a second way, from the small rises of the server's total. The two agree within 0.3 hours
  on all 858 days.
- **Rain** was compared with the server's separate "last hour" figure. On the days where they differ by more than
  0.4 mm, the minutes show why: a restart also clears the "last hour" figure, or takes it back to an earlier count.
- **Radiation** has no second source on the days with a restart, as the server's total is unreliable for hours
  afterwards. The rule rests on its close agreement on the ordinary days.
- On 13 days, more than 10 daylight minutes have a blank radiation reading (at most 185, on 11 January 2025). Their
  radiation and sunshine are too low by that part.
- Impossible readings stay in until someone marks them as bad: 62.7 °C and −41.9 °C on 24 August 2026, for example.

## 7. Every day that changes

Shown now → with the new rule. An empty cell means no real change. A day is listed when its rain changes by 0.2 mm or
more, its sunshine by 0.3 hours, or its radiation by both 5% and 50 J/cm².

| Day | Rain (mm) | Sunshine (h) | Radiation (J/cm²) |
|---|---|---|---|
| 2024-08-08 |  | 7.4 → 7.1 | 1,156 → 1,607 |
| 2024-08-09 |  |  | 1,865 → 1,674 |
| 2024-08-10 | 9.8 → 16.4 | 0.0 → 8.5 | 0 → 1,097 |
| 2024-08-11 |  |  | 1,089 → 996 |
| 2024-08-19 |  | 17.2 → 7.9 | 2,745 → 1,559 |
| 2024-08-25 |  |  | 1,051 → 780 |
| 2024-08-30 |  | 9.3 → 9.9 | 1,914 → 1,732 |
| 2024-09-01 |  | 0.8 → 9.7 | 154 → 2,200 |
| 2024-09-02 |  |  | 2,021 → 1,857 |
| 2024-09-03 |  | 8.8 → 9.8 | 1,575 → 1,806 |
| 2024-09-07 |  | 16.2 → 10.0 | 3,493 → 2,314 |
| 2024-09-09 | 0.4 → 29.8 | 0.0 → 6.0 | 16 → 694 |
| 2024-09-12 |  | 0.2 → 9.7 | 66 → 1,539 |
| 2024-09-13 |  | 19.9 → 10.0 | 4,604 → 2,225 |
| 2024-09-20 |  | 0.0 → 9.8 | 8 → 1,944 |
| 2024-09-24 |  |  | 1,383 → 1,230 |
| 2024-09-25 |  |  | 1,300 → 1,224 |
| 2024-09-29 |  | 8.3 → 8.7 | 1,888 → 1,660 |
| 2024-10-08 | 0.0 → 0.6 | 0.4 → 9.9 | 86 → 1,558 |
| 2024-10-16 |  |  | 2,129 → 1,733 |
| 2024-10-19 |  | 1.6 → 8.0 | 274 → 1,318 |
| 2024-10-20 |  | 2.8 → 9.2 | 454 → 1,479 |
| 2024-10-21 |  | 3.7 → 9.6 | 719 → 1,981 |
| 2024-10-23 | 0.0 → 1.0 | 3.7 → 10.0 | 924 → 1,524 |
| 2024-10-25 |  | 0.6 → 10.6 | 99 → 2,016 |
| 2024-10-31 |  | 0.4 → 9.2 | 82 → 1,209 |
| 2024-11-07 |  |  | 2,111 → 1,221 |
| 2024-11-09 |  |  | 1,278 → 1,139 |
| 2024-11-13 | 71.0 → 75.0 | 7.0 → 7.8 |  |
| 2024-11-25 | 0.2 → 5.8 | 2.7 → 9.1 | 487 → 1,320 |
| 2024-12-03 | 5.6 → 5.8 |  | 1,209 → 1,115 |
| 2024-12-05 |  |  | 2,921 → 2,228 |
| 2024-12-06 |  |  | 2,468 → 2,005 |
| 2024-12-07 |  |  | 1,944 → 1,772 |
| 2024-12-08 | 0.0 → 7.4 | 8.3 → 9.7 | 6,562 → 2,406 |
| 2024-12-09 |  | 8.8 → 9.7 |  |
| 2024-12-10 |  | 7.1 → 9.0 | 928 → 1,408 |
| 2025-01-10 | 237.2 → 306.0 |  |  |
| 2025-01-11 |  |  | 464 → 405 |
| 2025-01-15 | 3.6 → 3.8 |  |  |
| 2025-01-17 | 71.0 → 71.2 |  |  |
| 2025-01-22 |  |  | 720 → 602 |
| 2025-01-26 |  | 9.2 → 7.0 |  |
| 2025-01-28 |  | 0.0 → 9.1 | 15 → 1,599 |
| 2025-02-01 |  | 19.4 → 9.7 | 4,083 → 1,966 |
| 2025-02-06 |  | 17.0 → 9.0 | 4,739 → 2,100 |
| 2025-02-11 |  |  | 2,272 → 1,933 |
| 2025-03-02 |  | 21.2 → 9.1 | 5,591 → 1,767 |
| 2025-03-04 |  | 3.9 → 10.1 | 1,145 → 2,197 |
| 2025-03-07 |  | 7.0 → 8.6 |  |
| 2025-03-09 | 162.6 → 87.6 | 3.9 → 3.2 | 497 → 361 |
| 2025-03-12 |  | 7.7 → 9.5 | 939 → 1,084 |
| 2025-03-16 |  |  | 1,897 → 1,508 |
| 2025-03-25 |  |  | 2,267 → 1,827 |
| 2025-03-26 |  | 20.4 → 10.2 | 4,263 → 1,984 |
| 2025-04-20 | 33.2 → 41.8 | 3.5 → 8.4 | 588 → 1,351 |
| 2025-04-24 | 0.4 → 0.2 | 15.4 → 9.1 | 2,022 → 1,240 |
| 2025-05-04 | 0.0 → 0.2 | 7.7 → 9.1 |  |
| 2025-05-07 |  |  | 2,164 → 1,928 |
| 2025-05-11 |  |  | 2,205 → 2,338 |
| 2025-06-08 |  | 9.7 → 9.3 |  |
| 2025-07-31 |  |  | 1,845 → 1,696 |
| 2025-09-01 | 25.8 → 26.0 |  |  |
| 2025-09-03 |  | 0.1 → 10.8 | 1,405 → 2,285 |
| 2025-10-07 | 21.6 → 21.8 |  |  |
| 2025-10-08 |  |  | 2,438 → 2,309 |
| 2025-11-16 | 0.6 → 0.4 | 15.5 → 5.3 | 2,973 → 917 |
| 2025-11-18 | 44.4 → 44.6 |  |  |
| 2025-11-22 | 3.0 → 3.2 | 3.2 → 9.2 | 519 → 1,205 |
| 2026-03-16 | 0.0 → 0.2 | 3.2 → 10.4 | 780 → 2,190 |
| 2026-03-21 |  | 0.1 → 10.6 | 34 → 2,351 |
| 2026-03-28 |  | 10.0 → 10.4 |  |
| 2026-04-05 |  |  | 49,204 → 1,483 |
| 2026-04-06 |  | 8.9 → 8.5 |  |
| 2026-04-15 |  | 8.2 → 7.8 |  |
| 2026-05-19 | 31.8 → 32.0 |  |  |
| 2026-06-03 |  | 8.4 → 9.2 |  |
| 2026-06-22 | 72.4 → 72.6 |  |  |
| 2026-09-27 | 113.0 → 113.2 |  |  |
| 2026-12-03 |  |  | 1,651 → 1,531 |
| 2026-12-04 | 52.2 → 52.6 |  | 913 → 817 |
| 2026-12-11 |  |  | 1,409 → 1,329 |
| 2026-12-13 |  |  | 1,581 → 1,449 |
