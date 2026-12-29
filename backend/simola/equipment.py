"""The station's supporting equipment: servers, computers, links and power (FR-REG-008, D:EQUIP).

It is a list of its own beside the registry. Nothing here is ever counted: the figures, laik operasi and the Problems
panel read components only. Each piece has part records like a sensor's (``simola.records``). Signed-in users only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import records
from simola.auth import audit
from simola.registry import System

SERVER = "server"  # the place of what stands at no site
SERVER_NAME = "Server & Client"
CODE = re.compile(r"[A-Z0-9]+(-[A-Z0-9]+)*")
MAX_CODE = 20
# What an Admin can change. The code never changes, and which computer SIMOLA reads from comes with the import.
FIELDS = ("name", "place", "in_service_from", "in_service_to", "notes")


@dataclass(frozen=True)
class Equipment:
    id: int
    system_id: int
    code: str
    name: str
    place: str  # a site's slug, or SERVER
    place_name: str
    cdp: str | None
    in_service_from: datetime | None
    in_service_to: datetime | None
    notes: str | None


def where(system: System, item: Equipment) -> str:
    """How the audit log names a piece of equipment. Codes repeat between systems, so the system comes first."""
    return f"{system.code}:{item.code}"


def owner(system: System, item: Equipment) -> records.PartOwner:
    return records.PartOwner("equipment", item.id, where(system, item))


async def owner_of(conn: AsyncConnection, equipment_id: int) -> records.PartOwner:
    """The same from a part's row, which knows only the id."""
    name = await conn.scalar(
        text(
            "SELECT s.code || ':' || e.code FROM equipment e JOIN system s ON s.id = e.system_id WHERE e.id = :id"
        ),
        {"id": equipment_id},
    )
    return records.PartOwner("equipment", equipment_id, str(name))


def check_code(code: str | None, component_types: set[str]) -> str:
    """The code of a new piece of equipment, or RecordError with the screens' code."""
    if not code:
        raise records.RecordError("code_required")
    if len(code) > MAX_CODE or not CODE.fullmatch(code):
        raise records.RecordError("invalid_code")
    if code in component_types:
        raise records.RecordError("code_is_a_sensor")
    return code


def check_fields(system: System, d: dict[str, Any], *, cdp: str | None) -> None:
    """The fields of ``FIELDS`` as they would be saved."""
    if not d["name"]:
        raise records.RecordError("name_required")
    if d["place"] != SERVER and system.site_by_slug(d["place"] or "") is None:
        raise records.RecordError("place_required")
    start, end = d["in_service_from"], d["in_service_to"]
    if start is not None and end is not None and start >= end:
        raise records.RecordError("invalid_period")
    if cdp is not None and end is not None:
        raise records.RecordError("equipment_is_read")


def _site_id(system: System, place: str) -> int | None:
    site = system.site_by_slug(place)
    return site.id if site else None


async def load(
    conn: AsyncConnection, system: System, *, code: str | None = None, lock: bool = False
) -> list[Equipment]:
    """A system's equipment in the order it was added, or the one with that code."""
    rows = await conn.execute(
        text(f"""
        SELECT e.id, e.code, e.name, e.site_id, n.code AS cdp, e.in_service_from, e.in_service_to, e.notes
        FROM equipment e LEFT JOIN cdp_node n ON n.id = e.cdp_id
        WHERE e.system_id = :s {"AND e.code = :code" if code is not None else ""}
        ORDER BY e.id {"FOR UPDATE OF e" if lock else ""}
    """),
        {"s": system.id} | ({"code": code} if code is not None else {}),
    )
    sites = {s.id: s for s in system.sites}
    out = []
    for r in rows.mappings():
        site = sites.get(r["site_id"])
        out.append(
            Equipment(
                id=r["id"],
                system_id=system.id,
                code=r["code"],
                name=r["name"],
                place=site.slug if site else SERVER,
                place_name=site.name_en if site else SERVER_NAME,
                cdp=r["cdp"],
                in_service_from=r["in_service_from"],
                in_service_to=r["in_service_to"],
                notes=r["notes"],
            )
        )
    return out


def view(item: Equipment, today: date) -> dict[str, Any]:
    """One piece as the screens get it, without its parts."""
    return {
        "code": item.code,
        "place": item.place,
        "place_name": item.place_name,
        "cdp": item.cdp,
        "in_service": records.in_service_on(item, today),
        **{k: getattr(item, k) for k in ("name", "in_service_from", "in_service_to", "notes")},
    }


async def listing(conn: AsyncConnection, system: System, today: date) -> list[dict[str, Any]]:
    items = await load(conn, system)
    parts = await records.parts_of(conn, [e.id for e in items], owner="equipment")
    return [view(e, today) | {"parts": parts[e.id]} for e in items]


async def on_day(conn: AsyncConnection, system: System, day: date) -> list[dict[str, Any]]:
    """A system's equipment for another application (FR-INT-002), with the parts installed at the end of the day. Without
    notes, removal reasons and authors."""
    items = await load(conn, system)
    parts = await records.parts_on(conn, [e.id for e in items], day, owner="equipment")
    return [
        {
            "code": e.code,
            "name": e.name,
            "place": e.place,
            "place_name": e.place_name,
            "cdp": e.cdp,
            "in_service": records.in_service_on(e, day),
            "in_service_from": e.in_service_from,
            "in_service_to": e.in_service_to,
            "parts": parts[e.id],
        }
        for e in items
    ]


async def add(
    conn: AsyncConnection,
    system: System,
    code: str,
    d: dict[str, Any],
    *,
    actor: str,
    cdp: str | None = None,
    source_ip: str | None = None,
) -> Equipment | None:
    """Adds a piece already checked with ``check_code`` and ``check_fields``; audited. None when the code is taken."""
    node = system.cdp_by_code(cdp) if cdp else None
    added = await conn.scalar(
        text("""
        INSERT INTO equipment (system_id, code, name, site_id, cdp_id, in_service_from, in_service_to, notes, created_by)
        VALUES (:s, :code, :name, :site, :cdp, :in_service_from, :in_service_to, :notes, :by)
        ON CONFLICT (system_id, code) DO NOTHING RETURNING id
    """),
        {
            **{k: d[k] for k in FIELDS if k != "place"},
            "s": system.id,
            "code": code,
            "site": _site_id(system, d["place"]),
            "cdp": node.id if node else None,
            "by": actor,
        },
    )
    if added is None:
        return None
    [item] = await load(conn, system, code=code)
    await audit.record(
        conn,
        "equipment_added",
        actor=actor,
        entity_type="equipment",
        entity_id=where(system, item),
        after={k: getattr(item, k) for k in FIELDS},
        source_ip=source_ip,
    )
    return item


async def save(
    conn: AsyncConnection,
    system: System,
    old: Equipment,
    d: dict[str, Any],
    *,
    actor: str,
    source_ip: str | None = None,
) -> Equipment:
    """Replaces a piece's fields, already checked with ``check_fields``; audited when anything changed."""
    before, after = audit.diff({k: getattr(old, k) for k in FIELDS}, {k: d[k] for k in FIELDS})
    if not after:
        return old
    await conn.execute(
        text("""
        UPDATE equipment SET name = :name, site_id = :site, in_service_from = :in_service_from,
               in_service_to = :in_service_to, notes = :notes, updated_by = :by, updated_at = now()
        WHERE id = :id
    """),
        {
            **{k: d[k] for k in FIELDS if k != "place"},
            "site": _site_id(system, d["place"]),
            "by": actor,
            "id": old.id,
        },
    )
    await audit.record(
        conn,
        "equipment_changed",
        actor=actor,
        entity_type="equipment",
        entity_id=where(system, old),
        before=before,
        after=after,
        source_ip=source_ip,
    )
    [item] = await load(conn, system, code=old.code)
    return item
