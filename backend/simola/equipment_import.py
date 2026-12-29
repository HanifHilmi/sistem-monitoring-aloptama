"""Loads the station's supporting equipment from a private file (FR-REG-008, D:EQUIP).

`simola import-equipment <file.json> --actor <name>` takes a JSON document:

    {"equipment": [{"system": "WIDN-CAT3", "code": "UPS", "name": "UPS", "place": "server", "notes": "...",
                    "parts": [{"role": "Main unit", "model": "...", "serial_number": "..."}]}, ...]}

- ``place`` is a site's slug, or ``server`` for what stands at no site.
- ``cdp`` names the computer SIMOLA reads from (``cdp_node.code``), for equipment that is one. Only this import sets
  it, and such equipment can't be ended in the screens.
- Equipment whose code the system has, or had before it was changed, stays as it is: a second run of the same file
  undoes no change made in the screens. Only what was deleted since comes back. Its ``parts`` are written like those of
  ``import-records``.
- Everything is checked first, with the same rules as the Admin screens; one refusal stops the whole import and nothing
  is written. Every change is audited under ``actor``.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import equipment, records
from simola.core.timeutil import floor_minute
from simola.records_import import ImportRefused, PartEntry, _blank, part_fields, write_part
from simola.registry import System


class EquipmentEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    system: str
    code: str
    name: str | None = Field(None, max_length=60)
    place: str | None = None
    cdp: str | None = None
    in_service_from: AwareDatetime | None = None
    in_service_to: AwareDatetime | None = None
    notes: str | None = Field(None, max_length=500)
    parts: list[PartEntry] = []

    @field_validator("*", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> Any:
        return _blank(v)


class EquipmentDoc(BaseModel):
    model_config = ConfigDict(extra="forbid")

    equipment: list[EquipmentEntry] = Field(min_length=1)


def _checked(e: EquipmentEntry, system: System, types: set[str], today: dt.date) -> dict[str, Any]:
    """The entry's fields as they are saved, or RecordError."""
    equipment.check_code(e.code, types)
    if e.cdp is not None and system.cdp_by_code(e.cdp) is None:
        raise records.RecordError("unknown_cdp")
    d: dict[str, Any] = {k: getattr(e, k) for k in equipment.FIELDS}
    d["name"] = " ".join((e.name or "").split())
    for k in ("in_service_from", "in_service_to"):
        d[k] = floor_minute(d[k].astimezone(dt.UTC)) if d[k] else None
    equipment.check_fields(system, d, cdp=e.cdp)
    for part in e.parts:
        records.check_installed(part.installed_on, today)
    return d


async def run_import(
    conn: AsyncConnection, systems: list[System], doc: EquipmentDoc, *, actor: str, today: dt.date
) -> dict[str, int]:
    """Checks every entry, then writes. Raises ImportRefused (nothing written) when any entry is refused."""
    types = set((await conn.scalars(text("SELECT code FROM component_type"))).all())
    by_code = {s.code: s for s in systems}
    problems: list[str] = []
    checked: list[tuple[System, EquipmentEntry, dict[str, Any]]] = []
    seen: set[tuple[str, str]] = set()
    for e in doc.equipment:
        label = f"{e.system}:{e.code}"
        system = by_code.get(e.system)
        if system is None:
            problems.append(f"{label}: unknown system")
            continue
        for kind, value in (("code", e.code), ("cdp", e.cdp)):
            if value is not None and (key := (f"{e.system} {kind}", value)) in seen:
                problems.append(f"{label}: the file names {kind} {value} twice")
            elif value is not None:
                seen.add(key)
        try:
            checked.append((system, e, _checked(e, system, types, today)))
        except records.RecordError as exc:
            problems.append(f"{label}: {exc.code}")
    if problems:
        raise ImportRefused(problems)

    out = {
        "equipment_added": 0,
        "equipment_unchanged": 0,
        "parts_added": 0,
        "parts_changed": 0,
        "parts_unchanged": 0,
    }
    for system, e, d in checked:
        known = await equipment.load(conn, system, code=e.code, lock=True)
        item = known[0] if known else await equipment.add(conn, system, e.code, d, actor=actor, cdp=e.cdp)
        if item is None:  # added in the screens this very moment
            raise ImportRefused([f"{e.system}:{e.code}: code_taken"])
        out["equipment_unchanged" if known else "equipment_added"] += 1
        for part in e.parts:
            out[await write_part(conn, equipment.owner(system, item), part_fields(part), actor=actor)] += 1
    return out
