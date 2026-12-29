"""The station's supporting equipment (FR-REG-008, D:EQUIP): servers, computers, links and power.

- Signed-in users see the list and each piece with its parts and their history; the public sees none of it.
- Admins add equipment, change everything about it, its code too, and delete it. What is no longer used gets an end
  date, so its history stays. Its parts are changed like a sensor's (``routers.records``).
- An earlier code still leads to the equipment, until other equipment takes that code.
Nothing here changes a figure, so nothing is recomputed.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import equipment, records
from simola.api.deps import ApiError, system_or_404
from simola.api.routers.admin_ops import DEFAULT_SYSTEM, _system, _today
from simola.api.routers.records import PartBody, _acheck, _Body, _check, _part_fields
from simola.api.security import client_ip, csrf, require_admin, require_viewer
from simola.auth.sessions import Principal
from simola.core.db import connection, get_engine
from simola.core.timeutil import floor_minute
from simola.registry import System

router = APIRouter(prefix="/api/v1", tags=["records"], dependencies=[Depends(require_viewer)])
admin_router = APIRouter(
    prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(require_admin), Depends(csrf)]
)


class EquipmentBody(_Body):
    name: str | None = Field(max_length=60)  # required: checked with the screens' code
    place: str | None = Field(max_length=40)  # a site's slug, or "server"
    in_service_from: datetime | None
    in_service_to: datetime | None
    notes: str | None = Field(max_length=500)


class NewEquipmentBody(EquipmentBody):
    code: str | None = Field(max_length=60)


class ChangedEquipmentBody(EquipmentBody):
    code: str | None = Field(None, max_length=60)  # left out: it stays


def _fields(system: System, body: EquipmentBody, *, cdp: str | None = None) -> dict[str, Any]:
    d = body.model_dump(include=set(equipment.FIELDS))
    d["name"] = " ".join((d["name"] or "").split())
    for k in ("in_service_from", "in_service_to"):
        if d[k] is not None:
            if d[k].tzinfo is None:
                raise ApiError(422, "invalid_time", f"{k} needs a UTC offset")
            d[k] = floor_minute(d[k].astimezone(UTC))
    _check(lambda: equipment.check_fields(system, d, cdp=cdp))
    return d


async def _code(conn: AsyncConnection, code: str | None) -> str:
    types = set((await conn.scalars(text("SELECT code FROM component_type"))).all())
    return str(_check(equipment.check_code, code, types))


async def _one(
    conn: AsyncConnection, system: System, code: str, *, lock: bool = False
) -> equipment.Equipment:
    found = await equipment.load(conn, system, code=code, lock=lock)
    if not found:
        raise ApiError(404, "equipment_not_found", "no such equipment")
    return found[0]


def _taken() -> ApiError:
    return ApiError(409, "code_taken", "this system already has equipment with that code")


async def _page(conn: AsyncConnection, item: equipment.Equipment) -> dict[str, Any]:
    parts = await records.parts_of(conn, [item.id], removed=True, owner="equipment")
    return equipment.view(item, _today()) | {"parts": parts[item.id]}


@router.get("/systems/{code}/equipment")
async def list_equipment(code: str, conn: AsyncConnection = Depends(connection)) -> list[dict[str, Any]]:
    """A system's supporting equipment with the parts installed now."""
    return await equipment.listing(conn, await system_or_404(conn, code), _today())


@router.get("/systems/{code}/equipment/{item}")
async def get_equipment(code: str, item: str, conn: AsyncConnection = Depends(connection)) -> dict[str, Any]:
    """One piece of equipment with every part it ever had."""
    system = await system_or_404(conn, code)
    return await _page(conn, await _one(conn, system, item))


@admin_router.post("/equipment", status_code=201)
async def add_equipment(
    body: NewEquipmentBody,
    request: Request,
    system: str = DEFAULT_SYSTEM,
    admin: Principal = Depends(require_admin),
) -> dict[str, Any]:
    async with get_engine().begin() as conn:
        sy = await _system(conn, system)
        code = await _code(conn, body.code)
        added = await equipment.add(
            conn, sy, code, _fields(sy, body), actor=admin.username, source_ip=client_ip(request)
        )
        if added is None:
            raise _taken()
        return await _page(conn, added)


@admin_router.put("/equipment/{item}")
async def put_equipment(
    item: str,
    body: ChangedEquipmentBody,
    request: Request,
    system: str = DEFAULT_SYSTEM,
    admin: Principal = Depends(require_admin),
) -> dict[str, Any]:
    """Renames, moves or ends a piece of equipment, or gives it another code."""
    try:
        async with get_engine().begin() as conn:
            sy = await _system(conn, system)
            old = await _one(conn, sy, item, lock=True)
            code = await _code(conn, body.code) if "code" in body.model_fields_set else old.code
            d = _fields(sy, body, cdp=old.cdp)
            saved = await equipment.save(
                conn, sy, old, code, d, actor=admin.username, source_ip=client_ip(request)
            )
            if saved is None:
                raise _taken()
            return await _page(conn, saved)
    except IntegrityError as exc:  # another Admin gave the code away at the same moment
        raise _taken() from exc


@admin_router.delete("/equipment/{item}")
async def delete_equipment(
    item: str,
    request: Request,
    system: str = DEFAULT_SYSTEM,
    admin: Principal = Depends(require_admin),
) -> dict[str, Any]:
    """Deletes a piece of equipment with its parts and their history; the audit log keeps what they were. Not a computer
    SIMOLA reads from."""
    async with get_engine().begin() as conn:
        sy = await _system(conn, system)
        old = await _one(conn, sy, item, lock=True)
        await _acheck(equipment.delete(conn, sy, old, actor=admin.username, source_ip=client_ip(request)))
    return {"deleted": old.code}


@admin_router.post("/equipment/{item}/parts", status_code=201)
async def add_equipment_part(
    item: str,
    body: PartBody,
    request: Request,
    system: str = DEFAULT_SYSTEM,
    admin: Principal = Depends(require_admin),
) -> dict[str, Any]:
    d = _part_fields(body)
    async with get_engine().begin() as conn:
        sy = await _system(conn, system)
        owner = equipment.owner(sy, await _one(conn, sy, item, lock=True))
        return await records.add_part(conn, owner, d, actor=admin.username, source_ip=client_ip(request))
