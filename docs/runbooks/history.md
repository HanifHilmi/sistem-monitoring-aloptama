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
reprocessed. In WIDN's files from 24 December 2025 to 21 December 2026 that is two days:

| Day (UTC) | What changes | Left out |
|---|---|---|
| 2026-06-29 | 13:01–13:26 get their real readings back at all three sites, on both CDPs. 14:01–14:26 stay missing | 26 lines per CDP |
| 2026-02-16 | 03:07 gets its own reading back on CDP1. CDP2's stray line repeats the same values, so nothing changes there | 1 line per CDP |

```bash
simola reprocess --from 2026-06-29 --to 2026-06-29 --sources minutes
```

```bash
simola reprocess --from 2026-02-16 --to 2026-02-16 --sources minutes
```

- No availability figure changes: 29 June stays at 1,414 of 1,440 minutes (98.19 %), 16 February at 1,432 (99.44 %).
  Charts, exports and data-quality checks for those minutes do change.
- The job's log names the lines left out, for example `CDP1:wrong-clock-lines=26`.
- To find a later case, look for "AWOS clock wrong, lines left out" in the worker's log. Health counts the lines as
  parse warnings.
