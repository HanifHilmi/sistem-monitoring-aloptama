"""The figures of a shift for another application, against a real database (PRD v2.24, FR-INT-004, D:SHIFT).

The outage page is the measure: for every component and CDP the answer must hold its numbers and causes. The causes of
a fetched CDP and of AWS Digi's logger, and the AFTN counts, are checked where those tests have their data
(test_widb.py, test_aws_digi.py, test_reports_aftn.py).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola import shift
from tests.integration.browser import Browser, _add_user
from tests.integration.test_admin_ops import _ingestor
from tests.integration.test_keys import KEYS, _auth, _make

pytestmark = pytest.mark.integration

FIGURES = "/api/integration/v1/figures"
SYS = "/api/v1/systems/WIDN-CAT3"
DAY = date(2026, 11, 3)
MARK_FROM, MARK_TO = "2026-11-03T06:00:00Z", "2026-11-03T06:20:00Z"


@pytest.fixture(scope="module")
async def marked(engine: AsyncEngine) -> AsyncIterator[str]:
    """One day of real data, a flag of 20 minutes and two suspects, one of them outside the shift. All taken away."""
    ing = await _ingestor(engine)
    await ing.reprocess_day(DAY, now=datetime(2026, 11, 4, 3, 0, tzinfo=UTC))
    await _add_user(engine, "shift-admin", "admin")
    where = "FROM component c JOIN site s ON s.id = c.site_id WHERE s.slug = '04' AND c.type_code = "
    async with engine.begin() as conn:
        flag = await conn.scalar(
            text("INSERT INTO flag (system_id, start_at, end_at, reason, note, created_by)"
                 " VALUES (:s, :a, :b, 'maintenance', 'never outside SIMOLA', 'shift-admin') RETURNING id"),
            {"s": ing.system.id, "a": _time(MARK_FROM), "b": _time(MARK_TO)},
        )  # fmt: skip
        await conn.execute(
            text(f"INSERT INTO flag_component (flag_id, component_id) SELECT :f, c.id {where} 'ATRH'"),
            {"f": flag},
        )
        await conn.execute(
            text("INSERT INTO invalid_interval (component_id, during, source, source_id)"
                 f" SELECT c.id, tstzrange(:a, :b), 'flag', :f {where} 'ATRH'"),
            {"f": flag, "a": _time(MARK_FROM), "b": _time(MARK_TO)},
        )  # fmt: skip
        rule = await conn.scalar(
            text("INSERT INTO dq_rule (system_id, component_type_code, field_code, type)"
                 " VALUES (:s, 'BARO', 'QNH', 'range') RETURNING id"),
            {"s": ing.system.id},
        )  # fmt: skip
        await conn.execute(
            text("INSERT INTO dq_rule_version (rule_id, version, params, enabled, created_by)"
                 " VALUES (:r, 1, '{}', false, 'shift-admin')"),
            {"r": rule},
        )  # fmt: skip
        for a, b, status in (
            ("2026-11-03T03:50:00Z", "2026-11-03T04:10:00Z", "suspect"),  # touches the start of the shift
            ("2026-11-03T05:00:00Z", "2026-11-03T05:10:00Z", "suspect"),
            ("2026-11-03T05:30:00Z", "2026-11-03T05:40:00Z", "rejected"),
            ("2026-11-03T12:00:00Z", "2026-11-03T12:10:00Z", "suspect"),  # begins where it ends
        ):
            await conn.execute(
                text("INSERT INTO dq_detection (rule_id, rule_version, component_id, field_code, type, params,"
                     " start_at, end_at, status)"
                     f" SELECT :r, 1, c.id, 'QNH', 'range', '{{}}', :a, :b, :st {where} 'BARO'"),
                {"r": rule, "a": _time(a), "b": _time(b), "st": status},
            )  # fmt: skip
    yield "shift-admin"
    async with engine.begin() as conn:
        await conn.execute(
            text("DELETE FROM invalid_interval WHERE source = 'flag' AND source_id = :f"), {"f": flag}
        )
        await conn.execute(text("DELETE FROM flag_component WHERE flag_id = :f"), {"f": flag})
        await conn.execute(text("DELETE FROM flag WHERE id = :f"), {"f": flag})
        await conn.execute(text("DELETE FROM dq_detection WHERE rule_id = :r"), {"r": rule})
        await conn.execute(text("DELETE FROM dq_rule_version WHERE rule_id = :r"), {"r": rule})
        await conn.execute(text("DELETE FROM dq_rule WHERE id = :r"), {"r": rule})


def _time(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


async def _outages(admin: Browser, period: dict[str, str], scope: str) -> dict[str, Any]:
    r = await admin.get(f"{SYS}/outages", params={**period, "scope": scope, "limit": "500"})
    assert r.status_code == 200, r.text
    body: dict[str, Any] = r.json()
    return body


def _same_as_the_page(shown: dict[str, Any], page: dict[str, Any]) -> None:
    assert (shown["valid"], shown["expected"]) == (
        page["availability"]["valid"],
        page["availability"]["expected"],
    )
    assert len(shown["gaps"]) <= shift.MAX_GAPS
    if len(page["intervals"]) <= shift.MAX_GAPS:
        by_cause = Counter[str]()
        for g in shown["gaps"]:
            by_cause[g["cause"]] += g["minutes"]
        assert by_cause == Counter({c: n for c, n in page["by_cause"].items() if n})
        assert sum(by_cause.values()) == page["availability"]["missing"]


async def test_the_figures_of_a_shift_are_the_ones_on_the_outage_page(
    engine: AsyncEngine, marked: str
) -> None:
    async with Browser() as admin, Browser() as app:
        assert (await admin.login(marked)).status_code == 200
        key, secret = await _make(admin, "Shift app", "components")
        try:
            for period in (
                {"from": "2026-11-03T04:00:00Z", "to": "2026-11-03T12:00:00Z"},
                {"from": "2026-11-03T20:00:00Z", "to": "2026-11-04T02:00:00Z"},  # over midnight
            ):
                r = await app.get(FIGURES, params=period, **_auth(secret))
                assert r.status_code == 200, r.text
                assert "never outside SIMOLA" not in r.text and "shift-admin" not in r.text
                body = r.json()
                assert (body["from"], body["to"]) == (period["from"], period["to"])
                assert [(s["code"], s["has_alarms"], s["aftn"] is None) for s in body["systems"]] == [
                    ("WIDN-CAT3", True, False),
                    ("WIDB-CAT1", True, True),
                    ("DIGI-AWS", False, True),
                ]
                widn = body["systems"][0]
                assert (widn["counted_to"], widn["waiting_minutes"]) == (period["to"], 0)
                assert len(widn["components"]) == 21 and len(widn["cdps"]) == 2
                for c in widn["components"]:
                    _same_as_the_page(c, await _outages(admin, period, f"component:{c['site']}:{c['type']}"))
                for c in widn["cdps"]:
                    _same_as_the_page(c, await _outages(admin, period, f"cdp:{c['code']}"))

            r = await app.get(
                FIGURES,
                params={"from": "2026-11-03T04:00:30Z", "to": "2026-11-03T12:00:59Z"},
                **_auth(secret),
            )
            by_key = {f"{c['site']}:{c['type']}": c for c in r.json()["systems"][0]["components"]}
            flagged = [g for g in by_key["04:ATRH"]["gaps"] if g["cause"] == "flagged"]
            assert flagged == [
                {"from": MARK_FROM, "to": MARK_TO, "minutes": 20, "cause": "flagged", "reason": "maintenance"}
            ]
            assert {k: c["suspects"] for k, c in by_key.items() if c["suspects"]} == {"04:BARO": 2}
            assert all(c["in_service"] for c in by_key.values())
        finally:
            await admin.send("POST", f"{KEYS}/{key['id']}/revoke")


async def test_what_the_address_refuses_and_a_shift_that_still_runs(engine: AsyncEngine, marked: str) -> None:
    now = datetime.now(UTC).replace(second=0, microsecond=0)

    def z(t: datetime) -> str:
        return t.isoformat().replace("+00:00", "Z")

    async with Browser() as admin, Browser() as app:
        assert (await admin.login(marked)).status_code == 200
        key, secret = await _make(admin, "Shift refusals app", "components")
        reports, other = await _make(admin, "Shift reports app", "reports")
        try:
            good = {"from": "2026-11-03T04:00:00Z", "to": "2026-11-03T12:00:00Z"}
            assert (await app.get(FIGURES, params=good)).json()["code"] == "invalid_key"
            assert (await app.get(FIGURES, params=good, **_auth(other))).status_code == 403
            assert (await admin.get(FIGURES, params=good)).status_code == 401  # a sign-in opens nothing here
            for a, b, code in (
                ("2026-11-03T04:00:00", "2026-11-03T12:00:00Z", "invalid_time"),
                ("2026-11-03T12:00:00Z", "2026-11-03T04:00:00Z", "invalid_period"),
                ("2026-11-03T04:00:00Z", "2026-11-05T04:01:00Z", "period_too_long"),
                (z(now + timedelta(minutes=10)), z(now + timedelta(hours=1)), "future_period"),
            ):
                r = await app.get(FIGURES, params={"from": a, "to": b}, **_auth(secret))
                assert (r.status_code, r.json()["code"]) == (422, code), (a, b)

            # a shift that ends later is counted up to the grace before now
            r = await app.get(
                FIGURES,
                params={"from": z(now - timedelta(hours=2)), "to": z(now + timedelta(hours=6))},
                **_auth(secret),
            )
            widn = r.json()["systems"][0]
            counted = _time(widn["counted_to"])
            assert now - timedelta(minutes=5) <= counted <= now
            assert {c["expected"] for c in widn["components"]} == {
                int((counted - (now - timedelta(hours=2))).total_seconds() // 60)
            }
            # one that only just began isn't counted at all yet
            r = await app.get(
                FIGURES,
                params={"from": z(now - timedelta(minutes=1)), "to": z(now + timedelta(hours=8))},
                **_auth(secret),
            )
            for s in r.json()["systems"]:
                assert s["counted_to"] is None
                assert {(c["expected"], c["valid"], len(c["gaps"])) for c in s["components"]} == {(0, 0, 0)}
        finally:
            for k in (key, reports):
                await admin.send("POST", f"{KEYS}/{k['id']}/revoke")
