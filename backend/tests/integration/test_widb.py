"""WIDB, AWOS CAT.I Tambelan (Post-MVP A, docs/design/tambelan.md) against a real database (CI only):

- migration 0015 adds the system as designed [D:WIDB-T1, T2, T4, T10];
- a fetched copy is read with the CAT.I layout into the shared minute tables [D:WIDB-P4];
- the periods without contact: figures stop at the last fetch (waiting for data), a gap inside a period is the
  airport's electricity, the lines that arrived later are Starlink with no minute lost (FR-ING-017, FR-KPI-003);
- the API: the registry says how WIDB is read, and no connection for over a day is one Critical item.

The day is WIDB's real 25 November 2026: every minute but 13:30-13:34.
"""

from __future__ import annotations

import gzip
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola import contact, shift
from simola.api.app import create_app
from simola.api.deps import clear_registry_cache
from simola.core.config import get_settings
from simola.ingestion.cat3 import Cat3Ingestor
from simola.kpi import engine as kpi
from simola.kpi import outages
from simola.registry import System, load_system
from tests.conftest import FIXTURES

DAY = date(2026, 11, 25)
D0 = datetime(2026, 11, 25, tzinfo=UTC)
NEXT = D0 + timedelta(days=1)


def at(hhmm: str) -> datetime:
    h, m = hhmm.split(":")
    return D0 + timedelta(hours=int(h), minutes=int(m))


async def _widb(engine: AsyncEngine) -> System:
    async with engine.connect() as conn:
        system = await load_system(conn, "WIDB-CAT1")
    assert system is not None
    return system


async def _reset_contact(engine: AsyncEngine, system: System) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM cdp_contact_gap WHERE cdp_id = :c"), {"c": system.cdps[0].id})
        await conn.execute(
            text("DELETE FROM ingest_status WHERE source = :s"),
            {"s": contact.fetch_source(system, system.cdps[0])},
        )


async def test_migration_adds_widb_as_designed(engine: AsyncEngine) -> None:
    system = await _widb(engine)
    assert (system.type_code, system.kpi_profile, system.icao) == ("AWOS_CAT1", "sla_ola", "WIDB")
    assert system.fetched and not system.aftn
    assert system.coverage_start == datetime(2025, 5, 1, tzinfo=UTC)
    assert [c.code for c in system.cdps] == ["CDP1"]
    (site,) = system.sites
    assert (site.code, site.station_code, site.slug, site.name_en, site.name_id) == (
        "RWY21",
        "21",
        "21",
        "Runway 21",
        "Runway 21",
    )
    comps = {c.type_code: (c.fields, c.mandatory) for c in site.components}
    assert comps == {
        "DCP": ((), ()),
        "ATRH": (("TEMP", "DEWP", "RH"), ("TEMP", "RH")),
        "BARO": (("QNH", "DA"), ("QNH",)),
        "ANEM": (("WS", "WD", "WGS", "WGD"), ("WS", "WD")),
        "RAIN": (("RA",), ("RA",)),
        "SOLR": (("SOL",), ("SOL",)),
    }
    async with engine.connect() as conn:
        widn = await load_system(conn, "WIDN-CAT3")
    assert widn is not None and not widn.fetched and widn.aftn  # WIDN is unchanged


async def test_only_the_category_differs_per_language(engine: AsyncEngine) -> None:
    """ "Kat. III" on the Indonesian screens, "CAT.III" on the English ones; every other name is the same (FR-L10N-001)."""
    async with engine.connect() as conn:
        for table in ("system_type", "system", "site", "component_type"):
            rows = (
                await conn.execute(text(f"SELECT name_en, name_id FROM {table} WHERE name_en <> name_id"))
            ).all()
            expected = {
                "system_type": {("AWOS CAT.III", "AWOS Kat. III"), ("AWOS CAT.I", "AWOS Kat. I")},
                "system": {
                    ("AWOS CAT.III WIDN", "AWOS Kat. III WIDN"),
                    ("AWOS CAT.I WIDB", "AWOS Kat. I WIDB"),
                },
            }.get(table, set())
            assert {tuple(r) for r in rows} == expected, table


async def test_a_fetched_copy_is_read_into_the_shared_minute_tables(
    engine: AsyncEngine, tmp_path: Path
) -> None:
    system = await _widb(engine)
    settings = get_settings().model_copy(update={"fetch_root": str(tmp_path)})
    folder = tmp_path / "WIDB-CAT1" / "CDP1" / "oneminute"
    folder.mkdir(parents=True)
    raw = gzip.decompress((FIXTURES / "widb_000OneMinute.20261125.dat.gz").read_bytes())
    (folder / "000OneMinute.20261125.dat").write_bytes(raw)
    ing = Cat3Ingestor(engine, system, settings)
    summary = await ing.reprocess_day(DAY)
    assert summary["cdps"]["CDP1"]["minutes"] == 1435
    async with engine.begin() as conn:
        flow = await conn.scalar(
            text(
                "SELECT count(*) FROM cdp_minute_fact WHERE cdp_id = :c AND data_flow AND time >= :a AND time < :b"
            ),
            {"c": system.cdps[0].id, "a": D0, "b": NEXT},
        )
        rows = await conn.scalar(
            text("SELECT count(*) FROM awos_cat3_minute WHERE site_id = :s AND time >= :a AND time < :b"),
            {"s": system.sites[0].id, "a": D0, "b": NEXT},
        )
        assert (flow, rows) == (1435, 1435)
        assert await kpi.recompute_days(conn, system, [DAY], NEXT + timedelta(hours=1)) in (0, 1)


async def test_gaps_waiting_minutes_and_causes(engine: AsyncEngine) -> None:
    system = await _widb(engine)
    cdp = system.cdps[0]
    await _reset_contact(engine, system)
    async with engine.begin() as conn:
        # fetched at 13:20, then no contact until 13:45: the 13:30-13:34 gap is inside the period
        assert await contact.record_fetch(conn, system, cdp, True, at("13:20")) is None
        assert await contact.record_fetch(conn, system, cdp, False, at("13:22"), "timeout") is None
        assert await contact.open_gaps(conn, system) == {cdp.id: at("13:20")}
        # while it lasts the figures stop at the last fetch and the rest is waiting for data
        now = at("13:40")
        assert await contact.figures_now(conn, system, now, 3) == contact.known_until(
            at("13:20")
        ) + timedelta(minutes=3)
        assert await contact.waiting_minutes(conn, system, D0, NEXT, now, 3) == 18  # 13:19 .. 13:36
        state = await contact.state(conn, system, now)
        assert state["CDP1"]["state"] == "lost" and state["CDP1"]["since"] == at("13:20")
        figures = await shift.figures_between(conn, system, at("08:00"), at("16:00"), now)
        assert (figures["counted_to"], figures["waiting_minutes"]) == (contact.known_until(at("13:20")), 18)
        assert figures["cdps"][0]["gaps"] == [] and figures["aftn"] is None  # WIDB doesn't use AFTN
        # contact back: the period ends, and its start comes back so the missed files can be fetched
        assert await contact.record_fetch(conn, system, cdp, True, at("13:45")) == at("13:20")
        assert await contact.open_gaps(conn, system) == {}
        assert await contact.waiting_minutes(conn, system, D0, NEXT, at("13:50"), 3) == 0
        # and the day's outages: the gap was the airport's electricity, the lines around it Starlink
        await conn.execute(
            text("UPDATE ingest_status SET last_success_at = :t WHERE source = :s"),
            {"t": NEXT + timedelta(hours=1), "s": contact.fetch_source(system, cdp)},
        )
        report = await outages.outage_report(conn, system, "sla", D0, NEXT, NEXT + timedelta(hours=1), 50)
        figures = await shift.figures_between(
            conn, system, at("08:00"), at("16:00"), NEXT + timedelta(hours=1)
        )
    assert report["availability"]["missing"] == 5
    assert report["by_cause"]["power_down"] == 5 and report["by_cause"]["dcp_down"] == 0
    assert report["by_cause"]["link_down"] == 0 and report["intervals_total"] == 1
    got = sorted((i["start"], i["end"], i["cause"], i["lost_minutes"]) for i in report["intervals"])
    assert got == [
        (at("13:20"), at("13:30"), "link_down", 0),  # Starlink: the lines arrived later, nothing lost
        (at("13:30"), at("13:35"), "power_down", 5),
        (at("13:35"), at("13:45"), "link_down", 0),
    ]
    # the same for a shift (FR-INT-004): a power cut for the CDP and every component, and no Starlink gap
    cut = {"from": at("13:30"), "to": at("13:35"), "minutes": 5, "cause": "power_down", "reason": None}
    assert figures["cdps"] == [{"code": "CDP1", "expected": 480, "valid": 475, "gaps": [cut]}]
    assert len(figures["components"]) == 6 and all(cut in c["gaps"] for c in figures["components"])


async def test_api_widb_registry_and_no_connection(engine: AsyncEngine) -> None:
    system = await _widb(engine)
    cdp = system.cdps[0]
    await _reset_contact(engine, system)
    async with engine.begin() as conn:
        await contact.record_fetch(conn, system, cdp, True, at("12:00"))
        await contact.record_fetch(conn, system, cdp, False, at("12:02"), "timeout")  # open since 25 Nov
    clear_registry_cache()
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        info = (await client.get("/api/v1/systems/WIDB-CAT1")).json()
        assert (info["source"], info["aftn"], info["icao"]) == ("fetch", False, "WIDB")
        listed = (await client.get("/api/v1/systems")).json()
        assert {"WIDN-CAT3", "WIDB-CAT1"} <= {s["code"] for s in listed}
        problems = (await client.get("/api/v1/systems/WIDB-CAT1/problems")).json()["problems"]
        assert [(p["code"], p["severity"]) for p in problems] == [("no_connection", "critical")]
        st = (await client.get("/api/v1/systems/WIDB-CAT1/status")).json()
        assert st["cdps"][0]["contact"]["state"] == "lost" and st["cdps"][0]["data_flow"] == "unknown"
        k = (
            await client.get(
                "/api/v1/systems/WIDB-CAT1/kpis?from=2026-12-01T00:00:00Z&to=2027-01-01T00:00:00Z"
            )
        ).json()
        assert k["period"]["waiting_minutes"] > 0
    await _reset_contact(engine, system)
