"""The station's networks over a period, for another application (FR-INT-005, D:NETAPP).

Everything is judged as SIMOLA's own screens do: an interruption is a problem after as many minutes as in the Problems
panel, and AFTN stops at two reports in a row not sent, as on the page *Jaringan*. Both are judged whole, also the part
before or after the period, so a shift's edge never hides one. Addresses and their fingerprints are never in the answer.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import text as sql
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import aftn, network
from simola.core.timeutil import DAY, MINUTE, minutes_between
from simola.registry import System

MAX_OUTAGES = 200
AROUND = DAY  # how far before and after the period the rest of an interruption is looked for

NEWEST = sql("""
    SELECT max(time) AS newest, bool_or(line = 'intranet') AS intranet FROM (
        SELECT l.line, (SELECT max(m.time) FROM network_minute m WHERE m.line = l.line) AS time
        FROM unnest(CAST(:lines AS text[])) AS l(line)
    ) n WHERE time IS NOT NULL
""")
TOTALS = sql("""
    SELECT line, count(*) AS measured, count(*) FILTER (WHERE up) AS up
    FROM network_minute WHERE time >= :a AND time < :b GROUP BY line
""")
# ``whole``: the minutes down between two minutes up, as Problems counts them. A minute that wasn't checked cuts the
# interruption in two entries, as on the page, but doesn't end it.
OUTAGES = sql(f"""
    WITH m AS (
        SELECT line, time, up, cause, count(*) FILTER (WHERE up) OVER (PARTITION BY line ORDER BY time) AS n
        FROM network_minute WHERE time >= :before AND time < :after
    ), d AS (
        SELECT line, time, cause, n, count(*) OVER (PARTITION BY line, n) AS whole,
               time - row_number() OVER (PARTITION BY line ORDER BY time) * {network.STEP_SQL} AS run
        FROM m WHERE NOT up
    )
    SELECT line, min(time) AS first, max(time) AS last, count(*) AS minutes,
           mode() WITHIN GROUP (ORDER BY cause) AS cause, max(whole) AS whole
    FROM d WHERE time >= :a AND time < :b GROUP BY line, n, run
""")
SPEEDS = sql("""
    SELECT line, count(*) AS tests, count(failed) AS failed,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY down_mbps) AS down,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY up_mbps) AS up
    FROM network_speed WHERE time >= :a AND time < :b GROUP BY line
""")


def outages_view(line: str, found: Iterable[Any], until: datetime) -> list[dict[str, Any]]:
    """A line's interruptions: problems first, then the longest, at most ``MAX_OUTAGES``. None lasts beyond ``until``."""
    step = network.STEP[line]
    out = [
        {
            "from": o.first,
            "to": min(o.last + step, until),
            "minutes": minutes_between(o.first, min(o.last + step, until)),
            "cause": o.cause,
            "problem": o.whole >= network.PROBLEM_AFTER[line],
        }
        for o in found
    ]
    return sorted(out, key=lambda o: (not o["problem"], -o["minutes"], o["from"]))[:MAX_OUTAGES]


def minutes_of(
    line: str, total: Any, outages: Iterable[Any], start: datetime, until: datetime
) -> tuple[int, int]:
    """The minutes measured and the minutes up in [start, until). A check of the intranet stands for the five minutes
    until the next one, but never for more than the period has."""
    step = network.STEP[line]
    measured = min(total.measured * (step // MINUTE), minutes_between(start, until))
    down = sum(minutes_between(o.first, min(o.last + step, until)) for o in outages)
    return measured, max(0, min(total.up * (step // MINUTE), measured - down))


def stops_in(
    states: Sequence[tuple[datetime, aftn.State]], start: datetime, end: datetime
) -> list[dict[str, Any]]:
    """The runs of ``network.not_sent_runs`` that have a report issued in [start, end), whole."""
    missed = [at for at, state in states if state == "not_sent" and start <= at < end]
    return [
        r
        for r in network.not_sent_runs(states)
        if any(r["from"] <= at and (r["to"] is None or at <= r["to"]) for at in missed)
    ]


async def _detours(conn: AsyncConnection, start: datetime, end: datetime) -> dict[str, int] | None:
    """The minutes each internet line left over another line than usual, or from an address not seen before (FR-NET-003).
    None when that can't be told: no address is known, or both lines mostly leave from the same one."""
    seen = await conn.execute(network.SEEN, {"a": end - network.EXIT_DAYS * DAY, "b": end})
    exits = network.usual_exits((r.line, r.exit_id, r.n) for r in seen)
    if exits.lan is None or exits.shared:
        return None
    out = dict.fromkeys(network.INTERNET, 0)
    for r in await conn.execute(
        network.ROUTES, {"a": start, "b": end, "lan": exits.lan, "wlan": list(exits.wlan)}
    ):
        if r.kind != "usual":
            out[r.line] += r.minutes
    return out


async def _aftn(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, now: datetime
) -> dict[str, Any]:
    around = aftn.STOPPED_LOOKBACK
    states = await aftn.states_between(conn, system, start - around, end + around, now)
    return {
        "system": system.code,
        **aftn.issued_counts(state for at, state in states if start <= at < end),
        "stops": stops_in(states, start, end),
    }


async def figures_between(
    conn: AsyncConnection, systems: Sequence[System], start: datetime, end: datetime, now: datetime
) -> dict[str, Any]:
    """The lines and AFTN over [start, end), as far as they are checked. The intranet is left out until one of its
    servers is checked (OPEN-19)."""
    at = {"a": start, "b": end}
    known = (await conn.execute(NEWEST, {"lines": list(network.LINES)})).one()
    counted = min(known.newest + MINUTE, end) if known.newest is not None else None
    until = counted if counted is not None and counted > start else end
    totals = {r.line: r for r in await conn.execute(TOTALS, at)}
    outages: dict[str, list[Any]] = {}
    for o in await conn.execute(OUTAGES, {**at, "before": start - AROUND, "after": end + AROUND}):
        outages.setdefault(o.line, []).append(o)
    speeds = {r.line: r for r in await conn.execute(SPEEDS, at)}
    detours = await _detours(conn, start, end)

    def line_view(line: str) -> dict[str, Any]:
        total, speed = totals.get(line), speeds.get(line)
        internet = line in network.INTERNET
        out = outages.get(line, [])
        measured, up = minutes_of(line, total, out, start, until) if total else (0, 0)
        return {
            "line": line,
            "measured": measured,
            "up": up,
            "outages": outages_view(line, out, until),
            "detour_minutes": detours[line] if internet and detours is not None else None,
            "speed": {
                "tests": speed.tests if speed else 0,
                "failed": speed.failed if speed else 0,
                "down_mbps": network.mbps(speed.down) if speed else None,
                "up_mbps": network.mbps(speed.up) if speed else None,
            }
            if internet
            else None,
        }

    reporting = next((s for s in systems if s.aftn), None)
    return {
        "from": start,
        "to": end,
        "counted_to": until if counted is not None and counted > start else None,
        "lines": [line_view(x) for x in network.LINES if x in network.INTERNET or known.intranet],
        "aftn": await _aftn(conn, reporting, start, end, now) if reporting else None,
    }
