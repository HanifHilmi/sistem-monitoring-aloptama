# Runbook: WIDB, AWOS CAT.I Tambelan (Post-MVP A)

WIDB's files are fetched from the AWOS's own web page (AWI MetObserver, port 80, no login) through SIMOLA's own
Tailscale device, and read from the copies SIMOLA keeps (`docs/design/tambelan.md`, PRD v2.0 FR-ING-016/017). Every
step below needs the Product Owner's go-ahead. Deploy only with Coolify (`deploy.md`), never `docker compose` by
hand. Addresses, keys and tailnet names are deployment configuration: never write them in this repository.

## 1. Tailscale, once (H-5, done by the Product Owner)

In the admin console of the tailnet the Tambelan CDP is in:

1. **Access controls.** Add a tag for SIMOLA, a name for the CDP, and one rule that lets the tag reach only the
   CDP's web page. A tailnet still on the default policy allows everything to everything; that rule has to be
   narrowed, or `tag:simola` could reach every device:

   ```json
   "tagOwners": { "tag:simola": ["autogroup:admin"] },
   "hosts": { "widb-cdp": "<the CDP's Tailscale address>" },
   "acls": [
     { "action": "accept", "src": ["autogroup:member"], "dst": ["*:*"] },
     { "action": "accept", "src": ["tag:simola"], "dst": ["widb-cdp:80"] }
   ]
   ```

   The first rule keeps every user's own devices reaching each other as before. **Before saving, look at the
   Machines page:** a device that already carries a tag is not a member device, so add each such tag to the first
   rule's `src`, or that device loses its access. Keep every other part of the policy file as it is.
2. **Keys.** Settings → Keys → Generate auth key, one for staging and one for production: not reusable, not
   ephemeral, pre-approved, tag `tag:simola`. A tagged device's key does not expire.
3. **Coolify.** In each SIMOLA application's variables:
   - `SIMOLA_TS_AUTHKEY`: that environment's key, as a secret and not available at buildtime (used once: the device is kept in its state folder);
   - `SIMOLA_FETCH_URLS`: `{"WIDB-CAT1:CDP1": "http://<the CDP's Tailscale address>"}`;
   - optional: `SIMOLA_TS_STATE_DIR` (default: inside Coolify's folder for the application), e.g.
     `/var/lib/simola/<environment>/tailscale`. The fetched copies are in the named volume `fetch-copies`, which
     the worker's user owns; they can always be fetched again.

## 2. Deploy

The usual checks before (`deploy.md`: the network safety check, `ip route`, the CDP shares). The `tailscale` service
runs in userspace mode: it creates no tun device, no Docker network and no route on the host, and it accepts no
routes from the tailnet, so a subnet another device advertises can never reach SIMOLA. After the deploy:

- `ip route` on the host is unchanged;
- the tailscale container has joined: its log shows the login, and the device appears in the admin console as
  `simola-<environment>` with `tag:simola` (the key is not needed again);
- its socket file stands in the named volume `tailnet-socket` (PRD v2.43), where the worker reads, without the right to
  change anything, which devices Tailscale calls online (`awos-network.md` §8);
- the worker's log shows "fetch cycle" lines, and Health (signed in) shows the AWOS web page row: last successful
  fetch under 2 minutes old;
- WIDB's board shows today's minutes, 2–4 minutes old.

If the CDP can't be reached, the board says "No connection since …" after 15 minutes and Problems has a Major
item after an hour: check the access rule and the address first.

## 3. History from 1 May 2025 [D:WIDB-T10]

```
docker exec <worker container> simola load-history --system WIDB-CAT1
```

This queues a `fetch` job: it reads the web page's file lists, fetches each one-minute, alarm, METAR, MET REPORT and
TAF file from 1 May 2025 to today one at a time, pausing 2 s between them (about 1,800 files, roughly 80 minutes),
then reads the days like a reprocess. Follow it under Admin → Jobs or `simola jobs`. It can be cancelled and run
again: files already kept are only fetched again, not duplicated.

Check against the files: on 11 Sep 2026 the minutes stop at 04:44 and come back on 13 Sep at 03:09; on 25 Nov 2026
13:30–13:34 is missing. Before SIMOLA fetched, no period without contact was logged, so those older gaps show as
"DCP or its connection to the CDP down".

**Copies already kept by another environment** (production on 10 Dec 2026 used staging's): copy the files dated
before today from one worker's `/data/fetch` to the other's as the worker's user, never overwriting a file the
receiving side already has, check the checksums, then read them without fetching:

```
docker exec <source worker> sh -c 'cd /data/fetch && find WIDB-CAT1 -type f | grep -E "\.[0-9]{8}\.(dat|log)$" \
  | awk -F. "{ if (\$(NF-1) < \"<today, YYYYMMDD>\") print }" | tar -c -f - -T -' \
  | docker exec -i <target worker> tar -x --skip-old-files -f - -C /data/fetch
docker exec <target worker> simola reprocess --system WIDB-CAT1 --from 2025-05-01 --to <yesterday> \
  --sources minutes,alarms,reports
```

About 14 minutes instead of about 80, and Tambelan's Starlink isn't asked for 1,800 files again.

**Recount** (SM-1, SM-2), from a copy of the one-minute files taken out of the worker (read-only for SIMOLA):

```
mkdir -p <scratch>/widb/oneminute
docker exec <worker> sh -c 'cd /data/fetch/WIDB-CAT1/CDP1/oneminute && tar -c -f - 000OneMinute.*.dat' \
  | tar -x -f - -C <scratch>/widb/oneminute
python3 tools/recount.py --system WIDB-CAT1 --cdp1 <scratch>/widb --api http://<web-container-address>:8080 \
  --month 2026-12 --daily
```

## 4. Roll back

The release before this one runs on this database (migration 0015 only adds): it ignores WIDB, whose panel then
shows no data. Stop the tailscale service with the rest of the application; its device stays in the tailnet until
removed in the admin console.
