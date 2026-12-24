"""Each component's lost minutes per day and its AWOS alarms, for another application (FR-INT-003, D:EVT).

**Lost minutes** are the ones SIMOLA's availability misses (expected minus valid): no data, or data an Admin confirmed as
bad. A day's lost minutes are split in two, so a power cut doesn't look like a fault of every sensor:

- ``lost_shared``: for a sensor, the minutes its site's DCP (AWS Digi: the logger) lost too. A DCP is invalid only when
  no sensor of the site has a value, so every minute it loses is one each of its sensors loses as well: the smaller of the
  two counts is exactly the minutes they share. For a DCP or logger, the minutes the whole system had no data.
- ``lost_own``: the rest.

Only on the day a sensor enters or leaves service may minutes outside its service count as shared.

**Alarms**: every raise of an alarm an Admin (or the seed) placed on a component. The AWOS often logs no end, so an alarm
without one is not called active: it is ``active`` only while its latest change is at most ``alarms.OPEN_HOURS`` old, as on
the alarm page, and ``no_end_logged`` after that or when it was raised again first.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import contact
from simola.alarms import OPEN_HOURS
from simola.core.timeutil import DAY, day_start
from simola.kpi import engine
from simola.registry import System

MAX_DAYS = 31

AlarmStatus = Literal["ended", "active", "no_end_logged"]

# An alarm's text can name the equipment behind a connection. Those alarms aren't on a component today; should one be,
# its text stays here (IPv4, or four or more groups of an IPv6 or MAC address).
_ADDRESS = re.compile(
    r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])|(?:[0-9A-Fa-f]{1,4}[:-]){3,}[0-9A-Fa-f]{1,4}"
)


def lost_days(system: System, per_day: Mapping[date, engine.Counts]) -> list[dict[str, Any]]:
    """One entry per component and day that lost a minute, by day, then in the registry's order."""
    out: list[dict[str, Any]] = []
    for day in sorted(per_day):
        counts = per_day[day]
        valid, expected = counts.get(("sla", system.id))
        system_lost = expected - valid
        for site in system.sites:
            dcp_lost = 0
            if site.dcp is not None:
                valid, expected = counts.get(("component", site.dcp.id))
                dcp_lost = expected - valid
            for comp in site.components:
                valid, expected = counts.get(("component", comp.id))
                lost = expected - valid
                if lost <= 0:
                    continue
                shared = min(lost, system_lost if comp.is_dcp else dcp_lost)
                out.append(
                    {
                        "site": site.slug,
                        "type": comp.type_code,
                        "day": day,
                        "expected": expected,
                        "lost_shared": shared,
                        "lost_own": lost - shared,
                    }
                )
    return out


def alarm_status(
    next_time: datetime | None, next_active: bool | None, latest: datetime, now: datetime
) -> tuple[AlarmStatus, datetime | None]:
    """How a raise ended. ``next``: the alarm's first later change that ends it or raises it again; ``latest``: the time of
    its last change of all."""
    if next_time is not None:
        return ("no_end_logged", None) if next_active else ("ended", next_time)
    return ("active" if latest >= now - timedelta(hours=OPEN_HOURS) else "no_end_logged"), None


def shown_text(message: str) -> str | None:
    """The alarm's text, or None when it is empty or holds a network address."""
    return None if not message or _ADDRESS.search(message) else message


async def component_alarms(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, now: datetime
) -> list[dict[str, Any]]:
    """Every raise in [start, end) of an alarm on a component, oldest first."""
    if not system.logs:
        return []
    slugs = {s.id: s.slug for s in system.sites}
    rows = await conn.execute(
        text("""
        SELECT e.time, e.name, e.type, e.message, n.site_id, n.component_type,
               nx.time AS next_time, nx.active AS next_active, l.latest
        FROM alarm_event e
        JOIN alarm_name n ON n.system_id = e.system_id AND n.name = e.name AND n.place_kind = 'component'
        LEFT JOIN LATERAL (SELECT x.time, x.active FROM alarm_event x
                            WHERE x.system_id = e.system_id AND x.name = e.name
                              AND (x.time, x.id) > (e.time, e.id) AND (x.raised OR NOT x.active)
                            ORDER BY x.time, x.id LIMIT 1) nx ON true
        CROSS JOIN LATERAL (SELECT max(x.time) AS latest FROM alarm_event x
                             WHERE x.system_id = e.system_id AND x.name = e.name) l
        WHERE e.system_id = :s AND e.raised AND e.time >= :start AND e.time < :end
        ORDER BY e.time, e.id
    """),
        {"s": system.id, "start": start, "end": end},
    )
    out: list[dict[str, Any]] = []
    for r in rows.mappings():
        status, ended = alarm_status(r["next_time"], r["next_active"], r["latest"], now)
        out.append(
            {
                "site": slugs[r["site_id"]],
                "type": r["component_type"],
                "name": r["name"],
                "text": shown_text(r["message"]),
                "level": r["type"],
                "raised": r["time"],
                "status": status,
                "ended": ended,
            }
        )
    return out


async def events_between(
    conn: AsyncConnection, system: System, first: date, last: date, now: datetime
) -> dict[str, Any]:
    """A system's lost minutes and component alarms on the UTC days ``first`` to ``last``, both included."""
    start, end = day_start(first), day_start(last) + DAY
    figures_now = await contact.figures_now(conn, system, now, await engine.grace_minutes(conn))
    per_day, a, b = await engine.daily_counts(conn, system, start, end, figures_now)
    return {
        "code": system.code,
        "name": system.name_en,
        "history_from": system.coverage_start.date(),
        "counted_to": b if b > a else None,
        "has_alarms": system.logs,
        "days": lost_days(system, per_day),
        "alarms": await component_alarms(conn, system, start, end, now),
    }
