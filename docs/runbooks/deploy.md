# Runbook: deploy SIMOLA with Coolify

Every step below changes shared infrastructure. Do each one only with the Product Owner's go-ahead.

**Rules:** SIMOLA is deployed only by Coolify (UI or Coolify API/MCP); never `docker compose up` or `docker run` by hand on the
server. The compose file declares no networks of its own; Coolify creates one network per application **without a
subnet**, so its range comes from the Docker daemon. Docker's built-in pools are 172.17–31.x/16 and 192.168.x/20, which
can hijack intranet routes: do H-0 before the first deploy.

## One-time host preparation (PRD §12.9)

0. **Docker address pools (H-0):** in `/etc/docker/daemon.json` add
   `"default-address-pools": [{"base": "10.0.0.0/16", "size": 24}]` (keep the existing keys), then restart Docker at a
   quiet time (`sudo systemctl restart docker`; every container on the host restarts). Only networks created afterwards
   use the new range. Before every deploy, start or restart run `deploy/check-network-safety.sh` on the host (with
   the site's intranet ranges in `SIMOLA_FORBIDDEN_NETS`, never written in this repository) and do not continue unless
   it passes; after the deploy, check `ip route` shows no new 172.16.0.0/12 or 192.168.0.0/16 route.
1. **Read-only CDP shares (H-1):** the shares must refuse writes from this host: either the CDP's share permissions
   give the mount's account read access only, or the host mounts them `ro` (add `ro` to the two CIFS lines in
   `/etc/fstab`, `sudo systemctl daemon-reload`, then `sudo mount -o remount,ro /mnt/<cdp1-share-mount>` and the same
   for CDP2; `findmnt -t cifs` then shows `ro`). Keep `x-systemd.automount`, so a share that is down at boot is
   mounted when it comes back.

   SIMOLA binds the folder that holds both mounts (`SIMOLA_CDP_ROOT`, here `/mnt`) with the shares' folder names in
   `SIMOLA_CDP1_DIR` and `SIMOLA_CDP2_DIR`. Docker then checks only that local folder when it creates the worker, so a
   CDP that is off the network cannot block a deploy. The worker sees the whole folder read-only, so keep nothing
   else of value in it. Because the binding passes on mounts the host makes later, Docker cannot force the shares
   read-only inside the container; the read-only shares (and the worker's own user, which has no write permission
   on them) are what keep SIMOLA from writing.
2. **Data directories (H-2):**
   ```bash
   sudo mkdir -p /var/lib/simola/{production,staging}/{pg,backups}
   ```
3. **Cloudflare (H-3):**
   - Since 2026-11-21 the hostnames are on `stamet-rhf.com`, a domain in its own Cloudflare account with its own
     remote-managed tunnel. Its connector runs on the host as a second `cloudflared` systemd service, next to the
     one for the old account; neither is a Docker container.
   - In that tunnel's published applications, `simola.stamet-rhf.com` and `simola-staging.stamet-rhf.com` both point
     to the same origin, Traefik on the host (`http://127.0.0.1:80`).
   - *Access → Applications* in that account protects all of `simola-staging.stamet-rhf.com` (NFR-SEC-008).
   - Production has no Access policy since the switch on 2026-11-11: the dashboards are public, and SIMOLA's own
     sign-in protects the Viewer and Admin areas. An Access policy on `/admin*` and `/api/v1/admin*` is an optional
     second lock (decision D4, [accounts.md](accounts.md)).
   - The old `hilmihanif.my.id` names get permanent redirects (301) in the old account's zone: each SIMOLA name to
     its `stamet-rhf.com` twin, and `rhf-monitoring.hilmihanif.my.id` to production ([cutover.md](cutover.md),
     section 3). Until those rules exist, the old SIMOLA names still answer directly.

## Create the Coolify applications

For each of **simola-staging** (branch `staging`) and **simola-production** (branch `main`):

1. *New resource → Public/Private repository → Docker Compose*, compose file `/docker-compose.yml`.
2. Set the domain on the **web** service only, port 8080: `http://simola-staging.stamet-rhf.com` (or the production one).
   Use `http://`: Cloudflare ends TLS, and the tunnel reaches Traefik over plain HTTP. During a domain move, list the
   old and the new name separated by a comma, so both answer until the redirect is in place.
3. Turn **off** "auto deploy on push". Deploy from Coolify (UI or API) only once CI is green for that commit. A CI
   deploy job is prepared in `.github/workflows/ci.yml` but not switched on.
4. Environment variables: copy `.env.example` and set real values.
   - Production: `SIMOLA_ENVIRONMENT=production`, `SIMOLA_PG_DATA_DIR=/var/lib/simola/production/pg`, `SIMOLA_BACKUP_DIR=/var/lib/simola/production/backups`.
   - Staging: smaller memory limits.
   - Backups run only on request in both ([backup-restore.md](backup-restore.md)); there is no schedule to set.
   - `SIMOLA_APPS_HOST`, `SIMOLA_APPS_RANGE`: the way in for applications on this server ([applications.md](applications.md)).
     Also turn **off** "Escape special characters in labels" (Advanced), or the labels never match and nobody gets in.
   - The network checks (H-7, [design](../design/network.md)): `SIMOLA_NET_LAN` and `SIMOLA_NET_WLAN` hold the names of
     the server's own connections (`ip -br link`); an empty one isn't checked. `SIMOLA_FORBIDDEN_NETS` holds the ranges
     the checks may never connect to; set it before `SIMOLA_NET_INTRANET`, or the container doesn't start.
     `SIMOLA_NET_INTRANET` is `<address>:<port>` of the BMKG server, on production only; it is checked every 5 minutes.
     When it lies in a range that is off limits, `SIMOLA_NET_ALLOWED` must hold that single address, and nothing else:
     only an address the Product Owner allowed by name goes there. Staging leaves both empty.
     `SIMOLA_NET_SPEED=on` in production only (staging: just for a trial), or both lines are tested twice.
   - `SIMOLA_API_WORKERS` (default 2) sets the API's worker processes; give `SIMOLA_API_MEM` about 150 MB per process plus 100 MB (512m for 2). One process cannot meet NFR-PERF-001/002 under load.
   - Turn **off** "Available at Buildtime" for every password and key (`POSTGRES_PASSWORD`, `SIMOLA_APP_DB_PASSWORD`,
     `SIMOLA_TS_AUTHKEY`, `SIMOLA_DIGI_*`): no build needs them, and Coolify hands a build everything that is on. Docker
     then keeps the values in plain text in its build records (`docker buildx history inspect`) and in the images'
     history. To look into a failed build use `docker buildx history logs <id>`, which doesn't print them.
   - Coolify hands every container all variables, so `docker-compose.yml` starts every service from the block `x-no-secrets`,
     which puts the word `none` in place of each password and key, and a service names only the ones it needs. A new
     password or key goes into that block, into `.env.example`, and into `NEEDED` of `tools/security_check.py` for the
     containers that use it; a unit test compares the three. Never an empty value, which Coolify fills in again.
     `tools/security_check.py --containers <app-uuid>` fails when a container holds one it doesn't need.
   - Run `simola` commands that read AWS Digi in the worker: no other container has its password.
   - Use different passwords per environment, generated with `openssl rand -hex 24` (hex only: `/`, `+` or `@` would break the database URL).
5. Deploy. Startup order is `db` → `migrate` (exits 0) → `api`, `worker`, `backup` → `web`.

## Before every deploy

```bash
SIMOLA_FORBIDDEN_NETS=<intranet ranges> deploy/check-network-safety.sh   # must pass
ip route                                                           # note the routes, to compare afterwards
timeout 5 stat /mnt/<cdp1-share-mount> /mnt/<cdp2-share-mount>     # both shares answer
```

Don't deploy from 23:30 to 01:00 UTC around the turn of the year: the year closes at 00:00 UTC, and the pictures of the day are
saved right after it. The year's last figures are checked on 1–2 January.

## Verify after every deploy

```bash
curl -fsS https://simola.stamet-rhf.com/health                     # production: {"status":"ok"}
ip route                                                           # no new 172.16.0.0/12 or 192.168.0.0/16 route
docker ps -a --format '{{.Names}} {{.Status}}' | grep <app-uuid>  # all healthy, migrate exited
ss -ltn | grep 5432                                                # SIMOLA's db must NOT appear
docker exec <worker-container> ls /mnt/cdp/<cdp1-share-folder>/oneminute | tail -1  # today's file; same for CDP2
docker inspect -f '{{.Name}} {{.HostConfig.LogConfig.Config}} {{.HostConfig.CapDrop}} {{.HostConfig.ReadonlyRootfs}}' \
  $(docker ps -q --filter name=<app-uuid>)                         # every container: max-size 10m; api, worker, web, backup, netcheck, pictures: [ALL]; api, web, netcheck, pictures: true
docker inspect -f '{{.HostConfig.NetworkMode}} {{len .NetworkSettings.Networks}} {{.HostConfig.PortBindings}}' \
  $(docker ps -q --filter name=netcheck-<app-uuid>)                # host 1 map[]: the server's own network, no port
docker exec <netcheck-container> sh -c 'tail -n 3 /data/net/net-$(date -u +%F).jsonl'  # the last minute's checks
docker inspect -f '{{.HostConfig.NetworkMode}} {{.HostConfig.PortBindings}}' $(docker ps -q --filter name=pictures-<app-uuid>)  # none map[]
```

`netcheck` is the only container on the server's own network. It must create no Docker network and no route, and its
process must hold no password: `docker exec <netcheck-container> sh -c 'tr "\0" "\n" < /proc/1/environ | cut -d= -f1'`
lists only a few `SIMOLA_NET_*` names and the usual ones (names only, so nothing secret reaches the screen).

`pictures` draws the systems' web pages (FR-PIC, [design](../design/screen-pictures.md)) and has no network at all. The
same command on its container must list only `SIMOLA_LOG_LEVEL`, two `SIMOLA_PICTURES_*` names, `PLAYWRIGHT_BROWSERS_PATH` and the
usual ones. It needs no setting in Coolify: a picture every 5 minutes on production and every hour on staging. To change
that, set `SIMOLA_PICTURES_INTERVAL_S` in Coolify (seconds, at least 60) and redeploy. Its image holds a browser, so the first
build takes some minutes longer; later ones reuse it.

A CDP that is off the network does not stop a deploy: the worker starts, marks that CDP unavailable and reads its
missed minutes from the files once the share answers again.

On first deploy, load history ([history.md](history.md)) and create the first Admin ([accounts.md](accounts.md)).

## When the build fails

- **`npm run build` fails with "Cannot find native binding" (`@rolldown/binding-linux-x64-musl`):** `npm ci` skipped
  rolldown's optional native package without failing (an npm bug with optional dependencies), and Docker cached that
  incomplete step, so a plain redeploy failed the same way; a **force rebuild** (no build cache) fixed it. Seen on
  production on 2026-11-13; the running site was not affected, because Coolify replaces the containers only after a
  successful build. Since then the web Dockerfile loads that package right after `npm ci`, so a bad install fails at
  the `npm ci` step and is not cached: a plain redeploy retries it.
- **`npm ci` fails with `ECONNRESET` / "network aborted":** the build lost its connection to the npm registry (seen
  on production on 2026-11-20). Nothing is cached from a failed step and the running site is not touched: check
  that `https://registry.npmjs.org` answers from the host, then redeploy.

## Rollback

Redeploy the previous commit in Coolify. Data directories are untouched by deploys.

Migrations stay compatible with the release before them (NFR-OPS-002: add first, remove one release later), so the
previous release runs on the newer database. Its `migrate` step finds the newer migrations, logs
`database is ahead of this release; nothing to apply` and finishes; the API and worker then start as usual. Only
one release back is promised: further back, the older code may not run on the newer tables.

- **Releases before R3.11 (2026-11-22) cannot do this.** Their `migrate` refuses any migration it does not know, so
  once migration 0013 has run, going back past R3.11 fails at `migrate` and the API and worker do not start. Fix
  forward instead.
- `migrate` still stops, and nothing starts, when the database and the files disagree: the database has a
  migration that sorts among the release's own files (another branch, or a file renamed or removed), or the
  release has a file to apply while the database is ahead. Read its log; do not edit `schema_migration` by hand.
