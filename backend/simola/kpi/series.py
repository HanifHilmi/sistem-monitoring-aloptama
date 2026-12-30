"""Sensor chart data (FR-DSH-008): gap-preserving downsampled numeric series, text-state data, wind rose."""

from __future__ import annotations

import asyncio
import math
from bisect import bisect_right
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.core.timeutil import floor_minute, intersect, minutes_between
from simola.kpi import sensors
from simola.kpi.engine import (
    MINUTE_TABLE,
    clip_period,
    component_condition,
    grace_minutes,
    invalid_intervals,
    pct,
)
from simola.registry import Component, MetricField, Site, System

MAX_POINTS = 1000
# How some fields are charted (agreed with the user 2026-11-05; field codes of the AWOS registry).
# dots: a direction line jumps at 360/0; cloud bases are not a curve. AWS Digi's wind direction too.
DOT_FIELDS = frozenset({"WD", "LR1", "wind_direction_prevailing_60"})
# figures as a direction (stats.direction): a vector mean and the most-often sector, not an average of degrees
DIRECTION_FIELDS = frozenset({"WD", "wind_direction_prevailing_60"})
ZERO_IS_NONE = frozenset({"LR1"})  # cloud base 0 = no cloud detected: not a reading for the chart or figures
GUST_FIELDS = frozenset({"WGS", "WGD"})  # shown as gust events (sensors.gust_events), not as lines
TEXT_SUMMARIES = {
    "SKY": ("sky", sensors.sky_summary),
    "PW": ("weather", sensors.weather_summary),
    "LTX": ("lightning", sensors.lightning_summary),
}
FULL_RES_MINUTES = 1440  # windows up to 1 day are returned at full resolution
TEXT_TRANSITION_LIMIT = 2000
# the wind rose's speed classes, calm below the first step
CLASS_NAMES = ("calm", "light", "moderate", "strong", "gale")
KT_STEPS = (1.0, 10.0, 20.0, 30.0)
MINUTE_MS = 60_000


@dataclass(frozen=True)
class RoseOf:
    """The two fields an anemometer's wind rose is made of, and where its speed classes start, in their own unit."""

    speed: str
    direction: str
    unit: str
    steps: tuple[float, ...]


# AWS Digi's steps (Product Owner, 2026-12-30): it reports in m/s, and half of its minutes are between 0.5 and 2 m/s,
# so the AWOS steps in m/s (0.5, 5, 10, 15) would put seven minutes in ten in one class.
ROSES = (
    RoseOf("WS", "WD", "kt", KT_STEPS),
    RoseOf("wind_speed_avg_60", "wind_direction_prevailing_60", "m/s", (0.5, 2.0, 5.0, 10.0)),
)


def lttb(xs: Sequence[float], ys: Sequence[float], threshold: int) -> list[int]:
    """Largest-Triangle-Three-Buckets downsampling (Steinarsson, 2013): the indices of the kept points.

    Keeps the first and last point. Plain lists and hoisted terms keep it fast in pure Python; the arithmetic is
    the textbook one term for term, so the same points are chosen as by a straightforward implementation.
    """
    n = len(xs)
    if threshold >= n or threshold < 3:
        return list(range(n))
    kept = [0]
    every = (n - 2) / (threshold - 2)
    a = 0
    for i in range(threshold - 2):
        avg_start = math.floor((i + 1) * every) + 1
        avg_end = min(math.floor((i + 2) * every) + 1, n)
        span = max(1, avg_end - avg_start)
        avg_x = sum(xs[avg_start:avg_end]) / span
        avg_y = sum(ys[avg_start:avg_end]) / span
        range_start = math.floor(i * every) + 1
        range_end = math.floor((i + 1) * every) + 1
        ax, ay = xs[a], ys[a]
        dx, dy = ax - avg_x, avg_y - ay
        areas = [
            abs(dx * (y - ay) - (ax - x) * dy)
            for x, y in zip(xs[range_start:range_end], ys[range_start:range_end], strict=True)
        ]
        best = range_start
        if areas:
            top = max(areas)
            if top == top:  # first point with the largest area, as a strict ">" scan would pick
                best += areas.index(top)
            else:  # a NaN came first: fall back to the scan, which skips NaN areas
                best_area = -1.0
                for j, area in enumerate(areas, start=range_start):
                    if area > best_area:
                        best_area, best = area, j
        kept.append(best)
        a = best
    kept.append(n - 1)
    return kept


def numeric_series(ms: Sequence[int], values: Sequence[float | None], window_minutes: int) -> dict[str, Any]:
    """Split into gap-free segments, downsample each proportionally, join with null separators.

    `ms` holds each row's minute as epoch milliseconds (rows are whole minutes, in time order).
    """
    # Segment boundaries: a missing value ends a segment, a missing minute (time jump) starts a new one.
    stops = sorted(
        [(i, 0) for i, (a, b) in enumerate(pairwise(ms), start=1) if b - a != MINUTE_MS]
        + [(i, 1) for i, v in enumerate(values) if v is None]
    )
    spans: list[tuple[int, int]] = []
    begin = 0
    for i, skip in stops:
        if i > begin:
            spans.append((begin, i))
        begin = i + skip
    if len(ms) > begin:
        spans.append((begin, len(ms)))
    seg_x = [ms[a:b] for a, b in spans]
    # Spans hold no None, so every value converts.
    seg_y = [list(map(float, values[a:b])) for a, b in spans]  # type: ignore[arg-type]

    total = sum(len(x) for x in seg_x)
    budget = MAX_POINTS if window_minutes > FULL_RES_MINUTES else total
    out_t: list[Any] = []
    out_v: list[Any] = []
    for i, (xs, ys) in enumerate(zip(seg_x, seg_y, strict=True)):
        if i > 0:
            out_t.append(xs[0] - 1)
            out_v.append(None)  # explicit break so charts do not draw across gaps
        if budget >= total:
            out_t.extend(xs)
            out_v.extend(ys)
            continue
        idx = lttb(xs, ys, max(2, round(budget * len(xs) / max(1, total))))
        out_t.extend([xs[k] for k in idx])
        out_v.extend([ys[k] for k in idx])
    return {"t": out_t, "v": out_v, "downsampled": budget < total}


def text_series(ms: Sequence[int], values: Sequence[str | None]) -> dict[str, Any]:
    transitions: list[list[Any]] = []
    prev: object = object()
    for t, v in zip(ms, values, strict=True):
        if v != prev:
            if len(transitions) < TEXT_TRANSITION_LIMIT:
                transitions.append([t, v])
            prev = v
    counts = Counter(v for v in values if v is not None)
    return {
        "transitions": transitions,
        "truncated": len(transitions) >= TEXT_TRANSITION_LIMIT,
        "counts": [{"value": k, "minutes": n} for k, n in counts.most_common(20)],
        "missing_minutes": values.count(None),
    }


def wind_rose(
    ws: Sequence[float | None], wd: Sequence[float | None], steps: Sequence[float] = KT_STEPS
) -> list[dict[str, int]]:
    """Minutes per direction and speed class: 16 sectors centred on N, NNE, .... A class starts at its step, and
    everything below the first step counts as calm."""
    cells = Counter(
        (int(((d % 360.0) + 11.25) // 22.5) % 16, bisect_right(steps, s))
        for s, d in zip(ws, wd, strict=True)
        if s is not None and d is not None
    )
    rose = [dict.fromkeys(CLASS_NAMES, 0) for _ in range(16)]
    for (sector, k), n in cells.items():
        rose[sector][CLASS_NAMES[k]] += n
    return [{"sector": i, **r} for i, r in enumerate(rose)]


def wind_summary(
    ws: Sequence[float | None],
    wd: Sequence[float | None],
    gs: Sequence[float | None],
    gd: Sequence[float | None],
) -> dict[str, Any]:
    speeds = [s for s, d in zip(ws, wd, strict=True) if s is not None and d is not None]
    gust_events = [(g, d) for g, d in zip(gs, gd, strict=True) if g is not None and g > 0]
    top = max(gust_events, key=lambda x: x[0]) if gust_events else None
    return {
        "rose": wind_rose(ws, wd),
        "max_speed_kt": max(speeds) if speeds else None,
        "min_speed_kt": min(speeds) if speeds else None,
        "gust": {
            "count": len(gust_events),
            "max_speed_kt": top[0] if top else None,
            "direction_deg": top[1] if top else None,
        },
    }


def field_stats(ms: Sequence[int], values: Sequence[Any], *, numeric: bool) -> dict[str, Any]:
    """Latest value plus min/max/mean over the raw 1-minute data of the window (not the downsampled points)."""
    last = next(((t, v) for t, v in zip(reversed(ms), reversed(values), strict=True) if v is not None), None)
    nums = [float(v) for v in values if v is not None] if numeric else []
    out: dict[str, Any] = {
        "last": {"time": datetime.fromtimestamp(last[0] / 1000, UTC), "value": last[1]} if last else None,
        "count": len(values) - values.count(None),
    }
    if numeric:
        out.update(
            min=min(nums) if nums else None,
            max=max(nums) if nums else None,
            mean=round(sum(nums) / len(nums), 3) if nums else None,
        )
    return out


async def component_window_availability(
    conn: AsyncConnection, system: System, comp: Component, start: datetime, end: datetime, now: datetime
) -> dict[str, Any]:
    g = await grace_minutes(conn)
    a, b = clip_period(system, start, end, now, g)
    wa, wb = intersect((a, b), (comp.in_service_from, comp.in_service_to))
    expected = minutes_between(wa, wb)
    if expected <= 0:
        return {"valid": 0, "expected": 0, "missing": 0, "pct": None}
    params: dict[str, Any] = {"a": wa, "b": wb}
    invalid = await invalid_intervals(conn, [] if comp.is_dcp else [comp.id], wa, wb)
    cond = component_condition(system, comp, params, invalid)
    valid = (
        await conn.execute(
            text(
                f"SELECT count(*) FILTER (WHERE {cond}) FROM {MINUTE_TABLE[system.type_code]} "
                f"WHERE site_id = {int(comp.site_id)} AND time >= :a AND time < :b"
            ),
            params,
        )
    ).scalar_one()
    return {
        "valid": int(valid),
        "expected": expected,
        "missing": expected - int(valid),
        "pct": pct(int(valid), expected),
    }


async def component_series(
    conn: AsyncConnection,
    system: System,
    site: Site,
    comp: Component,
    start: datetime,
    end: datetime,
    now: datetime,
) -> dict[str, Any]:
    start, end = floor_minute(start), floor_minute(end)
    window_minutes = minutes_between(start, end)
    fields = [system.fields[f] for f in comp.fields]
    if comp.is_dcp:
        return {
            "fields": [],
            "availability": await component_window_availability(conn, system, comp, start, end, now),
        }
    cols = ", ".join(f.column for f in fields)
    rows = (
        await conn.execute(
            text(
                # Epoch milliseconds straight from the database: cheaper than 44,640 datetime objects.
                f"SELECT (extract(epoch FROM time) * 1000)::bigint, {cols} FROM {MINUTE_TABLE[system.type_code]} "
                "WHERE site_id = :s AND time >= :a AND time < :b ORDER BY time"
            ),
            {"s": site.id, "a": start, "b": end},
        )
    ).all()
    availability = await component_window_availability(conn, system, comp, start, end, now)
    # Building the chart is pure Python (up to ~0.3 s for 31 days). On a thread, this API process keeps
    # answering other requests meanwhile instead of making them wait until the chart is done.
    return await asyncio.to_thread(_build, comp, fields, rows, window_minutes, availability)


def _build(
    comp: Component,
    fields: list[MetricField],
    rows: Sequence[Sequence[Any]],
    window_minutes: int,
    availability: dict[str, Any],
) -> dict[str, Any]:
    by_column: list[tuple[Any, ...]] = list(zip(*rows, strict=True)) if rows else [()] * (len(fields) + 1)
    times = by_column[0]
    out_fields = []
    columns: dict[str, tuple[Any, ...]] = {}
    for idx, f in enumerate(fields, start=1):
        vals = by_column[idx]
        columns[f.code] = vals
        entry: dict[str, Any] = {
            "code": f.code,
            "unit": f.unit,
            "type": f.value_type,
            "mandatory": f.code in comp.mandatory,
        }
        if f.is_text:
            entry["text"] = text_series(times, vals)
            if f.code in TEXT_SUMMARIES:
                key, summarize = TEXT_SUMMARIES[f.code]
                entry[key] = summarize(times, vals, window_minutes)
        elif f.code in GUST_FIELDS:
            entry["chart"] = "gust"
            entry["series"] = {"t": [], "v": [], "downsampled": False}
        elif f.code in DOT_FIELDS:
            entry["chart"] = "dots"
            entry["series"] = sensors.dot_series(
                times, vals, window_minutes, zero_is_none=f.code in ZERO_IS_NONE
            )
        else:
            entry["chart"] = "line"
            entry["series"] = numeric_series(times, vals, window_minutes)
        entry["stats"] = field_stats(times, vals, numeric=not f.is_text)
        if f.code in ZERO_IS_NONE:
            entry["stats"] = sensors.nonzero_stats(entry["stats"], vals)
        if f.code in DIRECTION_FIELDS:
            entry["stats"]["direction"] = sensors.direction_stats(vals)
        out_fields.append(entry)
    result: dict[str, Any] = {"fields": out_fields, "availability": availability}
    rose = next((r for r in ROSES if {r.speed, r.direction} <= set(columns)), None)
    if comp.type_code == "ANEM" and rose is not None:
        # the fields whose charts the rose stands next to, and what its classes mean
        wind: dict[str, Any] = {
            "fields": [rose.speed, rose.direction],
            "unit": rose.unit,
            "steps": list(rose.steps),
        }
        if set(columns) >= GUST_FIELDS:
            wind |= wind_summary(columns["WS"], columns["WD"], columns["WGS"], columns["WGD"])
            wind["gust"].update(sensors.gust_events(times, columns["WGS"], columns["WGD"]))
        else:  # AWS Digi: no gust fields
            wind["rose"] = wind_rose(columns[rose.speed], columns[rose.direction], rose.steps)
        result["wind"] = wind
    return result


def max_series_window() -> timedelta:
    return timedelta(days=31)
