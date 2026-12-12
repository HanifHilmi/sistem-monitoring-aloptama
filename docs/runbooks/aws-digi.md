# Runbook: AWS Digi (Post-MVP B, first part)

AWS Digi's history files are fetched from its server's web app on the station LAN and read from the copies SIMOLA
keeps (`docs/design/aws-digi.md`, PRD v2.6 FR-ING-018, FR-DSH-014). Every step below needs the Product Owner's
go-ahead. Deploy only with Coolify (`deploy.md`), never `docker compose` by hand. The server's address, the username
and the password are deployment configuration: never write them in this repository, a log, a chat or a ticket.

## 1. Settings, once per environment (done by the Product Owner)

In each SIMOLA application's variables in Coolify:

- `SIMOLA_DIGI_URL`: the server's web app, `http://<address>:<port>`;
- `SIMOLA_DIGI_USERNAME`: the existing account (the Product Owner can't create a read-only one, RK-14);
- `SIMOLA_DIGI_PASSWORD`: its password, **as a secret**.

Staging and production each get the three (P5). With any of them empty the worker logs "AWS Digi is not fetched
here" once and the board shows no data. Nothing else is needed: no Tailscale and no new network, the worker reaches
the server through the host's LAN route the way the host reaches the CDPs (a TCP connect from the staging worker
was checked on 2026-12-11). The copies go into the named volume `fetch-copies` with WIDB's, under
`/data/fetch/DIGI-AWS/SERVER/history/<YYYY-MM-DD>.csv`; they can always be fetched again.

SIMOLA only ever makes three calls: sign in, refresh the token, and one day's history file. The client refuses any
other path or method before sending it (tested), so it can't change the server's settings, restart it or touch its
users, whatever the account allows.

## 2. Deploy

The usual checks before (`deploy.md`: the network safety check, `ip route`, the CDP shares). Migration 0016 adds the
system, its registry and the table `aws_minute`; it only adds. After the deploy:

- the worker's log shows "signed in to the AWS Digi server" once, and no warning about the sign-in;
- Health (signed in) shows AWS Digi's web app row: the last successful fetch under 2 minutes old;
- the board (`/systems/DIGI-AWS`) shows today's minutes, at most about 2 minutes old;
- the password and the tokens are in no log (FR-ING-018 acceptance 5):
  `docker logs <worker> 2>&1 | grep -c 'Bearer\|accessToken\|refreshToken'` gives 0.

If the sign-in is refused (the password was changed, say), the board says so after 15 minutes and Problems has
"AWS Digi: the server refuses SIMOLA's sign-in" after an hour (E24): update `SIMOLA_DIGI_PASSWORD` in Coolify and
redeploy. If the server can't be reached, Problems says "no connection with the server" instead.

## 3. History from 1 August 2024 [D:DIGI-D9]

```
docker exec <worker container> simola load-history --system DIGI-AWS
```

This queues a `fetch` job: one day's file at a time from the coverage start to today, pausing 2 s between them
(about 860 days, roughly an hour, ~420 KB each), then reads the days like a reprocess. Follow it under Admin → Jobs
or `simola jobs`. The job's message lists the days the server has no file for and any day that failed (run it again
with `--from` for those). Three failures in a row stop the job. If the server has no file for the first days from
1 August 2024, coverage moves to the first row of its first file (the PRD's rule), and the job says so.

Only one fetch job runs at a time (WIDB's included).

## 4. Checks

- **Daily values** (FR-DSH-014): day D runs from D 00:01 to D+1 00:00, as the server's own daily values close in the
  next day's 00:00 row. On a day without a stop each value equals the server's in that row (all 37 such days of
  1 November – 10 December 2026 did). On 4 December 2026 the rain is 52.2 mm though the server's own reads 0.0.
- **Minutes**: on 4 December 2026 20:16–20:34 is missing (19 minutes) and the 20:35 row is read after the 289 NUL
  bytes of the cut file (E21); every other minute of 1 November – 10 December has a row.

## 5. Roll back

The release before this one runs on this database (migration 0016 only adds): it ignores the AWS system type, its
table and its system. The copies stay in `fetch-copies`.
