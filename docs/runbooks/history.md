# Runbook: load, reprocess and verify history

Admins can also start reprocess and recompute jobs in **Admin → Jobs** ([admin.md](admin.md)).
All commands below run inside the worker container. In Coolify use *Terminal → worker*, or on the host:
`docker exec -it <worker-container> <command>`.

## First load (FR-ING-011)

```bash
simola load-history          # enqueues one reprocess job: coverage start (2025-12-24) .. today
simola jobs                  # watch progress; newest days are loaded first
```

The job rebuilds every day from both CDPs' files and stores the daily rollups. It is idempotent: running it again changes nothing.

## Reprocess a range (e.g. after a share outage)

```bash
simola reprocess --from 2026-11-02 --to 2026-11-03
```

- Rows missing from an **existing** file are removed.
- A **missing** file is skipped without deleting anything.
- Only one reprocess job can be queued or running at a time.

## Recompute figures only

```bash
simola recompute --from 2026-01-01 --to 2026-10-31
```

## Verify (acceptance SM-1 / SM-2)

From a machine that can read the shares and reach the API:

```bash
python3 tools/recount.py --cdp1 /mnt/<cdp1-share-mount> --cdp2 /mnt/<cdp2-share-mount> \
    --api http://<web-container-address>:8080 --month 2026-09 --month 2026-10 --daily
```

Every figure must match exactly (exit code 0). The script shares no code with SIMOLA. It compares 24 figures (SLA,
each CDP's data flow, every component) per month (SM-1) and, with `--daily`, for every completed UTC day (SM-2:
each day's stored minutes equal the minutes present in either CDP file); a day that differs is named, ready for
`simola reprocess`. Today is left out because its file is still growing. Run it on the host against the web
container's address ([testing.md](testing.md) shows how to find it): staging's hostname is behind Access, and
Cloudflare refuses scripts that send Python's default User-Agent.

## After the reader fix of 2026-11-05

Present weather was cut to 6 characters ("VCTS DZ" stored as "VCTS D") and the lightning text to 32. The reader
now takes present weather at its full 10 characters and the lightning text to the end of the line. Rows already
stored keep the cut text until their days are reprocessed:

```bash
simola load-history          # rebuilds every day from the files; figures do not change
```

## After the wrong-clock rule of 2026-12-22

When the AWOS clock jumps back more than 5 minutes onto minutes already read, SIMOLA now keeps the first readings and
leaves the wrongly dated lines out (PRD E25). Days read before the rule keep the wrong readings until they are
reprocessed. In all files up to 22 December 2026 that is two days at WIDN and one at WIDB:

| Day (UTC) | What changes | Left out |
|---|---|---|
| 2026-06-29 | 13:01–13:26 get their real readings back at all three sites, on both CDPs. 14:01–14:26 stay missing | 26 lines per CDP |
| 2026-02-16 | 03:07 gets its own reading back on CDP1. CDP2's stray line repeats the same values, so nothing changes there | 1 line per CDP |
| 2025-09-23, WIDB | 01:08 gets its own reading back. The clock ran about seven hours ahead from 09:04 to 13:08, so those minutes stay missing | 1 line |

```bash
simola reprocess --from 2026-06-29 --to 2026-06-29 --sources minutes
```

```bash
simola reprocess --from 2026-02-16 --to 2026-02-16 --sources minutes
```

```bash
simola reprocess --system WIDB-CAT1 --from 2025-09-23 --to 2025-09-23 --sources minutes
```

- **WIDB's day needs PRD v2.14 or later.** The rule as first written (v2.12) left out 418 good lines of that day too:
  1,019 minutes instead of 1,191.
- No availability figure changes: 29 June stays at 1,414 of 1,440 minutes (98.19 %), 16 February at 1,432 (99.44 %),
  WIDB's 23 September at 1,191 (82.71 %).
  Charts, exports and data-quality checks for those minutes do change.
- The job's log names the lines left out, for example `CDP1:wrong-clock-lines=26`.
- To find a later case, look for "AWOS clock wrong, lines left out" in the worker's log. Health counts the lines as
  parse warnings.

## After the rain unit fix of 2026-12-22

The AWOS writes the rain value `RA` in tenths of a millimetre. SIMOLA read it as whole millimetres, so the rain stored
before this release is 10 times too high at WIDN and WIDB (PRD v2.13). The release reads it right from its first
cycle, which also corrects the current day. Older days stay wrong until they are read again. Run these one after the
other, each when the one before is `done` (`simola jobs`), with today's date after `--to`:

```bash
simola reprocess --from 2025-12-24 --to <today> --sources minutes
```

```bash
simola reprocess --system WIDB-CAT1 --from 2025-05-01 --to <today> --sources minutes
```

- **Time:** about 40 minutes for each of the two, measured on staging on 2026-12-22. The newest days come first. Until
  the job reaches a day, its rain is still 10 times too high, so a chart over many days can show both.
- **Disk:** the job unpacks the compressed history it rewrites. On staging the database grew from about 0.6 to 2.1 GB.
  The compression policy, every 12 hours, packs it again; keep 3 GB free.
- **WIDB is read from the copies SIMOLA keeps**, so nothing is fetched from Tambelan. Don't use `load-history` for it:
  that fetches every file again.
- **Running it twice is safe:** each run writes the file's value. Nothing is divided.
- These runs also cover the three wrong-clock days, so the commands of the section above aren't needed as well.
- No availability figure changes. Check with the recount (Verify, above) and one hour: Runway Middle at
  2026-09-27 08:00 UTC reads **68.2 mm**.
- **Rules:** the limits of `RA` range rules were divided by 10 by the release itself (migration 0019). Set new ones in
  millimetres: 100, not 1000. The job clears the stored rule statistics, so the proposed values follow the new unit.
- **1-minute CSV files downloaded before the fix** hold tenths under the heading `RAIN.RA (mm)` or `PWX.RA (mm)`: the
  time each file was made is in its last column.
- **After going back to the release before this one** and forward again, reprocess the days in between: that release
  writes tenths.
