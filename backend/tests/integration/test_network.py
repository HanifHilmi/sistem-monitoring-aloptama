"""The station's network lines against a real database (PRD v2.27, FR-NET): reading the checker's files, the page's
figures and the Problems items. AFTN uses the reports the tests before this one stored."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola import network
from simola.ingestion.net_files import NetReader
from simola.registry import load_systems
from tests.integration.browser import Browser, _add_user

pytestmark = pytest.mark.integration

START = datetime(2026, 10, 30, tzinfo=UTC)
NEWEST = datetime(2026, 11, 2, 2, 59, tzinfo=UTC)
NOW = NEWEST + timedelta(seconds=80)
OURS, THEIRS = "a" * 16, "b" * 16


def at(day: int, hour: int, minute: int) -> datetime:
    return datetime(2026, 11, day, hour, minute, tzinfo=UTC)


def _within(t: datetime, *spans: tuple[datetime, datetime]) -> bool:
    return any(a <= t < b for a, b in spans)


def _rows(t: datetime) -> list[dict[str, Any]]:
    """What the checker would have written for a minute."""
    stamp = t.strftime("%Y-%m-%dT%H:%M:00Z")
    if _within(t, (at(2, 1, 0), at(2, 1, 3))):
        return []  # SIMOLA was off
    out: list[dict[str, Any]] = []
    detour = _within(t, (at(1, 3, 10), at(1, 3, 40)))
    lan = {
        "t": stamp,
        "line": "lan",
        "up": True,
        "ms": 5.0,
        "names": True,
        "exit": THEIRS if detour else OURS,
    }
    out.append(lan)
    if _within(t, (at(1, 12, 0), at(1, 12, 10)), (at(2, 2, 53), at(3, 0, 0))):
        # the provider was out, and for its last minutes the router didn't answer either
        cause = "router" if t.minute in (8, 9) else "provider"
        out.append({"t": stamp, "line": "wlan", "up": False, "cause": cause})
    else:
        out.append(
            {
                "t": stamp,
                "line": "wlan",
                "up": True,
                "ms": 10.0 + t.minute % 10,
                "names": True,
                "exit": THEIRS,
            }
        )
    if t >= at(2, 0, 0):  # the intranet server was set up later
        down = _within(t, (at(2, 0, 30), at(2, 0, 32)))
        row = {"up": False, "cause": "server"} if down else {"up": True, "ms": 23.0}
        out.append({"t": stamp, "line": "intranet", **row})
    if t.minute in (10, 40):
        out.append({"t": stamp, "speed": "lan", "down": 20.0 + (t.minute == 40), "up": 18.0})
    if t.minute in (11, 41):
        failed = {"failed": "down"} if t.minute == 11 and t.hour == 2 else {"down": 15.0, "up": 12.0}
        out.append({"t": stamp, "speed": "wlan", **failed})
    return out


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("net")
    t = START
    while t <= NEWEST:
        with (path / f"net-{t.date()}.jsonl").open("a") as f:
            while t <= NEWEST:
                for row in _rows(t):
                    f.write(json.dumps(row) + "\n")
                t += timedelta(minutes=1)
                if t.hour == 0 and t.minute == 0:
                    break
    return path


def _written(folder: Path) -> int:
    return sum(len(p.read_text().splitlines()) for p in folder.iterdir())


async def _count(engine: AsyncEngine, table: str) -> int:
    async with engine.connect() as conn:
        return int((await conn.execute(text(f"SELECT count(*) FROM {table}"))).scalar_one())


async def test_every_row_is_stored_once_and_a_restart_adds_nothing(engine: AsyncEngine, folder: Path) -> None:
    reader = NetReader(engine, folder)
    n = _written(folder)
    assert await reader.cycle(NOW) == n
    assert await _count(engine, "network_minute") + await _count(engine, "network_speed") == n
    assert await reader.cycle(NOW) == 0  # nothing was added
    again = NetReader(engine, folder)  # the worker restarted: it starts at the last stored day
    assert await again.cycle(NOW) > 0
    assert again.start == date(2026, 11, 2) and date(2026, 11, 1) not in again.offsets
    assert await _count(engine, "network_minute") + await _count(engine, "network_speed") == n
    with (folder / "net-2026-11-02.jsonl").open("a") as f:
        f.write(
            "damaged\n"
            + json.dumps({"t": "2026-11-02T03:00:00Z", "line": "lan", "up": True, "ms": 5.0})
            + "\n"
        )
    assert await reader.cycle(NOW) == 1  # the damaged line is left out, the next one isn't
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM network_minute WHERE time > :t"), {"t": NEWEST})


async def _view(engine: AsyncEngine, period: network.Period, now: datetime = NOW) -> dict[str, Any]:
    async with engine.connect() as conn:
        return await network.view(conn, await load_systems(conn), period, now)


async def test_the_page_of_a_day(engine: AsyncEngine) -> None:
    v = await _view(engine, "24h")
    assert (v["from"], v["to"], v["measuring_since"]) == (at(1, 3, 0), at(2, 3, 0), START)
    lan, wlan, intranet = v["lines"]
    assert (lan["state"], lan["since"], lan["since_exact"]) == ("up", START, False)  # never seen down
    assert (lan["measured"], lan["up"], lan["delay_ms"], lan["usual_ms"]) == (1437, 1437, 5.0, [5.0, 5.0])
    assert [(r["kind"], r["from"], r["to"]) for r in lan["runs"]] == [("off", at(2, 1, 0), at(2, 1, 3))]
    assert lan["exit"] == {"now": "usual", "since": None, "other_line": 1, "other": 0, "shared": False}

    assert (wlan["state"], wlan["since"], wlan["since_exact"]) == ("down", at(2, 2, 53), True)
    assert (wlan["cause"], wlan["delay_ms"], wlan["exit"]["other_line"]) == ("provider", None, 0)
    assert (wlan["measured"], wlan["up"]) == (1437, 1420)
    assert [(r["kind"], r["from"], r["to"], r["cause"]) for r in wlan["runs"]] == [
        ("down", at(1, 12, 0), at(1, 12, 10), "provider"),
        ("off", at(2, 1, 0), at(2, 1, 3), None),
        ("down", at(2, 2, 53), at(2, 3, 0), "provider"),
    ]
    assert len(wlan["delays"]) == 96 and wlan["delays"][0] == 13.0  # the middle one of 15
    assert intranet["measured"] == 177 and intranet["runs"][0]["kind"] == "off"
    assert intranet["exit"] is None and intranet["speed"] is None

    speed = wlan["speed"]
    assert len(speed["slots"]) == 48 and speed["median"] == {"down": 15.0, "up": 12.0}
    assert speed["slots"][46] == {"down": None, "up": None, "tests": 1, "failed": 1}
    assert speed["slots"][47] == {"down": 15.0, "up": 12.0, "tests": 1, "failed": 0}
    assert speed["last"]["time"] == at(2, 2, 41)
    assert [
        (e["kind"], e["line"], e["from"], e["to"], e["minutes"]) for e in v["events"] if e["kind"] != "aftn"
    ] == [
        ("down", "wlan", at(2, 2, 53), None, 7),
        ("off", None, at(2, 1, 0), at(2, 1, 3), 3),
        ("down", "intranet", at(2, 0, 30), at(2, 0, 32), 2),
        ("down", "wlan", at(1, 12, 0), at(1, 12, 10), 10),
        ("exit", "lan", at(1, 3, 10), at(1, 3, 40), 30),
    ]


async def test_the_page_of_thirty_days(engine: AsyncEngine) -> None:
    v = await _view(engine, "30d")
    assert v["from"] == datetime(2026, 10, 4, tzinfo=UTC)
    lan, wlan, _ = v["lines"]
    assert len(lan["days"]) == 30
    assert lan["days"][0] == {"day": date(2026, 10, 4), "measured": 0, "up": 0}  # not measured, not down
    assert wlan["days"][28] == {"day": date(2026, 11, 1), "measured": 1440, "up": 1430}
    assert wlan["days"][29] == {"day": date(2026, 11, 2), "measured": 177, "up": 170}
    assert [s is not None for s in lan["speed"]["slots"]] == [False] * 26 + [True] * 4
    assert lan["speed"]["slots"][28] == {"down": 20.5, "up": 18.0, "tests": 48, "failed": 0}
    assert len((await _view(engine, "7d"))["lines"][0]["speed"]["slots"]) == 42


async def test_aftn_follows_the_messages(engine: AsyncEngine) -> None:
    a = (await _view(engine, "24h"))["aftn"]
    assert (a["system"], a["sender"], a["state"], a["not_sent"]) == ("WIDN-CAT3", "CDP1", "sending", 0)
    assert a["sent"] == sum(s["sent"] for s in a["slots"]) > 90 and len(a["slots"]) == 48
    assert at(2, 2, 20) < a["last"] <= NOW and a["next"] == at(2, 3, 30)


async def test_what_is_a_problem(engine: AsyncEngine) -> None:
    async def codes(now: datetime) -> list[str]:
        async with engine.connect() as conn:
            return [p["code"] for p in await network.problems(conn, now)]

    async with engine.connect() as conn:
        found = await network.problems(conn, NOW)
    assert found == [
        {
            "code": "net_wlan_down",
            "severity": "major",
            "link": "/network",
            "params": {"line": "wlan", "since": at(2, 2, 53), "cause": "provider"},
        }
    ]
    assert await codes(NOW + timedelta(minutes=10)) == []  # no checks come in: nobody knows
    async with engine.begin() as conn:
        put = text("""INSERT INTO network_minute (time, line, up, cause) VALUES (:t, :l, false, :c)
                      ON CONFLICT (line, time) DO UPDATE SET up = false, cause = :c, delay_ms = NULL""")
        for i in range(2):
            for line in ("lan", "intranet"):
                await conn.execute(put, {"t": NEWEST - timedelta(minutes=i), "l": line, "c": "router"})
    assert await codes(NOW) == ["net_wlan_down"]  # two minutes are not yet a problem
    async with engine.begin() as conn:
        for line in ("lan", "intranet"):
            await conn.execute(put, {"t": NEWEST - timedelta(minutes=2), "l": line, "c": "router"})
    assert await codes(NOW) == ["net_lan_down", "net_wlan_down"]  # the intranet is out because the LAN is


async def test_only_signed_in_users_see_it_and_no_address_is_in_it(engine: AsyncEngine) -> None:
    await _add_user(engine, "net-viewer", "viewer")
    async with Browser() as visitor:
        assert (await visitor.get("/api/v1/network")).status_code == 401
        assert (await visitor.get("/api/v1/network/problems")).status_code == 401
    async with Browser() as viewer:
        assert (await viewer.login("net-viewer")).status_code == 200
        for period in ("24h", "7d", "30d"):
            answer = await viewer.get(f"/api/v1/network?period={period}")
            assert answer.status_code == 200 and OURS not in answer.text and THEIRS not in answer.text
            assert [x["state"] for x in answer.json()["lines"]] == ["unknown"] * 3  # these rows are weeks old
        assert (await viewer.get("/api/v1/network?period=1y")).status_code == 422
        assert (await viewer.get("/api/v1/network/problems")).json()["problems"] == []
