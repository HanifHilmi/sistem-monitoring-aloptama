"""The two lists of systems: GET /registry (the menus, no figures) and GET /systems (the Dashboard's figures).

The menus wait for a list on every page, so theirs must not work out figures or wait for a database connection
behind requests that do (staging, 2026-12-22: up to 10 s with four browsers at once).
"""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

os.environ.setdefault("SIMOLA_DATABASE_URL", "postgresql+asyncpg://unused:unused@localhost:1/unused")

from simola.api import deps
from simola.core import db
from simola.core.timeutil import DAY, day_start, minutes_between
from simola.kpi import engine
from simola.registry import Cdp, Component, MetricField, Site, System

EPOCH = datetime(2020, 1, 1, tzinfo=UTC)
SCOPES = {("sla", 1): 97, ("cdp_flow", 1): 11, ("cdp_flow", 2): 1440, ("component", 11): 7}


def _system(sid: int = 1, code: str = "WIDN-CAT3", coverage: datetime = EPOCH) -> System:
    atrh = Component(11, 1, "ATRH", False, "t", "t", 1, ("TEMP",), ("TEMP",), None, None)
    return System(
        sid,
        code,
        "AWOS_CAT3",
        "sla_ola",
        code,
        code,
        "WIDN",
        coverage,
        (Cdp(1, "CDP1", 1), Cdp(2, "CDP2", 2)),
        (Site(1, "RWY04", "04", "04", "Runway 04", "Runway 04", 1, (atrh,)),),
        {"TEMP": MetricField("TEMP", "temp_c", "numeric", "°C", "t", "t", 1)},
    )


# ------------------------------------------------------------------ the figures of today and of this month
def _minutes(a: datetime, b: datetime) -> engine.Counts:
    """A made-up history: each scope loses every 97th, 11th, 1440th or 7th minute since 2020."""
    counts = engine.Counts()
    n = minutes_between(a, b)
    if n > 0:
        first = minutes_between(EPOCH, a)
        for scope, every in SCOPES.items():
            lost = (first + n - 1) // every - (first - 1) // every
            counts.add(scope, n - lost, n)
    return counts


def _use_made_up_history(monkeypatch: pytest.MonkeyPatch) -> None:
    async def live(_conn: Any, _system: System, a: datetime, b: datetime) -> engine.Counts:
        return _minutes(a, b)

    async def stored(
        _conn: Any, _system: System, first: date, last: date, _group: str
    ) -> tuple[dict[date, engine.Counts], set[date]]:
        days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
        kept = {d for d in days if d.day != 5}  # the 5th has no stored counts: worked out live
        total = engine.Counts()
        for d in kept:
            total.merge(_minutes(day_start(d), day_start(d) + DAY))
        return {first: total}, kept

    async def grace(_conn: Any) -> int:
        return 3

    monkeypatch.setattr(engine, "live_counts", live)
    monkeypatch.setattr(engine, "_rollup_sums", stored)
    monkeypatch.setattr(engine, "grace_minutes", grace)


@pytest.fixture
def made_up_history(monkeypatch: pytest.MonkeyPatch) -> None:
    _use_made_up_history(monkeypatch)


async def _check(now: datetime, coverage: datetime, behind: int) -> None:
    system = _system(coverage=coverage)
    figures_now = now - timedelta(minutes=behind)  # a fetched system stops at its last fetch
    today_start = day_start(now.date())
    conn: Any = None
    want_today, *_ = await engine.period_counts(conn, system, today_start, now, figures_now)
    want_month, *_ = await engine.period_counts(conn, system, today_start.replace(day=1), now, figures_now)
    today, month = await engine.today_and_month(conn, system, now, figures_now)
    for scope in SCOPES:
        assert today.get(scope) == want_today.get(scope), scope
        assert month.get(scope) == want_month.get(scope), scope


@pytest.mark.usefixtures("made_up_history")
@pytest.mark.parametrize(
    ("now", "coverage", "behind"),
    [
        ("2026-12-22T07:48:31", "2025-12-24T00:00:00", 0),  # an ordinary moment
        ("2026-12-01T13:00:00", "2025-12-24T00:00:00", 0),  # the 1st: today is the month
        ("2026-12-01T00:01:10", "2025-12-24T00:00:00", 0),  # nothing of today or of this month counted yet
        ("2026-12-22T00:01:10", "2025-12-24T00:00:00", 0),  # yesterday's last minutes still within the grace
        ("2026-12-22T07:48:31", "2026-12-20T10:20:00", 0),  # coverage began this month
        ("2026-12-22T07:48:31", "2026-12-22T05:00:00", 0),  # coverage began today
        ("2026-12-22T07:48:31", "2025-12-24T00:00:00", 2_000),  # no contact since the day before
        ("2026-12-03T07:48:31", "2025-12-24T00:00:00", 9_000),  # no contact since last month
    ],
)
async def test_today_and_month_are_the_periods_own_figures(now: str, coverage: str, behind: int) -> None:
    await _check(
        datetime.fromisoformat(now).replace(tzinfo=UTC),
        datetime.fromisoformat(coverage).replace(tzinfo=UTC),
        behind,
    )


@pytest.mark.usefixtures("made_up_history")
async def test_today_is_read_once(monkeypatch: pytest.MonkeyPatch) -> None:
    reads: list[tuple[datetime, datetime]] = []
    live = engine.live_counts

    async def counted(conn: Any, system: System, a: datetime, b: datetime) -> engine.Counts:
        reads.append((a, b))
        return await live(conn, system, a, b)

    monkeypatch.setattr(engine, "live_counts", counted)
    now = datetime(2026, 12, 22, 7, 48, tzinfo=UTC)
    conn: Any = None
    await engine.today_and_month(conn, _system(), now, now)
    assert [r for r in reads if r[0] >= day_start(now.date())] == [
        (day_start(now.date()), now - timedelta(minutes=3))
    ]


@given(
    now=st.datetimes(datetime(2026, 11, 28), datetime(2027, 1, 3)),
    coverage=st.datetimes(datetime(2026, 10, 1), datetime(2027, 1, 3)),
    behind=st.integers(0, 60 * 24 * 40),
)
@settings(max_examples=200, deadline=None)
def test_today_and_month_at_any_moment(now: datetime, coverage: datetime, behind: int) -> None:
    with pytest.MonkeyPatch.context() as mp:
        _use_made_up_history(mp)
        asyncio.run(_check(now.replace(tzinfo=UTC), coverage.replace(tzinfo=UTC), behind))


# ------------------------------------------------------------------ the menus' list
class _NoConnection:
    def connect(self) -> Any:
        raise AssertionError(
            "the menus' list must not take a database connection while the registry is cached"
        )


async def _get(path: str) -> httpx.Response:
    from simola.api.app import create_app

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="https://testserver") as client:
        return await client.get(path)


async def test_the_menus_list_needs_no_database_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    listed = [_system(), _system(2, "WIDB-CAT1")]
    monkeypatch.setattr(deps, "_CACHE", (time.monotonic(), listed))
    monkeypatch.setattr(deps, "get_engine", _NoConnection)
    answer = await _get("/api/v1/registry")
    assert answer.status_code == 200
    body = answer.json()
    assert [s["code"] for s in body] == ["WIDN-CAT3", "WIDB-CAT1"]
    assert body[0]["sites"][0]["slug"] == "04" and body[0]["type"] == "AWOS_CAT3"
    assert not {"sla_today", "sla_month", "ola_month", "problems"} & set(body[0])


async def test_an_old_registry_is_read_again_once(monkeypatch: pytest.MonkeyPatch) -> None:
    opened, loads = [], []

    class _Engine:
        @asynccontextmanager
        async def connect(self) -> AsyncIterator[str]:
            opened.append(1)
            yield "connection"

    async def load(conn: Any) -> list[System]:
        loads.append(conn)
        return [_system(code="NEW")]

    old = (time.monotonic() - deps.CACHE_TTL_S - 1, [_system(code="OLD")])
    monkeypatch.setattr(deps, "_CACHE", old)
    monkeypatch.setattr(deps, "get_engine", _Engine)
    monkeypatch.setattr(deps, "load_systems", load)
    assert [s.code for s in await deps.registry()] == ["NEW"]
    assert [s.code for s in await deps.registry()] == ["NEW"]
    assert (len(opened), loads) == (1, ["connection"])


# ------------------------------------------------------------------ the API's database connections
def test_only_the_api_connections_never_build_a_general_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    """The sixth run of a query otherwise plans it for every chunk of the minute tables: 0.3-1.0 s."""
    made: list[dict[str, str]] = []

    def create(_url: str, **kw: Any) -> object:
        made.append(kw["connect_args"]["server_settings"])
        return object()

    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(db, "create_async_engine", create)
    db.get_engine()
    db.make_engine("postgresql+asyncpg://unused", application_name="simola-worker")
    assert made[0]["plan_cache_mode"] == "force_custom_plan" and made[0]["TimeZone"] == "UTC"
    assert "plan_cache_mode" not in made[1]
