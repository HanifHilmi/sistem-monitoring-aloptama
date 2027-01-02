# Runbook: other applications that read SIMOLA (PRD v2.18, v2.21, v2.24, v2.28, v2.31, v2.39, v2.43, FR-INT)

An application reads SIMOLA with a key of its own (Admin → *Kunci aplikasi*). A key is for one thing:

| A key for | Reads | Way in |
|---|---|---|
| Component data: calibrations and metadata, and each system's supporting equipment (v2.31) | `GET /api/integration/v1/laik?on=<UTC day>` | only inside the server, through Coolify's proxy |
| (the same key) lost minutes and AWOS alarms | `GET /api/integration/v1/events?from=<UTC day>&to=<UTC day>`, at most 31 days | the same |
| (the same key) the figures of a shift | `GET /api/integration/v1/figures?from=<UTC time>&to=<UTC time>`, at most 48 hours | the same |
| (the same key) the station's networks | `GET /api/integration/v1/network?from=<UTC time>&to=<UTC time>`, at most 48 hours | the same |
| The reports and AFTN: the latest six of each type | `GET /api/v1/systems/<system>/reports/latest` | SIMOLA's public address |
| (the same key) a day's reports of one type (v2.39) | `GET /api/v1/systems/<system>/reports?day=<UTC day>&type=<metar, metreport or taf>` | the same |
| (the same key) a search (v2.39) | `GET /api/v1/systems/<system>/reports/search?from=<UTC day>&to=<UTC day>&type=<type>&q=<text>`, at most 31 days; `limit` up to 200, `offset` for the next ones | the same |
| (the same key) whether AFTN sends (v2.39) | `GET /api/v1/systems/<system>/aftn/status`, only for a system that uses AFTN | the same |
| **Checking the AWOS network** (v2.43): the one kind that hands something in | `POST /api/v1/systems/<system>/awos-network`, answered with the devices to check | the same. Only for SIMOLA's own program on the computer there: `awos-network.md` |

All send the key as `Authorization: Bearer <key>`.

An application may link to the page of one sensor or one piece of equipment (FR-REG-009); whoever opens it signs in to
SIMOLA with their own account:

- `/systems/<system>/sites/<site>/components/<type>`, for example `/systems/WIDN-CAT3/sites/04/components/ATRH`
- `/systems/<system>/equipment/<code>`, with the code from the list `equipment` in the answer. A code can change (v2.32);
  a link with an earlier one keeps working

Keep a history of equipment under its `id` (v2.32), not under its code or name: only the `id` never changes. An item that
is no longer in the answer was deleted.

## Make a key and hand it over

1. Admin → *Kunci aplikasi* → *Buat kunci*: the application's name and what it may read. The choice can't be changed
   later; make a new key instead.
2. The key is shown once. Paste it straight into that application's settings (in Coolify: a secret environment
   variable of that application). Never send it by chat or email, and never commit it. When somebody else runs the
   application, hand it to them in person.
3. The key shows *Belum pernah dipakai* until the application reads for the first time, then when it was last used
   (to the minute).

**Replace a key**: make the new one under another name, put it in place, wait until the page shows it in use, then
turn the old one off. **A key that leaked or got lost**: turn it off at once, then make a new one. Turning off works from
the next request and can't be undone.

## The way in inside the server

The API has labels for Coolify's proxy in `docker-compose.yml`. The proxy passes `/api/integration/` to the API when the
request asks for the name in `SIMOLA_APPS_HOST` and comes from `SIMOLA_APPS_RANGE`:

- `SIMOLA_APPS_HOST`: a name that only containers on this server can use. On production it is the proxy's own container
  name, so an application needs no extra setting to find it. Staging has another name, so it never answers in
  production's place. Never a public hostname.
- `SIMOLA_APPS_RANGE`: Docker's address range on this server (`default-address-pools`), so the station LAN can't get in.
- In the Coolify application, *Escape special characters in labels* must be off. When it is on, or a variable is
  missing, the labels match nothing and every request gets 404.

The public web server answers 404 on the path, also with a valid key, and Cloudflare never routes the inside name.

The application's address for SIMOLA is `http://<SIMOLA_APPS_HOST>`. It must read production, never staging.

## When an application is refused

| Answer | Why |
|---|---|
| 401 `invalid_key` | no key, a wrong one, or one that was turned off |
| 403 `key_not_allowed` | the key is for the other thing |
| 404 `no_aftn` | this system doesn't use AFTN |
| 401 `not_authenticated` | no SIMOLA key was sent, or this address is only for signed-in people, such as a day's AFTN messages |
| 422 `future_day` | a day after today (UTC) was asked for |
| 422 `invalid_period`, `period_too_long` | `from` is after `to` (shift figures and networks: or in the same minute), or more than 31 days (shift figures and networks: 48 hours) |
| 422 `invalid_time`, `future_period` | shift figures and networks: a time without its UTC offset, or `from` still lies ahead |
| 403 from the proxy, without a code | called from outside Docker's range, such as the station LAN |
| 404 from the proxy | wrong name, or the labels don't match (above) |
| 404 from the web server | `/api/integration/` was asked for at the public address |

## Closing the temporary access by address

**Closed in production on 2027-01-01**: every request of the one application that used it came with its key.

`SIMOLA_REPORTS_OPEN_TO` lets in an application by its internet address until it uses its key. Should it ever be needed
again, close it once the page shows the key in use and every request comes with it: empty the variable in Coolify and
redeploy. The yellow note on the page goes away, and `tools/security_check.py --public` no longer needs
`--reports-open-here`.
