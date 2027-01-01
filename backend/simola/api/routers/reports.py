"""METAR/SPECI, MET REPORT/SPECIAL and TAF (R3.2: FR-RPT-001…003), for signed-in users (D:RPT, PRD v2.17).

Shown exactly as the AWOS issued them, never decoded (FR-RPT-004). The answers hold only the reports, the AWOS's
notes on them and which CDPs logged them: no addresses or paths (FR-AUTH-006).

They come with each report's AFTN status and a day's counts (R3.12: FR-RPT-005), and a day's AFTN messages
(FR-RPT-006) [D:AFTN-D5]. An application with a key for the reports gets all of it but the AFTN messages, and whether
the AFTN connection sends (FR-INT-006) [D:RPTAPP]. One let in by its address gets the latest reports only, without
their AFTN status (`require_latest_reports`).
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import aftn, reports
from simola.api.deps import ApiError, system_or_404
from simola.api.security import principal, require_latest_reports, require_reports, require_viewer
from simola.auth import keys
from simola.core.db import connection

router = APIRouter(prefix="/api/v1", tags=["reports"])

MAX_SEARCH_DAYS = 31
Type = Literal["metar", "metreport", "taf"]


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _today() -> dt.date:
    return _now().date()


async def _sees_aftn(request: Request) -> bool:
    """Everyone the route let in, but an application let in by its address."""
    if keys.bearer(request.headers.get("authorization")) is not None:
        return True  # checked by the route: a wrong key never comes this far
    user = await principal(request)
    return user is not None and not user.must_change_password


@router.get("/systems/{code}/reports/latest", dependencies=[Depends(require_latest_reports)])
async def latest_reports(
    request: Request, code: str, conn: AsyncConnection = Depends(connection)
) -> dict[str, Any]:
    system = await system_or_404(conn, code)
    out = await reports.latest(conn, system)
    if system.aftn and await _sees_aftn(request):  # WIDB doesn't use AFTN (D:WIDB-T2)
        await aftn.annotate(conn, system, [e for t in reports.TYPES for e in out[t]], _now())
    return out


@router.get("/systems/{code}/reports", dependencies=[Depends(require_reports)])
async def report_day(
    code: str,
    day: dt.date,
    type: Type = "metar",
    conn: AsyncConnection = Depends(connection),
) -> dict[str, Any]:
    system = await system_or_404(conn, code)
    if day > _today():
        raise ApiError(422, "future_day", "that day has not come yet")
    out = await reports.day(conn, system, day, type)
    if system.aftn:  # WIDB doesn't use AFTN (D:WIDB-T2)
        window, out["aftn"] = await aftn.day_counts(conn, system, day, _now())
        for e in out["reports"]:
            e["aftn"] = window.status(e["logged_at"], e["text"], aftn.ids(system, e["cdps"])).view()
    return out


@router.get("/systems/{code}/reports/search", dependencies=[Depends(require_reports)])
async def search_reports(
    code: str,
    from_: dt.date = Query(alias="from"),
    to: dt.date = Query(),
    type: Type = "metar",
    q: str = Query("", max_length=100),
    offset: int = Query(0, ge=0, le=100_000),
    limit: int = Query(50, ge=1, le=200),
    conn: AsyncConnection = Depends(connection),
) -> dict[str, Any]:
    system = await system_or_404(conn, code)
    if from_ > to:
        raise ApiError(422, "invalid_period", "from must not be after to")
    if (to - from_).days + 1 > MAX_SEARCH_DAYS:
        raise ApiError(422, "period_too_long", f"period longer than {MAX_SEARCH_DAYS} days")
    out = await reports.search(conn, system, type, from_, to, q.strip(), offset=offset, limit=limit)
    if system.aftn:  # WIDB doesn't use AFTN (D:WIDB-T2)
        await aftn.annotate(conn, system, out["reports"], _now())
    return out


@router.get("/systems/{code}/aftn/status", dependencies=[Depends(require_reports)])
async def aftn_status(code: str, conn: AsyncConnection = Depends(connection)) -> dict[str, Any]:
    """FR-INT-006: whether the AFTN connection sends, since when not, and the reports of the last 24 hours."""
    system = await system_or_404(conn, code)
    if not system.aftn:
        raise ApiError(404, "no_aftn", "this system doesn't use AFTN")  # WIDB (D:WIDB-T2)
    return await aftn.link_status(conn, system, _now())


@router.get("/systems/{code}/aftn", dependencies=[Depends(require_viewer)])
async def aftn_day(code: str, day: dt.date, conn: AsyncConnection = Depends(connection)) -> dict[str, Any]:
    """FR-RPT-006: a UTC day's AFTN messages as each CDP logged them, with the report each one matches."""
    system = await system_or_404(conn, code)
    if not system.aftn:
        raise ApiError(404, "no_aftn", "this system doesn't use AFTN")  # WIDB (D:WIDB-T2)
    if day > _today():
        raise ApiError(422, "future_day", "that day has not come yet")
    return await aftn.day_messages(conn, system, day)
