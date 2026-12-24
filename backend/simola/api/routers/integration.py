"""What other applications on this server read from SIMOLA with their own key (FR-INT-002, FR-INT-003, PRD §11.7).

Reached only inside the server, through Coolify's proxy: the public web server refuses this whole path, also with a
valid key (frontend/nginx.conf, docker-compose.yml). A sign-in doesn't open it either.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import events, records
from simola.api.deps import ApiError, systems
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
    now: its calibration, whether it counts as laik operasi, and its records. Each system has its own count."""
    if on > _today():
        raise ApiError(422, "future_day", "that day has not come yet")
    return {"on": on, "systems": [await records.laik_on(conn, s, on) for s in await systems(conn)]}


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
