"""Keys of other applications against a real database (PRD v2.18, v2.21, FR-INT-001 to FR-INT-003, D:KEY, D:EVT)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola.api.deps import clear_registry_cache
from simola.core.config import get_settings
from tests.integration.browser import Browser, _add_user
from tests.integration.test_records import _drop_parts

pytestmark = pytest.mark.integration

KEYS = "/api/v1/admin/keys"
LAIK = "/api/integration/v1/laik"
EVENTS = "/api/integration/v1/events"
LATEST = "/api/v1/systems/WIDN-CAT3/reports/latest"
AFTN = "/api/v1/systems/WIDN-CAT3/aftn"


def _auth(secret: str) -> dict[str, dict[str, str]]:
    return {"headers": {"authorization": f"Bearer {secret}"}}


def _today() -> date:
    return datetime.now(UTC).date()


@pytest_asyncio.fixture
async def admin(engine: AsyncEngine) -> AsyncIterator[Browser]:
    async with engine.connect() as conn:
        known = await conn.scalar(text("SELECT 1 FROM app_user WHERE username = 'key-admin'"))
    if not known:
        await _add_user(engine, "key-admin", "admin")
    async with Browser() as b:
        assert (await b.login("key-admin")).status_code == 200
        yield b


async def _make(admin: Browser, name: str, scope: str) -> tuple[dict[str, Any], str]:
    r = await admin.send("POST", KEYS, {"name": name, "scope": scope})
    assert r.status_code == 201, r.text
    return r.json()["key"], r.json()["secret"]


async def _in_service_from(engine: AsyncEngine, component_id: int, day: datetime | None) -> None:
    """Set directly: the Admin route would also start a recompute, which this test doesn't need."""
    async with engine.begin() as conn:
        await conn.execute(
            text("UPDATE component SET in_service_from = :d WHERE id = :c"), {"d": day, "c": component_id}
        )
    clear_registry_cache()


async def _audit(admin: Browser, action: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = (await admin.get(f"/api/v1/admin/audit?action={action}")).json()["events"]
    return events


async def test_a_key_is_shown_once_reads_one_thing_and_stops_at_once(
    engine: AsyncEngine, admin: Browser
) -> None:
    key, secret = await _make(admin, "  Test   app ", "components")
    assert (key["name"], key["scope"], key["last_used_at"], key["revoked_at"]) == (
        "Test app",
        "components",
        None,
        None,
    )
    assert key["created_by"] == "Key-Admin"  # the name people know, as on the screen
    async with engine.connect() as conn:
        stored = (
            await conn.execute(text("SELECT * FROM application_key WHERE id = :i"), {"i": key["id"]})
        ).one()
    assert secret not in str(stored) and len(stored.token_hash) == 32
    listed = await admin.get(KEYS)
    assert secret not in listed.text and "hash" not in listed.text
    assert secret not in str(await _audit(admin, "key_created"))

    async with Browser() as app:
        assert (await app.get(f"{LAIK}?on={_today()}")).json()["code"] == "invalid_key"
        assert (await app.get(f"{LAIK}?on={_today()}", **_auth(secret + "x"))).status_code == 401
        # a refused request doesn't make the key "in use"
        assert (await app.get(LATEST, **_auth(secret))).status_code == 403
        assert (await admin.get(KEYS)).json()["keys"][0]["last_used_at"] is None
        assert (await app.get(f"{LAIK}?on={_today()}", **_auth(secret))).status_code == 200
        # one key, one thing: neither the reports, nor anything a person signs in for
        for path in (LATEST, f"{LATEST.removesuffix('/latest')}?day={_today()}", f"{AFTN}/status"):
            r = await app.get(path, **_auth(secret))
            assert (r.status_code, r.json()["code"]) == (403, "key_not_allowed"), path
        for path in (
            "/api/v1/admin/users",
            "/api/v1/internal/health",
            "/api/v1/systems/WIDN-CAT3/alarms/active",
        ):
            assert (await app.get(path, **_auth(secret))).status_code == 401, path
        used = next(k for k in (await admin.get(KEYS)).json()["keys"] if k["id"] == key["id"])
        assert used["last_used_at"] is not None

        taken = await admin.send("POST", KEYS, {"name": "TEST APP", "scope": "reports"})
        assert (taken.status_code, taken.json()["code"]) == (409, "name_taken")
        for body in (
            {"name": "   ", "scope": "reports"},
            {"name": "x", "scope": "everything"},
            {"name": "x"},
        ):
            assert (await admin.send("POST", KEYS, body)).status_code == 422, body

        off = await admin.send("POST", f"{KEYS}/{key['id']}/revoke")
        assert off.status_code == 200 and off.json()["revoked_by"] == "Key-Admin"
        assert (await app.get(f"{LAIK}?on={_today()}", **_auth(secret))).status_code == 401
    again = await admin.send("POST", f"{KEYS}/{key['id']}/revoke")
    assert again.json()["revoked_at"] == off.json()["revoked_at"]
    revoked = [e for e in await _audit(admin, "key_revoked") if e["entity_id"] == "Test app"]
    assert len(revoked) == 1 and revoked[0]["actor"] == "key-admin"
    # the name is free again, and the old key stays in the list after the ones in use
    second, _ = await _make(admin, "Test app", "reports")
    order = [k["id"] for k in (await admin.get(KEYS)).json()["keys"]]
    assert order.index(second["id"]) < order.index(key["id"])
    await admin.send("POST", f"{KEYS}/{second['id']}/revoke")


async def test_a_reports_key_reads_the_reports_and_whether_aftn_sends(
    admin: Browser, monkeypatch: pytest.MonkeyPatch
) -> None:
    """FR-INT-006: the same answers a signed-in user gets, but not a day's AFTN messages nor anything else."""
    monkeypatch.setattr(get_settings(), "reports_open_to", "203.0.113.9")
    assert (await admin.get(KEYS)).json()["open_access"] is True
    key, secret = await _make(admin, "Reports app", "reports")
    async with Browser() as app:
        assert (await app.get(LATEST)).status_code == 401
        r = await app.get(LATEST, **_auth(secret))
        assert r.status_code == 200 and set(r.json()) >= {"metar", "metreport", "taf"}
        assert all("state" in e["aftn"] for t in ("metar", "metreport", "taf") for e in r.json()[t])
        assert (await app.get(f"{LAIK}?on={_today()}", **_auth(secret))).status_code == 403
        reports = LATEST.removesuffix("/latest")
        for path in (
            LATEST,
            f"{reports}?day=2026-11-01&type=metreport",
            f"{reports}/search?from=2026-11-01&to=2026-11-01&type=metar&q=WIDN&limit=3",
        ):
            assert (await app.get(path)).status_code == 401, path
            assert (await app.get(path, **_auth(secret + "x"))).json()["code"] == "invalid_key", path
            mine = await app.get(path, **_auth(secret))
            assert mine.status_code == 200 and mine.json() == (await admin.get(path)).json(), path
        assert (await app.get(LATEST.replace("WIDN-CAT3", "WIDB-CAT1"), **_auth(secret))).status_code == 200

        status = (await app.get(f"{AFTN}/status", **_auth(secret))).json()
        assert set(status) == {
            *("generated_at", "system", "sender", "state", "since", "last_sent_at", "checked_at", "last_24h")
        }
        assert set(status["last_24h"]) == {"sent", "waiting", "not_sent", "unknown", "not_checked"}
        assert (await app.get(f"{AFTN}/status")).status_code == 401
        # WIDB doesn't use AFTN (D:WIDB-T2)
        none = await app.get(f"{AFTN}/status".replace("WIDN-CAT3", "WIDB-CAT1"), **_auth(secret))
        assert (none.status_code, none.json()["code"]) == (404, "no_aftn")
        for path in (f"{AFTN}?day=2026-11-01", "/api/v1/network", "/api/v1/systems/WIDN-CAT3/alarms/active"):
            assert (await app.get(path, **_auth(secret))).status_code == 401, path
    # at an open address a wrong key is still refused, so its owner notices; another application's header is not a key
    async with Browser("203.0.113.9") as app:
        assert (await app.get(LATEST, **_auth(secret + "x"))).json()["code"] == "invalid_key"
        unkeyed = await app.get(LATEST, headers={"authorization": "Bearer abc"})
        assert unkeyed.status_code == 200 and '"aftn"' not in unkeyed.text
        for path in (f"{LATEST.removesuffix('/latest')}?day=2026-11-01", f"{AFTN}/status"):
            assert (await app.get(path)).status_code == 401, path  # the address opens the latest ones only
    await admin.send("POST", f"{KEYS}/{key['id']}/revoke")
    monkeypatch.setattr(get_settings(), "reports_open_to", "")
    assert (await admin.get(KEYS)).json()["open_access"] is False


async def test_the_answer_holds_every_component_as_it_stood_on_the_day(
    engine: AsyncEngine, admin: Browser
) -> None:
    """FR-INT-002: also for past days; each system has its own count, without components out of service; a
    calibration is only given while its own sensor is installed [D:SWAP]."""
    comps = {f"{c['site']}:{c['type']}": c for c in (await admin.get("/api/v1/admin/components")).json()}
    solr, baro = comps["middle:SOLR"], comps["04:BARO"]
    parts = f"/api/v1/admin/components/{solr['id']}/parts"
    part = {
        "role": "Pyranometer",
        "manufacturer": "Maker",
        "model": "P-1",
        "part_number": "PN-1",
        "serial_number": "SN-1",
        "firmware": None,
        "installed_on": "2020-01-01",
        "notes": "not for others",
    }
    first = await admin.send("POST", parts, part)
    assert first.status_code == 201, first.text
    swap = {**part, "serial_number": "SN-2", "installed_on": None}
    r = await admin.send(
        "POST",
        f"/api/v1/admin/parts/{first.json()['id']}/replace",
        {"removed_on": "2020-03-10", "notes": "worn out", "part": swap},
    )
    assert r.status_code == 200, r.text
    cal = await admin.send(
        "POST",
        "/api/v1/admin/calibrations",
        {
            "component_id": solr["id"],
            "date": "2020-02-01",
            "performed_by": "Lab",
            "certificate": "SECRET-NUMBER",
            "next_due": "2021-02-01",
            "interval_months": None,
            "validated_on": "2020-03-01",
            "result": "laik",
            "notes": None,
        },
    )
    assert cal.status_code == 201, cal.text
    # the new sensor's own, a month after it went in
    own = await admin.send(
        "POST",
        "/api/v1/admin/calibrations",
        {
            "component_id": solr["id"],
            "date": "2020-04-10",
            "performed_by": "Lab",
            "certificate": "SECRET-NUMBER",
            "next_due": "2021-04-10",
            "interval_months": None,
            "validated_on": "2020-04-20",
            "result": "laik",
            "notes": None,
            "part_id": r.json()["added"]["id"],
        },
    )
    assert own.status_code == 201, own.text
    await _in_service_from(engine, baro["id"], datetime(2020, 3, 1, tzinfo=UTC))
    key, secret = await _make(admin, "Day app", "components")
    try:
        async with Browser() as app:

            async def on(day: str) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
                r = await app.get(f"{LAIK}?on={day}", **_auth(secret))
                assert r.status_code == 200, r.text
                assert "SECRET-NUMBER" not in r.text and "worn out" not in r.text and "not for" not in r.text
                assert r.json()["on"] == day
                assert [s["code"] for s in r.json()["systems"]] == ["WIDN-CAT3", "WIDB-CAT1", "DIGI-AWS"]
                widn = r.json()["systems"][0]
                return widn, {f"{c['site']}:{c['type']}": c for c in widn["components"]}

            widn, by = await on("2020-01-15")
            assert (widn["laik"], widn["total"], len(by)) == (0, 20, 21)
            assert by["04:BARO"]["in_service"] is False and by["04:BARO"]["laik_operasi"] is False
            assert (by["middle:SOLR"]["calibrated_on"], by["middle:SOLR"]["certificate"]) == (None, None)

            widn, by = await on("2020-02-10")
            s = by["middle:SOLR"]
            assert (s["calibrated_on"], s["valid_until"]) == ("2020-02-01", "2021-02-01")
            assert (s["certificate"], s["laik_operasi"], widn["laik"]) == ("in_process", True, 1)
            assert [p["serial_number"] for p in s["parts"]] == ["SN-1"]
            assert set(s["parts"][0]) == {
                "role",
                "manufacturer",
                "model",
                "part_number",
                "serial_number",
                "firmware",
                "installed_on",
            }

            widn, by = await on("2020-03-09")  # the old part's last day
            s = by["middle:SOLR"]
            assert [p["serial_number"] for p in s["parts"]] == ["SN-1"]
            assert (s["certificate"], s["laik_operasi"], widn["laik"], widn["total"]) == ("laik", True, 1, 21)
            widn, by = await on("2020-03-10")  # the swap's own day: the new part, without a calibration yet
            s = by["middle:SOLR"]
            assert [p["serial_number"] for p in s["parts"]] == ["SN-2"]
            assert (s["calibrated_on"], s["valid_until"], s["certificate"]) == (None, None, None)
            assert (s["laik_operasi"], widn["laik"], widn["total"]) == (False, 0, 21)
            _, by = await on("2021-04-10")  # its own calibration, on the last day it is in date
            s = by["middle:SOLR"]
            assert (s["calibrated_on"], s["certificate"], s["laik_operasi"]) == ("2020-04-10", "laik", True)
            _, by = await on("2021-04-11")  # the day after it fell due
            assert by["middle:SOLR"]["laik_operasi"] is False

            tomorrow = await app.get(f"{LAIK}?on={_today() + timedelta(days=1)}", **_auth(secret))
            assert (tomorrow.status_code, tomorrow.json()["code"]) == (422, "future_day")
    finally:
        await _in_service_from(engine, baro["id"], None)
        for c in (cal, own):
            await admin.send("DELETE", f"/api/v1/admin/calibrations/{c.json()['id']}")
        await admin.send("POST", f"{KEYS}/{key['id']}/revoke")
        await _drop_parts(engine, [solr["id"]])


async def test_lost_minutes_and_alarms_of_each_component(engine: AsyncEngine, admin: Browser) -> None:
    """FR-INT-003: the split of a day's lost minutes, and only the alarms placed on a component."""
    comps = {
        f"{c['site']}:{c['type']}": c["id"] for c in (await admin.get("/api/v1/admin/components")).json()
    }
    day = date(2026, 1, 10)
    lost = {"04:DCP": 100, "04:CEL": 130, "04:ANEM": 100, "22:CEL": 5}
    names = {"evt_cel": ("component", "CEL"), "evt_site": ("site", None), "evt_station": ("station", None)}
    changes = [
        # raised again without an end, then ended; an end after the asked days still counts
        ("evt_cel", "2026-01-10 01:00Z", "warning", True, True, "Ceilometer 04 Dirty Window"),
        ("evt_cel", "2026-01-10 02:00Z", "warning", True, True, "No answer from 192.0.2.7"),
        ("evt_cel", "2026-01-10 02:05Z", "warning", True, False, "acknowledged"),
        ("evt_cel", "2026-01-12 03:00Z", "warning", False, False, "Ceilometer 04 Dirty Window"),
        ("evt_cel", "2026-01-13 04:00Z", "error", True, True, "Ceilometer 04 Dirty Window"),
        ("evt_site", "2026-01-10 05:00Z", "error", True, True, "whole site"),
        ("evt_station", "2026-01-10 06:00Z", "error", True, True, "whole station"),
    ]
    async with engine.begin() as conn:
        system, site = (
            await conn.execute(
                text("SELECT system_id, id FROM site WHERE slug = '04' AND station_code = '04'")
            )
        ).one()
        # other tests may have stored this day's figures: put aside, and back at the end
        stored = "scope_type, scope_id, day, valid, expected, computed_at"
        kept = [
            dict(r)
            for r in (
                await conn.execute(
                    text(f"DELETE FROM availability_daily WHERE day = :d RETURNING {stored}"), {"d": day}
                )
            ).mappings()
        ]
        for scope, sid, minus in (
            ("sla", system, 40),
            *(("component", cid, lost.get(k, 0)) for k, cid in comps.items()),
        ):
            await conn.execute(
                text("INSERT INTO availability_daily (scope_type, scope_id, day, valid, expected)"
                     " VALUES (:t, :i, :d, :v, 1440)"),
                {"t": scope, "i": sid, "d": day, "v": 1440 - minus},
            )  # fmt: skip
        for name, (kind, comp) in names.items():
            await conn.execute(
                text("INSERT INTO alarm_name (system_id, name, place_kind, site_id, component_type, source)"
                     " VALUES (:s, :n, :k, :site, :c, 'seed')"),
                {"s": system, "n": name, "k": kind, "site": None if kind == "station" else site, "c": comp},
            )  # fmt: skip
        for name, at, level, active, raised, message in changes:
            await conn.execute(
                text("INSERT INTO alarm_event (system_id, time, name, type, state, active, raised, message, cdp_ids)"
                     " VALUES (:s, :t, :n, :l, 'pending', :a, :r, :m, '{1}')"),
                {"s": system, "t": datetime.fromisoformat(at), "n": name, "l": level, "a": active, "r": raised,
                 "m": message},
            )  # fmt: skip
    key, secret = await _make(admin, "Events app", "components")
    reports, other = await _make(admin, "Events reports app", "reports")
    try:
        async with Browser() as app:
            assert (await app.get(f"{EVENTS}?from={day}&to={day}")).json()["code"] == "invalid_key"
            assert (await app.get(f"{EVENTS}?from={day}&to={day}", **_auth(other))).status_code == 403
            for query, code in (
                (f"from={day}&to={_today() + timedelta(days=1)}", "future_day"),
                (f"from={day}&to={day - timedelta(days=1)}", "invalid_period"),
                (f"from={day}&to={day + timedelta(days=31)}", "period_too_long"),
            ):
                r = await app.get(f"{EVENTS}?{query}", **_auth(secret))
                assert (r.status_code, r.json()["code"]) == (422, code), query
            r = await app.get(f"{EVENTS}?from={day}&to={day}", **_auth(secret))
            assert r.status_code == 200, r.text
            assert "192.0.2.7" not in r.text and "whole s" not in r.text
            body = r.json()
            assert (body["from"], body["to"]) == (str(day), str(day))
            assert [(s["code"], s["has_alarms"]) for s in body["systems"]] == [
                ("WIDN-CAT3", True),
                ("WIDB-CAT1", True),
                ("DIGI-AWS", False),
            ]
            widn = body["systems"][0]
            assert (widn["history_from"], widn["counted_to"]) == ("2025-12-24", "2026-01-11T00:00:00Z")
            split = {f"{d['site']}:{d['type']}": (d["lost_shared"], d["lost_own"]) for d in widn["days"]}
            assert split == {"04:DCP": (40, 60), "04:CEL": (100, 30), "04:ANEM": (100, 0), "22:CEL": (0, 5)}
            assert {(d["day"], d["expected"]) for d in widn["days"]} == {(str(day), 1440)}
            assert [(a["raised"], a["text"], a["status"], a["ended"]) for a in widn["alarms"]] == [
                ("2026-01-10T01:00:00Z", "Ceilometer 04 Dirty Window", "no_end_logged", None),
                ("2026-01-10T02:00:00Z", None, "ended", "2026-01-12T03:00:00Z"),
            ]
            assert {(a["site"], a["type"], a["name"], a["level"]) for a in widn["alarms"]} == {
                ("04", "CEL", "evt_cel", "warning")
            }
            r = await app.get(f"{EVENTS}?from=2026-01-13&to=2026-01-13", **_auth(secret))
            [last] = r.json()["systems"][0]["alarms"]
            assert (last["level"], last["status"], last["ended"]) == ("error", "no_end_logged", None)
            # before the history: nothing is counted, and nothing is called lost
            r = await app.get(f"{EVENTS}?from=2020-01-01&to=2020-01-31", **_auth(secret))
            assert {(s["counted_to"], len(s["days"]), len(s["alarms"])) for s in r.json()["systems"]} == {
                (None, 0, 0)
            }
    finally:
        async with engine.begin() as conn:
            for table, column in (("alarm_event", "name"), ("alarm_name", "name")):
                await conn.execute(text(f"DELETE FROM {table} WHERE {column} LIKE 'evt\\_%'"))
            await conn.execute(text("DELETE FROM availability_daily WHERE day = :d"), {"d": day})
            if kept:
                await conn.execute(
                    text(f"INSERT INTO availability_daily ({stored}) VALUES (:scope_type, :scope_id, :day, :valid, :expected, :computed_at)"),
                    kept,
                )  # fmt: skip
        for k in (key, reports):
            await admin.send("POST", f"{KEYS}/{k['id']}/revoke")
