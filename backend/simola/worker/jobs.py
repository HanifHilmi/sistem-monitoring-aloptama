"""Persistent jobs (FR-ING-010, FR-ADM-002): reprocess, fetch, recompute, detection runs and rule counts. Claimed
with SKIP LOCKED."""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola.core.timeutil import DAY, day_start, iter_days
from simola.dq import agreed, detect
from simola.ingestion.cat3 import Cat3Ingestor
from simola.ingestion.digi import DigiIngestor, history_message
from simola.kpi.engine import recompute_days
from simola.registry import System, load_system

logger = logging.getLogger(__name__)


class JobCancelled(Exception):
    pass


async def enqueue(engine: AsyncEngine, job_type: str, params: dict[str, Any], created_by: str = "cli") -> int:
    async with engine.begin() as conn:
        job_id = (
            await conn.execute(
                text(
                    "INSERT INTO job (type, params, created_by) VALUES (:t, CAST(:p AS jsonb), :by) RETURNING id"
                ),
                {"t": job_type, "p": json.dumps(params), "by": created_by},
            )
        ).scalar_one()
    return int(job_id)


async def claim(engine: AsyncEngine) -> dict[str, Any] | None:
    async with engine.begin() as conn:
        row = (
            (
                await conn.execute(
                    text("""
            UPDATE job SET status = 'running', started_at = now()
            WHERE id = (SELECT id FROM job WHERE status = 'queued' ORDER BY created_at
                        FOR UPDATE SKIP LOCKED LIMIT 1)
            RETURNING id, type, params
        """)
                )
            )
            .mappings()
            .first()
        )
    return dict(row) if row else None


async def mark_interrupted(engine: AsyncEngine) -> int:
    """At worker start, running jobs from a previous process are marked interrupted (PRD §8.6 E13)."""
    async with engine.begin() as conn:
        res = await conn.execute(
            text(
                "UPDATE job SET status = 'interrupted', finished_at = now(), "
                "message = 'worker restarted; re-run the job (it is idempotent)' WHERE status = 'running'"
            )
        )
    return int(res.rowcount or 0)


class JobContext:
    def __init__(self, engine: AsyncEngine, job_id: int, *, offset: float = 0.0, scale: float = 1.0) -> None:
        self.engine = engine
        self.job_id = job_id
        # A job in two parts (fetch, then read) reports each part on its share of the bar.
        self.offset = offset
        self.scale = scale

    async def progress(self, fraction: float, line: str | None = None) -> None:
        fraction = self.offset + self.scale * fraction
        async with self.engine.begin() as conn:
            status = (
                await conn.execute(
                    text(
                        "UPDATE job SET progress = :p, log = CASE WHEN CAST(:l AS text) IS NULL THEN log ELSE log || CAST(:l AS text) || E'\\n' END "
                        "WHERE id = :id RETURNING status"
                    ),
                    {"p": max(0.0, min(1.0, fraction)), "l": line, "id": self.job_id},
                )
            ).scalar_one()
        if status == "cancelled":
            raise JobCancelled

    async def finish(self, status: str, message: str) -> None:
        async with self.engine.begin() as conn:
            await conn.execute(
                text(
                    "UPDATE job SET status = :s, message = :m, finished_at = now(), "
                    "progress = CASE WHEN :s = 'done' THEN 1 ELSE progress END "
                    "WHERE id = :id AND status = 'running'"
                ),
                {"s": status, "m": message[:1000], "id": self.job_id},
            )


def _days(params: dict[str, Any]) -> list[date]:
    start = date.fromisoformat(params["from"])
    end = date.fromisoformat(params["to"])
    if end < start:
        raise ValueError("to must not be before from")
    return list(iter_days(start, end))


SOURCES = ("minutes", "alarms", "reports", "aftn")  # which CDP files a reprocess reads again (FR-ING-010)
Ingestor = Cat3Ingestor | DigiIngestor


def reprocess_sources(params: dict[str, Any], available: tuple[str, ...] = SOURCES) -> list[str]:
    """The sources a reprocess job reads; all the system has when the job does not say (AWS Digi: minutes only)."""
    chosen = params.get("sources") or SOURCES
    return [s for s in SOURCES if s in chosen and s in available]


async def run_reprocess(ctx: JobContext, ingestor: Ingestor, params: dict[str, Any]) -> str:
    days = _days(params)
    sources = reprocess_sources(params, ingestor.sources)
    if not sources:
        raise ValueError(f"{ingestor.system.code} has none of the files asked for ({params.get('sources')})")
    newest_first = list(reversed(days))  # recent data first, so dashboards become useful early
    total_minutes = 0
    alarm_rows = 0
    report_rows = 0
    aftn_rows = 0
    for i, d in enumerate(newest_first, start=1):
        line = [d.isoformat()]
        if "minutes" in sources:
            summary = await ingestor.reprocess_day(d)
            mins = {k: v.get("minutes", 0) for k, v in summary["cdps"].items()}
            total_minutes += sum(mins.values())
            line += [
                f"{k}={'no-file' if not v.get('file') else v['minutes']}" for k, v in summary["cdps"].items()
            ]
            line += [
                f"{k}:wrong-clock-lines={v['wrong_clock']}"
                for k, v in summary["cdps"].items()
                if v.get("wrong_clock")
            ]
        if "alarms" in sources and isinstance(ingestor, Cat3Ingestor):
            found_alarms = await ingestor.alarms.reprocess_day(d)
            alarm_rows += sum(v.get("new", 0) for v in found_alarms["cdps"].values())
            line += [
                f"alarms:{k}={'no-file' if not v.get('file') else v['rows']}"
                for k, v in found_alarms["cdps"].items()
            ]
        if "reports" in sources and isinstance(ingestor, Cat3Ingestor):
            found_reports = await ingestor.reports.reprocess_day(d)
            report_rows += sum(v.get("new", 0) for v in found_reports["cdps"].values())
            line += [f"reports:{k}={v['rows']}" for k, v in found_reports["cdps"].items()]
        if "aftn" in sources and isinstance(ingestor, Cat3Ingestor):
            found_aftn = await ingestor.aftn.reprocess_day(d)
            aftn_rows += sum(v.get("new", 0) for v in found_aftn["cdps"].values())
            line += [
                f"aftn:{k}={'no-file' if not v.get('file') else v['messages']}"
                for k, v in found_aftn["cdps"].items()
            ]
        await ctx.progress(i / (len(newest_first) + 1), " ".join(line))
    notes = []
    if "alarms" in sources:
        notes.append(f"{alarm_rows} new alarm row(s)")
    if "reports" in sources:
        notes.append(f"{report_rows} new report line(s)")
    if "aftn" in sources:
        notes.append(f"{aftn_rows} new AFTN message(s)")
    if "minutes" not in sources:
        # Alarms, reports and AFTN messages change no figure: nothing to check or recompute.
        names = {"alarms": "alarm", "reports": "report", "aftn": "AFTN"}
        files = ", ".join(names[x] for x in sources)
        return f"reprocessed {len(days)} day(s) of {files} files; " + "; ".join(notes)
    # The minutes changed: the rules look at them again (FR-DQ-003), before the figures are recomputed.
    async with ingestor.engine.connect() as conn:
        system = await load_system(conn, ingestor.system.code) or ingestor.system
    found = await detect_range(ingestor.engine, system, days[0], days[-1])
    async with ingestor.engine.begin() as conn:
        stored = await recompute_days(conn, system, days, datetime.now(UTC))
        await conn.execute(
            text("DELETE FROM rollup_dirty WHERE system_id = :s AND day = ANY(:d)"),
            {"s": ingestor.system.id, "d": days},
        )
        # The stored rule statistics describe the minutes as they were: worked out again when next asked for.
        await conn.execute(
            text("DELETE FROM dq_field_history WHERE system_id = :s"), {"s": ingestor.system.id}
        )
    message = f"reprocessed {len(days)} day(s), {total_minutes} CDP-minutes; {stored} daily rollup(s) stored; {found}"
    return "; ".join([message, *notes])


async def run_fetch(ctx: JobContext, ingestor: Ingestor, params: dict[str, Any]) -> str:
    """A fetched system's history (WIDB, FR-ING-016, D:WIDB-T10): every file the AWOS web page lists for the days,
    one at a time with a pause, then the days are read like a reprocess (minutes, alarms, reports). AWS Digi
    (FR-ING-018, D:DIGI-D9): each day's history file from its server, then the minutes."""
    if isinstance(ingestor, DigiIngestor):
        return await run_fetch_digi(ctx, ingestor, params)
    if ingestor.fetcher is None or not ingestor.fetcher.targets:
        raise ValueError(f"{ingestor.system.code} is not fetched, or has no web page configured")
    days = _days(params)

    async def half(p: float, line: str) -> None:
        await ctx.progress(p / 2, line)

    got = await ingestor.fetcher.history(days[0], days[-1], half)
    fetched = ", ".join(f"{n} {k}" for k, n in sorted(got.items())) or "nothing"
    sub = JobContext(ctx.engine, ctx.job_id, offset=0.5, scale=0.5)
    read = await run_reprocess(sub, ingestor, {**params, "sources": ["minutes", "alarms", "reports"]})
    return f"fetched files: {fetched}; {read}"


async def run_fetch_digi(ctx: JobContext, ingestor: DigiIngestor, params: dict[str, Any]) -> str:
    days = _days(params)

    async def half(p: float, line: str) -> None:
        await ctx.progress(p / 2, line)

    found = await ingestor.history(days[0], days[-1], half)
    if found["coverage_moved_to"] is not None:  # the days before the first file are outside coverage now
        first = found["coverage_moved_to"].date()
        params = {**params, "from": max(date.fromisoformat(params["from"]), first).isoformat()}
    sub = JobContext(ctx.engine, ctx.job_id, offset=0.5, scale=0.5)
    read = await run_reprocess(sub, ingestor, {**params, "sources": ["minutes"]})
    return f"{history_message(found)}; {read}"


def month_chunks(first: date, last: date) -> list[tuple[date, date]]:
    """[first, last] cut at month ends, oldest first (a later chunk extends stretches the earlier one found)."""
    out: list[tuple[date, date]] = []
    a = first
    while a <= last:
        nxt = (a.replace(day=1) + timedelta(days=32)).replace(day=1)
        b = min(last, nxt - timedelta(days=1))
        out.append((a, b))
        a = b + timedelta(days=1)
    return out


async def detect_range(
    engine: AsyncEngine,
    system: System,
    first: date,
    last: date,
    *,
    rule_ids: list[int] | None = None,
    ctx: JobContext | None = None,
) -> str:
    """Runs the rules over whole UTC days, a month per transaction, and queues the days whose figures move."""
    raised = changed = dropped = 0
    chunks = month_chunks(first, last)
    for i, (a, b) in enumerate(chunks, start=1):
        async with engine.begin() as conn:
            res = await detect.run(conn, system, day_start(a), day_start(b) + DAY, rule_ids=rule_ids)
            if res.days:
                await detect.mark_days(conn, system, res.days, datetime.now(UTC).date())
        raised, changed, dropped = raised + res.raised, changed + res.changed, dropped + res.dropped
        if ctx is not None:
            await ctx.progress(
                i / len(chunks), f"{a}..{b} new {res.raised}, extended {res.changed}, gone {res.dropped}"
            )
    return f"rules: {raised} new suspect(s), {changed} extended, {dropped} no longer hold"


async def run_detect(ctx: JobContext, engine: AsyncEngine, system: System, params: dict[str, Any]) -> str:
    days = _days(params)
    rule_ids = [int(params["rule_id"])] if params.get("rule_id") else params.get("rule_ids")
    found = await detect_range(engine, system, days[0], days[-1], rule_ids=rule_ids, ctx=ctx)
    return f"checked {len(days)} day(s); {found}"


async def run_count_rules(
    ctx: JobContext, engine: AsyncEngine, system: System, params: dict[str, Any]
) -> str:
    """What the station's waiting agreed rules would raise (FR-DQ-010). It goes through the days as run_detect does
    and changes nothing; the check sheet reads the stored result."""
    days = _days(params)
    result = await agreed.count(
        engine, system, month_chunks(days[0], days[-1]), str(params["key"]), ctx.progress
    )
    async with engine.begin() as conn:
        await conn.execute(
            text("UPDATE job SET result = CAST(:r AS jsonb) WHERE id = :id"),
            {"r": json.dumps(result), "id": ctx.job_id},
        )
    rules = [r for s in result["sensors"] for r in s["rules"]]
    suspects = sum(r["suspects"] for r in rules)
    return f"counted {len(rules)} rule(s) over {len(days)} day(s): {suspects} suspect(s); nothing changed"


async def run_recompute(ctx: JobContext, engine: AsyncEngine, system: System, params: dict[str, Any]) -> str:
    days = _days(params)
    stored = 0
    for i in range(0, len(days), 7):
        chunk = days[i : i + 7]
        async with engine.begin() as conn:
            stored += await recompute_days(conn, system, chunk, datetime.now(UTC))
        await ctx.progress((i + len(chunk)) / len(days), f"{chunk[0]}..{chunk[-1]}")
    return f"recomputed {stored} day(s)"


async def execute(
    engine: AsyncEngine, job: dict[str, Any], ingestor_for: Callable[[str], Awaitable[Ingestor]]
) -> None:
    ctx = JobContext(engine, job["id"])
    params = job["params"] if isinstance(job["params"], dict) else json.loads(job["params"])
    logger.info("job started", extra={"job_id": job["id"], "type": job["type"]})
    try:
        ingestor = await ingestor_for(params["system"])
        if job["type"] == "reprocess":
            message = await run_reprocess(ctx, ingestor, params)
        elif job["type"] == "recompute":
            # The rules may have just changed (mandatory fields, in-service periods): read them fresh.
            async with engine.connect() as conn:
                system = await load_system(conn, params["system"]) or ingestor.system
            message = await run_recompute(ctx, engine, system, params)
        elif job["type"] == "fetch":
            message = await run_fetch(ctx, ingestor, params)
        elif job["type"] == "detect":
            async with engine.connect() as conn:
                system = await load_system(conn, params["system"]) or ingestor.system
            message = await run_detect(ctx, engine, system, params)
        elif job["type"] == "count_rules":
            async with engine.connect() as conn:
                system = await load_system(conn, params["system"]) or ingestor.system
            message = await run_count_rules(ctx, engine, system, params)
        else:
            raise ValueError(f"unsupported job type {job['type']}")
        await ctx.finish("done", message)
        logger.info("job done", extra={"job_id": job["id"], "result": message})
    except JobCancelled:
        logger.info("job cancelled", extra={"job_id": job["id"]})
    except Exception as exc:
        logger.exception("job failed", extra={"job_id": job["id"]})
        await ctx.finish("failed", f"{type(exc).__name__}: {exc}")


def default_history_range(system: System, today: date) -> dict[str, str]:
    return {
        "system": system.code,
        "from": system.coverage_start.date().isoformat(),
        "to": (today - timedelta(days=0)).isoformat(),
    }
