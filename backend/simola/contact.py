"""Contact with a fetched CDP (WIDB, FR-ING-016/017): the periods without it, and what they mean for the figures.

SIMOLA fetches a remote CDP's files from its web page (WIDB: a remote island on Starlink, unstable electricity).
A period without contact runs from the last successful fetch to the next one (table cdp_contact_gap, NULL end
while it lasts). The AWOS keeps logging meanwhile, so nothing is lost: when contact returns, the missed files are
fetched.

- While a period is open, the minutes after the last fetch are *waiting for data*: every figure stops at the last
  fetch (FR-KPI-003, D:WIDB-P1). ``figures_now`` gives the "now" the figures use.
- A minute without a line gets its cause from the periods [D:WIDB-T7, T8]: inside one, a power cut or the CDP
  stopped (``power_down``); outside, the DCP or its connection to the CDP (``dcp_down``). Lines inside one: Starlink (``link_down``), no
  minute lost. Nothing is stored: a late file or a reprocess just changes the answer.
- The screens say "no connection" after 15 min; the Problems panel after 1 h (Major), 24 h (Critical) [D:WIDB-T9].
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.core.timeutil import floor_minute, merge_spans, minutes_between
from simola.registry import Cdp, System

SHOW_AFTER = timedelta(minutes=15)
MAJOR_AFTER = timedelta(hours=1)
CRITICAL_AFTER = timedelta(hours=24)
# AWS Digi (E24, D:DIGI-P7): the server answers but refuses SIMOLA's sign-in. Recorded as the failed fetch's error, so
# the period without contact says why.
SIGN_IN_REFUSED = "sign_in_refused"

Span = tuple[datetime, datetime]


def fetch_source(system: System, cdp: Cdp) -> str:
    """The ingest_status row of a fetched CDP's web page."""
    return f"{system.code}:{cdp.code}:fetch"


def known_until(last_fetch: datetime) -> datetime:
    """Minutes before this are in the files fetched at ``last_fetch``: the minute in progress, and the one just
    finished (its line can come a few seconds late), are not."""
    return floor_minute(last_fetch) - timedelta(minutes=1)


async def last_fetch(conn: AsyncConnection, system: System) -> datetime | None:
    """The oldest of the system's CDPs' last successful fetch (None until every CDP has been fetched once)."""
    rows = (
        await conn.execute(
            text(
                "SELECT source, last_success_at FROM ingest_status WHERE system_id = :s AND source = ANY(:src)"
            ),
            {"s": system.id, "src": [fetch_source(system, c) for c in system.cdps]},
        )
    ).all()
    found: dict[str, datetime | None] = {r[0]: r[1] for r in rows}
    times = [found.get(fetch_source(system, c)) for c in system.cdps]
    known = [t for t in times if t is not None]
    if not times or len(known) != len(times):
        return None
    return min(known)


async def figures_now(conn: AsyncConnection, system: System, now: datetime, grace: int) -> datetime:
    """The "now" the figures of a system use: for a fetched system, no later than its last fetch (plus the grace,
    which the engine takes off again), so minutes not fetched yet are never counted as missing."""
    if not system.fetched:
        return now
    last = await last_fetch(conn, system)
    horizon = known_until(last) if last is not None else floor_minute(system.coverage_start)
    return min(now, horizon + timedelta(minutes=grace))


async def open_gaps(conn: AsyncConnection, system: System) -> dict[int, datetime]:
    """CDP id -> start of its open period without contact."""
    rows = (
        await conn.execute(
            text(
                "SELECT cdp_id, started_at FROM cdp_contact_gap WHERE cdp_id = ANY(:c) AND ended_at IS NULL"
            ),
            {"c": [c.id for c in system.cdps]},
        )
    ).all()
    return {r[0]: r[1] for r in rows}


async def gaps(conn: AsyncConnection, system: System, a: datetime, b: datetime, now: datetime) -> list[Span]:
    """The periods without contact overlapping [a, b), merged over the system's CDPs, minute-aligned."""
    rows = (
        await conn.execute(
            text("""
        SELECT started_at, coalesce(ended_at, :now) FROM cdp_contact_gap
        WHERE cdp_id = ANY(:c) AND started_at < :b AND coalesce(ended_at, :now) > :a
    """),
            {"c": [c.id for c in system.cdps], "a": a, "b": b, "now": now},
        )
    ).all()
    spans = [(max(a, floor_minute(s)), min(b, floor_minute(e))) for s, e in rows]
    return merge_spans(s for s in spans if s[0] < s[1])


async def waiting_minutes(
    conn: AsyncConnection, system: System, a: datetime, b: datetime, now: datetime, grace: int
) -> int:
    """Minutes of [a, b) after the last fetch while there is no contact: counted neither up nor down yet."""
    if not system.fetched or not await open_gaps(conn, system):
        return 0
    last = await last_fetch(conn, system)
    lo = max(a, floor_minute(system.coverage_start), known_until(last) if last else a)
    hi = min(b, floor_minute(now) - timedelta(minutes=grace))
    return minutes_between(lo, hi) if hi > lo else 0


async def state(conn: AsyncConnection, system: System, now: datetime) -> dict[str, dict[str, Any]]:
    """Per CDP code: "lost" once a period without contact is 15 min old (since its start), else "ok"."""
    if not system.fetched:
        return {}
    opened = await open_gaps(conn, system)
    rows = (
        await conn.execute(
            text(
                "SELECT source, last_success_at, last_error FROM ingest_status "
                "WHERE system_id = :s AND source = ANY(:src)"
            ),
            {"s": system.id, "src": [fetch_source(system, c) for c in system.cdps]},
        )
    ).all()
    last = {r[0]: r[1] for r in rows}
    error = {r[0]: r[2] or "" for r in rows}
    out: dict[str, dict[str, Any]] = {}
    for c in system.cdps:
        since = opened.get(c.id)
        lost = since is not None and now - since >= SHOW_AFTER
        refused = lost and error.get(fetch_source(system, c), "").startswith(SIGN_IN_REFUSED)
        out[c.code] = {
            "state": "lost" if lost else "ok",
            "since": since if lost else None,
            "last_fetch": last.get(fetch_source(system, c)),
            "reason": SIGN_IN_REFUSED if refused else None,
        }
    return out


def problem_severity(since: datetime, now: datetime) -> str | None:
    """No Problems item for the first hour; Major after it, Critical after 24 h [D:WIDB-T9]."""
    age = now - since
    if age >= CRITICAL_AFTER:
        return "critical"
    if age >= MAJOR_AFTER:
        return "major"
    return None


async def record_fetch(
    conn: AsyncConnection, system: System, cdp: Cdp, ok: bool, now: datetime, error: str | None = None
) -> datetime | None:
    """Store a fetch attempt. A failure opens a period without contact (from the last successful fetch) unless one
    is open; a success ends it. Returns the start of the period a success just ended, so its files can be fetched."""
    await conn.execute(
        text("""
        INSERT INTO ingest_status (source, system_id, cdp_id, available, last_attempt_at, last_success_at,
                                   last_record_time, last_error, updated_at)
        VALUES (:src, :s, :c, :ok, :now, CASE WHEN :ok THEN CAST(:now AS timestamptz) END,
                CASE WHEN :ok THEN CAST(:now AS timestamptz) END, :err, now())
        ON CONFLICT (source) DO UPDATE SET
            available = EXCLUDED.available, last_attempt_at = EXCLUDED.last_attempt_at,
            last_success_at = coalesce(EXCLUDED.last_success_at, ingest_status.last_success_at),
            last_record_time = coalesce(EXCLUDED.last_record_time, ingest_status.last_record_time),
            last_error = EXCLUDED.last_error, updated_at = now()
    """),
        {"src": fetch_source(system, cdp), "s": system.id, "c": cdp.id, "ok": ok, "now": now, "err": error},
    )
    if ok:
        ended = (
            await conn.execute(
                text(
                    "UPDATE cdp_contact_gap SET ended_at = :now WHERE cdp_id = :c AND ended_at IS NULL "
                    "AND started_at < :now RETURNING started_at"
                ),
                {"c": cdp.id, "now": now},
            )
        ).first()
        return ended[0] if ended else None
    last_ok = (
        await conn.execute(
            text("SELECT last_success_at FROM ingest_status WHERE source = :src"),
            {"src": fetch_source(system, cdp)},
        )
    ).scalar()
    await conn.execute(
        text("""
        INSERT INTO cdp_contact_gap (cdp_id, started_at) SELECT :c, :start
        WHERE NOT EXISTS (SELECT 1 FROM cdp_contact_gap WHERE cdp_id = :c AND ended_at IS NULL)
        ON CONFLICT DO NOTHING
    """),
        {"c": cdp.id, "start": last_ok or now},
    )
    return None
