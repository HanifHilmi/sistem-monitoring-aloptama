"""WIDB, AWOS CAT.I Tambelan (Post-MVP A, docs/design/tambelan.md): its file layout, the fetcher's checks and
copies, the probe through the Tailscale proxy, the gap causes and the Problems items (pure functions).

Fixtures are WIDB's real files: 9 Dec 2026 as the AWOS web page serves it (LF, trailing spaces dropped), 25 Nov
2026 as copied by Remote Desktop (CRLF), with its 5-minute evening gap (13:30-13:34).
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from simola import alarms, contact
from simola.core.config import Settings
from simola.ingestion import fetch, widn
from simola.ingestion.cat3 import Cat3Ingestor
from simola.ingestion.probe import proxied_probe
from simola.kpi import status
from simola.kpi.outages import Group, Outage, by_cause, split_by_contact
from simola.registry import Cdp, Component, Site, System
from tests.conftest import fixture_text, missing_minutes

T0 = datetime(2026, 12, 9, tzinfo=UTC)


def m(i: int) -> datetime:
    return T0 + timedelta(minutes=i)


def widb() -> System:
    comps = tuple(
        Component(i, 1, c, c == "DCP", c, c, i, (), (), None, None)
        for i, c in enumerate(("DCP", "ATRH", "BARO", "ANEM", "RAIN", "SOLR"), start=1)
    )
    return System(
        2,
        "WIDB-CAT1",
        "AWOS_CAT1",
        "sla_ola",
        "AWOS CAT.I WIDB",
        "AWOS Kat. I WIDB",
        "WIDB",
        datetime(2025, 5, 1, tzinfo=UTC),
        (Cdp(9, "CDP1", 1),),
        (Site(1, "RWY21", "21", "21", "Runway 21", "Runway 21", 1, comps),),
        source="fetch",
        aftn=False,
    )


# ------------------------------------------------------------------------------------------ the file
def test_web_copy_parses_with_the_cat1_layout() -> None:
    res = widn.parse_text(fixture_text("widb_000OneMinute.20261209.dat"), widn.LAYOUTS["AWOS_CAT1"])
    assert len(res.records) == 1440 and res.warnings == 0 and res.skipped_lines == 0
    first = res.records[0]
    assert first.time == T0
    v = first.stations["21"].values
    # 000 20261209 00 00   5  048  ///  ///   269  264  97  10091  2000     9   41
    assert v == {
        "WS": 5.0,
        "WD": 48.0,
        "WGS": 0.0,  # gust rule: wind present, gust missing -> 0
        "WGD": 0.0,
        "TEMP": pytest.approx(26.9),
        "DEWP": pytest.approx(26.4),
        "RH": 97.0,
        "QNH": pytest.approx(1009.1),
        "DA": 2000.0,
        "RA": 0.9,  # tenths of a mm [D:RA]
        "SOL": 41.0,
    }
    assert res.records[-1].time == m(1439)


def test_remote_desktop_copy_has_the_evening_gap() -> None:
    res = widn.parse_text(fixture_text("widb_000OneMinute.20261125.dat"), widn.LAYOUTS["AWOS_CAT1"])
    assert missing_minutes({r.time for r in res.records}, "2026-11-25") == [
        "13:30",
        "13:31",
        "13:32",
        "13:33",
        "13:34",
    ]


def test_widn_layout_is_unchanged() -> None:
    assert widn.LAYOUTS["AWOS_CAT3"] is widn.STATION_SLICES
    assert set(widn.LAYOUTS["AWOS_CAT1"]) == {"21"}


# ------------------------------------------------------------------------------------------ fetching
def test_file_names() -> None:
    d = date(2026, 12, 9)
    assert fetch.file_name("oneminute", d) == "000OneMinute.20261209.dat"
    assert fetch.file_name("alarm", d) == "000ALARM.20261209.dat"
    assert fetch.file_name("metreport", d) == "METREPORT.20261209.log"


def test_check_accepts_the_file_and_an_empty_answer() -> None:
    fetch.check("oneminute", "One Minute Report for WIDB\r\nSTN ...", "WIDB")
    fetch.check("oneminute", "", "WIDB")  # no file yet: the connection is fine
    fetch.check("metar", "METAR/SPECI Report\n...", "WIDB")


@pytest.mark.parametrize(
    ("kind", "content"),
    [
        ("oneminute", "One Minute Report for WIDN\nSTN"),  # another station's file
        ("oneminute", "Error: no such file"),
        ("alarm", "<html><body>Jetty error</body></html>"),
        ("metar", "  <!DOCTYPE html>"),
    ],
)
def test_check_refuses_anything_else(kind: str, content: str) -> None:
    with pytest.raises(fetch.FetchError):
        fetch.check(kind, content, "WIDB")


def test_save_keeps_the_copy_and_both_when_shorter(tmp_path: Path) -> None:
    now = datetime(2026, 12, 10, 3, 4, tzinfo=UTC)
    name = "000OneMinute.20261210.dat"
    assert fetch.save(tmp_path, name, "a\nb\n", now) == "new"
    assert fetch.save(tmp_path, name, "a\nb\n", now) == "same"
    assert fetch.save(tmp_path, name, "a\nb\nc\n", now) == "changed"
    assert fetch.save(tmp_path, name, "a\n", now) == "shorter"  # cut short by a power cut, say
    assert (tmp_path / name).read_text() == "a\n"
    kept = list(tmp_path.glob(f"{name}.*.kept"))
    assert len(kept) == 1 and kept[0].read_text() == "a\nb\nc\n"
    assert not list(tmp_path.glob(".*.part"))


class _Engine:
    """Just enough of an engine for Fetcher.cycle: the database calls themselves are replaced in the test."""

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[None]:
        yield None


@pytest.mark.parametrize("ok", [True, False])
async def test_a_fetched_file_is_read_before_the_fetch_is_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ok: bool
) -> None:
    """The figures run up to the last recorded fetch (contact.figures_now). Recorded before the copy is read, the
    newest minutes showed as missing until the next read, up to a minute later (staging, 14 December 2026)."""
    settings = Settings(
        database_url="postgresql+asyncpg://u:p@localhost:1/x",
        fetch_root=str(tmp_path),
        fetch_urls={"WIDB-CAT1:CDP1": "http://192.0.2.20"},
    )
    ing = Cat3Ingestor(_Engine(), widb(), settings)  # type: ignore[arg-type]
    assert ing.fetcher is not None
    now = datetime(2026, 12, 10, 12, tzinfo=UTC)
    copy = ing.fetcher.folder(ing.system.cdps[0], "oneminute") / "000OneMinute.20261210.dat"
    events: list[tuple[str, object]] = []

    async def get(*_a: object) -> str:
        if not ok:
            raise fetch.FetchError("timeout")
        return "One Minute Report for WIDB\n"

    async def read(at: datetime | None = None) -> dict[str, int]:
        events.append(("read", copy.exists() and at == now))
        return {}

    async def record(_c: object, _s: object, _cdp: object, success: bool, *_a: object) -> None:
        events.append(("recorded", success))

    monkeypatch.setattr(ing.fetcher, "get", get)
    monkeypatch.setattr(ing, "cycle", read)
    monkeypatch.setattr(contact, "record_fetch", record)
    await ing.fetcher.cycle(now)
    assert events == ([("read", True), ("recorded", True)] if ok else [("recorded", False)])


async def test_the_timer_and_the_fetch_never_read_at_the_same_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings(database_url="postgresql+asyncpg://u:p@localhost:1/x", fetch_root=str(tmp_path))
    ing = Cat3Ingestor(_Engine(), widb(), settings)  # type: ignore[arg-type]
    running = most = 0

    async def read_cdp(_cdp: Cdp, _now: datetime) -> int:
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.01)
        running -= 1
        return 1

    monkeypatch.setattr(ing, "_cycle_cdp", read_cdp)
    assert await asyncio.gather(ing.cycle(), ing.cycle()) == [{"CDP1": 1}, {"CDP1": 1}]
    assert most == 1


async def _proxy(answer: bytes) -> tuple[asyncio.AbstractServer, int, list[bytes]]:
    seen: list[bytes] = []

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        seen.append(await reader.readline())
        writer.write(answer)
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    return server, server.sockets[0].getsockname()[1], seen


async def test_probe_through_the_proxy_connects_to_the_web_page_port() -> None:
    server, port, seen = await _proxy(b"HTTP/1.1 200 Connection established\r\n\r\n")
    async with server:
        ok, rtt, err = await proxied_probe(f"http://127.0.0.1:{port}", "http://100.64.0.9", 2.0)
    assert ok and rtt is not None and err is None
    assert seen == [b"CONNECT 100.64.0.9:80 HTTP/1.1\r\n"]


async def test_probe_through_the_proxy_fails_when_the_cdp_is_unreachable() -> None:
    server, port, _ = await _proxy(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
    async with server:
        ok, rtt, err = await proxied_probe(f"http://127.0.0.1:{port}", "http://100.64.0.9:80", 2.0)
    assert not ok and rtt is None and err is not None and "502" in err


# ------------------------------------------------------------------------------------------ causes
def test_no_data_is_split_by_the_periods_without_contact() -> None:
    lost = [
        Outage(m(600), m(660), "cdp_no_data"),
        Outage(m(700), m(705), "field_missing", "21", "ATRH", ("RH",)),
    ]
    out = split_by_contact(lost, [(m(620), m(640))])
    assert sorted((o.start, o.end, o.cause) for o in out) == [
        (m(600), m(620), "dcp_down"),  # contact, but no line: the DCP or sensors
        (m(620), m(640), "power_down"),  # no contact, and no line afterwards: the airport's electricity
        (m(640), m(660), "dcp_down"),
        (m(700), m(705), "field_missing"),
    ]
    totals = by_cause(out)
    assert totals["power_down"] == 20 and totals["dcp_down"] == 40 and totals["cdp_no_data"] == 0


def test_starlink_down_lost_nothing() -> None:
    link = Outage(m(370), m(525), "link_down")
    assert Group(link.start, link.end, link.cause, (link,)).lost == 0
    assert by_cause([link])["link_down"] == 0


def test_contact_limits() -> None:
    assert contact.known_until(datetime(2026, 12, 10, 3, 55, 47, tzinfo=UTC)) == datetime(
        2026, 12, 10, 3, 54, tzinfo=UTC
    )
    now = datetime(2026, 12, 10, 12, tzinfo=UTC)
    assert contact.problem_severity(now - timedelta(minutes=59), now) is None
    assert contact.problem_severity(now - timedelta(hours=1), now) == "major"
    assert contact.problem_severity(now - timedelta(hours=24), now) == "critical"


# ------------------------------------------------------------------------------------------ Problems
def _status(*, contact_state: dict | None = None, flow: str = "producing") -> dict:
    cdp = {
        "code": "CDP1",
        "data_flow": flow,
        "last_data_minute": m(0),
        "reachability": "reachable",
        "rtt_ms": 40,
    }
    if contact_state is not None:
        cdp["contact"] = contact_state
    return {
        "ingestion": [{"cdp": "CDP1", "available": True, "stale": False, "lag_min": 1.0}],
        "ingestion_stale": False,
        "cdps": [cdp],
        "sites": [],
        "backup": {"last_ok": None, "last_run": None},
        "thresholds": {"backup_overdue_h": 26},
    }


def test_no_connection_is_one_item_after_an_hour() -> None:
    now = m(600)
    lost = {"state": "lost", "since": now - timedelta(hours=2), "last_fetch": now - timedelta(hours=2)}
    st = _status(contact_state=lost, flow="unknown")
    st["ingestion"][0]["available"] = False  # would be "log share unavailable": replaced by the one item
    got = status.problems_from_status(widb(), st, now)
    assert got == [
        {
            "code": "no_connection",
            "severity": "major",
            "link": "/systems/WIDB-CAT1",
            "params": {"system": "WIDB", "since": now - timedelta(hours=2)},
        }
    ]


def test_no_connection_shows_no_item_in_its_first_hour() -> None:
    now = m(600)
    lost = {"state": "lost", "since": now - timedelta(minutes=20), "last_fetch": now - timedelta(minutes=20)}
    assert status.problems_from_status(widb(), _status(contact_state=lost, flow="unknown"), now) == []


def test_one_cdp_not_producing_data_is_critical_and_named() -> None:
    ok = {"state": "ok", "since": None, "last_fetch": m(599)}
    got = status.problems_from_status(widb(), _status(contact_state=ok, flow="not_producing"), m(600))
    assert [(p["code"], p["severity"], p["params"].get("cdp")) for p in got] == [
        ("cdp_no_data", "critical", "CDP1")
    ]


# ------------------------------------------------------------------------------------------ alarms
def test_dcp_a_alarms_go_to_runway_21() -> None:
    place = alarms.seed_place(widb(), "DCPA_windSensorWarning")
    assert place == alarms.Place("component", 1, "ANEM")
    assert alarms.seed_place(widb(), "DCPB_windSensorWarning") == alarms.UNMAPPED
