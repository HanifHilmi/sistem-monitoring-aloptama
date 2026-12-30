"""The station's supporting equipment: servers, computers, links and power (FR-REG-008, D:EQUIP).

It is a list of its own beside the registry. Nothing here is ever counted: the figures, laik operasi and the Problems
panel read components only. Each piece has part records like a sensor's (``simola.records``). Signed-in users only,
except for the name of what an Admin put in the drawing of the topology (``simola.topology``).

Everything about it can be corrected, its code too, and it can be deleted. Links with an earlier code keep working; other
applications go by the id, which never changes.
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
# A network address in a name: names can be public, in the drawing of the topology (FR-REG-010).
ADDRESS = re.compile(
    r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?!\d)"  # a whole one
    r"|(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}(?!\d)"  # the start of a private one
    r"|(?<![0-9a-f])(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}(?![0-9a-f])"  # of a network card
    r"|\w+://",
    re.IGNORECASE,
)
# What an Admin can change, besides the code. Which computer SIMOLA reads from comes with the import.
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
    former_codes: tuple[str, ...] = ()


def looks_like_address(name: str) -> bool:
    return ADDRESS.search(name) is not None


def public_name(name: str) -> str:
    """The name without an address that got into it before such names were refused."""
    return ADDRESS.sub("…", name)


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
    """The code as it would be saved, or RecordError with the screens' code."""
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
    if looks_like_address(d["name"]):
        raise records.RecordError("name_is_address")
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
    """A system's equipment in the order it was added, or the one with that code, now or before."""
    one = "AND (e.code = :code OR :code = ANY(e.former_codes))" if code is not None else ""
    rows = await conn.execute(
        text(f"""
        SELECT e.id, e.code, e.name, e.site_id, n.code AS cdp, e.in_service_from, e.in_service_to, e.notes,
               e.former_codes
        FROM equipment e LEFT JOIN cdp_node n ON n.id = e.cdp_id
        WHERE e.system_id = :s {one}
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
                former_codes=tuple(r["former_codes"]),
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
            "id": e.id,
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


async def _take_code(conn: AsyncConnection, system: System, item_id: int, code: str) -> None:
    """A code in use no longer leads to the equipment that had it before."""
    await conn.execute(
        text("""
        UPDATE equipment SET former_codes = array_remove(former_codes, :code)
        WHERE system_id = :s AND id <> :id AND :code = ANY(former_codes)
    """),
        {"s": system.id, "id": item_id, "code": code},
    )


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
    await _take_code(conn, system, added, code)
    [item] = await load(conn, system, code=code)
    await audit.record(
        conn,
        "equipment_added",
        actor=actor,
        entity_type="equipment",
        entity_id=where(system, item),
        after={k: getattr(item, k) for k in ("code", *FIELDS)},
        source_ip=source_ip,
    )
    return item


async def save(
    conn: AsyncConnection,
    system: System,
    old: Equipment,
    code: str,
    d: dict[str, Any],
    *,
    actor: str,
    source_ip: str | None = None,
) -> Equipment | None:
    """Replaces a piece's code and fields, already checked with ``check_code`` and ``check_fields``; audited when
    anything changed. Its earlier codes still lead to it. None when other equipment has the code."""
    new = {"code": code} | {k: d[k] for k in FIELDS}
    before, after = audit.diff({k: getattr(old, k) for k in new}, new)
    if not after:
        return old
    former = old.former_codes
    if code != old.code:
        if await conn.scalar(
            text("SELECT 1 FROM equipment WHERE system_id = :s AND code = :code"),
            {"s": system.id, "code": code},
        ):
            return None
        await _take_code(conn, system, old.id, code)
        former = (*(c for c in former if c != code), old.code)
    await conn.execute(
        text("""
        UPDATE equipment SET code = :code, former_codes = :former, name = :name, site_id = :site,
               in_service_from = :in_service_from, in_service_to = :in_service_to, notes = :notes, updated_by = :by,
               updated_at = now()
        WHERE id = :id
    """),
        {
            **{k: d[k] for k in FIELDS if k != "place"},
            "code": code,
            "former": list(former),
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
    [item] = await load(conn, system, code=code)
    return item


async def rename(
    conn: AsyncConnection,
    system: System,
    item_id: int,
    name: str,
    *,
    actor: str,
    source_ip: str | None = None,
) -> None:
    """Gives a piece another name, already checked, and changes nothing else about it; audited."""
    item = next((e for e in await load(conn, system, lock=True) if e.id == item_id), None)
    if item is not None:
        fields = {k: getattr(item, k) for k in FIELDS} | {"name": name}
        await save(conn, system, item, item.code, fields, actor=actor, source_ip=source_ip)


async def delete(
    conn: AsyncConnection, system: System, old: Equipment, *, actor: str, source_ip: str | None = None
) -> None:
    """Deletes a piece with every part it ever had, or RecordError. The audit log keeps them all, one entry each."""
    if old.cdp is not None:
        raise records.RecordError("equipment_is_read")
    parts = await records.parts_of(conn, [old.id], removed=True, owner="equipment")
    await conn.execute(text("DELETE FROM component_part WHERE equipment_id = :id"), {"id": old.id})
    await conn.execute(text("DELETE FROM equipment WHERE id = :id"), {"id": old.id})
    before = [("part_deleted", records.part_audit_view(p)) for p in parts[old.id]]
    before.append(("equipment_deleted", {k: getattr(old, k) for k in ("code", *FIELDS)}))
    for action, gone in before:
        await audit.record(
            conn,
            action,
            actor=actor,
            entity_type="equipment",
            entity_id=where(system, old),
            before=gone,
            source_ip=source_ip,
        )
