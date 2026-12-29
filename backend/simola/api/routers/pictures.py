"""Pictures of the systems' own web pages, for signed-in Viewers and Admins only (FR-PIC-003) [D:PIC]."""

from __future__ import annotations

import datetime as dt
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.api.deps import ApiError, system_or_404
from simola.api.security import require_viewer
from simola.core.config import get_settings
from simola.core.db import connection
from simola.pictures import view

router = APIRouter(
    prefix="/api/v1/systems/{code}/pictures", tags=["pictures"], dependencies=[Depends(require_viewer)]
)

MAX_DAYS = 366


def _jpeg(image: bytes | None, code: str, name: str) -> Response:
    if image is None:
        raise ApiError(404, "picture_not_found", "no such picture")
    return Response(
        image,
        media_type="image/jpeg",
        headers={
            "Content-Disposition": f'inline; filename="SIMOLA_{code}_{name}.jpg"',
            "Cache-Control": "no-store",
        },
    )


@router.get("")
async def get_pictures(
    code: str,
    first: dt.date = Query(alias="from"),
    last: dt.date = Query(alias="to"),
    conn: AsyncConnection = Depends(connection),
) -> dict[str, Any]:
    """The newest picture's time and state, and the days of the period (both included) that have a saved one."""
    if not dt.timedelta(0) <= last - first < dt.timedelta(days=MAX_DAYS):
        raise ApiError(422, "invalid_period", f"from must not be after to, at most {MAX_DAYS} days")
    system = await system_or_404(conn, code)
    every = dt.timedelta(seconds=get_settings().pictures_every_s)
    return await view.view(conn, system, first, last, dt.datetime.now(dt.UTC), every)


@router.get("/latest.jpg", response_class=Response)
async def get_latest_picture(code: str, conn: AsyncConnection = Depends(connection)) -> Response:
    system = await system_or_404(conn, code)
    return _jpeg(await view.latest_image(conn, system), system.code, "latest")


@router.get("/days/{day}.jpg", response_class=Response)
async def get_day_picture(code: str, day: dt.date, conn: AsyncConnection = Depends(connection)) -> Response:
    system = await system_or_404(conn, code)
    return _jpeg(await view.day_image(conn, system, day), system.code, day.isoformat())
