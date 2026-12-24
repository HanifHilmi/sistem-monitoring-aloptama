"""Detection runs (FR-DQ-003) and the invalidating intervals of confirmed detections (FR-DQ-005).

A run applies every enabled rule to a time range, reading each field's minutes once per site, and merges the hits
into the stored detections (rules.merge). The worker runs the recent minutes after ingestion; a job runs a whole
range month by month after a rule change or a reprocess. The same data and rule versions always give the same
detections; decisions are kept.

Most rules look at one site. A spatial rule compares a system's sites with each other, so every run reads them all:
new or changed minutes of one site check the others again. A step and a spike rule of one field are always run
together, because one event is one suspect: the step hits of a spike belong to the spike.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.core.timeutil import DAY
from simola.dq import rules as R
from simola.kpi.engine import MINUTE_TABLE
from simola.registry import Component, System

SKIP_FIELDS = frozenset({"WGS", "WGD", "RLS"})  # gust events and the light setting are not measurements


def minute_no(t: datetime) -> int:
    return int(t.timestamp() // 60)


def at(m: int) -> datetime:
    return datetime.fromtimestamp(m * 60, UTC)


def _json(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


async def load_rules(conn: AsyncConnection, system: System) -> list[R.RuleRow]:
    """Every rule of the system with its latest version, oldest rule first."""
    rows = (
        await conn.execute(
            text("""
        SELECT r.id, r.component_type_code, r.field_code, r.type, r.proposed,
               v.version, v.site_id, v.params, v.enabled, v.created_by, v.created_at
        FROM dq_rule r
        JOIN LATERAL (SELECT * FROM dq_rule_version x WHERE x.rule_id = r.id ORDER BY x.version DESC LIMIT 1) v
          ON true
        WHERE r.system_id = :sys ORDER BY r.id
    """),
            {"sys": system.id},
        )
    ).all()
    return [
        R.RuleRow(
            int(r[0]), r[1], r[2], r[3], bool(r[4]), int(r[5]), r[6], _json(r[7]), bool(r[8]), r[9], r[10]
        )
        for r in rows
    ]


def checked_fields(system: System, comp: Component) -> list[str]:
    return [
        f for f in comp.fields if f in system.fields and not system.fields[f].is_text and f not in SKIP_FIELDS
    ]


async def field_values(
    conn: AsyncConnection, system: System, site_id: int, field_code: str, a: datetime, b: datetime
) -> tuple[list[int], list[float]]:
    """The field's minutes with a value in [a, b), as minute numbers and values."""
    col = system.column(field_code)
    rows = (
        await conn.execute(
            text(
                f"SELECT (extract(epoch FROM time) / 60)::bigint, {col} FROM {MINUTE_TABLE[system.type_code]} "
                f"WHERE site_id = :s AND time >= :a AND time < :b AND {col} IS NOT NULL ORDER BY time"
            ),
            {"s": site_id, "a": a, "b": b},
        )
    ).all()
    return [int(r[0]) for r in rows], [float(r[1]) for r in rows]


@dataclass
class RunResult:
    raised: int = 0  # new suspects
    changed: int = 0  # extended or merged
    dropped: int = 0  # suspects that no longer hold
    decided_changed: bool = False  # a confirmed detection's stretch moved: figures may follow
    days: set[date] = field(default_factory=set)


async def run(
    conn: AsyncConnection,
    system: System,
    a: datetime,
    b: datetime,
    *,
    rule_ids: Iterable[int] | None = None,
    rules: list[R.RuleRow] | None = None,
) -> RunResult:
    """Applies the enabled rules (or only ``rule_ids``) to [a, b) and stores what changed."""
    all_rules = rules if rules is not None else await load_rules(conn, system)
    only = set(rule_ids) if rule_ids is not None else None
    result = RunResult()
    a_m, b_m = minute_no(a), minute_no(b)
    for rule in all_rules:
        if rule.type == "spatial" and rule.enabled and (only is None or rule.id in only):
            await _run_spatial(conn, system, rule, (a_m, b_m), result)
    for site in system.sites:
        for comp in site.components:
            if comp.is_dcp:
                continue
            for f in checked_fields(system, comp):
                here = [r for r in R.effective(all_rules, comp.type_code, site.id, f) if r.type != "spatial"]
                if chosen := together(here, only):
                    await _run_field(conn, system, comp, f, chosen, (a_m, b_m), result)
    if result.decided_changed:
        await sync_invalid(conn, system)
    return result


_EVENT_TYPES = ("step", "spike")


async def field_hits(
    conn: AsyncConnection,
    system: System,
    comp: Component,
    field_code: str,
    chosen: list[R.RuleRow],
    window: tuple[int, int],
) -> tuple[list[tuple[R.RuleRow, list[R.Hit]]], list[R.Hit]]:
    """What the rules that check one field at one site find in the window: each rule's hits, and the field's spikes.
    A count of rules that are not on yet asks the same (dq/agreed.py)."""
    a_m, b_m = window
    lb = max(R.lookback(r.type, r.params) for r in chosen)
    start, end = at(a_m - lb), at(b_m)
    minutes, values = await field_values(conn, system, comp.site_id, field_code, start, end)
    spike = next((r for r in chosen if r.type == "spike"), None)
    spikes = R.apply("spike", spike.params, minutes, values) if spike else []
    out = []
    for rule in chosen:
        if rule.type == "spike":
            hits = spikes
        else:
            other = rule.params.get("with")
            second = (
                await field_values(conn, system, comp.site_id, str(other), start, end)
                if other in comp.fields
                else None
            )
            hits = R.apply(rule.type, rule.params, minutes, values, second)
        if rule.type == "step":
            hits = R.without_spikes(hits, spikes, int(rule.params.get("window", 1)))
        out.append((rule, [h for h in hits if R.is_new(rule.type, h, a_m)]))
    return out, spikes


def together(here: list[R.RuleRow], only: set[int] | None) -> list[R.RuleRow]:
    """The rules to run of the ones that check a field: all, or ``only`` these. The step and the spike rule of a
    field always go together."""
    chosen = [r for r in here if only is None or r.id in only]
    if any(r.type in _EVENT_TYPES for r in chosen):
        chosen = [r for r in here if r in chosen or r.type in _EVENT_TYPES]
    return chosen


async def _run_field(
    conn: AsyncConnection,
    system: System,
    comp: Component,
    field_code: str,
    chosen: list[R.RuleRow],
    window: tuple[int, int],
    result: RunResult,
) -> None:
    """One field at one site under the rules that check it there."""
    a_m, b_m = window
    lb = max(R.lookback(r.type, r.params) for r in chosen)
    found, spikes = await field_hits(conn, system, comp, field_code, chosen, window)
    for rule, hits in found:
        await _store(conn, rule, comp, field_code, hits, window, lb, result)
        if rule.type == "step" and spikes:
            await _drop_spiked_steps(conn, rule, comp, spikes, (a_m - lb, b_m), result)


async def _drop_spiked_steps(
    conn: AsyncConnection,
    rule: R.RuleRow,
    comp: Component,
    spikes: list[R.Hit],
    window: tuple[int, int],
    result: RunResult,
) -> None:
    """Withdraws the step suspects that turned out to be a spike's jump away or back, also from before this run's
    range (a spike over a month's end). A decided one stays (FR-DQ-003)."""
    rows = await conn.execute(
        text("""
        SELECT id, start_at, end_at FROM dq_detection
        WHERE rule_id = :r AND rule_version = :v AND component_id = :c AND status = 'suspect'
          AND end_at >= :a AND start_at <= :b
    """),
        {"r": rule.id, "v": rule.version, "c": comp.id, "a": at(window[0]), "b": at(window[1])},
    )
    n = int(rule.params.get("window", 1))
    ids = [int(r[0]) for r in rows if any(R.in_spike(minute_no(r[1]), minute_no(r[2]), s, n) for s in spikes)]
    if ids:
        await conn.execute(text("DELETE FROM dq_detection WHERE id = ANY(:ids)"), {"ids": ids})
        result.dropped += len(ids)


def reporting(system: System, component_type: str, field_code: str) -> dict[int, Component]:
    """The components of this type that report the field, by site id."""
    return {
        s.id: c
        for s in system.sites
        for c in s.components
        if c.type_code == component_type and field_code in c.fields and not c.is_dcp
    }


async def spatial_hits(
    conn: AsyncConnection,
    system: System,
    component_type: str,
    field_code: str,
    params: dict[str, Any],
    a: datetime,
    b: datetime,
) -> dict[int, list[R.Hit]]:
    """What a spatial rule finds in [a, b), by site id; nothing when fewer than three sites report the field."""
    sites = reporting(system, component_type, field_code)
    if len(sites) < R.SPATIAL_SITES:
        return {}
    return R.spatial(
        params, {s: await field_values(conn, system, s, field_code, a, b) for s in sorted(sites)}
    )


async def _run_spatial(
    conn: AsyncConnection, system: System, rule: R.RuleRow, window: tuple[int, int], result: RunResult
) -> None:
    a_m, b_m = window
    lb = R.lookback(rule.type, rule.params)
    found = await spatial_hits(
        conn, system, rule.component_type, rule.field, rule.params, at(a_m - lb), at(b_m)
    )
    comps = reporting(system, rule.component_type, rule.field)
    for site_id, hits in found.items():
        new = [h for h in hits if R.is_new(rule.type, h, a_m)]
        await _store(conn, rule, comps[site_id], rule.field, new, window, lb, result)


async def _store(
    conn: AsyncConnection,
    rule: R.RuleRow,
    comp: Component,
    field_code: str,
    hits: list[R.Hit],
    window: tuple[int, int],
    lb: int,
    result: RunResult,
) -> None:
    a_m, b_m = window
    rows = (
        await conn.execute(
            text("""
        SELECT id, start_at, end_at, status, evidence FROM dq_detection
        WHERE rule_id = :r AND rule_version = :v AND component_id = :c AND end_at >= :lo AND start_at <= :hi
        ORDER BY start_at
    """),
            {"r": rule.id, "v": rule.version, "c": comp.id, "lo": at(a_m - lb), "hi": at(b_m)},
        )
    ).all()
    existing = [R.Existing(int(r[0]), minute_no(r[1]), minute_no(r[2]), r[3], _json(r[4])) for r in rows]
    plan = R.merge(rule.type, existing, hits, window)
    by_id = {e.id: e for e in existing}
    if plan.deletes:
        await conn.execute(
            text("DELETE FROM dq_detection WHERE id = ANY(:ids) AND status = 'suspect'"),
            {"ids": sorted(plan.deletes)},
        )
        result.dropped += len(plan.deletes)
    for det_id, h in plan.updates.items():
        await conn.execute(
            text("""
            UPDATE dq_detection SET start_at = :a, end_at = :b, evidence = CAST(:e AS jsonb), updated_at = now()
            WHERE id = :id
        """),
            {"id": det_id, "a": at(h.start), "b": at(h.end), "e": json.dumps(h.evidence)},
        )
        result.changed += 1
        old = by_id[det_id]
        if old.status == "confirmed":
            result.decided_changed = True
            result.days |= _days(min(old.start, h.start), max(old.end, h.end))
    if plan.inserts:
        await conn.execute(
            text("""
            INSERT INTO dq_detection (rule_id, rule_version, component_id, field_code, type, params,
                                      start_at, end_at, evidence)
            VALUES (:r, :v, :c, :f, :t, CAST(:p AS jsonb), :a, :b, CAST(:e AS jsonb))
        """),
            [
                {
                    "r": rule.id,
                    "v": rule.version,
                    "c": comp.id,
                    "f": field_code,
                    "t": rule.type,
                    "p": json.dumps(rule.params),
                    "a": at(h.start),
                    "b": at(h.end),
                    "e": json.dumps(h.evidence),
                }
                for h in plan.inserts
            ],
        )
        result.raised += len(plan.inserts)


def _days(start_m: int, end_m: int) -> set[date]:
    first, last = at(start_m).date(), at(end_m - 1).date()
    return {first + timedelta(days=i) for i in range((last - first).days + 1)}


async def sync_invalid(conn: AsyncConnection, system: System) -> None:
    """Rewrites the invalidating intervals of the system's confirmed detections: one per confirmed detection that
    marks a field that is mandatory for its component now (FR-DQ-005). DCPs never get one."""
    mandatory = {(c.id, f) for s in system.sites for c in s.components if not c.is_dcp for f in c.mandatory}
    comps = sorted({c.id for s in system.sites for c in s.components})
    await conn.execute(
        text("DELETE FROM invalid_interval WHERE source = 'detection' AND component_id = ANY(:c)"),
        {"c": comps},
    )
    rows = (
        await conn.execute(
            text("""
        SELECT id, component_id, field_code, start_at, end_at, params FROM dq_detection
        WHERE status = 'confirmed' AND component_id = ANY(:c)
    """),
            {"c": comps},
        )
    ).all()
    keep = [
        {"c": r[1], "a": r[3], "b": r[4], "id": r[0]}
        for r in rows
        if any((int(r[1]), f) in mandatory for f in R.marked_fields(str(r[2]), _json(r[5])))
    ]
    if keep:
        await conn.execute(
            text("""
            INSERT INTO invalid_interval (component_id, during, source, source_id)
            VALUES (:c, tstzrange(:a, :b, '[)'), 'detection', :id)
        """),
            keep,
        )


async def mark_days(conn: AsyncConnection, system: System, days: Iterable[date], today: date) -> None:
    """Asks the worker to recompute these complete days (the rollup queue, as after ingestion)."""
    complete = sorted(
        d
        for d in set(days)
        if d < today and datetime(d.year, d.month, d.day, tzinfo=UTC) + DAY > system.coverage_start
    )
    if complete:
        await conn.execute(
            text("""
            INSERT INTO rollup_dirty (system_id, day) VALUES (:s, :d)
            ON CONFLICT (system_id, day) DO UPDATE SET marked_at = now()
        """),
            [{"s": system.id, "d": d} for d in complete],
        )
