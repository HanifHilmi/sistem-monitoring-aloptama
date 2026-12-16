"""AWS daily values (FR-DSH-014, D:DIGI-D8, D:DIGI-D11, D:DIGI-D12): worked out from the minutes SIMOLA holds.

The server keeps daily values of its own (the ``_86400`` columns), but a restart sets them back to zero (E23), with or
without a gap in the rows, and after some gaps they carry on or come back. So SIMOLA never takes them as they are
(docs/design/aws-digi-daily-totals.md has the study of 858 days behind these rules):

- **The day's rows.** A row is labelled with the minute it ends: the server's daily values close in the next day's
  00:00 row and start again at 00:01. So day D is the rows from D 00:01 to D+1 00:00.
- **Radiation**: the sum of the 1-minute means. **Sunshine**: the minutes with 120 W/m² or more, as the server counts.
- **Rain**: the rises of the server's running total from row to row. A fall is a restart and takes nothing away. A rise
  of more than 5 mm a minute isn't rain: it's left out, unless it brings the total back to the sum so far.
- **Evaporation**: the fall of the pan's level from 00:00 to the next 00:00, plus the rain. A sudden change of the
  level is the pan being filled or drained, and is left out. Not available when the pan is nearly empty or full, or a
  00:00 level is missing.
- **Maximum and minimum temperature**: the 10-minute extremes of the rows from 00:10 on (their window lies inside the
  day), and the 1-minute means of the rows before.
- **Minutes confirmed as bad** (a confirmed detection or a manual flag, the component's invalidating intervals) are
  left out [D:DIGI-D11]: a bad temperature minute takes with it the 1-minute mean of that minute and every 10-minute
  extreme whose window holds it; a bad solar minute adds no radiation and no sunshine. The day says how many were left
  out. Rain and evaporation come from running readings that can't lose a minute, so a day with a bad one shows them as
  not available, with the count [D:DIGI-P9]. Suspect minutes not yet reviewed count as they are.

A minute without a row adds nothing: nothing is estimated. The availability counts of a day stay those of the rest of
SIMOLA (rows labelled 00:00–23:59).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta
from itertools import pairwise
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import contact
from simola.core.timeutil import DAY, MINUTE, day_start, floor_minute
from simola.kpi import engine
from simola.registry import System

SYSTEM_TYPES = frozenset({"AWS"})
RULE = 1  # the version of the rules below: raise it with them, and days stored by an older one are worked out again
STOP = timedelta(minutes=5)  # a gap of more than this between two rows is a stop, shown with the day
WINDOW = 10  # minutes in a 10-minute extreme's window: the row's own minute and the 9 before it
SUNSHINE_W_M2 = 120.0
RAIN_MM_PER_MINUTE = 5.0  # the heaviest ordinary minute from August 2024 to December 2026 was 3.2
PAN_SUDDEN_MM = 3.0  # a change of the level beyond the rain, within PAN_WITHIN: filled or drained
PAN_WITHIN = timedelta(minutes=5)
PAN_SETTLED_MM = 0.5  # the filling or draining lasts while the level moves more than this from row to row
PAN_EMPTY_MM = 10.0  # under this the pan is nearly empty
PAN_FULL_MM = 105.0  # from here on it is full, and rain runs over
# Days worked out together at most: their minutes are all in memory at once. A day needs only its own rows (its 00:00
# row to the next 00:00 row), so the pieces change no value. All 859 days at once took the worker past its 512 MB
# (production, 2026-12-15); 31 days is what the worker's rollups take, about 45,000 rows.
AT_ONCE = 31

TEMPERATURE, SOLAR, RAIN, PAN = "ATRH", "SOLR", "RAIN", "EVLEVEL"  # the components the values come from
SOLAR_MEAN = "solar_radiation_avg_60"
RAIN_TOTAL = "precipitation_accum_86400"
PAN_LEVEL = "ev_water_level_avg_60"
# The server's own daily values, shown beside SIMOLA's when a restart changed them.
SERVER = {
    "rain": RAIN_TOTAL,
    "evaporation": "evaporation_accum_86400",
    "sunshine": "sunshine_duration_accum_86400",
    "radiation": "solar_radiation_joule_86400",
    "tmax": "temperature_max_86400",
    "tmin": "temperature_min_86400",
}
COLUMNS = (
    *SERVER.values(),
    "temperature_avg_60",
    "temperature_max_600",
    "temperature_min_600",
    SOLAR_MEAN,
    PAN_LEVEL,
)
KEYS = ("rain", "evaporation", "sunshine", "radiation", "tmax", "tmin")

Row = dict[str, Any]  # "time" plus COLUMNS
Span = tuple[datetime, datetime]


def _bad(spans: Sequence[Span], minute: datetime) -> bool:
    return bool(spans) and any(s <= minute < e for s, e in spans)


def stops(rows: Sequence[Row]) -> list[dict[str, Any]]:
    """Where more than 5 minutes pass between two of the day's rows: the first minute without a row, the next row,
    and the minutes between."""
    return [
        {
            "from": (a["time"] + MINUTE).strftime("%H:%M"),
            "to": b["time"].strftime("%H:%M"),
            "minutes": int((b["time"] - a["time"]) / MINUTE) - 1,
        }
        for a, b in pairwise(rows)
        if b["time"] - a["time"] > STOP
    ]


def restarts(rows: Sequence[Row]) -> list[str]:
    """When the server's own daily values started again (E23): inside a day its maximum temperature can't fall, nor
    its minimum rise."""
    out: list[str] = []
    high = low = None
    for r in rows:
        hi, lo = r[SERVER["tmax"]], r[SERVER["tmin"]]
        if (high is not None and hi is not None and hi < high - 0.05) or (
            low is not None and lo is not None and lo > low + 0.05
        ):
            out.append(r["time"].strftime("%H:%M"))
        high = hi if hi is not None else high
        low = lo if lo is not None else low
    return out


def rain_so_far(rows: Sequence[Row], start: datetime) -> list[float]:
    """The rain since ``start`` (the day's 00:00) at each of the day's rows, from the rises of the server's total."""
    out: list[float] = []
    rain = last = 0.0
    last_at = start
    lost = 0  # minutes without a reading so far: what fell in them can come back with the server's total
    for r in rows:
        total = r[RAIN_TOTAL]
        if total is not None:
            minutes = max(1, int((r["time"] - last_at) / MINUTE))
            lost += minutes - 1
            most = RAIN_MM_PER_MINUTE * minutes
            if last <= total <= last + most:
                rain += total - last
            elif total < last:  # a restart; from near zero, it holds what fell since
                if total <= most and total < last / 2:
                    rain += total
            elif rain <= total <= rain + RAIN_MM_PER_MINUTE * (minutes + lost):  # the total came back
                rain = total
            last, last_at = total, r["time"]
        out.append(rain)
    return out


def evaporation(
    first: Row | None, rows: Sequence[Row], rain: Sequence[float], *, over: bool
) -> tuple[float | None, str | None]:
    """The day's evaporation, or why there is none. ``first``: the row of the day's own 00:00. ``over``: the day has
    ended, so its last level must be the next 00:00's."""
    levels = [(first["time"], first[PAN_LEVEL], 0.0)] if first and first[PAN_LEVEL] is not None else []
    if not levels:
        return None, "no_reading"
    levels += [
        (r["time"], r[PAN_LEVEL], mm) for r, mm in zip(rows, rain, strict=True) if r[PAN_LEVEL] is not None
    ]
    if len(levels) < 2 or (over and levels[-1][0] != first["time"] + DAY):  # type: ignore[index]
        return None, "no_reading"
    if max(x[1] for x in levels) >= PAN_FULL_MM:
        return None, "pan_full"
    if min(x[1] for x in levels) < PAN_EMPTY_MM:
        return None, "pan_low"
    risen = levels[-1][1] - levels[0][1]
    i = 0
    while i < len(levels) - 1:
        at, level, mm = levels[i]
        j = i + 1
        while j + 1 < len(levels) and levels[j + 1][0] - at <= PAN_WITHIN:
            j += 1
        if abs(levels[j][1] - level) <= PAN_SUDDEN_MM + levels[j][2] - mm:
            i += 1
            continue
        while (
            j + 1 < len(levels)
            and abs(levels[j + 1][1] - levels[j][1]) > PAN_SETTLED_MM
            and levels[j + 1][0] - levels[j][0] <= 2 * PAN_WITHIN
        ):
            j += 1
        risen -= levels[j][1] - level
        i = j
    return max(0.0, round(levels[-1][2] - risen, 2)), None


def day_values(
    day: date,
    rows: Sequence[Row],
    bad: dict[str, list[Span]],
    *,
    first: Row | None = None,
    over: bool = True,
) -> dict[str, Any]:
    """One day's values from its rows (D 00:01 .. D+1 00:00, in time order). ``bad``: per component type, the
    merged spans of minutes confirmed as bad. ``first``: the row of D 00:00, where the pan's level starts.
    ``over``: the day has ended (False: the values so far)."""
    start = day_start(day)
    values: dict[str, float | None] = dict.fromkeys(KEYS)
    not_available: dict[str, dict[str, Any]] = {}
    left_out: dict[str, int] = {}

    def bad_minutes(component: str, of: Sequence[Row]) -> int:
        spans = bad.get(component, [])
        return sum(1 for r in of if _bad(spans, r["time"]))

    # radiation and sunshine: minute by minute
    spans = bad.get(SOLAR, [])
    solar = [r[SOLAR_MEAN] for r in rows if r[SOLAR_MEAN] is not None and not _bad(spans, r["time"])]
    if solar:
        values["radiation"] = round(sum(solar) * 60 / 10_000, 2)  # W/m² over a minute -> J/cm²
        values["sunshine"] = round(sum(1 for w in solar if w >= SUNSHINE_W_M2) / 60, 2)
    if n := bad_minutes(SOLAR, rows):
        left_out["solar"] = n

    # rain, and the evaporation that needs it
    rain = rain_so_far(rows, start)
    measured = any(r[RAIN_TOTAL] is not None for r in rows)
    bad_rain = bad_minutes(RAIN, rows)
    bad_pan = bad_minutes(PAN, [first, *rows] if first else rows)
    if bad_rain:
        not_available["rain"] = {"reason": "bad_minutes", "minutes": bad_rain}
    elif measured:
        values["rain"] = round(rain[-1], 2)
    if bad_rain or bad_pan:
        not_available["evaporation"] = {"reason": "bad_minutes", "minutes": bad_rain + bad_pan}
    elif rows:
        mm, why = evaporation(first, rows, rain, over=over) if measured else (None, "no_reading")
        values["evaporation"] = mm
        if why:
            not_available["evaporation"] = {"reason": why}

    # temperatures
    spans = bad.get(TEMPERATURE, [])
    highs: list[float] = []
    lows: list[float] = []
    for r in rows:
        t = r["time"]
        if t - start >= timedelta(minutes=WINDOW):
            if spans and any(_bad(spans, t - k * MINUTE) for k in range(WINDOW)):
                continue
            hi, lo = r["temperature_max_600"], r["temperature_min_600"]
        else:
            if _bad(spans, t):
                continue
            hi = lo = r["temperature_avg_60"]
        if hi is not None:
            highs.append(hi)
        if lo is not None:
            lows.append(lo)
    values["tmax"] = max(highs) if highs else None
    values["tmin"] = min(lows) if lows else None
    if n := bad_minutes(TEMPERATURE, rows):
        left_out["temperature"] = n

    close = rows[-1] if rows else {}
    return {
        "day": day.isoformat(),
        "values": values,
        "server": {k: close.get(SERVER[k]) for k in KEYS},
        "stops": stops(rows),
        "restarts": restarts(rows),
        "closed": bool(rows) and rows[-1]["time"] == start + DAY,
        "left_out": left_out,
        "not_available": not_available,
    }


# ---------------------------------------------------------------------------- the days from the database
async def _worked_out(
    conn: AsyncConnection, system: System, first: date, last: date, eval_end: datetime
) -> dict[date, dict[str, Any]]:
    """The days [first, last] from their minutes, with the minutes each has and has had."""
    site = system.sites[0]
    cover = floor_minute(system.coverage_start)
    table = engine.MINUTE_TABLE[system.type_code]
    a, b = day_start(first), day_start(last) + DAY
    found = await conn.execute(
        text(
            f"SELECT time, {', '.join(COLUMNS)} FROM {table} "
            "WHERE site_id = :s AND time >= :a AND time <= :b ORDER BY time"
        ),
        {"s": site.id, "a": a, "b": b},
    )
    at_midnight: dict[datetime, Row] = {}
    by_day: dict[date, list[Row]] = {}
    counted: dict[date, int] = {}
    for m in found.mappings():
        r = dict(m)
        t = r["time"]
        if t == day_start(t.date()):
            at_midnight[t] = r
        by_day.setdefault((t - MINUTE).date(), []).append(r)
        if cover <= t < eval_end:
            counted[t.date()] = counted.get(t.date(), 0) + 1
    comps = {c.type_code: c for c in site.sensor_components}
    wanted = [t for t in (TEMPERATURE, SOLAR, RAIN, PAN) if t in comps]
    invalid = await engine.invalid_intervals(conn, (comps[t].id for t in wanted), a, b + MINUTE)
    bad = {t: engine.invalid_spans(invalid.get(comps[t].id, ())) for t in wanted}
    out: dict[date, dict[str, Any]] = {}
    d = first
    while d <= last:
        ds = day_start(d)
        due = max(0, min(1440, int((min(eval_end, ds + DAY) - max(ds, cover)) / MINUTE)))
        over = eval_end >= ds + DAY
        entry = day_values(d, by_day.get(d, []), bad, first=at_midnight.get(ds), over=over)
        out[d] = {**entry, "minutes": min(counted.get(d, 0), due), "expected": due, "over": over}
        d += DAY
    return out


def runs(days: Iterable[date], longest: int = AT_ONCE) -> list[tuple[date, date]]:
    """Days as stretches of consecutive days, each ``longest`` days at most: [(first, last), ...]."""
    out: list[tuple[date, date]] = []
    for d in sorted(set(days)):
        if out and d - out[-1][1] == DAY and (d - out[-1][0]).days < longest:
            out[-1] = (out[-1][0], d)
        else:
            out.append((d, d))
    return out


async def store_days(conn: AsyncConnection, system: System, days: Iterable[date], eval_end: datetime) -> None:
    """Keep finished days' values, worked out again whenever the day's availability counts are (new data, a flag, a
    confirmed detection). A day closes in the next day's 00:00 row, so the day before each goes with it."""
    cover = system.coverage_start
    wanted = {x for d in days for x in (d - DAY, d) if cover < day_start(x) + DAY <= eval_end}
    for first, last in runs(wanted):
        found = await _worked_out(conn, system, first, last, eval_end)
        await conn.execute(
            text("""
                INSERT INTO aws_daily (system_id, day, rule, answer, computed_at)
                VALUES (:s, :d, :rule, CAST(:answer AS jsonb), now())
                ON CONFLICT (system_id, day) DO UPDATE
                   SET rule = EXCLUDED.rule, answer = EXCLUDED.answer, computed_at = now()
            """),
            [{"s": system.id, "d": d, "rule": RULE, "answer": json.dumps(x)} for d, x in found.items()],
        )


async def daily_values(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, now: datetime
) -> dict[str, Any]:
    """The days of [start, end) inside coverage and up to now, newest first (GET /systems/{code}/daily). Finished days
    come from ``aws_daily`` (kept by the same recompute as ``availability_daily``), the others from their minutes: both
    with the same code."""
    grace = await engine.grace_minutes(conn)
    eval_end = engine.evaluation_end(await contact.figures_now(conn, system, now, grace), grace)
    first = max(start, floor_minute(system.coverage_start)).date()
    last = (min(end, floor_minute(now)) - MINUTE).date()
    found: dict[date, dict[str, Any]] = {}
    if last >= first:
        stored = await conn.execute(
            text(
                "SELECT day, answer FROM aws_daily WHERE system_id = :s AND day >= :a AND day <= :b "
                "AND rule = :rule AND (answer->>'closed')::boolean"  # the close row can still come in late
            ),
            {"s": system.id, "a": first, "b": last, "rule": RULE},
        )
        for d, answer in stored:
            if day_start(d) + DAY <= eval_end:
                found[d] = answer if isinstance(answer, dict) else json.loads(answer)
        every = (first + n * DAY for n in range((last - first).days + 1))
        for a, b in runs(d for d in every if d not in found):  # normally only today
            found.update(await _worked_out(conn, system, a, b, eval_end))
    return {
        "system": system.code,
        "from": start,
        "to": end,
        "days": [found[d] for d in sorted(found, reverse=True)],
    }
