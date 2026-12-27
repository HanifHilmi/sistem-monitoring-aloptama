"""Turning on a station's agreed rules together (FR-DQ-010) against a real database, with Tambelan's own list.

Four days around 1 March 2026 are written for Tambelan: its pressure is 990 hPa for twenty minutes over midnight, and
its dew point jumps away and back. The count changes nothing and finds what the detection run finds afterwards. One
rule an Admin had on with older limits gets the agreed ones; one an Admin saved since the agreement is left alone.
Everything written here is removed at the end, so the tests that follow see the station without rules.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola.dq import agreed
from tests.integration.browser import Browser, _add_user
from tests.integration.test_admin_ops import run_queued

pytestmark = pytest.mark.integration

SYS = "WIDB-CAT1"
RULES = "/api/v1/admin/rules"
AGREED = f"{RULES}/agreed"
A = datetime(2026, 2, 27, tzinfo=UTC)
B = datetime(2026, 3, 3, tzinfo=UTC)
MINE = f"(SELECT id FROM dq_rule WHERE system_id = (SELECT id FROM system WHERE code = '{SYS}'))"


@pytest.fixture(scope="module")
async def admin_name(engine: AsyncEngine) -> AsyncIterator[str]:
    await run_queued(engine)
    async with engine.begin() as conn:
        await conn.execute(
            text("""
            INSERT INTO awos_cat3_minute (time, site_id, all_missing, temp_c, dewp_c, rh_pct, qnh_hpa, source_cdp_id)
            SELECT t, s.id, false,
                   28 + 0.1 * (extract(minute FROM t)::int % 3),
                   CASE WHEN t >= '2026-03-01 10:00Z' AND t < '2026-03-01 10:06Z' THEN 12
                        ELSE 24 + 0.1 * (extract(minute FROM t)::int % 3) END,
                   80 + extract(minute FROM t)::int % 3,
                   CASE WHEN t >= '2026-02-28 23:50Z' AND t < '2026-03-01 00:10Z' THEN 990
                        ELSE 1010 + 0.1 * (extract(minute FROM t)::int % 3) END,
                   (SELECT min(n.id) FROM cdp_node n WHERE n.system_id = s.system_id)
            FROM site s CROSS JOIN generate_series(CAST(:a AS timestamptz),
                                                   CAST(:b AS timestamptz) - interval '1 minute',
                                                   interval '1 minute') AS t
            WHERE s.system_id = (SELECT id FROM system WHERE code = :s)
        """),
            {"a": A, "b": B, "s": SYS},
        )
    await _add_user(engine, "agr-admin", "admin")
    yield "agr-admin"
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE job SET status = 'cancelled' WHERE status IN ('queued', 'running')"))
        await conn.execute(text(f"DELETE FROM dq_detection WHERE rule_id IN {MINE}"))
        await conn.execute(text(f"DELETE FROM dq_rule_version WHERE rule_id IN {MINE}"))
        await conn.execute(text(f"DELETE FROM dq_rule WHERE id IN {MINE}"))
        await conn.execute(
            text("""
            DELETE FROM awos_cat3_minute WHERE time >= :a AND time < :b
              AND site_id IN (SELECT s.id FROM site s JOIN system y ON y.id = s.system_id WHERE y.code = :s)
        """),
            {"a": A, "b": B, "s": SYS},
        )


async def _view(admin: Browser) -> dict[str, Any]:
    r = await admin.get(AGREED, params={"system": SYS})
    assert r.status_code == 200, r.text
    return dict(r.json())


def _actions(view: dict[str, Any]) -> dict[str, str]:
    return {f"{r['component_type']}:{r['field']}:{r['type']}": r["action"] for r in view["rules"]}


def _counted(view: dict[str, Any]) -> dict[str, tuple[int, int]]:
    return {
        f"{s['component_type']}:{r['field']}:{r['type']}": (r["suspects"], r["withdrawn"])
        for s in view["result"]["sensors"]
        for r in s["rules"]
    }


async def _count(admin: Browser, engine: AsyncEngine) -> dict[str, Any]:
    r = await admin.send("POST", f"{AGREED}/count", {"system": SYS})
    assert r.status_code == 201, r.text
    asked = r.json()["count"]
    assert asked["type"] == "count_rules" and asked["status"] == "queued"
    again = await admin.send("POST", f"{AGREED}/count", {"system": SYS})
    assert again.json()["count"]["id"] == asked["id"]  # one count at a time
    assert asked["id"] in await run_queued(engine)
    view = await _view(admin)
    assert view["count"]["status"] == "done", view["count"]
    return view


async def _rules(admin: Browser) -> dict[str, dict[str, Any]]:
    rows = (await admin.get(RULES, params={"system": SYS})).json()
    return {f"{x['component_type']}:{x['field']}:{x['type']}": x for x in rows}


async def _suspects(engine: AsyncEngine) -> dict[str, int]:
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(f"""
            SELECT r.component_type_code || ':' || r.field_code || ':' || r.type, count(*)
            FROM dq_detection d JOIN dq_rule r ON r.id = d.rule_id
            WHERE d.status = 'suspect' AND d.rule_id IN {MINE} GROUP BY 1
        """)
        )
        return {str(r[0]): int(r[1]) for r in rows}


async def _turn_on(admin: Browser, sensors: list[str], key: str) -> Any:
    return await admin.send(
        "POST", f"{AGREED}/turn-on", {"system": SYS, "component_types": sensors, "key": key}
    )


async def test_counting_changes_nothing_and_turning_on_finds_what_was_counted(
    engine: AsyncEngine, admin_name: str
) -> None:
    async with Browser() as admin:
        assert (await admin.login(admin_name)).status_code == 200
        first = await _view(admin)
        assert set(_actions(first).values()) == {"on"} and len(first["rules"]) == 28
        assert first["count"] is None and first["result"] is None and first["run"] is None

        # Turning on without a count is refused.
        r = await _turn_on(admin, ["BARO"], first["key"])
        assert (r.status_code, r.json()["code"]) == (409, "not_counted")

        # One rule was on before the agreement with wider limits, another is an Admin's own later choice.
        base = {"system": SYS, "component_type": "BARO", "type": "range", "enabled": True}
        for field, params in (("QNH", {"min": 995, "max": 1025}), ("DA", {"min": -900, "max": 5000})):
            r = await admin.send("POST", RULES, {**base, "field": field, "params": params})
            assert r.status_code == 201, r.text
        await run_queued(engine)
        assert await _suspects(engine) == {"BARO:QNH:range": 1}
        async with engine.begin() as conn:
            await conn.execute(
                text(f"""
                UPDATE dq_rule_version SET created_at = '2026-11-05'
                WHERE rule_id IN (SELECT id FROM dq_rule WHERE id IN {MINE} AND field_code = 'QNH')
            """)
            )
        before = await _rules(admin)
        view = await _count(admin, engine)
        assert view["key"] != first["key"]
        actions = _actions(view)
        assert (actions["BARO:QNH:range"], actions["BARO:DA:range"]) == ("limit", "kept")
        assert next(r for r in view["rules"] if r["action"] == "limit")["old"] == {"min": 995, "max": 1025}
        counted = _counted(view)
        assert len(counted) == 27 and "BARO:DA:range" not in counted
        assert counted["BARO:QNH:range"] == (1, 1)  # once over midnight; the old limit's suspect goes
        assert counted["ATRH:DEWP:spike"][0] == 1 and counted["ATRH:DEWP:step"][0] == 0
        assert await _rules(admin) == before  # nothing was added, turned on or changed
        assert await _suspects(engine) == {"BARO:QNH:range": 1}

        # A count for other rules than the stored ones is refused, and nothing is saved.
        async with engine.begin() as conn:
            await conn.execute(
                text("""
                INSERT INTO job (type, params, created_by, status, finished_at)
                VALUES ('count_rules', CAST(:p AS jsonb), 'agr-admin', 'done', now())
            """),
                {"p": json.dumps({"system": SYS, "key": first["key"]})},
            )
        r = await _turn_on(admin, ["BARO"], first["key"])
        assert (r.status_code, r.json()["code"]) == (409, "rules_changed")
        assert await _rules(admin) == before

        # The dew-point sensor stays out at first.
        some = sorted({k.split(":")[0] for k in counted} - {"ATRH"})
        r = await _turn_on(admin, some, view["key"])
        assert r.status_code == 200, r.text
        done = r.json()
        mine = {k: n for k, (n, _) in counted.items() if not k.startswith("ATRH")}
        assert (done["rules"], done["withdrawn"], done["job"]["type"]) == (len(mine), 1, "detect")
        assert (await _view(admin))["run"]["id"] == done["job"]["id"]
        await run_queued(engine)
        assert await _suspects(engine) == {k: n for k, n in mine.items() if n}
        rules = await _rules(admin)
        assert all(rules[k]["enabled"] and rules[k]["changed_by"] == admin_name for k in mine)
        assert rules["BARO:QNH:range"]["params"] == {"min": 1000, "max": 1020}
        assert rules["BARO:DA:range"]["params"] == {"min": -900, "max": 5000}
        assert not any(k.startswith("ATRH") for k in rules)

        # What was left out still waits, and can follow later.
        view = await _count(admin, engine)
        assert view["run"] is None
        waiting = {k for k, a in _actions(view).items() if a in ("on", "limit")}
        assert waiting == {k for k in counted if k.startswith("ATRH")}
        assert _counted(view) == {k: v for k, v in counted.items() if k in waiting}
        assert (await _turn_on(admin, ["ATRH"], view["key"])).status_code == 200
        await run_queued(engine)
        assert await _suspects(engine) == {k: n for k, (n, _) in counted.items() if n}

        # Nothing is left to do.
        r = await admin.send("POST", f"{AGREED}/count", {"system": SYS})
        assert (r.status_code, r.json()["code"]) == (409, "nothing_waiting")

    async with engine.connect() as conn:
        log = [
            r[0]
            for r in await conn.execute(
                text("SELECT action FROM audit_event WHERE actor = 'agr-admin' AND action LIKE 'rule_%'")
            )
        ]
    # The two rules the Admin made, then one entry per agreed rule: 26 new ones and the changed limit.
    assert (log.count("rule_created"), log.count("rule_changed")) == (2 + 26, 1)


async def test_a_station_without_an_agreed_list_has_nothing_to_turn_on(
    engine: AsyncEngine, admin_name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(agreed, "document", lambda code: None)  # every station has a list by now
    async with Browser() as admin:
        assert (await admin.login(admin_name)).status_code == 200
        r = await admin.get(AGREED, params={"system": "DIGI-AWS"})
        assert r.status_code == 200 and r.json() is None
        r = await admin.send("POST", f"{AGREED}/count", {"system": "DIGI-AWS"})
        assert (r.status_code, r.json()["code"]) == (409, "nothing_waiting")
