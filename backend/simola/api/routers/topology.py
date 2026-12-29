"""The drawing of a system's topology (FR-REG-010, D:TOPO).

One address for everybody, whose answer depends on who asks: the public gets names, areas and lines, a Viewer what each
thing is as well, an Admin also the addresses. Only Admins save.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import records, topology
from simola.api.deps import ApiError, clear_registry_cache, system_or_404
from simola.api.routers.admin_ops import DEFAULT_SYSTEM, _system, _today
from simola.api.security import client_ip, csrf, principal, require_admin
from simola.auth.sessions import Principal
from simola.core.db import connection, get_engine

router = APIRouter(prefix="/api/v1", tags=["public"])
admin_router = APIRouter(
    prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(require_admin), Depends(csrf)]
)


class TopologyBody(topology.Drawing):
    version: int = Field(ge=0)  # the one it was opened with; 0 when none was saved yet


@router.get("/systems/{code}/topology")
async def get_topology(
    code: str, request: Request, conn: AsyncConnection = Depends(connection)
) -> dict[str, Any]:
    system = await system_or_404(conn, code)
    user = await principal(request)
    role: topology.Role = "public"
    if user is not None and not user.must_change_password:
        role = "admin" if user.is_admin else "viewer"
    return await topology.read(conn, system, role, _today())


@admin_router.put("/topology")
async def put_topology(
    body: TopologyBody,
    request: Request,
    system: str = DEFAULT_SYSTEM,
    admin: Principal = Depends(require_admin),
) -> dict[str, Any]:
    drawing = topology.Drawing(areas=body.areas, nodes=body.nodes, links=body.links)
    async with get_engine().begin() as conn:
        sy = await _system(conn, system)
        try:
            await topology.save(
                conn, sy, drawing, body.version, actor=admin.username, source_ip=client_ip(request)
            )
        except records.RecordError as exc:
            raise ApiError(422, exc.code, exc.code.replace("_", " ")) from exc
        except topology.TopologyChanged as exc:
            raise ApiError(
                409, "topology_changed", "somebody else saved this drawing since you opened it"
            ) from exc
        answer = await topology.read(conn, sy, "admin", _today())
    clear_registry_cache()  # the menus know at once that this system has a drawing
    return answer
