"""What the System page shows of the pictures (FR-PIC-003), for signed-in Viewers and Admins only: the AWOS's pages show
the METAR [D:RPT]."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.registry import System

LATEST = text("""
    SELECT p.state, p.tried_at, p.taken_at, p.shown_at, c.code AS cdp
    FROM picture_latest p LEFT JOIN cdp_node c ON c.id = p.cdp_id WHERE p.system_id = :s
""")
DAYS = text("""
    SELECT p.day, p.taken_at, c.code AS cdp
    FROM picture_daily p LEFT JOIN cdp_node c ON c.id = p.cdp_id
    WHERE p.system_id = :s AND p.day BETWEEN :a AND :b ORDER BY p.day
""")
# Sensors marked as broken with no end in sight (D:MARK): what the page shows of them can't be used.
BROKEN = text("""
    SELECT c.type_code AS component, s.slug AS site, min(f.start_at) AS since
    FROM flag f JOIN flag_component fc ON fc.flag_id = f.id
    JOIN component c ON c.id = fc.component_id
    JOIN site s ON s.id = c.site_id
    WHERE f.system_id = :s AND f.removed_at IS NULL AND f.end_at IS NULL AND f.reason = 'sensor_fault'
    GROUP BY 1, 2 ORDER BY 1, 2
""")


def state(row: Any, now: datetime, every: timedelta) -> str:
    """What the page says of the newest picture. ``late``: SIMOLA itself took none for a while."""
    if row.state != "ok":
        return str(row.state)
    return "late" if now - row.taken_at > 2 * every + timedelta(minutes=2) else "ok"


async def view(
    conn: AsyncConnection, system: System, first: date, last: date, now: datetime, every: timedelta
) -> dict[str, Any]:
    row = (await conn.execute(LATEST, {"s": system.id})).one_or_none()
    days = await conn.execute(DAYS, {"s": system.id, "a": first, "b": last})
    broken = await conn.execute(BROKEN, {"s": system.id})
    return {
        "generated_at": now,
        "every_min": int(every.total_seconds() // 60),
        "latest": None
        if row is None
        else {
            "state": state(row, now, every),
            "tried_at": row.tried_at,
            "taken_at": row.taken_at,
            "shown_at": row.shown_at,
            "cdp": row.cdp,
        },
        "days": [{"day": r.day, "taken_at": r.taken_at, "cdp": r.cdp} for r in days],
        "broken": [{"component": r.component, "site": r.site, "since": r.since} for r in broken],
    }


async def latest_image(conn: AsyncConnection, system: System) -> bytes | None:
    found = await conn.scalar(text("SELECT image FROM picture_latest WHERE system_id = :s"), {"s": system.id})
    return bytes(found) if found is not None else None


async def day_image(conn: AsyncConnection, system: System, day: date) -> bytes | None:
    found = await conn.scalar(
        text("SELECT image FROM picture_daily WHERE system_id = :s AND day = :d"), {"s": system.id, "d": day}
    )
    return bytes(found) if found is not None else None
