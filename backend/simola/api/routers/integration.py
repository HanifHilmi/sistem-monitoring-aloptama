"""What other applications on this server read from SIMOLA with their own key (FR-INT-002 to FR-INT-005, PRD §11.7).

Reached only inside the server, through Coolify's proxy: the public web server refuses this whole path, also with a
valid key (frontend/nginx.conf, docker-compose.yml). A sign-in doesn't open it either.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import equipment, events, netfigures, records, shift
from simola.api.deps import ApiError, parse_period, systems
from simola.api.security import require_key
from simola.core.db import connection

router = APIRouter(prefix="/api/integration/v1", tags=["integration"])


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _today() -> dt.date:
    return _now().date()


@router.get("/laik", dependencies=[Depends(require_key("components"))])
async def laik(on: dt.date, conn: AsyncConnection = Depends(connection)) -> dict[str, Any]:
    """Every component of every system as it stood on a day (UTC) up to today, from SIMOLA's records as they are
    now: its calibration, whether it counts as laik operasi, and its records. Each system has its own count. Its
    supporting equipment (FR-REG-008) is a list of its own and in no count."""
    if on > _today():
        raise ApiError(422, "future_day", "that day has not come yet")
    return {
        "on": on,
        "systems": [
            await records.laik_on(conn, s, on) | {"equipment": await equipment.on_day(conn, s, on)}
            for s in await systems(conn)
        ],
    }


@router.get("/events", dependencies=[Depends(require_key("components"))])
async def component_events(
    first: dt.date = Query(alias="from"),
    last: dt.date = Query(alias="to"),
    conn: AsyncConnection = Depends(connection),
) -> dict[str, Any]:
    """Every component's lost minutes per day and its AWOS alarms on the UTC days `from` to `to`, both included, from
    SIMOLA's records as they are now. Days without a lost minute are left out."""
    now = _now()
    if last > now.date():
        raise ApiError(422, "future_day", "that day has not come yet")
    if first > last:
        raise ApiError(422, "invalid_period", "from must not be after to")
    if (last - first).days >= events.MAX_DAYS:
        raise ApiError(422, "period_too_long", f"at most {events.MAX_DAYS} days at a time")
    return {
        "from": first,
        "to": last,
        "systems": [await events.events_between(conn, s, first, last, now) for s in await systems(conn)],
    }


@router.get("/figures", dependencies=[Depends(require_key("components"))])
async def shift_figures(
    from_: str = Query(alias="from"), to: str = Query(), conn: AsyncConnection = Depends(connection)
) -> dict[str, Any]:
    """The figures of a shift: every component and CDP over [from, to) with its gaps and their causes, the alarms on
    components and the AFTN counts. ``to`` may lie ahead: a running shift is counted as far as SIMOLA counts."""
    now = _now()
    start, end = parse_period(from_, to, max_span=shift.MAX_SPAN)
    if start > now:
        raise ApiError(422, "future_period", "from lies in the future")
    return {
        "from": start,
        "to": end,
        "systems": [await shift.figures_between(conn, s, start, end, now) for s in await systems(conn)],
    }


@router.get("/network", dependencies=[Depends(require_key("components"))])
async def network_figures(
    from_: str = Query(alias="from"), to: str = Query(), conn: AsyncConnection = Depends(connection)
) -> dict[str, Any]:
    """The station's networks over [from, to): each line's checked minutes, interruptions and speed, and the AFTN
    counts and stops. ``to`` may lie ahead, as for the figures of a shift."""
    now = _now()
    start, end = parse_period(from_, to, max_span=shift.MAX_SPAN)
    if start > now:
        raise ApiError(422, "future_period", "from lies in the future")
    return await netfigures.figures_between(conn, await systems(conn), start, end, now)
