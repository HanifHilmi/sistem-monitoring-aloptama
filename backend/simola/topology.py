"""The drawing of a system's topology (FR-REG-010, D:TOPO): what stands where, and what hangs on what.

It is a drawing and nothing else. It connects to nothing, no figure reads it, and no other application gets it. An Admin
can tick equipment in it that is to be checked on the AWOS's own network (``simola.awosnet``). Three kinds of things
stand in it: the system's supporting equipment, what SIMOLA has data of (its sites, AFTN and the
intranet server of the page *Jaringan*), and things that are only drawn.

- Everybody sees the names, the areas and the lines of a drawing an Admin has saved.
- Signed-in users see what each thing is as well, and the equipment that isn't in the drawing yet. Until an Admin has
  saved one the drawing is empty, and everything is among what isn't in it yet.
- Addresses are for Admins only. They are left out here, on the server, and the audit log doesn't repeat them.

Equipment and sites are kept by what never changes, so a new name shows at once. **A piece of equipment has one name**: the
one in the registry is the one in the drawing, and an Admin who renames it here renames it there. Only what isn't equipment
can be called something else here. What no longer exists leaves the drawing, with its lines.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import equipment, records
from simola.auth import audit
from simola.equipment import Equipment, looks_like_address
from simola.registry import Site, System

Role = Literal["public", "viewer", "admin"]
# Of equipment: the computer that checks the AWOS's network, or a device it checks, with or without a problem raised
# when it doesn't answer (FR-NET-005)
Check = Literal["from", "alert", "quiet"]
Icon = Literal[
    "radio", "ap", "camera", "pc", "server", "hub", "ups", "site", "aftn", "cloud", "solar", "sensor", "box"
]
ID = r"^[A-Za-z0-9_-]{1,20}$"
FIXED_NAMES = {
    "aftn": "AFTN",
    "intranet": "Intranet BMKG",
}  # an Admin can give each another name in the drawing
# The picture of a piece of equipment until an Admin chooses another: the first that fits its name or code.
GUESS: tuple[tuple[str, Icon], ...] = (
    (r"ups|baterai|battery", "ups"),
    (r"solar|panel surya", "solar"),
    (r"cam(?!pbell)|kamera", "camera"),
    (r"vpn|starlink|internet|intranet", "cloud"),
    (r"link|access point|wireless", "ap"),
    (r"radio|antenn?a", "radio"),
    (r"hub|switch|router", "hub"),
    (r"client|laptop", "pc"),
    (r"cdp|server|logger", "server"),
    (r"\bpc\b", "pc"),
)

Place = Annotated[int, Field(ge=-5000, le=15000)]


MAX_ADDRESSES = 6  # of one thing


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*", mode="before")
    @classmethod
    def _tidy(cls, v: Any) -> Any:
        """Spaces around a text go, and an empty one is none."""
        return (" ".join(v.split()) or None) if isinstance(v, str) else v


class Area(_Part):
    id: str = Field(pattern=ID)
    kind: Literal["area", "runway"] = "area"
    label: str | None = Field(None, max_length=60)
    left: str | None = Field(None, max_length=6)  # a runway's two ends
    right: str | None = Field(None, max_length=6)
    x: Place
    y: Place
    w: int = Field(ge=40, le=6000)
    h: int = Field(ge=40, le=6000)


class Node(_Part):
    id: str = Field(pattern=ID)
    kind: Literal["equipment", "site", "aftn", "intranet", "free"]
    equipment: int | None = None  # its id, for equipment
    site: str | None = Field(None, max_length=40)  # its slug, for a site
    # none: the one it has in SIMOLA. For equipment a new one, on its way to the registry: a drawing
    # saved since v2.36 holds none
    name: str | None = Field(None, max_length=60)
    icon: Icon
    x: Place
    y: Place
    # one, or several with commas between them: a computer in two networks has two (v2.37)
    address: str | None = Field(None, max_length=400, pattern=r"^[0-9A-Za-z.:/, _-]+$")
    check: Check | None = None  # kept beside the drawing (``Saved.checks``), by the equipment

    @field_validator("address")
    @classmethod
    def _addresses(cls, v: str | None) -> str | None:
        each = list(dict.fromkeys(" ".join(a.split()) for a in (v or "").split(",") if a.strip()))
        if len(each) > MAX_ADDRESSES or any(len(a) > 60 for a in each):
            raise ValueError(f"at most {MAX_ADDRESSES} addresses of 60 characters")
        return ", ".join(each) or None


class Link(_Part):
    id: str = Field(pattern=ID)
    a: str = Field(pattern=ID)
    b: str = Field(pattern=ID)
    # a LAN cable, a wireless LAN, a serial cable, a data radio, a power cable, and a way through a provider's
    # network, such as the internet or a VPN
    type: Literal["cable", "wireless", "serial", "radio", "power", "cloud"] = "cable"


class Drawing(_Part):
    areas: list[Area] = Field(max_length=40)
    nodes: list[Node] = Field(max_length=200)
    links: list[Link] = Field(max_length=400)


@dataclass(frozen=True)
class Saved:
    drawing: Drawing
    version: int
    saved_by: str
    saved_at: datetime
    checks: dict[int, Check] = field(default_factory=dict)  # by the equipment's id


class TopologyChanged(Exception):
    """Somebody else saved the drawing since this one was opened."""


# ------------------------------------------------------------------------------------------ what it names
class Things:
    """A system's equipment and sites, as the drawing names them."""

    def __init__(self, system: System, items: Iterable[Equipment]) -> None:
        self.system = system
        self.items = {e.id: e for e in items}

    def exists(self, n: Node) -> bool:
        if n.kind == "equipment":
            return n.equipment in self.items
        if n.kind == "site":
            return self.system.site_by_slug(n.site or "") is not None
        return self.system.aftn if n.kind == "aftn" else True

    def own_name(self, n: Node) -> str:
        """The name the thing has in SIMOLA; empty for one that is only drawn."""
        if n.kind == "equipment":
            return self.items[n.equipment].name if n.equipment in self.items else ""
        if n.kind == "site":
            site = self.system.site_by_slug(n.site or "")
            return site.name_en if site else ""
        return FIXED_NAMES.get(n.kind, "")

    def name(self, n: Node) -> str:
        return n.name or self.own_name(n)


def new_names(drawing: Drawing) -> dict[int, str]:
    """The equipment a checked drawing gives another name, by its id. RecordError when two boxes of one piece of equipment
    say different names."""
    out: dict[int, str] = {}
    for n in drawing.nodes:
        if n.equipment is not None and n.name is not None and out.setdefault(n.equipment, n.name) != n.name:
            raise records.RecordError("two_names")
    return out


def take_checks(drawing: Drawing) -> dict[int, Check]:
    """The ticks of a checked drawing by equipment, taken out of its boxes. RecordError when they can't work together.
    Two boxes of one piece of equipment have the same tick; if they differ, the one that says more counts."""
    from simola import awosnet  # it reads drawings itself

    out: dict[int, Check] = {}
    addresses: dict[int, list[str | None]] = {}
    for n in drawing.nodes:
        if n.equipment is not None:
            addresses.setdefault(n.equipment, []).append(n.address)
            ranked = [c for c in ("from", "alert", "quiet") if c in (n.check, out.get(n.equipment))]
            if ranked:
                out[n.equipment] = ranked[0]
        n.check = None
    if sum(c == "from" for c in out.values()) > 1:
        raise records.RecordError("check_one_from")
    for i, c in out.items():
        asked = awosnet.asked_at(addresses[i], awosnet.off_limits())
        if c != "from" and asked is None:
            raise records.RecordError("check_needs_address")
        if c != "from" and asked is not None and asked[0] == "computer" and "from" not in out.values():
            raise records.RecordError("check_needs_from")
    return out


def guess_icon(item: Equipment) -> Icon:
    said = f"{item.name} {item.code}".lower()
    return next((icon for pattern, icon in GUESS if re.search(pattern, said)), "box")


def present(drawing: Drawing, things: Things) -> Drawing:
    """The drawing without what no longer exists, and without the lines that led to it."""
    nodes = [n for n in drawing.nodes if things.exists(n)]
    known = {n.id for n in nodes}
    return Drawing(
        areas=drawing.areas,
        nodes=nodes,
        links=[link for link in drawing.links if link.a in known and link.b in known],
    )


def checked(drawing: Drawing, things: Things) -> Drawing:
    """The drawing as it is saved, or RecordError with the screens' code. Names, area labels and runway ends are public,
    so none may look like an address."""
    ids = [a.id for a in drawing.areas] + [n.id for n in drawing.nodes]
    if len(set(ids)) != len(ids) or len({x.id for x in drawing.links}) != len(drawing.links):
        raise records.RecordError("invalid_drawing")
    if any(x.a not in ids or x.b not in ids or x.a == x.b for x in drawing.links):
        raise records.RecordError("invalid_drawing")
    clean = present(drawing, things)
    for n in clean.nodes:
        if n.kind != "equipment":
            n.equipment = None
        if n.kind != "site":
            n.site = None
        if n.kind == "free" and not n.name:
            raise records.RecordError("name_required")
        if n.name == things.own_name(n):
            n.name = None  # so that it follows a new name
        if looks_like_address(things.name(n)):
            raise records.RecordError("name_is_address")
    for a in clean.areas:
        if a.kind == "area":
            a.left = a.right = None
        if any(looks_like_address(v) for v in (a.label, a.left, a.right) if v):
            raise records.RecordError("name_is_address")
    seen: set[tuple[Any, ...]] = set()
    links = []
    for link in clean.links:  # the same line twice is one line
        key = (*sorted((link.a, link.b)), link.type)
        if key not in seen:
            seen.add(key)
            links.append(link)
    clean.links = links
    return clean


# ------------------------------------------------------------------------------------------ what each role gets
def _equipment_view(item: Equipment, parts: dict[int, list[Any]], today: date) -> dict[str, Any]:
    return {
        "id": item.id,
        "code": item.code,
        "name": item.name,
        "place": item.place,
        "place_name": item.place_name,
        "cdp": item.cdp,
        "in_service": records.in_service_on(item, today),
        "parts": len(parts.get(item.id, [])),
    }


def _waiting(
    drawing: Drawing, things: Things, parts: dict[int, list[Any]], today: date
) -> list[dict[str, Any]]:
    """What could stand in the drawing and doesn't: equipment in service, sites, AFTN and the intranet server."""
    system = things.system
    placed = {(n.kind, n.equipment or n.site) for n in drawing.nodes}
    out: list[dict[str, Any]] = [
        {
            "kind": "equipment",
            "name": e.name,
            "icon": guess_icon(e),
            "site": None,
            "equipment": _equipment_view(e, parts, today),
        }
        for e in things.items.values()
        if ("equipment", e.id) not in placed and records.in_service_on(e, today)
    ]

    def measured(kind: str, name: str, site: Site | None = None) -> dict[str, Any]:
        icon = {"site": "site", "aftn": "aftn"}.get(kind, "server")
        return {"kind": kind, "name": name, "icon": icon, "site": site and site.slug, "equipment": None}

    out += [measured("site", s.name_en, s) for s in system.sites if ("site", s.slug) not in placed]
    out += [
        measured(kind, name)
        for kind, name in FIXED_NAMES.items()
        # the station's one intranet and its AFTN belong to the system that uses them
        if system.aftn and (kind, None) not in placed
    ]
    return out


def view(
    things: Things, saved: Saved | None, role: Role, today: date, parts: dict[int, list[Any]] | None = None
) -> dict[str, Any]:
    """GET /systems/{code}/topology for one role. Each role's answer is built from what it may see; nothing is taken out
    of a fuller one."""
    system = things.system
    out: dict[str, Any] = {"system": system.code, "saved": saved is not None}
    nodes: list[dict[str, Any]]
    d = present(saved.drawing, things) if saved else Drawing(areas=[], nodes=[], links=[])
    if role == "public":
        nodes = [
            {
                "id": n.id,
                "name": equipment.public_name(things.name(n)),
                "icon": n.icon,
                "x": n.x,
                "y": n.y,
            }
            for n in d.nodes
        ]
    else:
        nodes = [
            {
                "id": n.id,
                "kind": n.kind,
                "name": things.name(n),
                "own_name": things.own_name(n)
                or None,  # what SIMOLA calls it; the drawing of a site may say otherwise
                "icon": n.icon,
                "x": n.x,
                "y": n.y,
                "site": n.site,
                "equipment": _equipment_view(things.items[n.equipment], parts or {}, today)
                if n.equipment is not None
                else None,
                "check": saved.checks.get(n.equipment) if saved and n.equipment is not None else None,
            }
            | ({"address": n.address} if role == "admin" else {})
            for n in d.nodes
        ]
        out |= {
            "saved_at": saved.saved_at if saved else None,
            "tray": _waiting(d, things, parts or {}, today),
        }
        if role == "admin":
            out |= {"version": saved.version if saved else 0, "saved_by": saved.saved_by if saved else None}
    return out | {
        "areas": [a.model_dump() for a in d.areas],
        "nodes": nodes,
        "links": [link.model_dump() for link in d.links],
    }


# ------------------------------------------------------------------------------------------ the database
async def load(conn: AsyncConnection, system: System, *, lock: bool = False) -> Saved | None:
    row = (
        await conn.execute(
            text(f"""
            SELECT drawing, version, saved_by, saved_at, checks FROM topology WHERE system_id = :s
            {"FOR UPDATE" if lock else ""}
        """),
            {"s": system.id},
        )
    ).first()
    if row is None:
        return None
    drawing, checks = (json.loads(v) if isinstance(v, str) else v for v in (row.drawing, row.checks))
    return Saved(
        Drawing.model_validate(drawing),
        row.version,
        row.saved_by,
        row.saved_at,
        {int(i): c for i, c in checks.items()},
    )


async def read(conn: AsyncConnection, system: System, role: Role, today: date) -> dict[str, Any]:
    items = await equipment.load(conn, system)
    parts = (
        await records.parts_of(conn, [e.id for e in items], owner="equipment") if role != "public" else None
    )
    return view(Things(system, items), await load(conn, system), role, today, parts)


def changes(
    before: Drawing,
    after: Drawing,
    things: Things,
    then: Things | None = None,
    ticks: tuple[dict[int, Check], dict[int, Check]] = ({}, {}),
) -> tuple[dict[str, Any], dict[str, Any]]:
    """What the audit log keeps of a save, as (before, after): names, and how many. Never an address. ``then`` is what
    everything was called before, when the save renamed equipment, and ``ticks`` what was checked before and is now."""
    then = then or things
    old, new = ({n.id: n for n in d.nodes} for d in (before, after))
    both = [(old[i], n) for i, n in new.items() if i in old]

    def counts(d: Drawing) -> dict[str, Any]:
        return {"things": len(d.nodes), "areas": len(d.areas), "links": len(d.links)}

    was, now = audit.diff(counts(before), counts(after))
    more = {
        "added": sorted(things.name(n) for i, n in new.items() if i not in old),
        "taken_out": sorted(then.name(n) or "?" for i, n in old.items() if i not in new),
        "renamed": sorted(
            {f"{then.name(a)} → {things.name(b)}" for a, b in both if then.name(a) != things.name(b)}
        ),
        "moved": sum((a.x, a.y) != (b.x, b.y) for a, b in both),
        "addresses_changed": sum(a.address != b.address for a, b in both)
        + sum(n.address is not None for i, n in new.items() if i not in old),
    }
    for i, item in things.items.items():
        if ticks[0].get(i) != ticks[1].get(i):
            was[f"check {item.name}"] = ticks[0].get(i)
            now[f"check {item.name}"] = ticks[1].get(i)
    return was, now | {k: v for k, v in more.items() if v}


async def save(
    conn: AsyncConnection,
    system: System,
    drawing: Drawing,
    version: int,
    *,
    actor: str,
    source_ip: str | None = None,
) -> None:
    """Saves the drawing that began from ``version`` (0: from none), and gives equipment the new names in it. RecordError
    when it can't be saved as it is, TopologyChanged when somebody else saved one meanwhile."""
    then = things = Things(system, await equipment.load(conn, system))
    after = checked(drawing, things)
    names = new_names(after)
    checks = take_checks(after)
    saved = await load(conn, system, lock=True)
    if (saved.version if saved else 0) != version:
        raise TopologyChanged
    before = present(saved.drawing, things) if saved else Drawing(areas=[], nodes=[], links=[])
    checked_before = {i: c for i, c in saved.checks.items() if i in things.items} if saved else {}
    if saved is not None and before == after and not names and checks == checked_before:
        return
    if names:
        for item_id, name in names.items():
            await equipment.rename(conn, system, item_id, name, actor=actor, source_ip=source_ip)
        things = Things(system, await equipment.load(conn, system))
        for n in after.nodes:
            if n.kind == "equipment":
                n.name = None
    written = await conn.execute(
        text("""
        INSERT INTO topology (system_id, drawing, version, saved_by, checks)
        VALUES (:s, CAST(:d AS jsonb), 1, :by, CAST(:checks AS jsonb))
        ON CONFLICT (system_id) DO UPDATE
        SET drawing = excluded.drawing, version = topology.version + 1, saved_by = excluded.saved_by, saved_at = now(),
            checks = excluded.checks
        WHERE topology.version = :v
    """),
        {
            "s": system.id,
            "d": after.model_dump_json(exclude_none=True),
            "by": actor,
            "v": version,
            "checks": json.dumps(checks),
        },
    )
    if written.rowcount != 1:  # two first saves at the same moment
        raise TopologyChanged
    was, now = changes(before, after, things, then, (checked_before, checks))
    await audit.record(
        conn,
        "topology_saved",
        actor=actor,
        entity_type="topology",
        entity_id=system.code,
        before=was,
        after=now,
        source_ip=source_ip,
    )
