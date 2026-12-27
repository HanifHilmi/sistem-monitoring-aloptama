"""The checks of PRD v2.11 against a real database (FR-DQ-001, -003..006, -009).

A quiet week of March 2026 is written for the three WIDN sites, with one event of each kind in it:
- 2 March 10:00, runway 04's temperature is 8 °C low for ten minutes: one spike, not two steps;
- 2 March 12:00, Middle's wind speed and direction stand still for half an hour: one suspect on both fields;
- 3 March 05:00, runway 22's humidity is 25 points low for twenty minutes: one suspect, on that site;
- 2-4 March, runway 04's QNH is 0.4 hPa low all day: a drift that ended; from 6 March runway 22's temperature is
  2 °C high: a drift that goes on.
Everything written here is removed at the end, so the tests that follow see the figures without it.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola.dq import detect, drift
from simola.registry import System, load_system
from tests.integration.browser import Browser, _add_user
from tests.integration.test_admin_ops import run_queued

pytestmark = pytest.mark.integration

SYS = "/api/v1/systems/WIDN-CAT3"
A = datetime(2026, 3, 2, tzinfo=UTC)
B = datetime(2026, 3, 9, tzinfo=UTC)
WEEK = {"from": "2026-03-02T00:00:00Z", "to": "2026-03-09T00:00:00Z"}
RULES = "/api/v1/admin/rules"


async def _system(engine: AsyncEngine) -> System:
    async with engine.connect() as conn:
        system = await load_system(conn, "WIDN-CAT3")
    assert system is not None
    return system


@pytest.fixture(scope="module")
async def admin_name(engine: AsyncEngine) -> AsyncIterator[str]:
    args = {"a": A, "b": B}
    await run_queued(engine)
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM dq_site_offset"))
        await conn.execute(text("DELETE FROM dq_field_history"))  # kept for a week
        await conn.execute(
            text("""
            INSERT INTO awos_cat3_minute (time, site_id, all_missing, temp_c, dewp_c, rh_pct, qnh_hpa,
                                          wind_speed_kt, wind_dir_deg, source_cdp_id)
            SELECT t, s.id, false,
                   CASE WHEN s.slug = '04' AND t >= '2026-03-02 10:00Z' AND t < '2026-03-02 10:10Z' THEN 20
                        WHEN s.slug = '22' AND t >= '2026-03-06 00:00Z' THEN 30 ELSE 28 END,
                   24,
                   CASE WHEN s.slug = '22' AND t >= '2026-03-03 05:00Z' AND t < '2026-03-03 05:20Z' THEN 55
                        ELSE 80 END,
                   CASE WHEN s.slug = '04' AND t < '2026-03-05 00:00Z' THEN 1009.6 ELSE 1010 END,
                   5,
                   CASE WHEN s.slug = 'middle' AND t >= '2026-03-02 12:00Z' AND t < '2026-03-02 12:30Z' THEN 106
                        ELSE 100 + 10 * (extract(minute FROM t)::int % 2) END,
                   (SELECT min(n.id) FROM cdp_node n WHERE n.system_id = s.system_id)
            FROM site s CROSS JOIN generate_series(CAST(:a AS timestamptz),
                                                   CAST(:b AS timestamptz) - interval '1 minute',
                                                   interval '1 minute') AS t
            WHERE s.system_id = (SELECT id FROM system WHERE code = 'WIDN-CAT3')
        """),
            args,
        )
    await _add_user(engine, "chk-admin", "admin")
    await _add_user(engine, "chk-viewer", "viewer")
    yield "chk-admin"
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE job SET status = 'cancelled' WHERE status IN ('queued', 'running')"))
        mine = "(SELECT rule_id FROM dq_rule_version WHERE created_by = 'chk-admin')"
        await conn.execute(
            text(
                "DELETE FROM invalid_interval WHERE source = 'detection' AND source_id IN "
                f"(SELECT id FROM dq_detection WHERE rule_id IN {mine})"
            )
        )
        await conn.execute(text(f"DELETE FROM dq_detection WHERE rule_id IN {mine}"))
        await conn.execute(text("UPDATE dq_rule_version SET enabled = false WHERE created_by = 'chk-admin'"))
        await conn.execute(
            text("DELETE FROM availability_daily WHERE day >= CAST(:a AS date) AND day < CAST(:b AS date)"),
            {"a": A.date(), "b": B.date()},
        )
        await conn.execute(text("DELETE FROM alarm_event WHERE name = 'chk_ATRH'"))
        await conn.execute(text("DELETE FROM alarm_name WHERE name = 'chk_ATRH'"))
        await conn.execute(text("DELETE FROM calibration_record WHERE created_by = 'chk-admin'"))
        await conn.execute(text("DELETE FROM dq_site_offset"))
        await conn.execute(text("DELETE FROM dq_field_history"))  # kept for a week
        await conn.execute(text("DELETE FROM awos_cat3_minute WHERE time >= :a AND time < :b"), args)


async def _rule(admin: Browser, component: str, field: str, type: str, params: dict[str, Any]) -> int:
    """Turns on such a rule for all sites: a new one, or the proposal an earlier test left."""
    body = {"component_type": component, "field": field, "type": type, "params": params, "enabled": True}
    key = {k: body[k] for k in ("component_type", "field", "type")}
    old = next(
        (r for r in (await admin.get(RULES)).json() if r["site"] is None and {k: r[k] for k in key} == key),
        None,
    )
    r = (
        await admin.send("PUT", f"{RULES}/{old['id']}", body)
        if old
        else await admin.send("POST", RULES, body)
    )
    assert r.status_code in (200, 201), r.text
    assert r.json()["rule"]["type"] == type and r.json()["job"]["type"] == "detect"
    return int(r.json()["rule"]["id"])


async def _found(engine: AsyncEngine, rule_id: int) -> list[tuple[str, str, int, dict[str, Any]]]:
    """(site, start, minutes, evidence) of a rule's detections in the week."""
    async with engine.connect() as conn:
        rows = await conn.execute(
            text("""
            SELECT s.slug, d.start_at, d.end_at, d.evidence FROM dq_detection d
            JOIN component c ON c.id = d.component_id JOIN site s ON s.id = c.site_id
            WHERE d.rule_id = :r AND d.start_at >= :a AND d.start_at < :b ORDER BY d.start_at, s.slug
        """),
            {"r": rule_id, "a": A, "b": B},
        )
        return [
            (
                r[0],
                r[1].strftime("%d %H:%M"),
                int((r[2] - r[1]).total_seconds() // 60),
                r[3] if isinstance(r[3], dict) else json.loads(r[3]),
            )
            for r in rows
        ]


async def test_a_spike_with_both_rules_is_one_suspect(engine: AsyncEngine, admin_name: str) -> None:
    system = await _system(engine)
    async with Browser() as admin:
        await admin.login(admin_name)
        step = await _rule(admin, "ATRH", "TEMP", "step", {"max_change": 3})
        await run_queued(engine)
        # The step rule alone sees the jump away and the jump back...
        jumps = [
            ("04", "02 10:00", 1, {"change": -8.0}),
            ("04", "02 10:10", 1, {"change": 8.0}),
        ]
        assert await _found(engine, step) == jumps
        # ...and once there is a spike rule, the whole stretch away is one suspect (FR-DQ-003.2).
        spike = await _rule(admin, "ATRH", "TEMP", "spike", {"max_change": 3, "back": 30})
        await run_queued(engine)
        away = [("04", "02 10:00", 10, {"change": -8.0})]
        assert await _found(engine, spike) == away and await _found(engine, step) == []

        # Live, the jump is a step until the value is back; the run may also start or end inside the stretch.
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM dq_detection WHERE rule_id = :r"), {"r": spike})
            t = datetime(2026, 3, 2, 10, 5, tzinfo=UTC)
            await detect.run(conn, system, t - timedelta(minutes=30), t)
        assert await _found(engine, step) == jumps[:1] and await _found(engine, spike) == []
        async with engine.begin() as conn:
            await detect.run(conn, system, t, t + timedelta(minutes=30))
        assert await _found(engine, spike) == away and await _found(engine, step) == []

        # Turning the spike rule off gives the steps back.
        body = {
            "component_type": "ATRH",
            "field": "TEMP",
            "type": "spike",
            "params": {"max_change": 3, "back": 30},
        }
        off = await admin.send("PUT", f"{RULES}/{spike}", {**body, "enabled": False})
        assert off.status_code == 200 and off.json()["withdrawn"] == 1 and off.json()["job"]
        await run_queued(engine)
        assert await _found(engine, step) == jumps and await _found(engine, spike) == []


async def test_frozen_wind_is_one_suspect_on_both_fields(engine: AsyncEngine, admin_name: str) -> None:
    async with Browser() as admin:
        await admin.login(admin_name)
        history = await admin.get(f"{RULES}/history", params={"component_type": "ANEM", "field": "WS"})
        both = {"minutes": 15, "ignore": [0], "with": "WD"}
        assert history.status_code == 200 and history.json()["proposed"]["stuck"] == both
        rule = await _rule(admin, "ANEM", "WS", "stuck", both)
        await run_queued(engine)
        assert await _found(engine, rule) == [("middle", "02 12:00", 30, {"value": 5.0, "with_value": 106.0})]
        for field in ("WS", "WD"):  # the queue finds it under either field
            queue = await admin.get(
                "/api/v1/admin/detections",
                params={"status": "suspect", "site": "middle", "field": field, "type": "stuck"},
            )
            assert [d["minutes"] for d in queue.json()["detections"]] == [30]
            assert queue.json()["detections"][0]["params"]["with"] == "WD"

        ids = [queue.json()["detections"][0]["id"]]
        decide = "/api/v1/admin/detections/decide"
        assert (
            await admin.send("POST", decide, {"ids": ids, "decision": "confirm", "note": "Froze."})
        ).status_code == 200
        await run_queued(engine)
        scope = {"scope": "component:middle:ANEM", **WEEK}
        outages = (await admin.get(f"{SYS}/outages", params=scope)).json()
        assert outages["by_cause"]["detection"] == 30
        assert "WS + WD" in json.dumps(outages)
        assert (
            await admin.send("POST", decide, {"ids": ids, "decision": "reject", "note": "Undone."})
        ).status_code == 200
        await run_queued(engine)
        outages = (await admin.get(f"{SYS}/outages", params=scope)).json()
        assert outages["by_cause"].get("detection", 0) == 0


async def test_spatial_marks_the_site_that_is_off_and_shows_its_alarms(
    engine: AsyncEngine, admin_name: str
) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text("""
            INSERT INTO alarm_name (system_id, name, place_kind, site_id, component_type, source)
            SELECT system_id, 'chk_ATRH', 'component', id, 'ATRH', 'seed' FROM site WHERE slug = '22'
        """)
        )
        await conn.execute(
            text("""
            INSERT INTO alarm_event (system_id, time, name, type, state, active, raised, message, cdp_ids)
            SELECT s.system_id, t, 'chk_ATRH', 'warning', 'ACTIVE', true, r, m, '{1}' FROM site s,
                (VALUES (timestamptz '2026-03-03 03:59Z', true, 'too early'),
                        ('2026-03-03 04:10Z', true, 'an hour before'),
                        ('2026-03-03 05:10Z', true, 'during'),
                        ('2026-03-03 05:11Z', false, 'acknowledged'),
                        ('2026-03-03 05:20Z', true, 'after')) AS v (t, r, m)
            WHERE s.slug = '22'
        """)
        )
    async with Browser() as admin, Browser() as visitor:
        await admin.login(admin_name)
        base = {"component_type": "ATRH", "field": "RH", "type": "spatial"}
        for change, code in (
            ({"component_type": "RAIN", "field": "RA"}, "spatial_field"),
            ({"site": "04"}, "spatial_all_sites"),
            ({"params": {"minutes": 15}}, "invalid_difference"),
            ({"field": "DEWP", "params": {"max_diff": 4, "minutes": 15, "drift": 1}}, "drift_field"),
        ):
            draft = {"params": {"max_diff": 15, "minutes": 15}, **base, **change}
            refused = await admin.send("POST", RULES, draft)
            assert refused.status_code == 422 and refused.json()["code"] == code, (change, refused.text)
        stuck = {
            "component_type": "ANEM",
            "field": "WD",
            "type": "stuck",
            "params": {"minutes": 9, "with": "RH"},
        }
        refused = await admin.send("POST", RULES, stuck)
        assert refused.status_code == 422 and refused.json()["code"] == "invalid_second_field"

        history = (
            await admin.get(f"{RULES}/history", params={"component_type": "ATRH", "field": "RH"})
        ).json()
        assert history["proposed"]["spatial"] == {"max_diff": 15.0, "minutes": 15, "drift": 8.0}
        between = {s["site"]: s for s in history["spatial"]["sites"]}
        assert between["22"]["longest_minutes"] >= 20

        rule = await _rule(admin, "ATRH", "RH", "spatial", {"max_diff": 15, "minutes": 15})
        await run_queued(engine)
        assert await _found(engine, rule) == [("22", "03 05:00", 20, {"diff": -25.0})]
        params = {"scope": "component:22:ATRH", **WEEK}
        seen = [
            d for d in (await admin.get(f"{SYS}/detections", params=params)).json() if d["type"] == "spatial"
        ]
        assert [a["message"] for a in seen[0]["alarms"]] == ["an hour before", "during"]
        assert seen[0]["alarm_count"] == 2
        assert (await visitor.get(f"{SYS}/detections", params=params)).json() == []


async def test_drift_warns_signed_in_users_and_changes_no_figure(
    engine: AsyncEngine, admin_name: str
) -> None:
    system = await _system(engine)
    url = "/api/v1/internal/systems/WIDN-CAT3/drift"
    now = B + timedelta(minutes=30)
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM dq_site_offset"))  # a decision above recomputed 2 March
        days = (B.date() - system.coverage_start.date()).days
        assert [await drift.fill(conn, system, now) for _ in range(4)] == [31, 31, days - 62, 0]
        await conn.execute(
            text("""
            INSERT INTO calibration_record (component_id, date, performed_by, next_due, created_by)
            SELECT c.id, '2026-03-05', 'Tester', '2027-03-05', 'chk-admin'
            FROM component c JOIN site s ON s.id = c.site_id
            WHERE s.slug = '04' AND c.type_code = 'BARO'
        """)
        )
    async with Browser() as admin, Browser() as viewer, Browser() as visitor:
        await admin.login(admin_name)
        await viewer.login("chk-viewer")
        assert (await visitor.get(url)).status_code == 401
        assert (await viewer.get(url)).json() == {
            "system": "WIDN-CAT3",
            "from": None,
            "to": None,
            "fields": [],
        }
        await _rule(admin, "BARO", "QNH", "spatial", {"max_diff": 1, "minutes": 15, "drift": 0.3})
        await _rule(admin, "ATRH", "TEMP", "spatial", {"max_diff": 9, "minutes": 15, "drift": 1})
        view = (await viewer.get(url)).json()
        assert [(f["field"], f["limit"], f["unit"]) for f in view["fields"]] == [
            ("QNH", 0.3, "hPa"),
            ("TEMP", 1.0, "°C"),
        ]
        assert view["to"] == "2026-03-08"
        qnh = {s["site"]: s for s in view["fields"][0]["sites"]}
        assert qnh["04"]["drifts"] == [{"start": "2026-03-02", "end": "2026-03-04"}]
        assert qnh["04"]["drifting_since"] is None and qnh["04"]["calibrations"] == ["2026-03-05"]
        assert qnh["04"]["offsets"][-7:] == [-0.4, -0.4, -0.4, 0.0, 0.0, 0.0, 0.0]
        assert qnh["04"]["offsets"][-8] is None  # a day without data
        assert qnh["middle"]["drifts"] == [] == qnh["22"]["drifts"]
        temp = {s["site"]: s for s in view["fields"][1]["sites"]}
        assert temp["22"]["drifting_since"] == "2026-03-06"
        assert temp["22"]["latest"] == {"day": "2026-03-08", "offset": 2.0}

        found = [
            p
            for p in (await viewer.get(f"{SYS}/problems")).json()["problems"]
            if p["code"] == "sensor_drifting"
        ]
        assert len(found) == 1 and found[0]["severity"] == "minor"
        assert found[0]["params"] == {
            "site": "RWY22",
            "component": "ATRH",
            "field": "TEMP",
            "offset": 2.0,
            "unit": "°C",
            "since": "2026-03-06",
            "calibrated": None,
        }
        public = (await visitor.get(f"{SYS}/problems")).json()["problems"]
        assert not any(p["code"] == "sensor_drifting" for p in public)

        # A sensor known to be broken, under a flag that is still running, has no warning (PRD v2.23, D:MARK).
        async with engine.begin() as conn:
            fid = await conn.scalar(
                text("""
                WITH f AS (
                    INSERT INTO flag (system_id, start_at, end_at, reason, note, created_by)
                    SELECT system_id, '2026-03-06T00:00Z', NULL, 'sensor_fault', 'drift test', 'test'
                    FROM site WHERE slug = '22' RETURNING id
                ), fc AS (
                    INSERT INTO flag_component (flag_id, component_id)
                    SELECT f.id, c.id FROM f, component c JOIN site s ON s.id = c.site_id
                    WHERE s.slug = '22' AND c.type_code = 'ATRH'
                )
                SELECT id FROM f
            """)
            )
        known = (await viewer.get(f"{SYS}/problems")).json()["problems"]
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM flag_component WHERE flag_id = :id"), {"id": fid})
            await conn.execute(text("DELETE FROM flag WHERE id = :id"), {"id": fid})
        assert not any(p["code"] == "sensor_drifting" for p in known)

        # A warning only: nothing is raised by it, and flagged minutes are left out of the average.
        await run_queued(engine)
        async with engine.begin() as conn:
            assert (
                await conn.scalar(
                    text(
                        "SELECT count(*) FROM dq_detection WHERE type = 'spatial' AND field_code IN ('QNH', 'TEMP')"
                        " AND start_at >= :a AND start_at < :b"
                    ),
                    {"a": A, "b": B},
                )
                == 0
            )
            await conn.execute(
                text("""
                INSERT INTO dq_detection (rule_id, rule_version, component_id, field_code, type, params,
                                          start_at, end_at, evidence, status, decided_by, decided_at)
                SELECT v.rule_id, v.version, c.id, 'TEMP', 'spatial', '{}', '2026-03-08 00:00Z',
                       '2026-03-08 13:00Z', '{}', 'confirmed', 'chk-admin', now()
                FROM dq_rule_version v JOIN dq_rule r ON r.id = v.rule_id, component c JOIN site s ON s.id = c.site_id
                WHERE r.type = 'spatial' AND r.field_code = 'TEMP' AND s.slug = '22' AND c.type_code = 'ATRH'
            """)
            )
            await drift.store_days(conn, system, [date(2026, 3, 8)], now)
            left = await conn.scalar(
                text("""
                SELECT o.minutes FROM dq_site_offset o JOIN component c ON c.id = o.component_id
                JOIN site s ON s.id = c.site_id
                WHERE s.slug = '22' AND o.field_code = 'TEMP' AND o.day = '2026-03-08'
            """)
            )
            assert left == 11 * 60
