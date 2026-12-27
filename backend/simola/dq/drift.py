"""Drift between sites (FR-DQ-009): a slow offset of one site from the others, seen in daily averages.

For every complete UTC day, each site's average difference from the middle value of the sites is kept in
dq_site_offset, over the minutes that at least three sites report. Minutes a flag or a confirmed detection covers are
left out. The daily recompute keeps the days in line with the data and the decisions; the worker fills the days that
have none yet.

When a spatial rule has a drift limit, three days running beyond it start a warning, dated from the first of them, and
three days running back within it end it. A day with too few compared minutes is skipped: it neither counts nor
interrupts. A warning is never a suspect and changes no figure. The limit is applied when the warning is asked for, so a
new limit holds for the whole history at once.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.core.timeutil import DAY, day_start
from simola.dq import rules as R
from simola.dq.detect import load_rules, reporting
from simola.kpi.engine import MINUTE_TABLE, evaluation_end, grace_minutes, invalid_intervals
from simola.registry import Component, System

DAYS_RUNNING = 3
MIN_MINUTES = 720  # compared minutes a day needs to count
SHOWN_DAYS = 365
LOOKED_AT_DAYS = 400  # a warning that started before the shown year still has its first day
SHOWN_ORDER = ("QNH", "TEMP", "RH")
AT_ONCE = 31  # days worked out per statement and per worker round


@dataclass(frozen=True)
class DayOffset:
    day: date
    minutes: int  # compared
    diff: float | None  # the site minus the middle value, averaged


@dataclass(frozen=True)
class Drift:
    start: date  # the first of the three days beyond the limit
    end: date | None  # the last day beyond it; None while the warning stands


def drifts(days: Iterable[DayOffset], limit: float) -> list[Drift]:
    """The warnings of one sensor over its days, oldest first."""
    out: list[Drift] = []
    start: date | None = None  # of the warning that stands
    beyond: list[date] = []  # the current run of days beyond the limit
    within = 0  # the current run of days within it
    last = date.min
    for d in days:
        if d.diff is None or d.minutes < MIN_MINUTES:
            continue
        if abs(d.diff) > limit:
            beyond.append(d.day)
            within, last = 0, d.day
        else:
            beyond, within = [], within + 1
        if start is None and len(beyond) == DAYS_RUNNING:
            start = beyond[0]
        elif start is not None and within == DAYS_RUNNING:
            out.append(Drift(start, last))
            start = None
    if start is not None:
        out.append(Drift(start, None))
    return out


# ------------------------------------------------------------------------------------------ the daily averages
def compared(system: System) -> list[tuple[str, str, dict[int, Component]]]:
    """(component type, field, the reporting components by site) of everything drift is watched on: fields that three
    or more of the system's sites report."""
    types = sorted({c.type_code for s in system.sites for c in s.components if not c.is_dcp})
    out = []
    for t in types:
        for f in sorted(R.DRIFT_FIELDS):
            comps = reporting(system, t, f)
            if len(comps) >= R.SPATIAL_SITES:
                out.append((t, f, comps))
    return out


async def _averages(
    conn: AsyncConnection,
    system: System,
    field_code: str,
    comps: dict[int, Component],
    a: datetime,
    b: datetime,
) -> dict[tuple[int, date], tuple[int, float]]:
    """(site, day) -> compared minutes and average difference from the middle value, over [a, b)."""
    ids = {c.id: s for s, c in comps.items()}
    bad = [
        (ids[c], iv.start, iv.end)
        for c, ivs in (await invalid_intervals(conn, ids, a, b)).items()
        for iv in ivs
    ]
    # A confirmed detection on an optional field has no invalidating interval, but its minutes are bad all the same.
    rows = await conn.execute(
        text("""
        SELECT component_id, start_at, end_at FROM dq_detection
        WHERE status = 'confirmed' AND component_id = ANY(:c) AND end_at > :a AND start_at < :b
          AND (field_code = :f OR params->>'with' = :f)
    """),
        {"c": sorted(ids), "a": a, "b": b, "f": field_code},
    )
    bad += [(ids[int(r[0])], r[1], r[2]) for r in rows]
    params: dict[str, Any] = {"sites": sorted(comps), "a": a, "b": b, "need": R.SPATIAL_SITES}
    skip = []
    for k, (site, x, y) in enumerate(bad):
        params |= {f"s{k}": site, f"x{k}": x, f"y{k}": y}
        skip.append(f"AND NOT (site_id = :s{k} AND time >= :x{k} AND time < :y{k})")
    col = system.column(field_code)
    found = await conn.execute(
        text(f"""
        WITH v AS MATERIALIZED (
            SELECT site_id, time, {col}::float8 AS v FROM {MINUTE_TABLE[system.type_code]}
            WHERE site_id = ANY(:sites) AND time >= :a AND time < :b AND {col} IS NOT NULL {" ".join(skip)}
        ),
        mid AS (
            SELECT time, percentile_cont(0.5) WITHIN GROUP (ORDER BY v) AS v FROM v GROUP BY time
            HAVING count(*) >= :need
        )
        SELECT v.site_id, (v.time AT TIME ZONE 'UTC')::date, count(*), avg(v.v - mid.v)
        FROM v JOIN mid USING (time) GROUP BY 1, 2
    """),
        params,
    )
    return {(int(r[0]), r[1]): (int(r[2]), float(r[3])) for r in found}


async def store_days(conn: AsyncConnection, system: System, days: Iterable[date], eval_end: datetime) -> int:
    """Works out and stores the complete days' averages. A day nothing could be compared on is stored too, with 0
    minutes, so it isn't asked for again. Returns the number of days stored."""
    watched = compared(system)
    first = system.coverage_start.date()
    todo = sorted({d for d in days if d >= first and day_start(d) + DAY <= eval_end}) if watched else []
    for run in _runs(todo):
        a, b = max(day_start(run[0]), system.coverage_start), day_start(run[-1]) + DAY
        rows = []
        for _t, f, comps in watched:
            got = await _averages(conn, system, f, comps, a, b)
            for site, comp in comps.items():
                for d in run:
                    n, diff = got.get((site, d), (0, None))
                    rows.append({"c": comp.id, "f": f, "d": d, "n": n, "v": diff})
        await conn.execute(
            text("""
            INSERT INTO dq_site_offset (component_id, field_code, day, minutes, mean_diff)
            VALUES (:c, :f, :d, :n, :v)
            ON CONFLICT (component_id, field_code, day)
            DO UPDATE SET minutes = EXCLUDED.minutes, mean_diff = EXCLUDED.mean_diff, computed_at = now()
        """),
            rows,
        )
    return len(todo)


def _runs(days: Sequence[date]) -> list[list[date]]:
    """Sorted days cut into stretches without a gap, at most AT_ONCE long."""
    out: list[list[date]] = []
    for d in days:
        if out and d - out[-1][-1] == timedelta(days=1) and len(out[-1]) < AT_ONCE:
            out[-1].append(d)
        else:
            out.append([d])
    return out


async def fill(conn: AsyncConnection, system: System, now: datetime) -> int:
    """The newest complete days without averages (the first run after an update, a long stop of the worker)."""
    watched = compared(system)
    if not watched:
        return 0
    eval_end = evaluation_end(now, await grace_minutes(conn))
    _t, f, comps = watched[-1]
    rows = await conn.execute(
        text("""
        SELECT d::date FROM generate_series(CAST(:a AS date), CAST(:b AS date), interval '1 day') AS d
        WHERE NOT EXISTS (
            SELECT 1 FROM dq_site_offset o WHERE o.component_id = :c AND o.field_code = :f AND o.day = d::date
        ) ORDER BY 1 DESC LIMIT :n
    """),
        {
            "a": system.coverage_start.date(),
            "b": eval_end.date() - timedelta(days=1),
            "c": max(c.id for c in comps.values()),
            "f": f,
            "n": AT_ONCE,
        },
    )
    return await store_days(conn, system, [r[0] for r in rows], eval_end)


async def forget(conn: AsyncConnection, system: System, days: Iterable[date]) -> None:
    """Drops these days' averages, so the worker works them out again: a decision on an optional field changes them
    without a recompute of the figures."""
    ids = sorted({c.id for _, _, comps in compared(system) for c in comps.values()})
    await conn.execute(
        text("DELETE FROM dq_site_offset WHERE component_id = ANY(:c) AND day = ANY(:d)"),
        {"c": ids, "d": sorted(set(days))},
    )


# ------------------------------------------------------------------------------------------ the warnings
async def _limits(conn: AsyncConnection, system: System) -> dict[tuple[str, str], float]:
    return {
        (r.component_type, r.field): float(r.params["drift"])
        for r in await load_rules(conn, system)
        if r.type == "spatial" and r.enabled and r.params.get("drift")
    }


async def view(conn: AsyncConnection, system: System) -> dict[str, Any]:
    """Every sensor under a drift limit: its daily offsets over a year, its warnings and its calibrations, for the
    health page and the Problems panel. Empty without a limit."""
    limits = await _limits(conn, system)
    watched = [(t, f, comps) for t, f, comps in compared(system) if (t, f) in limits]
    if not watched:
        return {"system": system.code, "from": None, "to": None, "fields": []}
    ids = sorted({c.id for _, _, comps in watched for c in comps.values()})
    rows = (
        await conn.execute(
            text("""
        SELECT component_id, field_code, day, minutes, mean_diff FROM dq_site_offset
        WHERE component_id = ANY(:c) AND day > (SELECT max(day) FROM dq_site_offset WHERE component_id = ANY(:c))
                                               - CAST(:n AS integer)
        ORDER BY day
    """),
            {"c": ids, "n": LOOKED_AT_DAYS},
        )
    ).all()
    series: dict[tuple[int, str], list[DayOffset]] = {}
    for cid, f, day, n, diff in rows:
        series.setdefault((int(cid), f), []).append(
            DayOffset(day, int(n), None if diff is None else float(diff))
        )
    calibrated: dict[int, list[date]] = {}
    for cid, day in await conn.execute(
        text("""
        SELECT component_id, date FROM calibration_record
        WHERE component_id = ANY(:c) AND removed_at IS NULL ORDER BY date
    """),
        {"c": ids},
    ):
        calibrated.setdefault(int(cid), []).append(day)
    last = max((r[2] for r in rows), default=None)
    first = max(rows[0][2], last - timedelta(days=SHOWN_DAYS - 1)) if last else None
    fields = []
    for t, f, comps in watched:
        limit = limits[(t, f)]
        sites = []
        for s in system.sites:
            if s.id not in comps:
                continue
            days = series.get((comps[s.id].id, f), [])
            by_day = {d.day: d for d in days if d.diff is not None and d.minutes >= MIN_MINUTES}
            newest = max(by_day, default=None)
            found = drifts(days, limit)
            cals = calibrated.get(comps[s.id].id, [])
            sites.append(
                {
                    "site": s.slug,
                    "site_code": s.code,
                    "offsets": [
                        round(float(by_day[d].diff or 0), 3) if d in by_day else None
                        for d in _between(first, last)
                    ],
                    "latest": (
                        {"day": newest, "offset": round(float(by_day[newest].diff or 0), 3)}
                        if newest
                        else None
                    ),
                    "drifts": [{"start": x.start, "end": x.end} for x in found],
                    "drifting_since": found[-1].start if found and found[-1].end is None else None,
                    "calibrations": cals,
                }
            )
        unit = system.fields[f].unit
        fields.append({"field": f, "component": t, "unit": unit, "limit": limit, "sites": sites})
    fields.sort(key=lambda x: SHOWN_ORDER.index(str(x["field"])))
    return {"system": system.code, "from": first, "to": last, "fields": fields}


def _between(first: date | None, last: date | None) -> list[date]:
    if first is None or last is None:
        return []
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


async def problems(conn: AsyncConnection, system: System) -> list[dict[str, Any]]:
    """Problems panel, signed-in users: one minor item per sensor that is drifting (FR-DSH-010).

    A sensor under a flag that is still running has none: it is known to be broken, and with its minutes left out no
    new day could end its last warning (PRD v2.23, D:MARK).
    """
    from simola.kpi.status import running_marks  # the live status reads the engine, which reads this module

    marks = await running_marks(conn, system)
    broken = {(s.code, c.type_code) for s in system.sites for c in s.components if c.id in marks}
    return [
        {
            "code": "sensor_drifting",
            "severity": "minor",
            "link": "/internal/health",
            "params": {
                "site": s["site_code"],
                "component": f["component"],
                "field": f["field"],
                "offset": s["latest"]["offset"],
                "unit": f["unit"],
                "since": s["drifting_since"].isoformat(),
                "calibrated": s["calibrations"][-1].isoformat() if s["calibrations"] else None,
            },
        }
        for f in (await view(conn, system))["fields"]
        for s in f["sites"]
        if s["drifting_since"] is not None and (s["site_code"], f["component"]) not in broken
    ]
