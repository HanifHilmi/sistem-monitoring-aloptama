# SIMOLA permission matrix (R3.6, PRD §5.4 and §15.4)

Every API route, the least role it needs, and the PRD §5.4 capability it serves. Public means anyone, without
signing in; Viewer means any signed-in user (Viewer or Admin); Admin means Admins only. Key means another application
with a key for it (FR-INT-001), and nobody else: no session opens such a route.

The matrix is enforced, not only written down:

- `backend/tests/permissions.py` holds the same table for the tests. `tests/unit/test_permissions.py` fails
  when a route is missing from it, and when this page and that table disagree, so neither can drift.
- `tests/integration/test_accounts.py` calls every route as the public, a Viewer and an Admin and checks the
  answer (401 without a session, 403 for a Viewer on an Admin route).
- `tools/security_check.py` repeats the public and signed-out checks against a running site (staging or
  production).

Routes marked Public still shape their answer by role where §5.4 says so: serial and part numbers, and the parts'
notes and authors (assets, R3.7),
suspect detections (detections, data-quality), and flag notes and authors are only in a signed-in user's answer.
The Problems list holds the number of active AWOS alarms only for signed-in users: the public sees no alarm
information at all (OPEN-13 as changed on 2026-11-13; until then the public saw the count). The
calibrations are for signed-in users too since PRD v2.15 (D:LAIK, 2026-12-23): the public answers of *assets* and
*problems* hold no calibration date, status, certificate, result or overdue item. The public only learns whether
each component is calibrated (`calibrated` in *assets*: true, false, or null without a record; v2.16). The security
check fails if a public answer holds more.

METAR, MET REPORT and TAF are for signed-in users since PRD v2.17 (D:RPT, 2026-12-23). *reports/latest* can also answer
the internet addresses in `SIMOLA_REPORTS_OPEN_TO`, without the AFTN status: it let in the one application that read the
reports before v2.17 until it had its own key, and is empty since 2027-01-01, so nobody is let in that way. Since v2.18 a key for the reports opens it too, and since v2.39 (D:RPTAPP,
2027-01-01) also a day, the search, the AFTN status of each report and *aftn/status* (FR-INT-006), but not a day's
AFTN messages. A request with a SIMOLA key is judged by the key alone. Only Cloudflare's own header names the caller; empty, nobody is let in.

The station's networks (FR-NET, PRD v2.27) are for signed-in users: their weak spots are not for the public. Their items
in the Problems panel come from *network/problems*, never from a system's public *problems*. No answer, at any role,
holds a public address, a connection's name or an intranet server's address.

One detail beyond §5.4: a component's **figure change trace** (FR-AUD-003) is open to Viewers, as decided in the R2
design (§4, R2.5). It lists only the audit entries that changed that component's figures in a period; the
audit log itself stays Admin-only.

| PRD §5.4 capability | Route | Least role |
|---|---|---|
| Health checks for the platform | `GET /health` | Public |
|  | `GET /ready` | Public |
| Sign in and out; who is signed in | `GET /api/v1/auth/me` | Public |
|  | `POST /api/v1/auth/login` | Public |
|  | `POST /api/v1/auth/logout` | Public |
| Change one's own password | `POST /api/v1/auth/password` | Viewer |
| View dashboards, KPIs, charts, status, Problems panel (the number of active AWOS alarms only when signed in) | `GET /api/v1/settings/display` | Public |
|  | `GET /api/v1/registry` | Public |
|  | `GET /api/v1/systems` | Public |
|  | `GET /api/v1/systems/{code}` | Public |
|  | `GET /api/v1/systems/{code}/kpis` | Public |
|  | `GET /api/v1/systems/{code}/status` | Public |
|  | `GET /api/v1/systems/{code}/problems` | Public |
|  | `GET /api/v1/systems/{code}/history` | Public |
|  | `GET /api/v1/systems/{code}/calendar` | Public |
|  | `GET /api/v1/systems/{code}/sites/{slug}/components/{component}/series` | Public |
|  | `GET /api/v1/systems/{code}/matrix` | Public |
|  | `GET /api/v1/systems/{code}/outages` | Public |
|  | `GET /api/v1/systems/{code}/daily` | Public |
|  | `GET /api/v1/systems/{code}/minutes` | Public |
|  | `GET /api/v1/definitions` | Public |
| View the drawing of a system's topology: names, areas and lines (what each thing is only signed in; addresses only for Admins) | `GET /api/v1/systems/{code}/topology` | Public |
| View confirmed flags and detections; data-quality summary (suspects only signed in) | `GET /api/v1/systems/{code}/flags` | Public |
|  | `GET /api/v1/systems/{code}/detections` | Public |
|  | `GET /api/v1/systems/{code}/data-quality` | Public |
| View METAR / MET REPORT / TAF | `GET /api/v1/systems/{code}/reports/latest` | Viewer |
|  | `GET /api/v1/systems/{code}/reports` | Viewer |
|  | `GET /api/v1/systems/{code}/reports/search` | Viewer |
|  | `GET /api/v1/systems/{code}/aftn` | Viewer |
|  | `GET /api/v1/systems/{code}/aftn/status` | Viewer |
| View the station's networks: internet, intranet and AFTN | `GET /api/v1/network` | Viewer |
|  | `GET /api/v1/network/problems` | Viewer |
|  | `GET /api/v1/network/awos` | Viewer |
| View pictures of the systems' own web pages, and download them | `GET /api/v1/systems/{code}/pictures` | Viewer |
|  | `GET /api/v1/systems/{code}/pictures/latest.jpg` | Viewer |
|  | `GET /api/v1/systems/{code}/pictures/days/{day}.jpg` | Viewer |
| View asset metadata (serial and part numbers, and calibrations beyond calibrated or not, only signed in) | `GET /api/v1/systems/{code}/assets` | Public |
| View one sensor's own page: every part it had and its calibrations | `GET /api/v1/systems/{code}/sites/{slug}/components/{component_type}` | Viewer |
| View the station's supporting equipment and its parts | `GET /api/v1/systems/{code}/equipment` | Viewer |
|  | `GET /api/v1/systems/{code}/equipment/{item}` | Viewer |
| View AWOS alarm list, history and message text | `GET /api/v1/systems/{code}/alarms/active` | Viewer |
|  | `GET /api/v1/systems/{code}/alarms` | Viewer |
| View infrastructure details (health internals, ingestion diagnostics) | `GET /api/v1/internal/health` | Viewer |
|  | `GET /api/v1/internal/systems/{code}/drift` | Viewer |
| View a component's figure change trace (FR-AUD-003; R2 design: Viewer) | `GET /api/v1/systems/{code}/trace` | Viewer |
| Export monthly PDF and CSV | `GET /api/v1/systems/{code}/exports/daily.csv` | Viewer |
|  | `GET /api/v1/systems/{code}/exports/minutes.csv` | Viewer |
|  | `GET /api/v1/systems/{code}/exports/alarms.csv` | Viewer |
|  | `GET /api/v1/systems/{code}/exports/quality.csv` | Viewer |
|  | `POST /api/v1/systems/{code}/exports/monthly-report` | Viewer |
| Confirm/reject detections; create/remove manual flags | `GET /api/v1/admin/flags` | Admin |
|  | `GET /api/v1/admin/flags/preview` | Admin |
|  | `POST /api/v1/admin/flags` | Admin |
|  | `PATCH /api/v1/admin/flags/{flag_id}` | Admin |
|  | `DELETE /api/v1/admin/flags/{flag_id}` | Admin |
|  | `GET /api/v1/admin/detections` | Admin |
|  | `POST /api/v1/admin/detections/decide` | Admin |
| Edit validity rules, mandatory fields, thresholds, settings | `GET /api/v1/admin/settings` | Admin |
|  | `PUT /api/v1/admin/settings/{key}` | Admin |
|  | `GET /api/v1/admin/mandatory-fields` | Admin |
|  | `GET /api/v1/admin/mandatory-fields/{component_type}/preview` | Admin |
|  | `PUT /api/v1/admin/mandatory-fields/{component_type}` | Admin |
|  | `GET /api/v1/admin/rules` | Admin |
|  | `GET /api/v1/admin/rules/history` | Admin |
|  | `GET /api/v1/admin/rules/dry-run` | Admin |
|  | `GET /api/v1/admin/rules/{rule_id}/versions` | Admin |
|  | `POST /api/v1/admin/rules` | Admin |
|  | `PUT /api/v1/admin/rules/{rule_id}` | Admin |
|  | `DELETE /api/v1/admin/rules/{rule_id}` | Admin |
|  | `GET /api/v1/admin/rules/agreed` | Admin |
|  | `POST /api/v1/admin/rules/agreed/count` | Admin |
|  | `POST /api/v1/admin/rules/agreed/turn-on` | Admin |
| Edit registry, metadata, calibration records, alarm mapping | `GET /api/v1/admin/components` | Admin |
|  | `PATCH /api/v1/admin/components/{component_id}` | Admin |
|  | `GET /api/v1/admin/station` | Admin |
|  | `PUT /api/v1/admin/station` | Admin |
|  | `PUT /api/v1/admin/sites/{slug}` | Admin |
|  | `PUT /api/v1/admin/components/{component_id}/meta` | Admin |
|  | `GET /api/v1/admin/components/{component_id}/calibrations` | Admin |
|  | `POST /api/v1/admin/calibrations` | Admin |
|  | `POST /api/v1/admin/calibrations/batch` | Admin |
|  | `POST /api/v1/admin/calibrations/results` | Admin |
|  | `PATCH /api/v1/admin/calibrations/{cal_id}` | Admin |
|  | `DELETE /api/v1/admin/calibrations/{cal_id}` | Admin |
|  | `GET /api/v1/admin/components/{component_id}/parts` | Admin |
|  | `POST /api/v1/admin/components/{component_id}/parts` | Admin |
|  | `PATCH /api/v1/admin/parts/{part_id}` | Admin |
|  | `POST /api/v1/admin/parts/{part_id}/remove` | Admin |
|  | `POST /api/v1/admin/parts/{part_id}/replace` | Admin |
|  | `POST /api/v1/admin/equipment` | Admin |
|  | `PUT /api/v1/admin/equipment/{item}` | Admin |
|  | `DELETE /api/v1/admin/equipment/{item}` | Admin |
|  | `POST /api/v1/admin/equipment/{item}/parts` | Admin |
|  | `DELETE /api/v1/admin/parts/{part_id}` | Admin |
|  | `PUT /api/v1/admin/topology` | Admin |
|  | `GET /api/v1/admin/alarm-names` | Admin |
|  | `PUT /api/v1/admin/alarm-names/{name}` | Admin |
| Start reprocess / recompute jobs | `GET /api/v1/admin/jobs` | Admin |
|  | `POST /api/v1/admin/jobs` | Admin |
|  | `GET /api/v1/admin/jobs/{job_id}` | Admin |
|  | `POST /api/v1/admin/jobs/{job_id}/cancel` | Admin |
| Manage user accounts | `GET /api/v1/admin/users` | Admin |
|  | `POST /api/v1/admin/users` | Admin |
|  | `PATCH /api/v1/admin/users/{user_id}` | Admin |
|  | `POST /api/v1/admin/users/{user_id}/reset-password` | Admin |
| Make and turn off keys of other applications | `GET /api/v1/admin/keys` | Admin |
|  | `POST /api/v1/admin/keys` | Admin |
|  | `POST /api/v1/admin/keys/{key_id}/revoke` | Admin |
| Components on a day, for another application (inside the server only) | `GET /api/integration/v1/laik` | Key |
| Components' lost minutes and alarms, for another application (inside the server only) | `GET /api/integration/v1/events` | Key |
| The figures of a shift, for another application (inside the server only) | `GET /api/integration/v1/figures` | Key |
| The station's networks over a period, for another application (inside the server only) | `GET /api/integration/v1/network` | Key |
| What a computer inside the AWOS's network found there | `POST /api/v1/systems/{code}/awos-network` | Key |
| View audit log | `GET /api/v1/admin/audit` | Admin |
