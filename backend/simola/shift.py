"""The figures of a shift, for another application (FR-INT-004, D:SHIFT).

Everything is what the dashboard shows for the same period: the counts of ``engine.period_counts``, the causes of the
outage breakdown (``outages.explained_outages``) and the AFTN statuses. The gaps are only looked up for what lost a
minute, so the usual answer, with nothing lost, stays cheap.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import aftn, contact, events
from simola.kpi import engine, outages
from simola.registry import Component, System

MAX_SPAN = timedelta(hours=48)
MAX_GAPS = 10


def gaps_view(lost: Iterable[outages.Outage]) -> list[dict[str, Any]]:
    """One component's or CDP's lost intervals, longest first, at most ``MAX_GAPS``. Touching ones with the same cause
    and reason are one gap (two flags in a row, for example): the application judges a gap by its length."""
    joined: list[dict[str, Any]] = []
    for o in sorted(lost, key=lambda o: o.start):
        if o.cause == "link_down":  # the data arrived later: no minute lost
            continue
        last = joined[-1] if joined else None
        if last and (last["to"], last["cause"], last["reason"]) == (o.start, o.cause, o.reason):
            last["to"] = o.end
            last["minutes"] += o.minutes
        else:
            joined.append(
                {"from": o.start, "to": o.end, "minutes": o.minutes, "cause": o.cause, "reason": o.reason}
            )
    return sorted(joined, key=lambda g: (-g["minutes"], g["from"]))[:MAX_GAPS]


async def suspects(
    conn: AsyncConnection, comps: Iterable[Component], start: datetime, end: datetime
) -> dict[int, int]:
    """Component id -> its suspects waiting for review that touch [start, end)."""
    rows = await conn.execute(
        text("""
        SELECT component_id, count(*) FROM dq_detection
        WHERE status = 'suspect' AND component_id = ANY(:ids) AND start_at < :b AND end_at > :a
        GROUP BY component_id
    """),
        {"ids": [c.id for c in comps], "a": start, "b": end},
    )
    return {r[0]: int(r[1]) for r in rows}


async def figures_between(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, now: datetime
) -> dict[str, Any]:
    """A system's figures over [start, end), as far as they are counted."""
    grace = await engine.grace_minutes(conn)
    figures_now = await contact.figures_now(conn, system, now, grace)
    counts, a, b = await engine.period_counts(conn, system, start, end, figures_now)

    comps = [(site, c) for site in system.sites for c in site.components]
    short = tuple(c for _, c in comps if _lost(counts, "component", c.id))
    short_cdps = [c for c in system.cdps if _lost(counts, "cdp_flow", c.id)]
    contact_gaps: list[outages.Span] = []
    if system.fetched and (short or short_cdps):
        contact_gaps = await contact.gaps(conn, system, a, b, now)
    by_comp: dict[tuple[str | None, str | None], list[outages.Outage]] = {}
    if short:
        scope = outages.Scope("components", components=short)
        for o in await outages.explained_outages(conn, system, scope, a, b, contact_gaps):
            by_comp.setdefault((o.site, o.component), []).append(o)
    by_cdp = {
        c.id: await outages.explained_outages(
            conn, system, outages.Scope("cdp", cdp_id=c.id), a, b, contact_gaps
        )
        for c in short_cdps
    }
    waiting = await suspects(conn, (c for _, c in comps), start, end)

    components: list[dict[str, Any]] = []
    for site, comp in comps:
        valid, expected = counts.get(("component", comp.id))
        since, until = engine.component_window(comp, start, end)
        components.append(
            {
                "site": site.slug,
                "type": comp.type_code,
                "in_service": since < until,
                "expected": expected,
                "valid": valid,
                "gaps": gaps_view(by_comp.get((site.slug, comp.type_code), [])),
                "suspects": waiting.get(comp.id, 0),
            }
        )
    cdps: list[dict[str, Any]] = []
    for cdp in system.cdps:
        valid, expected = counts.get(("cdp_flow", cdp.id))
        cdps.append(
            {
                "code": cdp.code,
                "expected": expected,
                "valid": valid,
                "gaps": gaps_view(by_cdp.get(cdp.id, [])),
            }
        )
    return {
        "code": system.code,
        "name": system.name_en,
        "counted_to": b if b > a else None,
        "waiting_minutes": await contact.waiting_minutes(conn, system, start, end, now, grace),
        "has_alarms": system.logs,
        "components": components,
        "cdps": cdps,
        "alarms": await events.component_alarms(conn, system, start, end, now),
        "aftn": await aftn.period_counts(conn, system, start, end, now) if system.aftn else None,
    }


def _lost(counts: engine.Counts, scope: str, scope_id: int) -> bool:
    valid, expected = counts.get((scope, scope_id))
    return valid < expected
