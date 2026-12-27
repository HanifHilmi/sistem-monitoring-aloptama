"""`simola import-rules` against a real database (FR-DQ-002, OPEN-08), with the two stations' own files.

Tambelan starts without rules: its file adds them, all off and proposed, and a second run changes nothing. A rule an
Admin turned on is left alone. WIDN's file is only checked against its registry. Tambelan's rules are removed at the
end, so the tests that follow see the station without them.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola.cli import _cmd_import_rules
from simola.dq.agreed import FILES
from tests.integration.browser import Browser, _add_user

pytestmark = pytest.mark.integration

WIDB = {"system": "WIDB-CAT1"}
RULES = "/api/v1/admin/rules"


@pytest.fixture(scope="module")
async def admin_name(engine: AsyncEngine) -> AsyncIterator[str]:
    await _add_user(engine, "imp-admin", "admin")
    yield "imp-admin"
    mine = "(SELECT id FROM dq_rule WHERE system_id = (SELECT id FROM system WHERE code = 'WIDB-CAT1'))"
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE job SET status = 'cancelled' WHERE status IN ('queued', 'running')"))
        await conn.execute(text(f"DELETE FROM dq_detection WHERE rule_id IN {mine}"))
        await conn.execute(text(f"DELETE FROM dq_rule_version WHERE rule_id IN {mine}"))
        await conn.execute(text(f"DELETE FROM dq_rule WHERE id IN {mine}"))


async def _run(path: Path, capsys: pytest.CaptureFixture[str], *, dry_run: bool = False) -> dict[str, Any]:
    args = argparse.Namespace(file=str(path), actor="rules-import", dry_run=dry_run)
    assert await _cmd_import_rules(args) == 0
    *lines, last = capsys.readouterr().out.strip().splitlines()
    return {**json.loads(last), "lines": lines}


async def _rules(admin: Browser, system: str) -> dict[str, dict[str, Any]]:
    r = await admin.get(RULES, params={"system": system})
    assert r.status_code == 200, r.text
    return {f"{x['component_type']}:{x['field']}:{x['type']}": x for x in r.json()}


async def _audit(engine: AsyncEngine) -> list[tuple[str, dict[str, Any] | None, dict[str, Any]]]:
    async with engine.connect() as conn:
        rows = await conn.execute(
            text("SELECT action, before, after FROM audit_event WHERE actor = 'rules-import' ORDER BY id")
        )
        load = lambda v: json.loads(v) if isinstance(v, str) else v  # noqa: E731
        return [(r[0], load(r[1]), load(r[2])) for r in rows]


async def test_the_agreed_rules_are_added_off_and_only_once(
    engine: AsyncEngine, admin_name: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    file = FILES / "WIDB-CAT1.json"
    async with Browser() as admin:
        assert (await admin.login(admin_name)).status_code == 200
        assert await _rules(admin, "WIDB-CAT1") == {}

        dry = await _run(file, capsys, dry_run=True)
        assert (dry["added"], len(dry["lines"]), dry["dry_run"]) == (28, 28, True)
        assert (
            await _rules(admin, "WIDB-CAT1") == {} and await _audit(engine) == []
        )  # a dry run writes nothing

        done = await _run(file, capsys)
        assert (done["added"], done["changed"], done["on"]) == (28, 0, 0)
        rules = await _rules(admin, "WIDB-CAT1")
        assert len(rules) == 28
        assert all(r["proposed"] and not r["enabled"] and r["version"] == 1 for r in rules.values())
        assert rules["BARO:QNH:range"]["params"] == {"min": 1000, "max": 1020}
        assert rules["ANEM:WS:stuck"]["params"] == {"minutes": 15, "ignore": [0], "with": "WD"}
        log = await _audit(engine)
        assert [a for a, _, _ in log] == ["rule_created"] * 28
        assert all(after["proposed"] and not after["enabled"] for _, _, after in log)
        async with engine.connect() as conn:
            waiting = await conn.scalar(
                text(
                    "SELECT count(*) FROM job WHERE type = 'detect' AND status = 'queued' AND created_by = 'rules-import'"
                )
            )
        assert waiting == 0  # nothing is on, so there is nothing to check again

        again = await _run(file, capsys)
        assert (again["same"], again["added"], again["changed"], again["lines"]) == (28, 0, 0, [])
        assert len(await _audit(engine)) == 28

        # An Admin turns one on; the file then has other values for it and for one that is off.
        on = rules["BARO:QNH:stuck"]
        body = {**WIDB, "component_type": "BARO", "field": "QNH", "type": "stuck", "params": on["params"]}
        r = await admin.send("PUT", f"{RULES}/{on['id']}", {**body, "enabled": True})
        assert r.status_code == 200, r.text
        other = json.loads(file.read_text())
        for e in other["rules"]:
            if (e["field"], e["type"]) == ("QNH", "stuck"):
                e["params"] = {"minutes": 240}
            if (e["field"], e["type"]) == ("QNH", "range"):
                e["params"] = {"min": 995, "max": 1025}
        path = tmp_path / "other.json"
        path.write_text(json.dumps(other))
        third = await _run(path, capsys)
        assert (third["on"], third["changed"], third["same"]) == (1, 1, 26)
        rules = await _rules(admin, "WIDB-CAT1")
        kept, moved = rules["BARO:QNH:stuck"], rules["BARO:QNH:range"]
        assert (kept["params"], kept["enabled"], kept["version"]) == ({"minutes": 180}, True, 2)
        assert (moved["params"], moved["enabled"]) == ({"min": 995, "max": 1025}, False)
        assert moved["proposed"] and moved["version"] == 2  # still waiting for an Admin
        action, before, after = (await _audit(engine))[-1]
        assert action == "rule_changed" and before == {"params": {"min": 1000, "max": 1020}}
        assert after == {"params": {"min": 995, "max": 1025}}

        # One wrong entry: nothing at all is written.
        other["rules"][0]["params"] = {"min": 10, "max": 5}
        other["rules"][1]["params"] = {"minutes": 90}
        path.write_text(json.dumps(other))
        assert (
            await _cmd_import_rules(argparse.Namespace(file=str(path), actor="rules-import", dry_run=False))
            == 2
        )
        assert "ANEM:WD:range: invalid_range" in capsys.readouterr().err
        assert await _rules(admin, "WIDB-CAT1") == rules


async def test_widns_list_fits_its_registry_and_touches_no_other_station(
    engine: AsyncEngine, admin_name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    async with Browser() as admin:
        assert (await admin.login(admin_name)).status_code == 200
        before = await _rules(admin, "WIDB-CAT1")
        dry = await _run(FILES / "WIDN-CAT3.json", capsys, dry_run=True)
        assert dry["system"] == "WIDN-CAT3"
        assert dry["added"] + dry["changed"] + dry["same"] + dry["on"] == 42
        assert await _rules(admin, "WIDB-CAT1") == before


async def test_aws_digis_list_fits_its_sensors_and_long_names_are_accepted(
    engine: AsyncEngine, admin_name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    dry = await _run(FILES / "DIGI-AWS.json", capsys, dry_run=True)
    assert (dry["added"], len(dry["lines"]), dry["dry_run"]) == (26, 26, True)
    async with Browser() as admin:
        assert (await admin.login(admin_name)).status_code == 200
        assert await _rules(admin, "DIGI-AWS") == {}
        body = {"system": "DIGI-AWS", "component_type": "ANEM", "field": "wind_direction_prevailing_60"}
        r = await admin.send("POST", RULES, {**body, "type": "range", "params": {}})
        assert (r.status_code, r.json()["code"]) == (422, "range_needs_a_limit")  # not refused for its length
