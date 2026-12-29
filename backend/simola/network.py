"""The station's networks: internet over the LAN and the WLAN, the BMKG intranet, and AFTN (FR-NET-004).

The lines are read from what ``netcheck`` measured (``ingestion/net_files.py``), AFTN from the AWOS's own files with the
rules of FR-RPT-005. A minute without a row was not measured: it is left out of the share of time up and is never an
interruption. These figures are no part of SLA or OLA [D:NET].

A public address is known only as a fingerprint (FR-NET-003). The LAN's usual one is the one seen most in the last 30
days. The WLAN's changes by itself, as an ordinary connection's does, so for it only "it leaves through the LAN's line"
is told.

The intranet is checked every five minutes (N12). A check stands for the time until the next one is due, so its figures
are in minutes like the others'.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal

from sqlalchemy import text as sql
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import aftn, alarms
from simola.core.timeutil import DAY, MINUTE, day_start, floor_minute, minutes_between
from simola.registry import System

LINES = ("lan", "wlan", "intranet")
INTERNET = ("lan", "wlan")
# How often a line is checked: ``netcheck.INTRANET_EVERY`` for the intranet. STEP_SQL says the same for ``line``.
STEP = {"lan": MINUTE, "wlan": MINUTE, "intranet": 5 * MINUTE}
STEP_SQL = "CASE WHEN line = 'intranet' THEN INTERVAL '5 minutes' ELSE INTERVAL '1 minute' END"
FRESH = timedelta(minutes=3)  # a newest check older than this: not measured now
USUAL_DAYS = 7
USUAL_MIN = timedelta(hours=6)  # a range from less says nothing
EXIT_DAYS = 30
LOOK_BACK = timedelta(days=366)  # how far back the start of the present state is looked for
MAX_EVENTS = 100
# N7: this many checks in a row down before it is a problem. For the intranet two, five minutes apart (N12)
PROBLEM_AFTER = {"lan": 3, "intranet": 2, "wlan": 5}
SEVERITY = {"lan": "critical", "intranet": "critical", "wlan": "major"}
AFTN_ALARM = "AFTNSocketFailedPortConnectionWarning"
AFTN_SILENT = timedelta(
    hours=2
)  # reports go out every half hour: after this without any there is nothing to go by

Period = Literal["24h", "7d", "30d"]


@dataclass(frozen=True)
class Shape:
    """How a period is cut up for the page."""

    length: timedelta
    delay: timedelta  # one point of the response time
    speed: timedelta  # one bar of the speed tests
    aftn: timedelta  # one box of reports


SHAPES: dict[Period, Shape] = {
    "24h": Shape(DAY, timedelta(minutes=15), timedelta(minutes=30), timedelta(minutes=30)),
    "7d": Shape(7 * DAY, timedelta(hours=2), timedelta(hours=4), timedelta(hours=4)),
    "30d": Shape(30 * DAY, timedelta(hours=8), DAY, DAY),
}


def span(period: Period, now: datetime, newest: datetime | None) -> tuple[datetime, datetime]:
    """The period's first minute and the minute it ends at. It ends with the newest check while checks come in, so the
    minute being checked right now isn't shown as missing. 30 days are whole UTC days, today included."""
    end = floor_minute(now)
    if newest is not None and end - FRESH <= newest < end:
        end = newest + MINUTE
    if period == "30d":
        return day_start((end - MINUTE).date()) - 29 * DAY, end
    return end - SHAPES[period].length, end


# ------------------------------------------------------------------------------------------ the present state
NOW = sql("""
    SELECT l.line, x.time, x.up, x.cause, x.delay_ms, x.names_ok, x.exit_id, turn.time IS NOT NULL AS turned,
           (SELECT min(m.time) FROM network_minute m
            WHERE m.line = l.line AND m.time > coalesce(turn.time, CAST(:back AS timestamptz))) AS since
    FROM unnest(CAST(:lines AS text[])) AS l(line)
    JOIN LATERAL (SELECT * FROM network_minute m WHERE m.line = l.line ORDER BY m.time DESC LIMIT 1) x ON true
    LEFT JOIN LATERAL (
        SELECT m.time FROM network_minute m
        WHERE m.line = l.line AND m.up <> x.up AND m.time < x.time AND m.time > CAST(:back AS timestamptz)
        ORDER BY m.time DESC LIMIT 1
    ) turn ON true
""")


async def _present(conn: AsyncConnection, now: datetime) -> dict[str, Any]:
    rows = await conn.execute(NOW, {"lines": list(LINES), "back": now - LOOK_BACK})
    return {r.line: r for r in rows}


def _state(row: Any, now: datetime) -> str:
    if row is None:
        return "none"
    if now - row.time > FRESH + STEP[row.line]:
        return "unknown"
    return "up" if row.up else "down"


# ------------------------------------------------------------------------------------------ the period
TOTALS = sql("""
    SELECT line, CAST(floor(extract(epoch FROM time - CAST(:a AS timestamptz)) / 86400) AS integer) AS day,
           count(*) AS measured, count(*) FILTER (WHERE up) AS up, min(time) AS first, max(time) AS last
    FROM network_minute WHERE time >= :a AND time < :b GROUP BY 1, 2 ORDER BY 1, 2
""")
OUTAGES = sql(f"""
    SELECT line, min(time) AS first, max(time) AS last, count(*) AS minutes,
           mode() WITHIN GROUP (ORDER BY cause) AS cause
    FROM (
        SELECT line, time, cause,
               time - row_number() OVER (PARTITION BY line ORDER BY time) * {STEP_SQL} AS run
        FROM network_minute WHERE time >= :a AND time < :b AND NOT up
    ) d GROUP BY line, run ORDER BY first
""")
# Time without a check between two that have one: per line, and for all lines together (line NULL).
GAPS = sql(f"""
    WITH m AS (SELECT line, time FROM network_minute WHERE time >= :a AND time < :b)
    SELECT line, before, time FROM (
        SELECT line, time, lag(time) OVER (PARTITION BY line ORDER BY time) AS before FROM m
        UNION ALL
        SELECT NULL, time, lag(time) OVER (ORDER BY time) FROM (SELECT DISTINCT time FROM m) t
    ) g WHERE time - before > {STEP_SQL} ORDER BY time
""")
DELAYS = sql("""
    SELECT line,
           CAST(floor(extract(epoch FROM time - CAST(:a AS timestamptz)) / CAST(:w AS float8)) AS integer) AS slot,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY delay_ms) AS ms
    FROM network_minute WHERE time >= :a AND time < :b AND delay_ms IS NOT NULL GROUP BY 1, 2
""")
USUAL = sql("""
    SELECT line, count(*) AS n, percentile_cont(ARRAY[0.1, 0.9]) WITHIN GROUP (ORDER BY delay_ms) AS ms
    FROM network_minute WHERE time >= :a AND time < :b AND delay_ms IS NOT NULL GROUP BY line
""")
SPEEDS = sql("""
    SELECT line,
           CAST(floor(extract(epoch FROM time - CAST(:a AS timestamptz)) / CAST(:w AS float8)) AS integer) AS slot,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY down_mbps) AS down,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY up_mbps) AS up,
           count(*) AS tests, count(failed) AS failed
    FROM network_speed WHERE time >= :a AND time < :b GROUP BY GROUPING SETS ((1, 2), (1))
""")
LAST_SPEED = sql("""
    SELECT DISTINCT ON (line) line, time, down_mbps, up_mbps, failed
    FROM network_speed WHERE time >= :a AND time < :b ORDER BY line, time DESC
""")


def _iso_run(kind: str, start: datetime, end: datetime, cause: str | None = None) -> dict[str, Any]:
    return {"kind": kind, "from": start, "to": end, "cause": cause}


def runs(
    start: datetime,
    end: datetime,
    first: datetime,
    last: datetime,
    gaps: Iterable[Any],
    outages: Iterable[Any],
    step: timedelta = MINUTE,
) -> list[dict[str, Any]]:
    """What isn't "up" in a line's strip of minutes: its interruptions and the time that wasn't measured. A check stands
    for ``step`` from its own minute on, but never beyond the period."""
    out = [_iso_run("down", o.first, min(o.last + step, end), o.cause) for o in outages]
    out += [_iso_run("off", g.before + step, g.time) for g in gaps]
    if first - start >= step:
        out.append(_iso_run("off", start, first))
    if last + step < end:
        out.append(_iso_run("off", last + step, end))
    return sorted(out, key=lambda r: r["from"])


def _ms(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def mbps(value: float | None) -> float | None:
    return None if value is None else round(value, 2)


# ------------------------------------------------------------------------------------------ the line a line uses
SEEN = sql("""
    SELECT line, exit_id, count(*) AS n FROM network_minute
    WHERE time >= :a AND time < :b AND exit_id IS NOT NULL AND line IN ('lan', 'wlan') GROUP BY 1, 2
""")
# The stretches a line left through its usual address, the other line, or an address not seen before.
ROUTES = sql("""
    SELECT line, kind, min(time) AS first, max(time) AS last, count(*) AS minutes FROM (
        SELECT line, time, kind, row_number() OVER (PARTITION BY line ORDER BY time)
                                 - row_number() OVER (PARTITION BY line, kind ORDER BY time) AS run
        FROM (
            SELECT line, time, CASE
                WHEN line = 'lan' AND exit_id = :lan THEN 'usual'
                WHEN line = 'lan' AND exit_id = ANY(CAST(:wlan AS text[])) THEN 'other_line'
                WHEN line = 'lan' THEN 'other'
                WHEN exit_id = :lan THEN 'other_line'
                ELSE 'usual' END AS kind
            FROM network_minute
            WHERE time >= :a AND time < :b AND exit_id IS NOT NULL AND line IN ('lan', 'wlan')
        ) k
    ) g GROUP BY line, kind, run ORDER BY first
""")


@dataclass(frozen=True)
class Exits:
    lan: str | None  # the LAN's usual address
    wlan: tuple[str, ...]  # addresses the WLAN left from, other than that one
    shared: bool  # both lines mostly leave from the same address: which one is the other's can't be told


def usual_exits(seen: Iterable[tuple[str, str, int]]) -> Exits:
    by_line: dict[str, list[tuple[int, str]]] = {"lan": [], "wlan": []}
    for line, exit_id, n in seen:
        by_line[line].append((n, exit_id))
    top = {k: max(v)[1] if v else None for k, v in by_line.items()}
    return Exits(
        top["lan"],
        tuple(sorted(e for _, e in by_line["wlan"] if e != top["lan"])),
        top["lan"] is not None and top["lan"] == top["wlan"],
    )


# ------------------------------------------------------------------------------------------ AFTN
def _due(now: datetime, last: datetime) -> datetime:
    """About when the next message goes out: reports are issued around every full and half hour."""
    base = max(now, last + timedelta(minutes=15))
    half = base.replace(minute=30 if base.minute >= 30 else 0, second=0, microsecond=0)
    return half if half == base else half + timedelta(minutes=30)


def not_sent_runs(states: Sequence[tuple[datetime, aftn.State]]) -> list[dict[str, Any]]:
    """``aftn.STOPPED_AFTER`` reports in a row not sent, or more: from the first of them until the next report that was
    sent, or None when none was. Reports still waiting or not checked are left out."""
    out: list[dict[str, Any]] = []
    first: datetime | None = None
    n = 0
    for at, state in [*(s for s in states if s[1] not in ("waiting", "not_checked"))]:
        if state == "not_sent":
            first, n = first or at, n + 1
            continue
        if first is not None and n >= aftn.STOPPED_AFTER:
            out.append({"from": first, "to": at, "reports": n})
        first, n = None, 0
    if first is not None and n >= aftn.STOPPED_AFTER:
        out.append({"from": first, "to": None, "reports": n})
    return out


async def _aftn(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, width: timedelta, now: datetime
) -> dict[str, Any]:
    decided, w = await aftn.decided(conn, system, start, now)
    slots = [{"sent": 0, "not_sent": 0, "unknown": 0} for _ in range(-(-(end - start) // width))]
    states: list[tuple[datetime, aftn.State]] = []
    missed: list[dict[str, Any]] = []
    for r, s in decided:
        states.append((r.logged_at, s.state))
        i = min((r.logged_at - start) // width, len(slots) - 1)
        if s.state in slots[i]:
            slots[i][s.state] += 1
        if s.state == "not_sent":
            missed.append({"at": r.logged_at, "type": r.type})
    last = (
        await conn.execute(
            sql(
                "SELECT max(filed_at) FROM aftn_message WHERE system_id = :s AND cdp_id = :c AND filed_at <= :n"
            ),
            {"s": system.id, "c": w.sender.id, "n": now + aftn.BEFORE},
        )
    ).scalar_one()
    stopped = await aftn.stopped(conn, system, now, decided, w)
    if stopped is not None:
        state = "stopped"
    else:
        state = "unknown" if last is None or now - last > AFTN_SILENT else "sending"
    open_alarms = await alarms.current(conn, system, now)
    alarm = next(
        (a for a in (*open_alarms["active"], *open_alarms["not_cleared"]) if a["name"] == AFTN_ALARM), None
    )
    totals = {k: sum(s[k] for s in slots) for k in ("sent", "not_sent", "unknown")}
    return {
        "system": system.code,
        "sender": w.sender.code,
        "state": state,
        "since": stopped,
        "last": last,
        "next": _due(now, last) if state == "sending" and last is not None else None,
        **totals,
        "slot_minutes": int(width / MINUTE),
        "slots": slots,
        "missed": missed[-5:],
        "runs": not_sent_runs(states),
        "alarm_since": alarm["since"] if alarm else None,
    }


# ------------------------------------------------------------------------------------------ the page
def _by_line(rows: Iterable[Any]) -> dict[Any, list[Any]]:
    out: dict[Any, list[Any]] = {}
    for r in rows:
        out.setdefault(r.line, []).append(r)
    return out


async def view(
    conn: AsyncConnection, systems: Sequence[System], period: Period, now: datetime
) -> dict[str, Any]:
    """Everything the page *Jaringan* shows for a period."""
    shape = SHAPES[period]
    present = await _present(conn, now)
    newest = max((r.time for r in present.values()), default=None)
    start, end = span(period, now, newest)
    at = {"a": start, "b": end}
    totals = _by_line(await conn.execute(TOTALS, at))
    outages = _by_line(await conn.execute(OUTAGES, at))
    gaps = _by_line(await conn.execute(GAPS, at))
    delays = {
        (r.line, r.slot): r.ms for r in await conn.execute(DELAYS, {**at, "w": shape.delay.total_seconds()})
    }
    usual = {
        r.line: r.ms
        for r in await conn.execute(USUAL, {"a": end - USUAL_DAYS * DAY, "b": end})
        if r.n * STEP[r.line] >= USUAL_MIN
    }
    speeds = {
        (r.line, r.slot): r for r in await conn.execute(SPEEDS, {**at, "w": shape.speed.total_seconds()})
    }
    last_speed = {r.line: r for r in await conn.execute(LAST_SPEED, at)}
    seen = await conn.execute(SEEN, {"a": end - EXIT_DAYS * DAY, "b": end})
    exits = usual_exits((r.line, r.exit_id, r.n) for r in seen)
    routes = _by_line(await conn.execute(ROUTES, {**at, "lan": exits.lan, "wlan": list(exits.wlan)}))
    detours = {k: [r for r in v if r.kind != "usual"] for k, v in routes.items()}

    def exit_view(line: str) -> dict[str, Any] | None:
        if line not in INTERNET or exits.lan is None:
            return None
        latest = routes[line][-1] if line in routes else None
        away = latest is not None and latest.kind != "usual"
        return {
            "now": latest.kind if latest is not None else "usual",
            "since": latest.first if latest is not None and away else None,
            # how often it left another way in the period: through the other line, or an address not seen before
            "other_line": sum(1 for d in detours.get(line, []) if d.kind == "other_line"),
            "other": sum(1 for d in detours.get(line, []) if d.kind == "other"),
            "shared": exits.shared,
        }

    def speed_view(line: str) -> dict[str, Any] | None:
        if line not in INTERNET:
            return None
        whole, last = speeds.get((line, None)), last_speed.get(line)
        bars = []
        for i in range(-(-(end - start) // shape.speed)):
            r = speeds.get((line, i))
            bars.append(
                {"down": mbps(r.down), "up": mbps(r.up), "tests": r.tests, "failed": r.failed} if r else None
            )
        return {
            "slot_minutes": int(shape.speed / MINUTE),
            "slots": bars,
            "median": {"down": mbps(whole.down), "up": mbps(whole.up)} if whole else None,
            "last": {
                "time": last.time,
                "down": mbps(last.down_mbps),
                "up": mbps(last.up_mbps),
                "failed": last.failed,
            }
            if last
            else None,
        }

    def line_view(line: str) -> dict[str, Any]:
        row, mine, step = present.get(line), totals.get(line, []), STEP[line]
        each = step // MINUTE
        state = _state(row, now)
        out: dict[str, Any] = {
            "line": line,
            "state": state,
            # While it isn't measured: since the first minute without a check.
            "since": None if row is None else row.time + step if state == "unknown" else row.since,
            "since_exact": row is not None and (state == "unknown" or row.turned),
            "cause": row.cause if row is not None and state == "down" else None,
            "delay_ms": _ms(row.delay_ms) if row is not None and state == "up" else None,
            "usual_ms": [_ms(x) for x in usual[line]] if line in usual else None,
            "names_ok": row.names_ok if row is not None and state == "up" else None,
            "measured": sum(r.measured for r in mine) * each,
            "up": sum(r.up for r in mine) * each,
            "runs": runs(
                start, end, mine[0].first, mine[-1].last, gaps.get(line, []), outages.get(line, []), step
            )
            if mine
            else [_iso_run("off", start, end)],
            "delays": [_ms(delays.get((line, i))) for i in range(-(-(end - start) // shape.delay))],
            "exit": exit_view(line),
            "speed": speed_view(line),
        }
        if period == "30d":
            by_day = {r.day: r for r in mine}
            out["days"] = [
                {
                    "day": (start + i * DAY).date(),
                    "measured": by_day[i].measured * each if i in by_day else 0,
                    "up": by_day[i].up * each if i in by_day else 0,
                }
                for i in range(30)
            ]
        return out

    reporting = next((s for s in systems if s.aftn), None)
    aftn_view = await _aftn(conn, reporting, start, end, shape.aftn, now) if reporting else None
    fresh = (
        newest is not None and _state(present[max(present, key=lambda k: present[k].time)], now) != "unknown"
    )
    events = _events(outages, gaps.get(None, []), detours, aftn_view, end if fresh else None, newest, start)
    return {
        "as_of": now,
        "period": period,
        "from": start,
        "to": end,
        "measuring_since": await _first(conn),
        "lines": [line_view(line) for line in LINES],
        "aftn": aftn_view,
        "events": events[:MAX_EVENTS],
        "events_total": len(events),
    }


async def _first(conn: AsyncConnection) -> datetime | None:
    first: datetime | None = (await conn.execute(sql("SELECT min(time) FROM network_minute"))).scalar_one()
    return first


def _events(
    outages: dict[Any, list[Any]],
    gaps: Sequence[Any],
    detours: dict[Any, list[Any]],
    aftn_view: dict[str, Any] | None,
    running_end: datetime | None,
    newest: datetime | None,
    start: datetime,
) -> list[dict[str, Any]]:
    """What happened in the period, newest first: interruptions, minutes not measured, detours, and reports in a row
    that AFTN didn't get. ``to`` is None while it goes on."""

    def item(
        kind: str, line: str | None, first: datetime, to: datetime | None, minutes: int, **more: Any
    ) -> dict[str, Any]:
        return {"kind": kind, "line": line, "from": first, "to": to, "minutes": minutes, **more}

    def ends(last: datetime, step: timedelta = MINUTE) -> datetime | None:
        return None if running_end is not None and last + step >= running_end else last + step

    out = [
        item(
            "down", line, o.first, ends(o.last, STEP[line]), o.minutes * (STEP[line] // MINUTE), cause=o.cause
        )
        for line, found in outages.items()
        for o in found
    ]
    out += [
        item("off", None, g.before + MINUTE, g.time, minutes_between(g.before + MINUTE, g.time)) for g in gaps
    ]
    if newest is not None and running_end is None and newest >= start:
        out.append(item("off", None, newest + MINUTE, None, 0))
    out += [
        item("exit", line, d.first, ends(d.last), minutes_between(d.first, d.last + MINUTE), through=d.kind)
        for line, found in detours.items()
        for d in found
    ]
    if aftn_view is not None:
        out += [
            item(
                "aftn",
                None,
                r["from"],
                r["to"],
                minutes_between(r["from"], r["to"]) if r["to"] else 0,
                reports=r["reports"],
            )
            for r in aftn_view["runs"]
        ]
    return sorted(out, key=lambda e: (e["from"], e["line"] or ""), reverse=True)


# ------------------------------------------------------------------------------------------ Problems panel
RUNNING = sql("""
    SELECT count(*) FROM network_minute WHERE line = :l AND NOT up AND time >= :since
""")


async def problems(conn: AsyncConnection, now: datetime) -> list[dict[str, Any]]:
    """FR-DSH-010, for signed-in users: a line that was down in its last minutes [D:NET]. Nothing is raised while the
    checks themselves don't come in. An intranet that is out because the LAN is belongs to the LAN's item."""
    present = await _present(conn, now)
    out: list[dict[str, Any]] = []
    for line in LINES:
        row = present.get(line)
        if row is None or _state(row, now) != "down":
            continue
        if line == "intranet" and row.cause != "server" and any(p["params"]["line"] == "lan" for p in out):
            continue
        n = (await conn.execute(RUNNING, {"l": line, "since": row.since})).scalar_one()
        if n >= PROBLEM_AFTER[line]:
            out.append(
                {
                    "code": f"net_{line}_down",
                    "severity": SEVERITY[line],
                    "link": "/network",
                    "params": {"line": line, "since": row.since, "cause": row.cause},
                }
            )
    return sorted(out, key=lambda p: p["severity"] != "critical")
