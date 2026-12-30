"""AWS Digi (Post-MVP B, docs/design/aws-digi.md) against a real database (CI only):

- migration 0016 adds the system as designed: the server as its CDP, the logger as its DCP, 8 sensors, all 61
  parameters, the AWOS's component types where the instrument is the AWOS's kind [D:DIGI-D1] [D:DIGI-D3] [D:DIGI-P8];
- the kept copies are read into aws_minute, and each row is the server's data flow (FR-ING-018);
- a period without contact: the rows that came later are the LAN or the web app (nothing lost), the minutes without
  rows a power cut or the server stopped; a row with no sensor value is the logger or its sensors down
  (FR-ING-017, D:DIGI-D6);
- the daily values API (FR-DSH-014): 52.6 mm on 4 December, and 1 November's fault left out (D11);
- finished days' values are kept in aws_daily and follow the recompute (migration 0017);
- a refused sign-in is one Problems item of its own (E24, D:DIGI-P7).

The days are the server's real files of 1 November, 4 and 10 December 2026, each with the next day's first rows.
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
from simola.ingestion.digi import SENSOR_COLUMNS, DigiIngestor
from simola.kpi import daily, outages
from simola.kpi import engine as kpi
from simola.registry import System, load_system
from tests.conftest import FIXTURES

D4 = datetime(2026, 12, 4, tzinfo=UTC)
DAYS = ("2026-11-01", "2026-11-02", "2026-12-04", "2026-12-05", "2026-12-10", "2026-12-11")


def at(day: datetime, hhmm: str) -> datetime:
    h, m = hhmm.split(":")
    return day + timedelta(hours=int(h), minutes=int(m))


async def _digi(engine: AsyncEngine) -> System:
    async with engine.connect() as conn:
        system = await load_system(conn, "DIGI-AWS")
    assert system is not None
    return system


async def _reset_contact(engine: AsyncEngine, system: System) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM cdp_contact_gap WHERE cdp_id = :c"), {"c": system.cdps[0].id})
        await conn.execute(
            text("DELETE FROM ingest_status WHERE source = :s"),
            {"s": contact.fetch_source(system, system.cdps[0])},
        )


async def _load(engine: AsyncEngine, system: System, root: Path) -> DigiIngestor:
    settings = get_settings().model_copy(update={"fetch_root": str(root)})
    ing = DigiIngestor(engine, system, settings)
    assert ing.client is None  # no server here: the copies are read as they are
    for name in DAYS:
        suffix = ".csv.gz" if name in ("2026-11-01", "2026-12-04", "2026-12-10") else ".head.csv.gz"
        ing.path(date.fromisoformat(name)).write_bytes(
            gzip.decompress((FIXTURES / f"aws-{name}{suffix}").read_bytes())
        )
    for name in DAYS:
        await ing.reprocess_day(date.fromisoformat(name), now=datetime(2026, 12, 12, tzinfo=UTC))
    return ing


async def test_migration_adds_aws_digi_as_designed(engine: AsyncEngine) -> None:
    system = await _digi(engine)
    assert (system.type_code, system.kpi_profile, system.icao, system.name_en) == (
        "AWS",
        "sla_ola",
        None,
        "AWS Digi",
    )
    assert system.fetched and not system.aftn and not system.logs
    assert system.coverage_start == datetime(2024, 8, 8, 2, 23, tzinfo=UTC)  # migration 0017
    assert [c.code for c in system.cdps] == ["SERVER"]
    (site,) = system.sites
    assert (site.code, site.slug, site.name_en) == ("DIGI", "digi", "AWS Digi")
    comps = {c.type_code: (c.is_dcp, c.name_en, c.mandatory) for c in site.components}
    assert comps == {
        "LOGGER": (True, "Logger", ()),
        "ATRH": (False, "Air Temperature & Humidity", ("temperature_avg_60", "humidity_avg_60")),
        "BARO": (False, "Barometer", ("pressure_avg_60",)),
        "ANEM": (False, "Anemometer", ("wind_speed_avg_60", "wind_direction_prevailing_60")),
        "RAIN": (False, "Rain Gauge", ("precipitation_accum_3600",)),
        "SOLR": (False, "Solar Radiation Sensor", ("solar_radiation_avg_60",)),
        "EVLEVEL": (False, "Evaporation Pan Level Sensor", ("ev_water_level_avg_60",)),
        "EVTEMP": (False, "Evaporation Pan Water Thermometer", ("ev_water_temperature_avg_60",)),
        "EVWIND": (False, "Evaporation Pan Anemometer", ("ev_wind_speed_avg_60",)),
    }
    assert len(system.fields) == 61
    async with engine.connect() as conn:
        widn = await load_system(conn, "WIDN-CAT3")
        shared = await conn.scalar(
            text(
                "SELECT count(*) FROM mandatory_field WHERE system_type_code = 'AWOS_CAT3' AND field_code LIKE '%_60'"
            )
        )
    assert widn is not None and widn.logs and shared == 0  # no AWOS rule is shared [D:DIGI-P8]


async def test_the_copies_are_read_and_each_row_is_data_flow(engine: AsyncEngine, tmp_path: Path) -> None:
    system = await _digi(engine)
    await _load(engine, system, tmp_path)
    async with engine.begin() as conn:
        flow = await conn.scalar(
            text(
                "SELECT count(*) FROM cdp_minute_fact WHERE cdp_id = :c AND data_flow AND time >= :a AND time < :b"
            ),
            {"c": system.cdps[0].id, "a": D4, "b": D4 + timedelta(days=1)},
        )
        rows = await conn.scalar(
            text("SELECT count(*) FROM aws_minute WHERE site_id = :s AND time >= :a AND time < :b"),
            {"s": system.sites[0].id, "a": D4, "b": D4 + timedelta(days=1)},
        )
        assert (flow, rows) == (1421, 1421)
        counts = await kpi.live_counts(conn, system, D4, D4 + timedelta(days=1))
    assert counts.get(("sla", system.id)) == (1421, 1440)
    logger = system.sites[0].dcp
    assert logger is not None and counts.get(("component", logger.id)) == (1421, 1440)


async def test_contact_gaps_and_the_logger_down(engine: AsyncEngine, tmp_path: Path) -> None:
    system = await _digi(engine)
    cdp = system.cdps[0]
    await _load(engine, system, tmp_path)
    await _reset_contact(engine, system)
    later = D4 + timedelta(days=2)
    empty = at(D4, "12:00")
    try:
        async with engine.begin() as conn:
            # no contact 20:06-20:36: rows for 20:06-20:15 and 20:35, none for 20:16-20:34 (the server stopped)
            await contact.record_fetch(conn, system, cdp, True, at(D4, "20:06"))
            await contact.record_fetch(conn, system, cdp, False, at(D4, "20:07"), "timeout")
            assert await contact.record_fetch(conn, system, cdp, True, at(D4, "20:36")) == at(D4, "20:06")
            await conn.execute(
                text("UPDATE ingest_status SET last_success_at = :t WHERE source = :s"),
                {"t": later, "s": contact.fetch_source(system, cdp)},
            )
            # a row with no sensor value: the logger or its sensors down
            await conn.execute(
                text(
                    f"UPDATE aws_minute SET all_missing = true, {', '.join(f'{c} = NULL' for c in SENSOR_COLUMNS)} "
                    "WHERE site_id = :s AND time = :t"
                ),
                {"s": system.sites[0].id, "t": empty},
            )
            sla = await outages.outage_report(conn, system, "sla", D4, D4 + timedelta(days=1), later, 50)
            ola = await outages.outage_report(conn, system, "ola", D4, D4 + timedelta(days=1), later, 50)
            figures = await shift.figures_between(conn, system, at(D4, "11:00"), at(D4, "19:00"), later)
    finally:
        await _reset_contact(engine, system)
    assert sla["availability"]["missing"] == 19  # the empty row keeps data availability
    assert sla["by_cause"]["power_down"] == 19 and sla["by_cause"]["dcp_down"] == 0
    got = sorted((i["start"], i["end"], i["cause"], i["lost_minutes"]) for i in sla["intervals"])
    assert got == [
        (at(D4, "20:06"), at(D4, "20:16"), "link_down", 0),  # the rows came later: nothing lost
        (at(D4, "20:16"), at(D4, "20:35"), "power_down", 19),
        (at(D4, "20:35"), at(D4, "20:36"), "link_down", 0),
    ]
    down = [i for i in ola["intervals"] if i["cause"] == "logger_down"]
    assert [(i["start"], i["minutes"], len(i["components"])) for i in down] == [(empty, 1, 9)]
    assert ola["by_cause"]["logger_down"] == 9
    # the same for a shift (FR-INT-004): the logger and every sensor lose the minute, the server doesn't
    gap = {
        "from": empty,
        "to": empty + timedelta(minutes=1),
        "minutes": 1,
        "cause": "logger_down",
        "reason": None,
    }
    assert len(figures["components"]) == 9 and all(gap in c["gaps"] for c in figures["components"])
    assert figures["cdps"][0]["valid"] == figures["cdps"][0]["expected"] == 480
    assert sum(ola["by_cause"].values()) == ola["availability"]["missing"]


async def test_finished_days_values_are_kept_and_follow_the_recompute(
    engine: AsyncEngine, tmp_path: Path
) -> None:
    system = await _digi(engine)
    await _load(engine, system, tmp_path)
    now = datetime.now(UTC)
    end = D4 + timedelta(days=1)

    async with engine.connect() as conn:
        work = await conn.begin()  # rolled back: the other tests find the database as it was
        try:
            await contact.record_fetch(conn, system, system.cdps[0], True, now)
            await conn.execute(text("DELETE FROM aws_daily"))
            live = await daily.daily_values(conn, system, D4, end, now)
            assert live["days"][0]["values"]["rain"] == 52.6
            # 5 December's recompute keeps 4 December again too: that day closes in 5 December's 00:00 row
            assert await kpi.recompute_days(conn, system, [date(2026, 12, 5)], now) == 1
            kept = (await conn.execute(text("SELECT day, rule FROM aws_daily ORDER BY day"))).all()
            assert [tuple(r) for r in kept] == [
                (date(2026, 12, 4), daily.RULE),
                (date(2026, 12, 5), daily.RULE),
            ]
            assert await daily.daily_values(conn, system, D4, end, now) == live
            # it's really the kept answer that is given
            await conn.execute(
                text("UPDATE aws_daily SET answer = jsonb_set(answer, '{values,rain}', '1.5')")
            )
            got = await daily.daily_values(conn, system, D4, end, now)
            assert got["days"][0]["values"]["rain"] == 1.5
            # one kept by older rules, or without its close row, is worked out again
            await conn.execute(text("UPDATE aws_daily SET rule = rule - 1"))
            assert await daily.daily_values(conn, system, D4, end, now) == live
            await conn.execute(
                text("UPDATE aws_daily SET rule = rule + 1, answer = jsonb_set(answer, '{closed}', 'false')")
            )
            assert await daily.daily_values(conn, system, D4, end, now) == live
        finally:
            await work.rollback()


async def test_daily_values_api(engine: AsyncEngine, tmp_path: Path) -> None:
    system = await _digi(engine)
    await _load(engine, system, tmp_path)
    atrh = next(c for c in system.sites[0].components if c.type_code == "ATRH")
    n1 = datetime(2026, 11, 1, tzinfo=UTC)
    clear_registry_cache()
    transport = httpx.ASGITransport(app=create_app())
    async with engine.begin() as conn:
        flag = await conn.scalar(
            text(
                "INSERT INTO flag (system_id, start_at, end_at, reason, note, created_by) "
                "VALUES (:s, :a, :b, 'sensor_fault', 'thermohygrometer fault', 'test') RETURNING id"
            ),
            {"s": system.id, "a": at(n1, "01:07"), "b": at(n1, "02:08")},
        )
        await conn.execute(text("INSERT INTO flag_component VALUES (:f, :c)"), {"f": flag, "c": atrh.id})
        await conn.execute(
            text("INSERT INTO invalid_interval VALUES (:c, tstzrange(:a, :b), 'flag', :f)"),
            {"c": atrh.id, "a": at(n1, "01:07"), "b": at(n1, "02:08"), "f": flag},
        )
        # fetched just now: the figures (and the minutes due) run to the last fetch (FR-KPI-003)
        await contact.record_fetch(conn, system, system.cdps[0], True, datetime.now(UTC))
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            d = (
                await client.get(
                    "/api/v1/systems/DIGI-AWS/daily?from=2026-12-04T00:00:00Z&to=2026-12-05T00:00:00Z"
                )
            ).json()
            (day,) = d["days"]
            assert (day["day"], day["values"]["rain"], day["server"]["rain"]) == ("2026-12-04", 52.6, 0.0)
            assert (day["minutes"], day["expected"], day["closed"]) == (1421, 1440, True)
            assert day["stops"] == [{"from": "20:16", "to": "20:35", "minutes": 19}]
            assert day["restarts"] == ["20:35"] and day["over"] is True
            # the level at 4 December's own 00:00 comes with the rows: full, so no evaporation
            assert day["not_available"] == {"evaporation": {"reason": "pan_full"}}
            n = (
                await client.get(
                    "/api/v1/systems/DIGI-AWS/daily?from=2026-11-01T00:00:00Z&to=2026-11-02T00:00:00Z"
                )
            ).json()["days"][0]
            assert (n["values"]["tmin"], n["left_out"]) == (24.1, {"temperature": 61})
            refused = await client.get(
                "/api/v1/systems/WIDN-CAT3/daily?from=2026-12-04T00:00:00Z&to=2026-12-05T00:00:00Z"
            )
            assert refused.status_code == 404 and refused.json()["code"] == "no_daily_values"
            # the anemometer's wind rose in m/s (D16); the pan's has no direction, so none
            chart = "/api/v1/systems/DIGI-AWS/sites/digi/components/{}/series?from=2026-12-04T00:00:00Z&to=2026-12-05T00:00:00Z"
            anem = (await client.get(chart.format("ANEM"))).json()
            wind, speed = anem["wind"], anem["fields"][0]
            assert wind["fields"] == ["wind_speed_avg_60", "wind_direction_prevailing_60"]
            assert (wind["unit"], wind["steps"], "gust" in wind) == ("m/s", [0.5, 2.0, 5.0, 10.0], False)
            minutes = sum(n for r in wind["rose"] for k, n in r.items() if k != "sector")
            assert 0 < minutes <= speed["stats"]["count"]
            assert "wind" not in (await client.get(chart.format("EVWIND"))).json()
            info = (await client.get("/api/v1/systems/DIGI-AWS")).json()
            assert (info["type"], info["source"], info["aftn"], info["logs"]) == (
                "AWS",
                "fetch",
                False,
                False,
            )
    finally:
        async with engine.begin() as conn:
            await conn.execute(
                text("DELETE FROM invalid_interval WHERE source = 'flag' AND source_id = :f"), {"f": flag}
            )
            await conn.execute(text("DELETE FROM flag_component WHERE flag_id = :f"), {"f": flag})
            await conn.execute(text("DELETE FROM flag WHERE id = :f"), {"f": flag})
        await _reset_contact(engine, system)


async def test_a_refused_sign_in_is_its_own_problem(engine: AsyncEngine) -> None:
    system = await _digi(engine)
    cdp = system.cdps[0]
    await _reset_contact(engine, system)
    async with engine.begin() as conn:
        await contact.record_fetch(conn, system, cdp, True, datetime(2026, 12, 1, tzinfo=UTC))
        await contact.record_fetch(
            conn,
            system,
            cdp,
            False,
            datetime(2026, 12, 1, 0, 1, tzinfo=UTC),
            f"{contact.SIGN_IN_REFUSED}: HTTP 401",
        )
    clear_registry_cache()
    transport = httpx.ASGITransport(app=create_app())
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            problems = (await client.get("/api/v1/systems/DIGI-AWS/problems")).json()["problems"]
            assert [(p["code"], p["severity"], p["params"]["system"]) for p in problems] == [
                ("sign_in_refused", "critical", "AWS Digi")
            ]
            st = (await client.get("/api/v1/systems/DIGI-AWS/status")).json()
            assert st["cdps"][0]["contact"]["reason"] == "sign_in_refused"
            assert "HTTP 401" not in str(st)  # the error text itself stays internal
    finally:
        await _reset_contact(engine, system)
