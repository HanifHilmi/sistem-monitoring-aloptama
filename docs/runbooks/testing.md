# Runbook: checks against a running site (browser, language, security, load)

PRD §15.3–15.5. Unit and integration tests are in CI (`.github/workflows/ci.yml`); this page covers the checks that
need a running site. Everything here only **reads** from staging or production. Never commit the addresses you use:
the repository is public (NFR-SEC-010).

## Find a site's web container

Staging is behind Cloudflare Access, and Cloudflare's bot protection refuses scripts with Python's default
User-Agent, so the checks talk to the web container directly from the host (production too):

```bash
web=$(docker ps --format '{{.Names}}' | grep '^web-<app-uuid>' | head -1)
addr=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$web")
echo "http://$addr:8080"
```

The address changes with every deploy.

## Browser tests (§15.3)

Desktop 1440 px and phone 390 px, Indonesian and English: the public pages, and on sample data the Viewer and
Admin pages too.

```bash
cd frontend
npm run e2e                                    # sample data (what CI runs)
SIMOLA_E2E_URL=http://<address>:8080 npm run e2e  # staging, real data
```

Against a deployed site, tests that need a session sign in with `SIMOLA_E2E_USER` and `SIMOLA_E2E_PASSWORD` (a
Viewer account made for testing; they are skipped without it). The session cookie is Secure, so the test browser
treats the container's plain-http address as secure (`playwright.config.ts`).

The flag, detection and records tests (`e2e/flags.spec.ts`, `e2e/detections.spec.ts`, `e2e/records.spec.ts`)
change data, so they run on sample data only and are skipped against a deployed site: staging must not get test
flags, decisions or calibrations from a test run (see [admin.md](admin.md)). On a deployed site, U5 is checked by
the backend's integration test (`tests/integration/test_records.py`, in CI) and by hand.

Against a deployed site this also measures NFR-PERF-003 (largest contentful paint ≤ 2.5 s, initial JS ≤ 400 KB
gzip). It is measured from the host, so it leaves out the Cloudflare leg.

**U9, language** (`e2e/u9-language.spec.ts`, desktop): every public page, and on sample data every Viewer and
Admin page, is opened in each language, and its visible text must hold no phrase that only the other language
has; switching the language keeps the page and its period. `src/i18n/i18n.test.ts` (unit test) checks that both
languages have the same keys, no empty text, the same placeholders, and no Indonesian text left in English
except a reviewed list of words both languages share (SLA, Status, Admin …). Since 2026-11-13 that list also holds
the aviation terms the Indonesian screens keep in English (gust, wind rose, present weather, cloud amounts, the
METAR weather words); system, site, sensor and parameter names come from the database, where both languages hold
the English name (migration 0011).

Playwright 1.62.1 uses the browser cached in `~/.cache/ms-playwright` (`chromium_headless_shell-1234`), so no
browser download is needed on this host.

## Security checks (§15.4)

```bash
python3 tools/security_check.py --web http://<address>:8080 \
    --public https://simola.stamet-rhf.com --containers <production-app-uuid>
```

It checks security headers; that the only state-changing routes are the known account ones and that every write
without a session and CSRF token is refused; that every published API route is covered; that, without a session,
Viewer and Admin routes answer 401 and the CSRF cookie is Secure and SameSite=Lax; that public answers hold no IP
address, file path, serial or infrastructure field, and no AWOS alarm count (OPEN-13, since 2026-11-13); that
internal and Admin routes never answer with data through the public hostname either (their pages are only the empty
app shell; with `--admin-access`, the Admin area must answer with the Cloudflare Access login, D4); and that no
SIMOLA container publishes a port on the host. Exit code 1 on any failure. It sends its own User-Agent
(`simola-security-check/1`), since Cloudflare answers Python's default one with a 403 of its own. Accounts in
detail: [accounts.md](accounts.md).

The OWASP ZAP scans run in CI (`zap` job) against a throwaway stack on GitHub's runner: the baseline scan of the
pages, and (since R3.6) a scan of every API route listed in the OpenAPI document, in safe mode (passive checks,
no attacks). The job fails on any High-risk alert; both reports are kept as the `zap-report` artifact.

The permission matrix (every route, its least role and its PRD §5.4 capability) is written out in
[../design/permissions.md](../design/permissions.md); a unit test keeps it equal to the table the tests use. Account behaviour (CSRF, sessions, lockout, the audit log, the permission matrix) is tested by the
backend's integration tests in CI (`tests/integration/test_accounts.py`).

## Load test (§15.5)

20 virtual users, J1-style navigation, 1–3 s between pages, 5 minutes. Since R3.6 each user also opens the
dashboard (summary, latest reports, the month by day, outages, calibration) and now and then the METAR archive, a
report search, the data-quality summary and the definitions. Signed-in pages (alarms, exports) are not in it:

```bash
uvx --from 'locust>=2.30' locust -f tools/load/locustfile.py --headless -u 20 -r 2 -t 5m \
    --host http://<address>:8080 --csv /tmp/simola-load
```

It prints PASS/FAIL for NFR-PERF-001 (KPI, status and dashboard summary p95 ≤ 1.0 s) and NFR-PERF-002 (31-day
chart p95 ≤ 1.5 s, ≤ 500 KB), the other routes for information, and exits 1 on a miss. The host also runs SIMOLA
production (and ran v2 until 2026-11-11): run it against staging at a quiet time, watch the load, and run nothing
else on the host meanwhile (a browser test run during the load test pushes the load past 11 on the 4 CPUs and
spoils the figures).

## Results

| Date (UTC) | Check | Result |
|---|---|---|
| 2026-11-04 | Browser, staging | 30 passed (2 skipped by design); LCP 0.88–0.95 s; initial JS 86.5 KB gzip |
| 2026-11-04 | Security, staging | All passed (36 checks) |
| 2026-11-04 | Load, staging | **Failed**: p95 1.9–3.5 s for KPI and status, 2.5 s for the 31-day chart; no errors in 4,777 requests. Cause: one API process; the 31-day chart reads ~44,600 rows per component and processes them in Python, which blocks every other request |
| 2026-11-05 | Load, staging (05bf3bc: faster charts, 2 API processes) | **Failed**: p95 0.56–1.3 s; 134 HTTP 500 of 9,922 requests: the database refused connections (pools asked for up to 30 of 22) |
| 2026-11-05 | Load, staging (66065ef: pools 17 of 22) | **Nearly passed**: 0 errors in 11,403 requests; every target met except the yearly matrix, p95 1.2 s (limit 1.0; 60 ms when idle). The host's 4 CPUs were saturated (load ≈ 4), the load generator included |
| 2026-11-05 | Browser, staging | 30 passed, twice in a row |
| 2026-11-05 | Security, staging | All passed |
| 2026-11-05 | CI (66065ef) | All 6 jobs green, including e2e and the ZAP baseline (no High-risk alert) |
| 2026-11-05 | Load, staging (189ec8c: yearly figures summed in the database) | **Passed**: every target met, 0 errors in 11,515 requests. p95: status 0.82 s, problems 0.80 s, KPIs 0.64/0.84 s (month/year), matrix 0.79/0.93 s (month/year), 31-day chart 1.10 s (limit 1.5), largest chart 90.8 KB. Thin margins: the 4 CPUs were saturated (load ≈ 3.9), the load generator included |
| 2026-11-05 | CI (189ec8c) | All 6 jobs green |
| 2026-11-05 | Browser, staging (eb484ae: menus, Dashboard, sensor views) | 74 passed (2 skipped by design); LCP 0.78–1.57 s; initial JS 92.4 KB gzip |
| 2026-11-05 | Security, staging (eb484ae) | All passed |
| 2026-11-05 | Load, staging (20fb06b: sensor views + dead-share fix) | **Nearly passed**: 0 errors in 10,638 requests; every target met except the yearly matrix, p95 1.10 s (limit 1.0; 24 ms when idle). KPIs 1 year 1.00 s, status 0.94 s, 31-day chart 1.20 s (limit 1.5), largest chart 103.5 KB. Cause: each 31-day chart is 0.17–0.44 s of Python work inside the API process's request loop, so quick requests wait behind it; the sensor views made charts slightly heavier. Host load ≈ 4.7 on 4 CPUs, the load generator included |
| 2026-11-05 | Load, staging (6494653: charts built on a thread) | **Passed**: every target met, 0 errors in 10,661 requests. p95: status 0.76 s, problems 0.82 s, KPIs 0.66/0.78 s (month/year), matrix 0.70/0.72 s (month/year), 31-day chart 1.30 s (limit 1.5), largest chart 103.9 KB. Host load ≈ 4.2 on 4 CPUs, the load generator included |
| 2026-11-05 | Recount, staging (SM-1 and SM-2) | Every figure matches: 12 months (2025-12 to 2026-11 up to the 5th) and all 340 completed days, 24 figures each (`tools/recount.py --daily`) |
| 2026-11-09 | Browser, staging (281d511: dashboard redesign) | 78 passed (170 skipped: signed-in or sample-only); security 76 passed |
| 2026-11-09 | Load, staging (281d511, R3.6 load test with the dashboard and R3 pages), first run | Not counted: a browser test run on the same host pushed the load to 11–12 on 4 CPUs; the 31-day chart missed (p95 1.70 s), every other target met, 0 errors in 11,868 requests |
| 2026-11-09 | Load, staging (same, nothing else running) | **Passed**: every target met, 0 errors in 13,793 requests. p95: dashboard summary 0.86 s, status 0.50 s, problems 0.59 s, KPIs 0.39/0.57 s (month/year), matrix 0.47/0.66 s (month/year), 31-day chart 1.10 s (limit 1.5), largest chart 106.0 KB. For information: outages 7 days 0.97 s, data quality 0.79 s, reports 0.30–0.38 s, assets 0.31 s. Host load ≈ 4–5 on 4 CPUs, the load generator included |
| 2026-11-11 | Recount, production (643f219, first history load: 323 days in 22 min) | Every figure matches: 12 months (2025-12 to 2026-11 up to the 10th) and every completed day, 24 figures each (`tools/recount.py --daily`) |
| 2026-11-11 | Security, production (no domain yet) | 62 passed, 0 failed; the Access checks wait for the public hostname |
| 2026-11-11 | Security, production (public hostname, after the switch) | 74 passed, 0 failed. Found on 2026-11-13: the Admin-area Access lines passed only because Cloudflare refused the script's default User-Agent; production has no Access lock there (D4 is optional). The script now sends its own User-Agent and checks SIMOLA's answer |
| 2026-11-13 | Security, production (643f219, updated script) | 1 failure, as expected before the fix: the public Problems list held the AWOS alarm count. Every route refuses without a session through the public hostname too |
| 2026-11-13 | Browser, sample data (5730233: names in English, alarms hidden from the public) | 250 passed (14 skipped by design); CI 6/6 on main and staging |
| 2026-11-13 | Security, staging and production (5730233) | Staging 76 passed, production 74 passed, 0 failed: the public Problems list holds no alarm count |
| 2026-11-20 | R3.7 sensor parts (2594f84), sample data and staging | Browser 262 passed (14 skipped by design), CI 6/6 incl. the parts integration test; staging: migration 0012 made 2 parts from the 2 sensors with details, calibrations untouched; security 76 passed, 0 failed (no part or serial number in the public answer) |
| 2026-11-20 | R3.7 sensor parts on production (d88f9a6) | Migration 0012: all 21 sensors' details carried over exactly into 21 parts (21 serial numbers, 8 firmware versions), calibrations and audit log untouched; security 74 passed, 0 failed |
| 2026-11-20 | Admin system chooser (FR-ADM-001, PRD v1.6) and two phone layout fixes (the station card, the Admin section row), sample data | Browser 268 passed (16 skipped by design), incl. the chooser test in all four layouts and a phone test that failed before the fixes; unit 59 passed; type check, lint and i18n check pass |
| 2026-11-20 | Admin system chooser and phone fixes (59ad495) on staging | CI 6/6; security 76 passed, 0 failed; browser 82 passed (202 skipped: the Admin chooser tests and other signed-in tests need a staging account) |
| 2026-11-20 | Admin system chooser and phone fixes on production (43933e8) | CI 6/6; deploy healthy in about 90 s, data current; security 74 passed, 0 failed |
| 2026-11-21 | SIMOLA logo (docs/brand): full logo on the sign-in page, the mark in the top bar, new favicon, sample data | Browser 268 passed (16 skipped by design), and the new logo test 20 passed (one logo for the theme in four device and chosen-theme cases, and the top bar mark, in all four layouts); unit 59 passed; type check, lint and i18n check pass |
| 2026-11-21 | SIMOLA logo (f3fba8e) on staging | CI 6/6; deploy healthy in 88 s; the two logo files and the favicon served byte for byte as in docs/brand, the logos cached as immutable; security 76 passed, 0 failed; browser 102 passed incl. the 20 logo tests (202 skipped: signed-in tests need a staging account) |
| 2026-11-21 | SIMOLA logo on production (ccc60af) | CI 6/6; deploy healthy in about 170 s, data current; the logo files and the favicon served as in docs/brand, also through the public name; security 74 passed, 0 failed |
| 2026-11-21 | BMKG logo on the monthly report cover, sample data | Backend unit tests pass (the two PDF renders skipped here: no Pango on this host; CI renders them and checks the logo is embedded); ruff and mypy pass; the cover checked in Chrome in both languages |
| 2026-11-21 | BMKG logo on the report (adc5c2c) on staging | CI 6/6, its backend job rendering both PDFs with the logo embedded; deploy healthy in 85 s, data current; the logo in the API image identical to the repository's; security 76 passed, 0 failed; browser 102 passed (202 skipped: signed-in tests need a staging account) |
| 2026-11-22 | BMKG logo on the report on production (2f908ec) | CI 6/6; deploy healthy in 84 s across midnight UTC, data current; the logo in the API image identical to the repository's; security 74 passed, 0 failed |
| 2026-11-22 | R3.11 clean-up (ef8525d) on staging: migration 0013 drops the old sensor detail columns; rollbacks run on a newer database; PRD v1.8 | CI 6/6, incl. the integration tests that replay 0013 on the old table shape and run the previous release's files against the test database; before the deploy, a read-only check found every sensor with old details had a part (staging 2 of 2, production 21 of 21); deploy healthy in 85 s, migrate applied 0013 only, the five columns gone, both parts intact, data current; security 76 passed, 0 failed; browser 102 passed |
| 2026-11-22 | R3.11 clean-up on production (b5ea815) | CI 6/6; before the deploy, every sensor with old details had a part (21 of 21); deploy healthy in 84 s; migrate applied 0013 only, the five old sensor columns gone, all 21 parts intact (21 serial numbers, 8 firmware versions), the public sensor list still without part or serial numbers; data current; security 74 passed, 0 failed |
| 2026-12-09 | R3.12 AFTN check (cc1a24e) on staging: migration 0014; the AFTN logs loaded from 24 Dec 2025 | CI 6/6, incl. the first run of the AFTN integration tests; deploy healthy in about 3 min, migrate applied 0014 only, the live reader stored the day's CDP1 messages at start; history job (source aftn) 351 days in 12 s: CDP1 38,336 messages, a log on 348 of 351 days; CDP2 131 messages on 6 days, the last on 8 Oct; 24 Dec 2025 to 29 Nov 2026: 42,540 reports, 37,121 sent, 845 not sent, 0 unknown, 4,574 not checked (CDP2 only); longest run not sent 2 Nov 01:57 to 5 Nov 10:29 (369 reports), as read straight from the files; the stored reports equal the CDP files counted as stored (one row per CDP, time and text; copies merged across midnight); public answers carry no AFTN data; security 78 passed, 0 failed (after the AFTN route was added to the check); browser 102 passed (signed-in tests, incl. AFTN, need a staging account) |
| 2026-12-10 | R3.12 AFTN check on production (76d633e): migration 0014; the AFTN logs loaded from 24 Dec 2025 | CI 6/6; deploy healthy in about 3 min, migrate applied 0014 only, the live reader stored the latest CDP1 messages at start, data current; history job (source aftn) 352 days in 14 s: CDP1 38,386 messages, a log on 349 of 352 days; CDP2 131 messages on 6 days, the last on 8 Oct; 24 Dec 2025 to 29 Nov 2026 the same as on staging: 42,540 reports, 37,121 sent, 845 not sent, 0 unknown, 4,574 not checked (CDP2 only), longest run not sent 2 Nov 01:57 to 5 Nov 10:29 (369 reports); 1 to 10 Dec: 1,121 of 1,124 sent, 3 not sent, none waiting; no AFTN item in Problems; public answers carry no AFTN data; security 76 passed, 0 failed |
| 2026-12-10 | Tambelan, WIDB (6e41f74) on staging: migration 0015; files fetched from the AWOS web page over SIMOLA's own Tailscale device | CI 6/6, incl. the first run of the WIDB integration tests; the first deploy (054bf66) was healthy in about 4 min, migrate applied 0015 only, the tailscale container joined as simola-staging with tag:simola (no routes accepted or advertised, no exit node, no extra privileges), host routes unchanged, no ports; its fetch failed: Docker had created the copies' host folder as root and the worker runs as simola. Fixed with a named volume owned by the worker (6e41f74), redeployed in 1.5 min: today's one-minute, METAR and MET REPORT files fetched, fetches every 2 min since, WIDB CDP1 producing data with contact, 6 of 6 sensors valid, no WIDB Problems; WIDN unaffected and current; security 66 passed, 0 failed (6 containers, none publishes a port). History job (fetch) 1 May 2025 to 10 Dec 2026 in 1 h 24 min: 1,826 files fetched one at a time, 589 days read (827,465 CDP-minutes), 116 alarm rows, 55,986 report lines; data on 585 days, as the web page lists; the 99 days compared with the files (1 Sep to 9 Dec 2026) equal minute for minute (141,178 minutes), incl. the stop 11 Sep 04:44 to 13 Sep 03:09 and 25 Nov 13:30-13:34; gaps before SIMOLA fetched show as DCP or sensors down (no contact periods were logged then); live fetching carried on during the job. The PO's screen check found two top-bar faults, fixed and redeployed (each in about 2 min, the same Tailscale device kept): each system's menu dot now shows its own state wherever you are (ca210d3), and moving to the same page of the other system shows that system instead of "Site not found" or the other system's board (42bc45e; checked on staging through the menus: Runway to Runway, board to board, quickly back and forth) |
| 2026-12-10 | Tambelan, WIDB on production (f36402a): migration 0015; its own Tailscale device; the history read from staging's fetched files | CI 6/6; deploy healthy in about 4 min, migrate applied 0015 only; the tailscale container joined as simola-production with tag:simola (no key expiry, no routes accepted or advertised, no exit node, no extra privileges, its own state folder), no ports, host routes unchanged; first fetch 14:07, WIDB CDP1 producing data with contact, 6 of 6 sensors valid, no Problems; WIDN unaffected and current; security 77 passed, 0 failed (incl. the public hostname; a first try ended in a one-off connection reset); the menus checked in a browser (Runway to Runway, board to board, quickly back and forth). History: instead of fetching every file again over Starlink (about 1.5 h), staging's 1,823 fetched files dated 1 May 2025 to 9 Dec 2026 were copied into production's copies (as the worker's user, none of production's own files overwritten; checksums equal for all 1,823) and read there by a reprocess job (minutes, alarms, reports) in 14 min: 588 days, 827,039 CDP-minutes, 588 daily rollups, 116 alarm rows, 55,986 report lines; every WIDB figure (SLA, CDP1 uptime, Runway 21 and its 6 sensors) equal to staging's for each month May 2025 to Nov 2026 and for 1-9 Dec (20 periods, 0 differences); live fetching carried on during the job |
| 2026-12-10 | Recount, WIDB on production (`tools/recount.py --system WIDB-CAT1 --daily`, new WIDB profile read off the file header: one station, 11 fields, gusts left out of "any field"; WIDN's default mandatory fields) | Every figure matches: 20 months (May 2025 to Dec 2026 up to the 9th), 8 figures each, and all 588 completed days. WIDN re-checked with the changed tool: Nov 2026 and Dec up to the 9th, 24 figures each and every completed day, all match |
| 2026-12-10 | WIDB gap causes renamed by what the files can tell, and their colours in the monthly PDF (12896b9), on staging and production; no migration | CI 6/6. Staging: redeployed in about 3 min, the same Tailscale device kept; the new names served ("Power cut or CDP stopped", "DCP or its connection to the CDP down", and the Indonesian ones), WIDB's Sep 2026 outages show the new name, WIDB fetching and WIDN current; the PO downloaded a real WIDB monthly PDF from staging and found the names, the coloured dots and the causes summary right. Production: redeployed in about 2 min, the same Tailscale device kept (no routes accepted or advertised), no ports, host routes unchanged; the new names served and none of the old; the first fetch after the restart brought WIDB up to the minute, no contact period opened by the restart, no Problems; WIDN unaffected and current; security 77 passed, 0 failed (incl. the public hostname) |
| 2026-12-11 | Wrong AFTN headings marked on WIDN, WIDB's two Problems limits in Settings, PRD v2.2 (12102db), on staging and production; no migration | CI 6/6; locally all 334 browser tests passed (18 skipped by design), screens approved from screenshots. Staging and production each redeployed in about 3 min, the same Tailscale device kept (no routes accepted or advertised), no ports, host routes unchanged. On both, read-only through the app's own code: of WIDN's 110 AFTN messages on 7 Dec, the 06:59 METAR under SPID32 is marked "wrong heading" and its report still shows sent (CDP1, MCA028) with SPID32 beside it; 149 WIDN METARs under SPID32 in the log; Settings show WIDB's limits at 6 and 8 minutes; WIDB fetched straight after the restart, no contact period opened, no Problems; WIDN current. Security on staging 0 failed; on production 77 passed, 0 failed (incl. the public hostname) |
| 2026-12-14 | AWS Digi (d90169d) on staging: migration 0016; the PO entered the three `SIMOLA_DIGI_*` settings in Coolify, build time off, the password as a secret | CI 6/6; deploy healthy in about 3.5 min, migrate applied 0016 only; the worker signed in to the AWS Digi server once, fetched every minute, and no token or password appeared in the logs; the day's 29,646 stored values equal the server's file; WIDN's and WIDB's figures equal production |
| 2026-12-14 | WIDB read after its fetch is recorded (53698f8) and the AWS Digi server's 204 for a day without a file (33bf2ca), on staging; AWS Digi's history loaded from 1 Aug 2024 | CI on main and tambelan-widb 6/6; on staging 5/6, the ZAP tool timing out (exit 3). Deploy healthy in about 1.5 min. Falsely missing WIDB minutes: 0 of 23 samples after, 5 of 22 before. History job: 861 days in about 40 min, no file for 3–6 Aug 2024; 70.0 M values stored, equal to the files, 0 different |
| 2026-12-15 | AWS Digi's daily totals worked out from the minutes, from 8 Aug 2024 (1b7894c), the daily values as strips under the availability grid (b146cbf), PRD v2.8 (8334a70), on staging: migration 0017 | CI 6/6 on main, staging and tambelan-widb; locally 360 browser tests passed (20 skipped by design). Deploy healthy in about 3.5 min, migrate applied 0017 only; no `SIMOLA_DIGI` in the images' history. 15 Apr 2026 read again from its kept copy: 33 → 1,440 minutes. The worker stored 858 days of daily values (8 Aug 2024 to 13 Dec 2026) in about 15 min, every one equal to the approved draft's, except the draft's minute count for 8 Aug 2024 (staging's 1,291 of 1,297 is right). A year on AWS Digi's page loads in 0.07 s (7.7 s before). WIDN's and WIDB's figures equal production, apart from the contact checks, which each site records itself |
| 2026-12-15 | Yesterday finalised for every system, not just the first (d34ecbb), on staging; no migration | CI 6/6 on all three branches; deploy healthy in about 1.5 min, host routes unchanged. Found before the fix: WIDB's finished days stored up to 9 Dec only, AWS Digi's up to 13 Dec; the figures were right, worked out from the minutes. After it: the restarted worker stored 14 Dec for all three systems; `simola recompute --system WIDB-CAT1 --from 2026-12-10 --to 2026-12-13` stored the rest in 3 s. Recount of WIDB against its files: December's 8 figures and all 14 days match. WIDN's and WIDB's 1–14 Dec equal production, apart from the contact checks |
| 2026-12-15 | Table-free screens for UX-013, PRD v2.9 (6579f5b), and a wind direction's figures as a direction, PRD v2.10 (6566b77), on staging; no migration | CI 6/6 on all three branches; locally the browser tests passed, incl. e2e/ux-013.spec.ts (no table on the screens). Each deploy finished in about 1.5 min; after the second, every container healthy, host routes unchanged, no ports, no worker errors. Wind direction tiles over the last 24 h: WIDN Runway 04 mean 16.9° NNE (160° before), WIDB Runway 21 52.2° NE (76.6°), AWS Digi 18.6° NNE (128.9°). The signed-in screens (alarm history, exports, Health, Admin users, audit and mandatory fields, the flag form) have been checked on sample data only, waiting for the PO on staging |
| 2026-12-15 | AWS Digi and everything since 12102db (up to 6566b77) on production: migrations 0016 and 0017 | CI 6/6 for 6566b77. Deploy healthy in about 3 min (14:46–14:49 UTC); every container healthy, host routes unchanged, no published ports; migrate applied 0016 and 0017 only. Signed in to the AWS Digi server once; no token or password in the logs, no `SIMOLA_DIGI` in the images' history. Today's server file has 245 NUL bytes and no unreadable row, the same on staging from the same file. `simola recompute --system WIDB-CAT1 --from 2026-12-10 --to 2026-12-13` stored the four days WIDB had missed in about 1 s. WIDN's and WIDB's figures (1–15 Dec, November, 2026 to date) equal those from before the deploy; recount against the files: WIDN December 24/24 figures and 14/14 days, WIDB 8/8 and 14/14. `simola load-history --system DIGI-AWS` fetched 860 day files and read them in about 43 min; its final step, working out all 859 days at once, ran the worker out of its 512 MB at 15:33 UTC: Docker restarted it, the job shows as interrupted. The worker's own rollups, 31 days at a time, had stored the days meanwhile: AWS Digi's minutes, daily values and availability for 8 Aug 2024 to 14 Dec 2026 equal staging's, 859 days and 11,167 availability rows, 0 different. No minute lost at the restart (every site 30/30 from 15:20 to 15:50) |
| 2026-12-16 | AWS Digi's daily values worked out at most 31 days at a time (9c7b1d3), on staging; no migration | CI 6/6 on main, staging and tambelan-widb; 330 backend unit tests passed. Deploy healthy in about 4 min (04:06–04:10 UTC); host routes unchanged, no published ports, the old containers gone; no worker error, signed in to the AWS Digi server once, no token in the logs, no `SIMOLA_DIGI` in the images' history. The worker and the API cut 859 days into 28 pieces. Before it: production and staging stored their days in differently cut batches (4 of about 28 cut points shared) with every day's values identical. After it: AWS Digi's minutes (859 days), daily values (860) and availability (11,167 rows) equal production's, 0 different; the year view gives the same 365 days; WIDN's and WIDB's 1–14 Dec equal production, apart from the contact checks. Then `simola reprocess --system DIGI-AWS --from 2024-08-08 --to 2026-12-15` read 860 days (1,237,046 minutes) in 13.5 min and worked out all 860 days at its last step, where production's worker had been killed: no restart, no out-of-memory event, the worker process at 137 MB at most (limit 384 MB; the rest of the 384 MB peak was the files' page cache, given back as needed). Minutes, daily values and availability unchanged and equal to production's |
| 2026-12-16 | AWS Digi's daily values worked out at most 31 days at a time (9c7b1d3), on production; no migration | Same commit as staging (5d8b0ae), CI 6/6. Deploy healthy in about 3 min (04:36–04:39 UTC); host routes unchanged, no published ports, the old containers gone, migrations still up to 0017; no worker error, signed in to the AWS Digi server once, no token in the logs, no `SIMOLA_DIGI` in the images' history. The worker and the API cut 859 days into 28 pieces. WIDN's and WIDB's figures (1–15 Dec, November, 2026 to date) equal those from before the deploy; AWS Digi's minutes (859 days), daily values (860) and availability (11,167 rows) unchanged and equal to staging's; the year view gives the same 365 days. No history job needed: production's data was already complete |
| 2026-12-18 | Audit batch 1 (ec5c256) on staging: vite 8.4.4, contrast, API headers, dot-paths 404, log rotation, container hardening; no migration | CI 6/6 on main, staging and tambelan-widb; its zap job started the database, migrate, API and web with the hardening and backed up and restored in the hardened backup container. Frontend lint, types, i18n, 81 unit tests and the browser suite passed locally. Deploy healthy in about 4 min (08:59–09:03 UTC); host routes unchanged, no published ports, the old containers gone. Every container's logs rotate at 5 × 10 MB; migrate, API, worker, web and backup drop all capabilities with no-new-privileges; API and web have a read-only root (writes outside /tmp refused) and the monthly PDF still renders in the API. No worker or API error; signed in to the AWS Digi server once; WIDN, WIDB (over Tailscale) and AWS Digi kept their minutes current. API responses carry CSP, HSTS and Permissions-Policy; `/.env` and `/.git/config` answer 404. The served CSS has the new muted and on-accent colours. Today's and the month's figures equal production's on all three systems; WIDN's and WIDB's 1–14 Dec equal production's |
| 2026-12-18 | Audit batch 1 (ec5c256) on production; no migration | Same commit as staging, CI 6/6. Deploy healthy in about 3 min (09:11–09:14 UTC); host routes unchanged, no published ports, the old containers gone. Every container's logs rotate at 5 × 10 MB; migrate, API, worker, web and backup drop all capabilities with no-new-privileges; API and web have a read-only root, and the monthly PDF still renders in the API. No worker or API error, no token in the logs; signed in to the AWS Digi server once; WIDN, WIDB and AWS Digi kept their minutes current. On the public hostname: API responses carry CSP, HSTS and Permissions-Policy, `/.env` and `/.git/config` answer 404, the API docs stay off, and the served CSS has the new colours. WIDN's and WIDB's figures (1–15 Dec, November, 2026 to date) equal those from before the deploy; today's and the month's figures equal staging's on all three systems |
