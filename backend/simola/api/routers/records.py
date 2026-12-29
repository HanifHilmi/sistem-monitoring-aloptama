"""Station, site and sensor records, sensor parts and calibration (R2.5, R3.7, FR-REG-004/005, FR-AUD-003).

- Everyone sees the records and each sensor's installed parts; part and serial numbers, part notes and who changed
  them, and calibrations (D:LAIK), are for signed-in users: the public sees only calibrated or not.
- Admins add, correct, replace and remove parts. A replacement closes the old part and adds the new one, so the
  history of what was installed when is kept.
- Supporting equipment (FR-REG-008) has parts of the same kind: the routes under ``/parts`` serve both.
- One sensor's own page (its parts and calibrations with their history) is for signed-in users.
- The figure change trace (which changes moved a component's figures in a period) is for signed-in users.
- Admins edit the records and record, correct or remove calibrations, for one component or several at once, and
  enter the certificates' results (laik or tidak laik). Every change is audited in its transaction.
  Nothing here changes a figure, so nothing is recomputed.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Awaitable
from datetime import timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import equipment, records
from simola.api.deps import ApiError, parse_period, system_or_404
from simola.api.routers.admin_ops import DEFAULT_SYSTEM, _system, _today, component_rows
from simola.api.security import client_ip, csrf, principal, require_admin, require_viewer
from simola.auth import audit
from simola.auth.sessions import Principal
from simola.core.db import connection, get_engine
from simola.registry import Component, System

router = APIRouter(prefix="/api/v1", tags=["records"])
admin_router = APIRouter(
    prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(require_admin), Depends(csrf)]
)

MAX_TRACE_SPAN = timedelta(days=366)
MAX_AT_ONCE = 200  # components or certificates in one call
Result = Literal["laik", "tidak_laik"]


def _blank(v: Any) -> Any:
    """Text fields: surrounding spaces dropped, and empty means not given."""
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


class _Body(BaseModel):
    """A PUT replaces the whole record, so every field must be sent (null to clear it)."""

    @field_validator("*", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> Any:
        return _blank(v)


class StationBody(_Body):
    wmo_number: str | None
    airport_name: str | None = Field(max_length=120)
    lat: float | None
    lon: float | None
    elevation_m: float | None = Field(ge=-500, le=9000)
    procurement_year: int | None
    notes: str | None = Field(max_length=500)


class SiteBody(_Body):
    lat: float | None
    lon: float | None
    elevation_m: float | None = Field(ge=-500, le=9000)
    threshold_elevation_m: float | None = Field(ge=-500, le=9000)
    description: str | None = Field(max_length=500)


class ComponentMetaBody(_Body):
    """The sensor as a whole; models and numbers belong to its parts (R3.7)."""

    sensor_type: str | None = Field(max_length=100)
    installed_on: dt.date | None
    notes: str | None = Field(max_length=500)


class PartBody(_Body):
    role: str | None = Field(None, max_length=60)  # required: checked with the screens' code
    manufacturer: str | None = Field(None, max_length=100)
    model: str | None = Field(None, max_length=100)
    part_number: str | None = Field(None, max_length=100)
    serial_number: str | None = Field(None, max_length=100)
    firmware: str | None = Field(None, max_length=100)
    installed_on: dt.date | None = None
    notes: str | None = Field(None, max_length=500)


class RemoveBody(_Body):
    removed_on: dt.date
    notes: str | None = Field(None, max_length=500)  # the reason, kept with the removed part


class ReplaceBody(RemoveBody):
    part: PartBody


class _CalibrationFields(_Body):
    date: dt.date
    performed_by: str | None = Field(None, max_length=100)  # required: checked with the screens' code
    certificate: str | None = Field(None, max_length=100)
    next_due: dt.date | None = None
    interval_months: int | None = None
    validated_on: dt.date | None = None  # empty while the certificate is pending
    result: Result | None = None  # what the certificate says (D:LAIK); needs validated_on
    notes: str | None = Field(None, max_length=500)


class CalibrationBody(_CalibrationFields):
    component_id: int
    part_id: int | None = None  # R3.7: the part the certificate names; null for the sensor as a whole


class CalibrationsBody(_CalibrationFields):
    """One calibration of several components, with the same dates; each gets its own record."""

    component_ids: list[int] = Field(min_length=1, max_length=MAX_AT_ONCE)


class ResultLine(BaseModel):
    id: int  # the calibration
    result: Result


class ResultsBody(_Body):
    """The results of certificates validated on the same day."""

    validated_on: dt.date
    certificate: str | None = Field(
        None, max_length=100
    )  # one number for all of them; null keeps each one's own
    results: list[ResultLine] = Field(min_length=1, max_length=MAX_AT_ONCE)


def _check(fn: Any, *args: Any) -> Any:
    try:
        return fn(*args)
    except records.RecordError as exc:
        raise ApiError(422, exc.code, exc.code.replace("_", " ")) from exc


async def _acheck[T](coro: Awaitable[T]) -> T:
    try:
        return await coro
    except records.RecordError as exc:
        raise ApiError(422, exc.code, exc.code.replace("_", " ")) from exc


# ------------------------------------------------------------------------------------------ public
@router.get("/systems/{code}/assets")
async def get_assets(
    request: Request, code: str, conn: AsyncConnection = Depends(connection)
) -> dict[str, Any]:
    """The station, its sites and sensors (FR-REG-004). Serial and part numbers and the calibrations are for
    signed-in users; the public sees whether each component is calibrated (PRD §5.4, FR-REG-005)."""
    system = await system_or_404(conn, code)
    user = await principal(request)
    full = user is not None and not user.must_change_password
    return await records.assets(conn, system, full=full, today=_today())


@router.get("/systems/{code}/sites/{slug}/components/{component_type}")
async def get_component_record(
    code: str,
    slug: str,
    component_type: str,
    _viewer: Principal = Depends(require_viewer),
    conn: AsyncConnection = Depends(connection),
) -> dict[str, Any]:
    """One sensor's own page: its record, every part it ever had and its calibrations (FR-REG-008)."""
    system = await system_or_404(conn, code)
    site = system.site_by_slug(slug)
    comp = next((c for c in site.components if c.type_code == component_type), None) if site else None
    if comp is None:
        raise ApiError(404, "component_not_found", "no such component")
    return {
        "component": (await component_rows(conn, system, [comp]))[0],
        "parts": (await records.parts_of(conn, [comp.id], removed=True))[comp.id],
        "calibrations": await records.calibration_history(conn, comp.id),
    }


@router.get("/systems/{code}/trace")
async def get_trace(
    code: str,
    from_: str = Query(alias="from"),
    to: str = Query(),
    scope: str = Query(pattern=r"^component:[a-z0-9-]+:[A-Z0-9]+$"),
    viewer: Principal = Depends(require_viewer),
    conn: AsyncConnection = Depends(connection),
) -> list[dict[str, Any]]:
    """The changes that moved one component's figures in a period, newest first (FR-AUD-003)."""
    system = await system_or_404(conn, code)
    start, end = parse_period(from_, to, max_span=MAX_TRACE_SPAN)
    _, slug, type_code = scope.split(":")
    site = system.site_by_slug(slug)
    comp = next((c for c in site.components if c.type_code == type_code), None) if site else None
    if comp is None:
        raise ApiError(404, "scope_not_found", f"unknown scope {scope!r}")
    return await records.trace(conn, system, slug, comp, start, end)


# ------------------------------------------------------------------------------------------ station and sites
@admin_router.get("/station")
async def get_station(system: str = DEFAULT_SYSTEM) -> dict[str, Any]:
    async with get_engine().connect() as conn:
        return await records.station_meta(conn, await _system(conn, system))


@admin_router.put("/station")
async def put_station(
    body: StationBody,
    request: Request,
    system: str = DEFAULT_SYSTEM,
    admin: Principal = Depends(require_admin),
) -> dict[str, Any]:
    meta = body.model_dump()
    _check(records.check_place, meta, _today())
    async with get_engine().begin() as conn:
        sy = await _system(conn, system)
        await conn.execute(text("SELECT id FROM system WHERE id = :id FOR UPDATE"), {"id": sy.id})
        old = await records.station_meta(conn, sy)
        await conn.execute(
            text(
                f"UPDATE system SET {', '.join(f'{k} = :{k}' for k in records.STATION_FIELDS)} WHERE id = :id"
            ),
            {**meta, "id": sy.id},
        )
        before, after = audit.diff({k: old[k] for k in records.STATION_FIELDS}, meta)
        if after:
            await audit.record(
                conn,
                "station_changed",
                actor=admin.username,
                entity_type="system",
                entity_id=sy.code,
                before=before,
                after=after,
                source_ip=client_ip(request),
            )
        return await records.station_meta(conn, sy)


@admin_router.put("/sites/{slug}")
async def put_site(
    slug: str,
    body: SiteBody,
    request: Request,
    system: str = DEFAULT_SYSTEM,
    admin: Principal = Depends(require_admin),
) -> dict[str, Any]:
    meta = body.model_dump()
    _check(records.check_place, meta, _today())
    async with get_engine().begin() as conn:
        sy = await _system(conn, system)
        site = sy.site_by_slug(slug)
        if site is None:
            raise ApiError(404, "site_not_found", f"unknown site {slug!r}")
        await conn.execute(text("SELECT id FROM site WHERE id = :id FOR UPDATE"), {"id": site.id})
        old = (await records.site_meta(conn, sy))[site.id]
        await conn.execute(
            text(f"UPDATE site SET {', '.join(f'{k} = :{k}' for k in records.SITE_FIELDS)} WHERE id = :id"),
            {**meta, "id": site.id},
        )
        before, after = audit.diff(old, meta)
        if after:
            await audit.record(
                conn,
                "site_changed",
                actor=admin.username,
                entity_type="site",
                entity_id=site.slug,
                before=before,
                after=after,
                source_ip=client_ip(request),
            )
        return (await records.site_meta(conn, sy))[site.id]


# ------------------------------------------------------------------------------------------ sensors
async def _component(
    conn: AsyncConnection, component_id: int, *, lock: bool = False
) -> tuple[System, Component]:
    row = (
        await conn.execute(
            text(f"""
            SELECT sy.code FROM component c JOIN site st ON st.id = c.site_id JOIN system sy ON sy.id = st.system_id
            WHERE c.id = :id {"FOR UPDATE OF c" if lock else ""}
        """),
            {"id": component_id},
        )
    ).first()
    if row is None:
        raise ApiError(404, "component_not_found", "no such component")
    sy = await _system(conn, row[0])
    return sy, next(c for s in sy.sites for c in s.components if c.id == component_id)


@admin_router.put("/components/{component_id}/meta")
async def put_component_meta(
    component_id: int, body: ComponentMetaBody, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    meta = body.model_dump()
    _check(records.check_installed, meta["installed_on"], _today())
    async with get_engine().begin() as conn:
        sy, comp = await _component(conn, component_id, lock=True)
        return await records.save_component_meta(
            conn, sy, comp, meta, actor=admin.username, source_ip=client_ip(request)
        )


# ------------------------------------------------------------------------------------------ calibration
async def _calibration(conn: AsyncConnection, cal_id: int, *, lock: bool = False) -> dict[str, Any]:
    row = await records.calibration_row(conn, cal_id, lock=lock)
    if row is None:
        raise ApiError(404, "calibration_not_found", "no such calibration")
    return row


def _checked(d: dict[str, Any]) -> dict[str, Any]:
    d["next_due"] = _check(
        records.check_calibration,
        d["date"],
        d["performed_by"],
        d["next_due"],
        d["interval_months"],
        _today(),
        d["validated_on"],
        d["result"],
    )
    return d


def _distinct(ids: list[int]) -> list[int]:
    """In a fixed order, so two calls at once wait for each other instead of blocking each other."""
    if len(set(ids)) != len(ids):
        raise ApiError(422, "listed_twice", "the same one is listed twice")
    return sorted(ids)


@admin_router.get("/components/{component_id}/calibrations")
async def list_calibrations(component_id: int) -> list[dict[str, Any]]:
    """A component's calibrations, newest first. Removed ones stay in the database and the audit log."""
    async with get_engine().connect() as conn:
        await _component(conn, component_id)
        return await records.calibration_history(conn, component_id)


@admin_router.post("/calibrations", status_code=201)
async def add_calibration(
    body: CalibrationBody, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    async with get_engine().begin() as conn:
        sy, comp = await _component(conn, body.component_id, lock=True)
        await _acheck(records.check_calibration_part(conn, comp, body.part_id, installed=True))
        return await records.add_calibration(
            conn, sy, comp, _checked(body.model_dump()), actor=admin.username, source_ip=client_ip(request)
        )


@admin_router.post("/calibrations/batch", status_code=201)
async def add_calibrations(
    body: CalibrationsBody, request: Request, admin: Principal = Depends(require_admin)
) -> list[dict[str, Any]]:
    """The same calibration for several components: all are recorded, or none. A component that already has a
    calibration on that date is refused, so sending the form twice adds nothing."""
    ids = _distinct(body.component_ids)
    d = _checked(body.model_dump(exclude={"component_ids"}))
    out = []
    async with get_engine().begin() as conn:
        for component_id in ids:
            sy, comp = await _component(conn, component_id, lock=True)
            if await records.calibrated_on(conn, comp.id, d["date"]):
                raise ApiError(
                    409, "already_recorded", f"{records.where(sy, comp)} has a calibration on that date"
                )
            out.append(
                await records.add_calibration(
                    conn, sy, comp, d, actor=admin.username, source_ip=client_ip(request)
                )
            )
    return out


@admin_router.post("/calibrations/results")
async def add_results(
    body: ResultsBody, request: Request, admin: Principal = Depends(require_admin)
) -> list[dict[str, Any]]:
    """What several certificates say (laik or tidak laik), with the day they were validated: all are saved, or
    none. Only for certificates still in process; one entered before is corrected on its own component."""
    results = {line.id: line.result for line in body.results}
    out = []
    async with get_engine().begin() as conn:
        for cal_id in _distinct([line.id for line in body.results]):
            old = await _calibration(conn, cal_id, lock=True)
            if old["validated_on"] is not None:
                raise ApiError(
                    409, "already_validated", "this certificate's result was entered in the meantime"
                )
            sy, comp = await _component(conn, old["component_id"])
            new = {k: old[k] for k in records.CALIBRATION_AUDIT} | {
                "validated_on": body.validated_on,
                "result": results[cal_id],
                "certificate": body.certificate or old["certificate"],
            }
            out.append(
                await records.save_calibration(
                    conn,
                    sy,
                    comp,
                    old,
                    _checked(new),
                    actor=admin.username,
                    source_ip=client_ip(request),
                )
            )
    return out


@admin_router.patch("/calibrations/{cal_id}")
async def update_calibration(
    cal_id: int, body: CalibrationBody, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    """Corrects a calibration: the whole record is replaced. It stays on its sensor."""
    async with get_engine().begin() as conn:
        old = await _calibration(conn, cal_id, lock=True)
        if body.component_id != old["component_id"]:
            raise ApiError(422, "component_mismatch", "a calibration stays on its sensor")
        sy, comp = await _component(conn, old["component_id"])
        d = _checked(body.model_dump())
        await _acheck(records.check_calibration_part(conn, comp, body.part_id, installed=False))
        return await records.save_calibration(
            conn, sy, comp, old, d, actor=admin.username, source_ip=client_ip(request)
        )


@admin_router.delete("/calibrations/{cal_id}")
async def remove_calibration(
    cal_id: int, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, int]:
    """Removes a calibration from the history. The row is kept (PRD §9.6) and the status falls back to the
    previous record."""
    async with get_engine().begin() as conn:
        old = await _calibration(conn, cal_id, lock=True)
        sy, comp = await _component(conn, old["component_id"])
        await conn.execute(
            text("UPDATE calibration_record SET removed_by = :by, removed_at = now() WHERE id = :id"),
            {"by": admin.username, "id": cal_id},
        )
        await audit.record(
            conn,
            "calibration_removed",
            actor=admin.username,
            entity_type="calibration",
            entity_id=str(cal_id),
            before={"component": records.where(sy, comp), **records.audit_view(old)},
            source_ip=client_ip(request),
        )
    return {"removed": cal_id}


# ------------------------------------------------------------------------------------------ parts (R3.7)
def _part_fields(body: PartBody) -> dict[str, Any]:
    d = body.model_dump()
    if not d["role"]:
        raise ApiError(422, "role_required", "name the part")
    d["role"] = " ".join(d["role"].split())
    _check(records.check_installed, d["installed_on"], _today())
    return d


async def _part(conn: AsyncConnection, part_id: int, *, lock: bool = False) -> dict[str, Any]:
    row = await records.part_row(conn, part_id, lock=lock)
    if row is None:
        raise ApiError(404, "part_not_found", "no such part")
    return row


async def _owner(conn: AsyncConnection, part: dict[str, Any]) -> records.PartOwner:
    """The sensor or the piece of equipment a part belongs to."""
    if "component_id" in part:
        return records.sensor(*await _component(conn, part["component_id"]))
    return await equipment.owner_of(conn, part["equipment_id"])


@admin_router.get("/components/{component_id}/parts")
async def list_parts(component_id: int, removed: bool = False) -> list[dict[str, Any]]:
    """A sensor's installed parts; with ``removed=1`` every part ever recorded, removed ones included."""
    async with get_engine().connect() as conn:
        await _component(conn, component_id)
        return (await records.parts_of(conn, [component_id], removed=removed))[component_id]


@admin_router.post("/components/{component_id}/parts", status_code=201)
async def add_part(
    component_id: int, body: PartBody, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    d = _part_fields(body)
    async with get_engine().begin() as conn:
        owner = records.sensor(*await _component(conn, component_id, lock=True))
        return await records.add_part(conn, owner, d, actor=admin.username, source_ip=client_ip(request))


@admin_router.patch("/parts/{part_id}")
async def update_part(
    part_id: int, body: PartBody, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    """Corrects a part's record. A physical swap is a replacement, not a correction."""
    d = _part_fields(body)
    async with get_engine().begin() as conn:
        old = await _part(conn, part_id, lock=True)
        owner = await _owner(conn, old)
        return await _acheck(
            records.update_part(conn, owner, old, d, actor=admin.username, source_ip=client_ip(request))
        )


@admin_router.post("/parts/{part_id}/remove")
async def remove_part(
    part_id: int, body: RemoveBody, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    """Takes a part out without a replacement; it stays in the history."""
    async with get_engine().begin() as conn:
        old = await _part(conn, part_id, lock=True)
        _check(records.check_removal, old, body.removed_on, _today())
        return await records.remove_part(
            conn,
            await _owner(conn, old),
            old,
            body.removed_on,
            body.notes,
            actor=admin.username,
            source_ip=client_ip(request),
        )


@admin_router.delete("/parts/{part_id}")
async def delete_part(
    part_id: int, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    """Deletes a record of supporting equipment's part that should not be there; the part it had replaced is installed
    again. A sensor's parts stay: its calibrations count by them."""
    async with get_engine().begin() as conn:
        old = await _part(conn, part_id, lock=True)
        owner = await _owner(conn, old)
        await _acheck(
            records.delete_part(conn, owner, old, actor=admin.username, source_ip=client_ip(request))
        )
    return {"deleted": part_id}


@admin_router.post("/parts/{part_id}/replace")
async def replace_part(
    part_id: int, body: ReplaceBody, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    """A physical swap: the old part is removed on ``removed_on`` and the new one installed in its place."""
    d = _part_fields(body.part)
    async with get_engine().begin() as conn:
        old = await _part(conn, part_id, lock=True)
        _check(records.check_removal, old, body.removed_on, _today())
        _check(records.check_replacement, body.removed_on, d["installed_on"])
        removed, added = await records.replace_part(
            conn,
            await _owner(conn, old),
            old,
            body.removed_on,
            body.notes,
            d,
            actor=admin.username,
            source_ip=client_ip(request),
        )
        return {"removed": removed, "added": added}
