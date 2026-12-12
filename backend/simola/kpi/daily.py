"""AWS daily values (FR-DSH-014, D:DIGI-D8, D:DIGI-D11, D:DIGI-P9): worked out from the minutes SIMOLA holds.

The server keeps daily values of its own (the ``_86400`` columns), but a restart sets them back to zero (E23), so
SIMOLA never takes them as they are:

- **The day's rows.** A row is labelled with the minute it ends: the server's daily values close in the next day's
  00:00 row and start again at 00:01. So day D is the rows from D 00:01 to D+1 00:00 (checked on the 41 days of
  1 November – 11 December 2026: on the 37 without a stop, every value equals the server's own in that close row).
- **Rain, evaporation, sunshine and radiation** come from the server's running daily totals. A gap of more than
  5 minutes between rows is a stop; the total of each stretch between stops is its last value, and the day's value
  is their sum, so a restart doesn't lose what came before it (4 December 2026: 52.2 mm).
- **Maximum and minimum temperature**: the 10-minute extremes of the rows from 00:10 on (their window lies inside the
  day), and the 1-minute means of the rows before.
- **Minutes confirmed as bad** (a confirmed detection or a manual flag, the component's invalidating intervals) are
  left out [D:DIGI-D11]: a bad temperature minute takes with it the 1-minute mean of that minute and every 10-minute
  extreme whose window holds it, and the day's row says how many minutes were left out. A running total can't lose a
  minute, so a day whose total has a bad minute shows that value as not available, with the count [D:DIGI-P9].
  Suspect minutes not yet reviewed count as they are.

The availability counts of a day stay those of the rest of SIMOLA (rows labelled 00:00–23:59).
"""

from __future__ import annotations

from collections.abc import Sequence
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
STOP = timedelta(minutes=5)  # a gap of more than this between two rows ends a stretch
WINDOW = 10  # minutes in a 10-minute extreme's window: the row's own minute and the 9 before it

# value -> (the component it comes from, the server's running total)
TOTALS: dict[str, tuple[str, str]] = {
    "rain": ("RAIN", "precipitation_accum_86400"),
    "evaporation": ("EVLEVEL", "evaporation_accum_86400"),
    "sunshine": ("SOLR", "sunshine_duration_accum_86400"),
    "radiation": ("SOLR", "solar_radiation_joule_86400"),
}
TEMPERATURE = "ATRH"
SERVER_TEMPS = {"tmax": "temperature_max_86400", "tmin": "temperature_min_86400"}
COLUMNS = (
    *(col for _, col in TOTALS.values()),
    "temperature_avg_60",
    "temperature_max_600",
    "temperature_min_600",
    *SERVER_TEMPS.values(),
)
KEYS = ("rain", "evaporation", "sunshine", "radiation", "tmax", "tmin")

Row = dict[str, Any]  # "time" plus COLUMNS
Span = tuple[datetime, datetime]


def _bad(spans: Sequence[Span], minute: datetime) -> bool:
    return bool(spans) and any(s <= minute < e for s, e in spans)


def stretches(rows: Sequence[Row]) -> list[list[Row]]:
    """The day's rows cut where more than 5 minutes pass between two of them (a stop)."""
    out: list[list[Row]] = []
    for r in rows:
        if out and r["time"] - out[-1][-1]["time"] <= STOP:
            out[-1].append(r)
        else:
            out.append([r])
    return out


def stops(parts: Sequence[Sequence[Row]]) -> list[dict[str, Any]]:
    """The stops between stretches: the first minute without a row, the next row, and the minutes between."""
    out = []
    for a, b in pairwise(parts):
        last, nxt = a[-1]["time"], b[0]["time"]
        out.append(
            {
                "from": (last + MINUTE).strftime("%H:%M"),
                "to": nxt.strftime("%H:%M"),
                "minutes": int((nxt - last) / MINUTE) - 1,
            }
        )
    return out


def day_values(day: date, rows: Sequence[Row], bad: dict[str, list[Span]]) -> dict[str, Any]:
    """One day's values from its rows (D 00:01 .. D+1 00:00, in time order). ``bad``: per component type, the
    merged spans of minutes confirmed as bad."""
    start = day_start(day)
    parts = stretches(rows)
    values: dict[str, float | None] = {}
    not_available: dict[str, dict[str, int]] = {}
    for key, (comp, col) in TOTALS.items():
        spans = bad.get(comp, [])
        hit = sum(1 for r in rows if _bad(spans, r["time"]))
        if hit:
            values[key] = None
            not_available[key] = {"minutes": hit}
            continue
        lasts = [next((r[col] for r in reversed(p) if r[col] is not None), None) for p in parts]
        found = [v for v in lasts if v is not None]
        values[key] = round(sum(found), 2) if found else None
    spans = bad.get(TEMPERATURE, [])
    highs: list[float] = []
    lows: list[float] = []
    left_out = 0
    for r in rows:
        t = r["time"]
        if _bad(spans, t):
            left_out += 1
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
    close = rows[-1] if rows else {}
    server = {key: close.get(col) for key, (_, col) in TOTALS.items()}
    server.update({key: close.get(col) for key, col in SERVER_TEMPS.items()})
    return {
        "day": day.isoformat(),
        "values": {k: values[k] for k in KEYS},
        "server": {k: server[k] for k in KEYS},
        "stops": stops(parts),
        "closed": bool(rows) and rows[-1]["time"] == start + DAY,
        "left_out": left_out,
        "not_available": not_available,
    }


async def daily_values(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, now: datetime
) -> dict[str, Any]:
    """The days of [start, end) inside coverage and up to now, newest first (GET /systems/{code}/daily)."""
    grace = await engine.grace_minutes(conn)
    fnow = await contact.figures_now(conn, system, now, grace)
    eval_end = engine.evaluation_end(fnow, grace)
    cover = floor_minute(system.coverage_start)
    first = max(start, cover).date()
    last = (min(end, floor_minute(now)) - MINUTE).date()
    out: list[dict[str, Any]] = []
    if last >= first:
        site = system.sites[0]
        a, b = day_start(first), day_start(last) + DAY
        cols = ", ".join(COLUMNS)
        rows = [
            dict(r)
            for r in (
                await conn.execute(
                    text(
                        f"SELECT time, {cols} FROM {engine.MINUTE_TABLE[system.type_code]} "
                        "WHERE site_id = :s AND time > :a AND time <= :b ORDER BY time"
                    ),
                    {"s": site.id, "a": a, "b": b},
                )
            ).mappings()
        ]
        counted = {
            d.date(): int(n)
            for d, n in await conn.execute(
                text(
                    f"SELECT date_trunc('day', time), count(*) FROM {engine.MINUTE_TABLE[system.type_code]} "
                    "WHERE site_id = :s AND time >= :a AND time < :b AND time < :e GROUP BY 1"
                ),
                {"s": site.id, "a": a, "b": b, "e": eval_end},
            )
        }
        comps = {c.type_code: c for c in site.sensor_components}
        wanted = {TEMPERATURE, *(comp for comp, _ in TOTALS.values())}
        invalid = await engine.invalid_intervals(
            conn, (comps[t].id for t in wanted if t in comps), a, b + MINUTE
        )
        bad = {t: engine.invalid_spans(invalid.get(comps[t].id, ())) for t in wanted if t in comps}
        by_day: dict[date, list[Row]] = {}
        for r in rows:
            by_day.setdefault((r["time"] - MINUTE).date(), []).append(r)
        d = last
        while d >= first:
            ds = day_start(d)
            due = max(0, min(1440, int((min(eval_end, ds + DAY) - max(ds, cover)) / MINUTE)))
            entry = day_values(d, by_day.get(d, []), bad)
            entry["minutes"] = min(counted.get(d, 0), due)
            entry["expected"] = due
            out.append(entry)
            d -= DAY
    return {"system": system.code, "from": start, "to": end, "days": out}
