"""The station's network lines against a real database (PRD v2.27, FR-NET): reading the checker's files, the page's
figures, the Problems items and what LOGTEK reads (FR-INT-005). Its AFTN part is tested with the AFTN logs, in test_reports_aftn.py."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola import netfigures, network
from simola.ingestion.net_files import NetReader
from simola.registry import load_systems
from tests.integration.browser import Browser, _add_user
from tests.integration.test_keys import KEYS, _auth, _make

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
    if (
        t >= at(2, 0, 0) and t.minute % 5 == 0
    ):  # the intranet server was set up later, and is asked less often
        down = _within(t, (at(2, 0, 30), at(2, 0, 40)))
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
    # 35 checks, each for the five minutes until the next one; the one at 01:00 was missed
    assert (intranet["measured"], intranet["up"], intranet["state"]) == (175, 165, "up")
    assert [(r["kind"], r["from"], r["to"]) for r in intranet["runs"]] == [
        ("off", at(1, 3, 0), at(2, 0, 0)),
        ("down", at(2, 0, 30), at(2, 0, 40)),
        ("off", at(2, 1, 0), at(2, 1, 5)),
    ]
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
        ("down", "intranet", at(2, 0, 30), at(2, 0, 40), 10),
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


async def test_without_messages_the_state_of_aftn_is_not_known(engine: AsyncEngine) -> None:
    a = (await _view(engine, "24h"))["aftn"]  # no AFTN log has been read yet: test_reports_aftn.py does that
    assert (a["system"], a["sender"], a["state"]) == ("WIDN-CAT3", "CDP1", "unknown")
    assert (a["since"], a["next"], a["runs"]) == (None, None, [])


FIGURES = "/api/integration/v1/network"


async def _figures(
    engine: AsyncEngine, start: datetime, end: datetime, down: dict[str, list[datetime]] | None = None
) -> dict[str, Any]:
    """The figures for another application; ``down``: minutes that are down for this one answer only."""
    async with engine.connect() as conn:
        trans = await conn.begin()
        for line, minutes in (down or {}).items():
            await conn.execute(
                text("""UPDATE network_minute SET up = false, cause = 'provider', delay_ms = NULL
                        WHERE line = :l AND time = ANY(:t)"""),
                {"l": line, "t": minutes},
            )
        out = await netfigures.figures_between(conn, await load_systems(conn), start, end, NOW)
        await trans.rollback()
    return out


def _outages(line: dict[str, Any]) -> list[tuple[Any, ...]]:
    return [(o["from"], o["to"], o["minutes"], o["cause"], o["problem"]) for o in line["outages"]]


async def test_the_figures_for_another_application_are_the_pages(engine: AsyncEngine) -> None:
    page = await _view(engine, "24h")
    f = await _figures(engine, page["from"], page["to"])
    assert (f["from"], f["to"], f["counted_to"]) == (page["from"], page["to"], page["to"])
    assert [x["line"] for x in f["lines"]] == ["lan", "wlan", "intranet"]
    for mine, its in zip(f["lines"], page["lines"], strict=True):
        assert (mine["measured"], mine["up"]) == (its["measured"], its["up"])
        assert sorted((o["from"], o["to"], o["cause"]) for o in mine["outages"]) == [
            (r["from"], r["to"], r["cause"]) for r in its["runs"] if r["kind"] == "down"
        ]
        if its["speed"] is None:
            assert mine["speed"] is None and mine["detour_minutes"] is None
            continue
        assert {"down": mine["speed"]["down_mbps"], "up": mine["speed"]["up_mbps"]} == its["speed"]["median"]
        slots = [s for s in its["speed"]["slots"] if s]
        assert mine["speed"]["tests"] == sum(s["tests"] for s in slots)
        assert mine["speed"]["failed"] == sum(s["failed"] for s in slots)
    lan, wlan, intranet = f["lines"]
    assert (lan["detour_minutes"], wlan["detour_minutes"]) == (30, 0)
    assert _outages(wlan) == [
        (at(1, 12, 0), at(1, 12, 10), 10, "provider", True),
        (at(2, 2, 53), at(2, 3, 0), 7, "provider", True),
    ]
    assert _outages(intranet) == [(at(2, 0, 30), at(2, 0, 40), 10, "server", True)]


async def test_an_interruption_is_judged_whole_at_the_edge_of_a_shift(engine: AsyncEngine) -> None:
    until = await _figures(engine, at(1, 0, 0), at(1, 12, 2))  # the WLAN goes down two minutes before its end
    assert _outages(until["lines"][1]) == [(at(1, 12, 0), at(1, 12, 2), 2, "provider", True)]
    since = await _figures(engine, at(1, 12, 9), at(1, 20, 0))
    assert _outages(since["lines"][1]) == [(at(1, 12, 9), at(1, 12, 10), 1, "router", True)]
    # SIMOLA was off from 01:00 to 01:03: that cuts an interruption in two entries, and doesn't end it
    cut = await _figures(engine, at(2, 0, 0), at(2, 2, 0), {"lan": [at(2, 0, 59), at(2, 1, 3), at(2, 1, 4)]})
    assert _outages(cut["lines"][0]) == [
        (at(2, 1, 3), at(2, 1, 5), 2, "provider", True),
        (at(2, 0, 59), at(2, 1, 0), 1, "provider", True),
    ]
    # up for one minute in between: two short ones, neither a problem
    twice = await _figures(engine, at(2, 0, 0), at(2, 2, 0), {"lan": [at(2, 1, m) for m in (10, 11, 13, 14)]})
    assert [o["problem"] for o in twice["lines"][0]["outages"]] == [False, False]


async def test_how_far_the_figures_are_counted(engine: AsyncEngine) -> None:
    running = await _figures(engine, at(2, 2, 0), at(2, 14, 0))
    assert (running["to"], running["counted_to"]) == (at(2, 14, 0), at(2, 3, 0))
    assert running["lines"][0]["measured"] == 60
    ahead = await _figures(engine, at(2, 3, 0), at(2, 14, 0))  # no minute of it has been checked yet
    assert ahead["counted_to"] is None
    assert [(x["measured"], x["up"], x["outages"]) for x in ahead["lines"]] == [(0, 0, [])] * 3
    assert ahead["lines"][0]["speed"] == {"tests": 0, "failed": 0, "down_mbps": None, "up_mbps": None}
    # before the first check ever: counted, and nothing was measured
    old = await _figures(engine, START - timedelta(hours=8), START)
    assert (old["counted_to"], old["lines"][0]["measured"], old["lines"][0]["detour_minutes"]) == (
        START,
        0,
        None,
    )


async def test_the_address_of_the_figures(engine: AsyncEngine) -> None:
    await _add_user(engine, "net-admin", "admin")
    good = {"from": "2026-11-01T03:00:00Z", "to": "2026-11-02T03:00:00Z"}
    ahead = [(datetime.now(UTC) + timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:00Z") for m in (10, 60)]
    async with Browser() as admin, Browser() as app:
        assert (await admin.login("net-admin")).status_code == 200
        key, secret = await _make(admin, "Network app", "components")
        reports, other = await _make(admin, "Network reports app", "reports")
        try:
            r = await app.get(FIGURES, params=good, **_auth(secret))
            assert r.status_code == 200, r.text
            assert OURS not in r.text and THEIRS not in r.text  # not even a fingerprint
            body = r.json()
            assert (body["from"], body["to"], body["counted_to"]) == (good["from"], good["to"], good["to"])
            assert set(body["lines"][0]) == {
                "line",
                "measured",
                "up",
                "outages",
                "detour_minutes",
                "speed",
            }
            assert (body["aftn"]["system"], body["aftn"]["stops"]) == ("WIDN-CAT3", [])
            assert (await app.get(FIGURES, params=good)).json()["code"] == "invalid_key"
            assert (await app.get(FIGURES, params=good, **_auth(other))).status_code == 403
            assert (await admin.get(FIGURES, params=good)).status_code == 401  # a sign-in opens nothing here
            for a, b, code in (
                ("2026-11-01T03:00:00", good["to"], "invalid_time"),
                (good["to"], good["from"], "invalid_period"),
                (good["from"], "2026-11-03T03:01:00Z", "period_too_long"),
                (ahead[0], ahead[1], "future_period"),
            ):
                r = await app.get(FIGURES, params={"from": a, "to": b}, **_auth(secret))
                assert (r.status_code, r.json()["code"]) == (422, code), (a, b)
        finally:
            for k in (key, reports):
                await admin.send("POST", f"{KEYS}/{k['id']}/revoke")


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
        for t, line in ((59, "lan"), (58, "lan"), (55, "intranet")):
            await conn.execute(put, {"t": at(2, 2, t), "l": line, "c": "router"})
    assert await codes(NOW) == [
        "net_wlan_down"
    ]  # two minutes, or one check of the intranet: not yet a problem
    async with engine.begin() as conn:
        for t, line in ((57, "lan"), (50, "intranet")):
            await conn.execute(put, {"t": at(2, 2, t), "l": line, "c": "router"})
    assert await codes(NOW) == ["net_lan_down", "net_wlan_down"]  # the intranet is out because the LAN is
    async with engine.begin() as conn:
        for t in (50, 55):
            await conn.execute(put, {"t": at(2, 2, t), "l": "intranet", "c": "server"})
    assert await codes(NOW) == ["net_lan_down", "net_intranet_down", "net_wlan_down"]  # its own fault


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
