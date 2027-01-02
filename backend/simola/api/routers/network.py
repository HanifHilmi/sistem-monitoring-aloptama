"""The station's networks, for signed-in Viewers and Admins only (FR-NET-004) [D:NET]. No address is in the answers."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import awosnet, network
from simola.api.deps import systems
from simola.api.security import require_viewer
from simola.core.db import connection

router = APIRouter(prefix="/api/v1/network", tags=["network"], dependencies=[Depends(require_viewer)])


@router.get("")
async def get_network(
    period: network.Period = Query(default="24h"), conn: AsyncConnection = Depends(connection)
) -> dict[str, Any]:
    return await network.view(conn, await systems(conn), period, datetime.now(UTC))


@router.get("/awos")
async def get_awos_networks(
    period: network.Period = Query(default="24h"), conn: AsyncConnection = Depends(connection)
) -> dict[str, Any]:
    """The devices inside the AWOS's own networks (FR-NET-006)."""
    return await awosnet.view(conn, await systems(conn), period, datetime.now(UTC))


@router.get("/problems")
async def get_network_problems(conn: AsyncConnection = Depends(connection)) -> dict[str, Any]:
    now = datetime.now(UTC)
    return {"generated_at": now, "problems": await network.problems(conn, now)}
