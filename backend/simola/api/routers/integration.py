"""What other applications on this server read from SIMOLA with their own key (FR-INT-002, PRD §11.7).

Reached only inside the server, through Coolify's proxy: the public web server refuses this whole path, also with a
valid key (frontend/nginx.conf, docker-compose.yml). A sign-in doesn't open it either.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import records
from simola.api.deps import ApiError, systems
from simola.api.security import require_key
from simola.core.db import connection

router = APIRouter(prefix="/api/integration/v1", tags=["integration"])


def _today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


@router.get("/laik", dependencies=[Depends(require_key("components"))])
async def laik(on: dt.date, conn: AsyncConnection = Depends(connection)) -> dict[str, Any]:
    """Every component of every system as it stood on a day (UTC) up to today, from SIMOLA's records as they are
    now: its calibration, whether it counts as laik operasi, and its records. Each system has its own count."""
    if on > _today():
        raise ApiError(422, "future_day", "that day has not come yet")
    return {"on": on, "systems": [await records.laik_on(conn, s, on) for s in await systems(conn)]}
