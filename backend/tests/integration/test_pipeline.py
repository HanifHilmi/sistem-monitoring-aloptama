"""End-to-end pipeline on real CDP files: ingestion -> merge -> data flow -> KPIs -> API (PRD §15.2)."""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
from datetime import UTC, date, datetime
from pathlib import Path

import asyncpg
import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from simola.api.app import create_app
from simola.api.deps import clear_registry_cache
from simola.api.routers import public
from simola.core.config import get_settings
from simola.ingestion import widn
from simola.ingestion.cat3 import Cat3Ingestor
from simola.kpi import engine as kpi
from simola.migrations.runner import MigrationError, migrate
from simola.registry import load_system
from simola.worker import jobs
from tests.conftest import fixture_text, missing_minutes
from tests.integration.conftest import LEAK_PROBE_ADDRESS

pytestmark = pytest.mark.integration

DAY = date(2026, 11, 3)
DAY_START = datetime(2026, 11, 3, tzinfo=UTC)
DAY_END = datetime(2026, 11, 4, tzinfo=UTC)
NOW = datetime(2026, 11, 4, 3, 0, tzinfo=UTC)


async def _system(engine: AsyncEngine):  # type: ignore[no-untyped-def]
    async with engine.connect() as conn:
        system = await load_system(conn, "WIDN-CAT3")
    assert system is not None
    return system


@pytest.fixture(scope="module")
async def loaded(engine: AsyncEngine):  # type: ignore[no-untyped-def]
    system = await _system(engine)
    ing = Cat3Ingestor(engine, system, get_settings())
    summary = await ing.reprocess_day(DAY, now=NOW)
    return system, ing, summary


async def test_migrations_are_idempotent_and_immutable(engine: AsyncEngine, tmp_path: Path) -> None:
    dsn = get_settings().asyncpg_dsn
    assert await migrate(dsn) == []
    from simola.migrations.runner import SQL_DIR

    for f in SQL_DIR.glob("*.sql"):
        (tmp_path / f.name).write_text(
            f.read_text() + ("\n-- tampered\n" if f.name.startswith("0001") else "")
        )
    with pytest.raises(MigrationError, match="checksum mismatch"):
        await migrate(dsn, tmp_path)


async def test_the_previous_release_runs_on_this_database(engine: AsyncEngine, tmp_path: Path) -> None:
    """A rollback (NFR-OPS-002): the release before this one, which has every file but the newest, runs on this
    database and applies nothing. A release missing a file among its own is refused."""
    from simola.migrations.runner import SQL_DIR

    dsn = get_settings().asyncpg_dsn
    files = sorted(SQL_DIR.glob("*.sql"))
    older, gap = tmp_path / "older", tmp_path / "gap"
    older.mkdir()
    gap.mkdir()
    for f in files[:-1]:
        (older / f.name).write_bytes(f.read_bytes())
    for f in files:
        if f != files[4]:
            (gap / f.name).write_bytes(f.read_bytes())
    assert await migrate(dsn, older) == []
    with pytest.raises(MigrationError, match="unknown to this release"):
        await migrate(dsn, gap)
    assert await migrate(dsn) == []


OLD_DETAILS = ("manufacturer", "model", "part_number", "serial_number", "firmware")


async def test_the_old_sensor_details_are_dropped_only_when_carried_over(engine: AsyncEngine) -> None:
    """Migration 0013 drops the detail columns R3.7 moved to parts, and stops without dropping anything while a
    sensor still has details there but no part (migration 0012 would not have carried them over)."""
    from simola.migrations.runner import SQL_DIR

    sql = (SQL_DIR / "0013_drop_old_component_details.sql").read_text()
    conn = await asyncpg.connect(get_settings().asyncpg_dsn)
    try:
        columns = {
            r["column_name"]
            for r in await conn.fetch(
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'component'"
            )
        }
        assert not columns & set(OLD_DETAILS)
        assert {"sensor_type", "installed_on", "notes"} <= columns
        restore = "ALTER TABLE component " + ", ".join(f"ADD COLUMN {c} text" for c in OLD_DETAILS)
        bare = await conn.fetchval(
            "SELECT c.id FROM component c WHERE NOT EXISTS "
            "(SELECT 1 FROM component_part p WHERE p.component_id = c.id) ORDER BY c.id LIMIT 1"
        )
        assert bare is not None

        # the database as R3.7 left it, with one sensor's details never carried over: refused, nothing dropped
        tr = conn.transaction()
        await tr.start()
        try:
            await conn.execute("SET LOCAL lock_timeout = '10s'")
            await conn.execute(restore)
            await conn.execute("UPDATE component SET serial_number = 'S-OLD' WHERE id = $1", bare)
            with pytest.raises(asyncpg.exceptions.RaiseError, match="no part; nothing dropped"):
                await conn.execute(sql)
        finally:
            await tr.rollback()

        # the same sensor with a part: the columns go
        tr = conn.transaction()
        await tr.start()
        try:
            await conn.execute("SET LOCAL lock_timeout = '10s'")
            await conn.execute(restore)
            await conn.execute("UPDATE component SET serial_number = 'S-OLD' WHERE id = $1", bare)
            await conn.execute(
                "INSERT INTO component_part (component_id, role, serial_number, created_by) "
                "VALUES ($1, 'Data logger', 'S-OLD', 'test')",
                bare,
            )
            await conn.execute(sql)
            left = await conn.fetchval(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'component' AND column_name = ANY($1::text[])",
                list(OLD_DETAILS),
            )
            assert left == 0
        finally:
            await tr.rollback()
    finally:
        await conn.close()


async def test_rain_rules_keep_their_meaning_in_the_new_unit(engine: AsyncEngine) -> None:
    """Migration 0019: an RA rule's limits get a new version with a tenth of them, on or off as before; stuck rules
    and other fields stay, and the undecided suspects of the version before go."""
    from simola.migrations.runner import SQL_DIR

    sql = (SQL_DIR / "0019_rain_in_mm.sql").read_text()
    conn = await asyncpg.connect(get_settings().asyncpg_dsn)
    tr = conn.transaction()
    await tr.start()
    try:

        async def rule(field: str, kind: str, params: str, enabled: bool) -> int:
            rule_id = await conn.fetchval(
                "INSERT INTO dq_rule (system_id, component_type_code, field_code, type) "
                "SELECT id, 'RAIN', $1::text, $2::text FROM system WHERE code = 'WIDN-CAT3' RETURNING id",
                field,
                kind,
            )
            await conn.execute(
                "INSERT INTO dq_rule_version (rule_id, version, params, enabled, created_by) "
                "VALUES ($1, 1, $2::jsonb, $3, 'test')",
                rule_id,
                params,
                enabled,
            )
            return int(rule_id)

        both = await rule("RA", "range", '{"min": 0.0, "max": 334.0}', False)
        top = await rule("RA", "range", '{"min": null, "max": 1000}', True)
        step = await rule("RA", "step", '{"max_change": 25, "window": 5}', True)
        stuck = await rule("RA", "stuck", '{"minutes": 120, "ignore": [0.0]}', True)
        other = await rule("SOL", "range", '{"min": 0, "max": 1400}', True)
        for status in ("suspect", "confirmed"):
            await conn.execute(
                "INSERT INTO dq_detection (rule_id, rule_version, component_id, field_code, type, params, "
                "start_at, end_at, status) SELECT $1::int, 1, min(id), 'RA', 'range', '{}'::jsonb, "
                "'2026-02-16 06:00Z'::timestamptz, '2026-02-16 06:05Z'::timestamptz, $2::text "
                "FROM component WHERE type_code = 'RAIN'",
                top,
                status,
            )
        await conn.execute(sql)

        async def versions(rule_id: int) -> list[tuple[int, dict[str, object], bool]]:
            rows = await conn.fetch(
                "SELECT version, params, enabled FROM dq_rule_version WHERE rule_id = $1 ORDER BY version",
                rule_id,
            )
            return [(r["version"], json.loads(r["params"]), r["enabled"]) for r in rows]

        assert (await versions(both))[1:] == [(2, {"min": 0, "max": 33.4}, False)]
        assert (await versions(top))[1:] == [(2, {"min": None, "max": 100}, True)]
        assert (await versions(step))[1:] == [(2, {"max_change": 2.5, "window": 5}, True)]
        assert len(await versions(stuck)) == 1 and len(await versions(other)) == 1
        left = await conn.fetch("SELECT status FROM dq_detection WHERE rule_id = $1", top)
        assert [r["status"] for r in left] == ["confirmed"]
        names = await conn.fetch(
            "SELECT DISTINCT name_en, name_id FROM metric_field WHERE code = 'RA' AND system_type_code LIKE 'AWOS%'"
        )
        assert [tuple(r) for r in names] == [("Rain since the full hour",) * 2]
    finally:
        await tr.rollback()
        await conn.close()


async def test_reading_a_day_again_corrects_the_old_rain_unit(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    """The rain stored before v2.13 is 10 times too high. Reprocessing the day writes the file's value in both minute
    tables, as often as it is run (PRD D:RA)."""
    _system, ing, _ = loaded
    day = date(2026, 2, 16)
    span = {"a": datetime(2026, 2, 16, tzinfo=UTC), "b": datetime(2026, 2, 17, tzinfo=UTC)}
    tables = ("awos_cat3_source_minute", "awos_cat3_minute")

    async def rain() -> list[list[tuple[object, ...]]]:
        async with engine.connect() as conn:
            return [
                [
                    tuple(r)
                    for r in await conn.execute(
                        text(
                            f"SELECT time, site_id, precip_mm FROM {t} WHERE time >= :a AND time < :b ORDER BY 1, 2"
                        ),
                        span,
                    )
                ]
                for t in tables
            ]

    try:
        await ing.reprocess_day(day, now=NOW)
        right = await rain()
        six = [r[2] for r in right[1] if r[0] == datetime(2026, 2, 16, 6, tzinfo=UTC)]
        assert sorted(six) == [1.7, 2.4, 5.1]
        async with engine.begin() as conn:
            for t in tables:
                await conn.execute(
                    text(f"UPDATE {t} SET precip_mm = precip_mm * 10 WHERE time >= :a AND time < :b"), span
                )
        assert await rain() != right
        for _ in range(2):
            await ing.reprocess_day(day, now=NOW)
            assert await rain() == right
    finally:
        async with engine.begin() as conn:
            for t in (*tables, "cdp_minute_fact"):
                await conn.execute(text(f"DELETE FROM {t} WHERE time >= :a AND time < :b"), span)
            await conn.execute(text("DELETE FROM rollup_dirty WHERE day = :d"), {"d": day})


async def test_reprocess_counts_match_source_files(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    system, _ing, summary = loaded
    assert summary["cdps"]["CDP1"]["minutes"] == 1430
    assert summary["cdps"]["CDP2"]["minutes"] == 1433
    async with engine.connect() as conn:
        flow = dict(
            (
                await conn.execute(
                    text(
                        "SELECT n.code, count(*) FROM cdp_minute_fact f JOIN cdp_node n ON n.id = f.cdp_id "
                        "WHERE f.data_flow AND f.time >= :a AND f.time < :b GROUP BY n.code"
                    ),
                    {"a": DAY_START, "b": DAY_END},
                )
            ).all()
        )
        site04 = system.site_by_slug("04")
        merged = {
            r[0]
            for r in (
                await conn.execute(
                    text("SELECT time FROM awos_cat3_minute WHERE site_id = :s AND time >= :a AND time < :b"),
                    {"s": site04.id, "a": DAY_START, "b": DAY_END},
                )
            ).all()
        }
    assert flow == {"CDP1": 1430, "CDP2": 1433}
    assert missing_minutes(merged, "2026-11-03") == ["00:30", "10:50", "10:51", "10:52"]  # FR-ING-005 AC1


def _python_recount(system, comp_type: str, slug: str) -> int:  # type: ignore[no-untyped-def]
    """Independent recount: merge per minute in Python (CDP1 preferred unless all-missing)."""
    site = system.site_by_slug(slug)
    comp = next(c for c in site.components if c.type_code == comp_type)
    p1 = {
        r.time: r.stations[site.station_code]
        for r in widn.parse_text(fixture_text("cdp1_091OneMinute.20261103.dat")).records
    }
    p2 = {
        r.time: r.stations[site.station_code]
        for r in widn.parse_text(fixture_text("cdp2_091OneMinute.20261103.dat")).records
    }
    valid = 0
    for t in set(p1) | set(p2):
        rec = p1.get(t)
        if rec is None or (rec.all_missing and t in p2 and not p2[t].all_missing):
            rec = p2[t]
        if comp.is_dcp:
            ok = any(rec.values.get(f) is not None for c in site.sensor_components for f in c.fields)
        else:
            ok = all(rec.values.get(f) is not None for f in comp.mandatory)
        valid += int(ok)
    return valid


async def test_kpis_match_independent_recount(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    system, *_ = loaded
    async with engine.connect() as conn:
        counts = await kpi.live_counts(conn, system, DAY_START, DAY_END)
    assert counts.get(("sla", system.id)) == (1436, 1440)
    cdp1, cdp2 = system.cdps
    assert counts.get(("cdp_flow", cdp1.id)) == (1430, 1440)
    assert counts.get(("cdp_flow", cdp2.id)) == (1433, 1440)
    for site in system.sites:
        for comp in site.components:
            expected_valid = _python_recount(system, comp.type_code, site.slug)
            assert counts.get(("component", comp.id)) == (expected_valid, 1440), (site.slug, comp.type_code)


async def test_reprocess_is_idempotent(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    system, ing, _ = loaded
    async with engine.connect() as conn:
        before = (await kpi.live_counts(conn, system, DAY_START, DAY_END)).data
        rows_before = (await conn.execute(text("SELECT count(*) FROM awos_cat3_source_minute"))).scalar_one()
    await ing.reprocess_day(DAY, now=NOW)
    async with engine.connect() as conn:
        after = (await kpi.live_counts(conn, system, DAY_START, DAY_END)).data
        rows_after = (await conn.execute(text("SELECT count(*) FROM awos_cat3_source_minute"))).scalar_one()
    assert dict(before) == dict(after)
    assert rows_before == rows_after


async def test_rollup_equals_live(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    system, *_ = loaded
    async with engine.begin() as conn:
        assert await kpi.recompute_days(conn, system, [DAY], NOW) == 1
    async with engine.connect() as conn:
        live = await kpi.live_counts(conn, system, DAY_START, DAY_END)
        via_rollup, a, b = await kpi.period_counts(conn, system, DAY_START, DAY_END, NOW)
        n_rollup = (
            await conn.execute(text("SELECT count(*) FROM availability_daily WHERE day = :d"), {"d": DAY})
        ).scalar_one()
    assert (a, b) == (DAY_START, DAY_END)
    assert n_rollup > 0
    assert dict(live.data) == dict(via_rollup.data)


async def test_grouped_counts_equal_summed_days(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    """The database's per-group sums give exactly the per-day counts added up (matrix and KPIs, FR-KPI-001)."""
    system, *_ = loaded
    async with engine.begin() as conn:
        assert await kpi.recompute_days(conn, system, [DAY], NOW) == 1
    start = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)  # partial first day, stored full day, partial last day
    nonzero = lambda c: {k: tuple(v) for k, v in c.data.items() if v != [0, 0]}  # noqa: E731
    async with engine.connect() as conn:
        days, a, b = await kpi.daily_counts(conn, system, start, NOW, NOW)
        for group in ("day", "week", "month", "all"):
            expected: dict[date, kpi.Counts] = {}
            for d, c in days.items():
                expected.setdefault(kpi.group_key(d, group, start.date()), kpi.Counts()).merge(c)
            got, ga, gb = await kpi.grouped_counts(conn, system, start, NOW, NOW, group)
            assert (ga, gb) == (a, b)
            assert {k: nonzero(c) for k, c in got.items()} == {k: nonzero(c) for k, c in expected.items()}, (
                group
            )


async def test_live_cycle_after_midnight_rescans_yesterday(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    system, *_ = loaded
    fresh = Cat3Ingestor(engine, system, get_settings())
    now = datetime(2026, 11, 4, 0, 30, tzinfo=UTC)  # today's file does not exist (PRD §8.6 E4)
    assert fresh.days_to_scan(now) == [date(2026, 11, 3), date(2026, 11, 4)]
    result = await fresh.cycle(now)
    assert set(result) == {"CDP1", "CDP2"} and all(v >= 0 for v in result.values())
    async with engine.connect() as conn:
        live = await kpi.live_counts(conn, system, DAY_START, DAY_END)
        status = (
            await conn.execute(
                text("SELECT count(*) FROM ingest_status WHERE available AND source LIKE :k"),
                {"k": "%:oneminute"},
            )
        ).scalar_one()
    assert live.get(("sla", system.id)) == (1436, 1440)
    assert status == 2


async def test_a_dead_share_does_not_stop_the_other_cdp(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    """CDP1 off the network: its share hangs, CDP2 keeps ingesting, CDP1 recovers when the share answers."""
    system, *_ = loaded
    settings = get_settings().model_copy(update={"file_io_timeout_s": 0.5})
    ing = Cat3Ingestor(engine, system, settings)
    answer = threading.Event()
    resolve = ing.resolve_file

    def hanging_cdp1(cdp_code: str, day: date) -> Path | None:
        if cdp_code == "CDP1":
            answer.wait(30)
        return resolve(cdp_code, day)

    ing.resolve_file = hanging_cdp1  # type: ignore[method-assign]
    try:
        first = await ing.cycle(NOW)
        started = time.monotonic()
        second = await ing.cycle(NOW)  # the first call is still blocked: CDP1 fails at once
        assert time.monotonic() - started < 0.45  # less than the 0.5 s time limit
        assert first["CDP1"] == -1 and second["CDP1"] == -1
        assert first["CDP2"] >= 0 and second["CDP2"] >= 0
        async with engine.connect() as conn:
            rows = (
                await conn.execute(
                    text(
                        "SELECT source, available, last_error FROM ingest_status "
                        "WHERE source LIKE :k ORDER BY source"
                    ),
                    {"k": "%:oneminute"},
                )
            ).all()
        status = {r.source.split(":")[1]: r for r in rows}  # WIDN-CAT3:CDP1:oneminute
        assert status["CDP1"].available is False and "not answer" in status["CDP1"].last_error
        assert status["CDP2"].available is True
    finally:
        answer.set()
    for _ in range(100):
        if ing._share["CDP1"].stuck == 0:
            break
        await asyncio.sleep(0.05)
    assert (await ing.cycle(NOW))["CDP1"] >= 0
    async with engine.connect() as conn:
        available = (
            await conn.execute(
                text("SELECT count(*) FROM ingest_status WHERE available AND source LIKE :k"),
                {"k": "%:oneminute"},
            )
        ).scalar_one()
    assert available == 2


async def test_reprocess_job_runs_end_to_end(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    """A queued job is claimed, runs, logs progress and finishes (FR-ING-010, FR-ADM-002). The rule statistics stored
    before it describe the old minutes, and go."""
    _system, ing, _ = loaded
    async with engine.begin() as conn:
        await conn.execute(
            text("""
            INSERT INTO dq_field_history (system_id, component_type_code, field_code, stats)
            VALUES (:s, 'RAIN', 'RA', '{"max": 682}') ON CONFLICT DO NOTHING
        """),
            {"s": _system.id},
        )
    job_id = await jobs.enqueue(
        engine, "reprocess", {"system": "WIDN-CAT3", "from": "2026-11-03", "to": "2026-11-03"}
    )
    job = await jobs.claim(engine)
    assert job is not None and job["id"] == job_id

    async def _ing(_code: str) -> Cat3Ingestor:
        return ing

    await jobs.execute(engine, job, _ing)
    async with engine.connect() as conn:
        row = (
            await conn.execute(
                text("SELECT status, progress, log, message FROM job WHERE id = :i"), {"i": job_id}
            )
        ).one()
    assert row.status == "done", row.message
    assert row.progress == 1.0
    assert "2026-11-03 CDP1=1430 CDP2=1433" in row.log
    async with engine.connect() as conn:
        kept = await conn.scalar(
            text("SELECT count(*) FROM dq_field_history WHERE system_id = :s"), {"s": _system.id}
        )
    assert kept == 0


async def test_one_active_reprocess_job(engine: AsyncEngine) -> None:
    first = await jobs.enqueue(
        engine, "reprocess", {"system": "WIDN-CAT3", "from": "2026-11-03", "to": "2026-11-03"}
    )
    with pytest.raises(IntegrityError):
        await jobs.enqueue(
            engine, "reprocess", {"system": "WIDN-CAT3", "from": "2026-11-03", "to": "2026-11-03"}
        )
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE job SET status = 'cancelled' WHERE id = :i"), {"i": first})


_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


async def test_api_figures_and_public_shaping(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    clear_registry_cache()
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    q = "from=2026-11-03T00:00:00Z&to=2026-11-04T00:00:00Z"
    public_paths = [
        "/api/v1/registry",
        "/api/v1/systems",
        "/api/v1/systems/WIDN-CAT3",
        f"/api/v1/systems/WIDN-CAT3/kpis?{q}",
        "/api/v1/systems/WIDN-CAT3/status",
        "/api/v1/systems/WIDN-CAT3/problems",
        "/api/v1/systems/WIDN-CAT3/history?from=2026-11-01T00:00:00Z&to=2026-11-04T00:00:00Z&bucket=day",
        "/api/v1/systems/WIDN-CAT3/calendar?year=2026&metric=cdp:CDP1",
        f"/api/v1/systems/WIDN-CAT3/sites/04/components/ANEM/series?{q}",
        f"/api/v1/systems/WIDN-CAT3/sites/22/components/CEL/series?{q}",
        "/api/v1/settings/display",
    ]
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        bodies = {}
        for path in public_paths:
            r = await client.get(path)
            assert r.status_code == 200, (path, r.text[:300])
            bodies[path] = r.text
            assert LEAK_PROBE_ADDRESS not in r.text and not _IPV4.search(r.text), path  # FR-AUTH-006
            assert "/cdp1" not in r.text and "/cdp2" not in r.text, path
        k = json.loads(bodies[f"/api/v1/systems/WIDN-CAT3/kpis?{q}"])
        assert k["sla"] == {"valid": 1436, "expected": 1440, "missing": 4, "pct": 99.72}
        assert [c["uptime"]["valid"] for c in k["cdps"]] == [1430, 1433]
        assert k["cdps"][0]["reachability"]["pct"] is None  # no probes in this test -> "not measured"
        # Infrastructure details only for signed-in users (R2.1); test_accounts.py checks the signed-in view.
        internal = await client.get("/api/v1/internal/health")
        assert internal.status_code == 401 and LEAK_PROBE_ADDRESS not in internal.text
        bad = await client.get(
            "/api/v1/systems/WIDN-CAT3/kpis?from=2026-11-04T00:00:00Z&to=2026-11-03T00:00:00Z"
        )
        assert bad.status_code == 422 and bad.headers["content-type"].startswith("application/problem+json")
        series = json.loads(bodies[f"/api/v1/systems/WIDN-CAT3/sites/04/components/ANEM/series?{q}"])
        assert {f["code"] for f in series["fields"]} == {"WS", "WD", "WGS", "WGD"} and "wind" in series
        # wind direction's figures are a direction (vector mean, most-often sector), not an average of degrees
        wd = next(f for f in series["fields"] if f["code"] == "WD")
        assert wd["chart"] == "dots" and set(wd["stats"]["direction"]) == {"mean", "prevailing"}
        assert "direction" not in next(f for f in series["fields"] if f["code"] == "WS")["stats"]
        ready = await client.get("/ready")
        assert ready.status_code == 200


async def test_the_lists_of_systems_match_their_own_routes(
    engine: AsyncEngine,
    loaded,  # type: ignore[no-untyped-def]
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GET /systems counts today's minutes once for both its figures: each is still the KPI figure of its own period.
    GET /registry (the menus) gives every system exactly as its own route does."""
    clear_registry_cache()
    monkeypatch.setattr(public, "_now", lambda: datetime(2026, 11, 3, 18, 30, 40, tzinfo=UTC))
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        listed = (await client.get("/api/v1/systems")).json()
        row = next(s for s in listed if s["code"] == "WIDN-CAT3")
        kpis = "/api/v1/systems/WIDN-CAT3/kpis?to=2026-11-03T18:30:00Z&from="
        today = (await client.get(kpis + "2026-11-03T00:00:00Z")).json()
        month = (await client.get(kpis + "2026-11-01T00:00:00Z")).json()
        assert row["sla_today"] == today["sla"] and today["sla"]["valid"] > 0
        assert row["sla_month"] == month["sla"]
        assert month["sla"]["expected"] == today["sla"]["expected"] + 2 * 1440
        assert row["ola_month"] == month["ola"]
        registry = (await client.get("/api/v1/registry")).json()
        assert [s["code"] for s in registry] == [s["code"] for s in listed]
        for s in registry:
            assert s == (await client.get(f"/api/v1/systems/{s['code']}")).json()


async def test_matrix_and_minutes_match_kpis(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    """Board matrix and minute view agree with the KPI engine for the same day (FR-KPI-001, FR-DSH-009)."""
    clear_registry_cache()
    transport = httpx.ASGITransport(app=create_app())
    q = "from=2026-11-03T00:00:00Z&to=2026-11-04T00:00:00Z"
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        k = (await client.get(f"/api/v1/systems/WIDN-CAT3/kpis?{q}")).json()
        m = (await client.get(f"/api/v1/systems/WIDN-CAT3/matrix?{q}&bucket=day")).json()
        rows = {r["key"]: r for r in m["rows"]}
        assert rows["sla"]["total"] == k["sla"]
        assert rows["sla"]["cells"][0]["valid"] == 1436
        atrh = next(
            c for s in k["sites"] if s["slug"] == "04" for c in s["components"] if c["type"] == "ATRH"
        )
        assert rows["component:04:ATRH"]["total"] == atrh["availability"]

        mins = (
            await client.get("/api/v1/systems/WIDN-CAT3/minutes?day=2026-11-03&scope=component:04:ATRH")
        ).json()
        assert len(mins["codes"]) == 1440
        assert mins["valid"] == atrh["availability"]["valid"]
        assert sum(r["minutes"] for r in mins["intervals"]) == mins["expected"] - mins["valid"]

        cdp1 = (await client.get("/api/v1/systems/WIDN-CAT3/minutes?day=2026-11-03&scope=cdp:CDP1")).json()
        assert cdp1["codes"].count("n") == 10  # CDP1's file lacks exactly 10 minutes that day

        bad = await client.get("/api/v1/systems/WIDN-CAT3/minutes?day=2026-11-03&scope=component:04:NOPE")
        assert bad.status_code == 404

        series = (await client.get(f"/api/v1/systems/WIDN-CAT3/sites/04/components/ATRH/series?{q}")).json()
        temp = next(f for f in series["fields"] if f["code"] == "TEMP")
        assert (
            temp["stats"]["count"] > 1400
            and temp["stats"]["min"] <= temp["stats"]["mean"] <= temp["stats"]["max"]
        )


async def test_outages_add_up_to_missing_minutes(engine: AsyncEngine, loaded) -> None:  # type: ignore[no-untyped-def]
    """FR-KPI-009 AC1: interval durations add up exactly to the missing minutes the KPIs and the matrix show."""
    system, *_ = loaded
    async with engine.begin() as conn:
        assert await kpi.recompute_days(conn, system, [DAY], NOW) == 1
    clear_registry_cache()
    transport = httpx.ASGITransport(app=create_app())
    scopes = ["sla", "ola", *(f"cdp:{c.code}" for c in system.cdps)]
    for site in system.sites:
        scopes.append(f"site:{site.slug}")
        scopes += [f"component:{site.slug}:{c.type_code}" for c in site.components]
    # A stored full day, then a partial day computed live (11-02 12:00 has no files: every minute is lost).
    periods = [
        "from=2026-11-03T00:00:00Z&to=2026-11-04T00:00:00Z",
        "from=2026-11-02T12:00:00Z&to=2026-11-04T00:00:00Z",
    ]
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        for q in periods:
            k = (await client.get(f"/api/v1/systems/WIDN-CAT3/kpis?{q}")).json()
            m = (await client.get(f"/api/v1/systems/WIDN-CAT3/matrix?{q}&bucket=day")).json()
            rows = {r["key"]: r for r in m["rows"]}
            for scope in scopes:
                r = await client.get(f"/api/v1/systems/WIDN-CAT3/outages?{q}&scope={scope}&limit=500")
                assert r.status_code == 200, (scope, r.text[:300])
                assert not _IPV4.search(r.text) and LEAK_PROBE_ADDRESS not in r.text  # FR-AUTH-006
                o = r.json()
                missing = o["availability"]["missing"]
                assert not o["truncated"], scope
                assert sum(o["by_cause"].values()) == missing, scope
                assert sum(i["lost_minutes"] for i in o["intervals"]) == missing, scope
                assert (
                    sum(i["minutes"] * max(1, len(i.get("components", []))) for i in o["intervals"])
                    == missing
                )
                assert o["by_cause"]["flagged"] == o["by_cause"]["detection"] == 0  # R2
                if scope == "ola":
                    assert missing == sum(s["availability"]["missing"] for s in k["sites"])
                else:
                    assert o["availability"] == rows[scope]["total"], scope  # same figure as the board
            if q == periods[1]:
                sla = (await client.get(f"/api/v1/systems/WIDN-CAT3/outages?{q}&scope=sla")).json()
                assert sla["availability"]["missing"] == 720 + 4
                assert sla["intervals"][0]["minutes"] == 720  # 11-02 12:00 .. 11-03 00:00, no files
                assert sla["intervals"][0]["cause"] == "cdp_no_data"

        q = periods[0]
        sla = (await client.get(f"/api/v1/systems/WIDN-CAT3/outages?{q}&scope=sla")).json()
        assert sla["availability"] == {"valid": 1436, "expected": 1440, "missing": 4, "pct": 99.72}
        # FR-ING-005 AC1: both CDPs lack 00:30 and 10:50-10:52; the longest interval comes first.
        assert [(i["start"][11:16], i["end"][11:16], i["minutes"], i["cause"]) for i in sla["intervals"]] == [
            ("10:50", "10:53", 3, "cdp_no_data"),
            ("00:30", "00:31", 1, "cdp_no_data"),
        ]
        assert all("components" not in i for i in sla["intervals"])
        cdp1 = (await client.get(f"/api/v1/systems/WIDN-CAT3/outages?{q}&scope=cdp:CDP1")).json()
        assert cdp1["by_cause"]["cdp_no_data"] == 10  # FR-ING-004 AC1

        # The minute view of each component tells the same story, minute by minute.
        for site in system.sites:
            for comp in site.components:
                scope = f"component:{site.slug}:{comp.type_code}"
                o = (await client.get(f"/api/v1/systems/WIDN-CAT3/outages?{q}&scope={scope}")).json()
                codes = (
                    await client.get(f"/api/v1/systems/WIDN-CAT3/minutes?day=2026-11-03&scope={scope}")
                ).json()["codes"]
                assert codes.count("f") == o["by_cause"]["field_missing"], scope
                assert codes.count("n") == o["by_cause"]["cdp_no_data"] + o["by_cause"]["no_record"], scope
                for i in o["intervals"]:
                    assert [c["component"] for c in i["components"]] == [comp.type_code]
                    if i["cause"] == "field_missing":  # which mandatory fields were missing (DCP: all)
                        assert set(i["components"][0]["fields"]) <= set(comp.mandatory), scope
                        assert comp.is_dcp or i["components"][0]["fields"], scope

        # Both CDPs stopping hits every component at once: listed once, with all 21 components.
        ola = (await client.get(f"/api/v1/systems/WIDN-CAT3/outages?{q}&scope=ola")).json()
        gap = next(
            i for i in ola["intervals"] if i["start"][11:16] == "10:50" and i["cause"] == "cdp_no_data"
        )
        assert len(gap["components"]) == sum(len(s.components) for s in system.sites)
        assert gap["lost_minutes"] == 3 * len(gap["components"])

        long = await client.get(
            "/api/v1/systems/WIDN-CAT3/outages?from=2026-01-01T00:00:00Z&to=2026-06-01T00:00:00Z&scope=sla"
        )
        assert long.status_code == 422 and long.json()["code"] == "period_too_long"
        unknown = await client.get(f"/api/v1/systems/WIDN-CAT3/outages?{q}&scope=site:nowhere")
        assert unknown.status_code == 404 and unknown.json()["code"] == "scope_not_found"
        malformed = await client.get(f"/api/v1/systems/WIDN-CAT3/outages?{q}&scope=everything")
        assert malformed.status_code == 422
        capped = (await client.get(f"/api/v1/systems/WIDN-CAT3/outages?{q}&scope=ola&limit=1")).json()
        assert len(capped["intervals"]) == 1 and capped["truncated"] == (capped["intervals_total"] > 1)
        assert sum(capped["by_cause"].values()) == capped["availability"]["missing"]  # totals ignore the cap
