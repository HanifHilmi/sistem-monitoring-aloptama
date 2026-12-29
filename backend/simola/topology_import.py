"""Loads the drawing of a system's topology from a private file (FR-REG-010, D:TOPO).

`simola import-topology <file.json> --actor <name>` takes a JSON document:

    {"system": "WIDN-CAT3",
     "areas": [{"label": "Server & Client", "x": 60, "y": 290, "w": 680, "h": 290},
               {"kind": "runway", "left": "22", "right": "04", "x": 40, "y": 20, "w": 1480, "h": 80}],
     "things": [{"key": "s22", "site": "rwy22", "x": 230, "y": 190},
                {"key": "cdp1", "equipment": "CDP1", "icon": "server", "x": 690, "y": 730},
                {"key": "aftn", "kind": "aftn", "x": 1410, "y": 510},
                {"key": "hub", "name": "Hub", "icon": "hub", "x": 690, "y": 605}],
     "links": [["s22", "hub"], ["hub", "cdp1", "radio"]]}

- ``x`` and ``y`` of a thing are its middle. Equipment goes by its code; a thing without ``equipment``, ``site`` or
  ``kind`` is only drawn. ``name`` gives equipment another name in the drawing.
- A system that has a saved drawing keeps it, unless ``--replace`` is given.
- The same rules hold as for a drawing saved in the screens, and one refusal stops the import. The save is audited under
  ``actor``.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import equipment, topology
from simola.records import RecordError
from simola.records_import import ImportRefused
from simola.registry import System


class AreaEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["area", "runway"] = "area"
    label: str | None = None
    left: str | None = None
    right: str | None = None
    x: int
    y: int
    w: int
    h: int


class ThingEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(pattern=topology.ID)
    kind: Literal["aftn", "intranet"] | None = None
    equipment: str | None = None
    site: str | None = None
    name: str | None = None
    icon: topology.Icon | None = None
    x: int
    y: int
    address: str | None = None


class TopologyDoc(BaseModel):
    model_config = ConfigDict(extra="forbid")

    system: str
    areas: list[AreaEntry]
    things: list[ThingEntry] = Field(min_length=1)
    links: list[tuple[str, str] | tuple[str, str, str]]


def drawing_of(doc: TopologyDoc, system: System, items: list[equipment.Equipment]) -> topology.Drawing:
    """The document as a drawing, or ImportRefused with everything it names that isn't there."""
    by_code = {c: e for e in items for c in e.former_codes} | {e.code: e for e in items}
    problems: list[str] = []
    nodes: list[dict[str, Any]] = []
    for t in doc.things:
        if sum(x is not None for x in (t.kind, t.equipment, t.site)) > 1:
            problems.append(f"{t.key}: give one of kind, equipment and site")
            continue
        node: dict[str, Any] = {"id": t.key, "name": t.name, "x": t.x, "y": t.y, "address": t.address}
        if t.equipment is not None:
            item = by_code.get(t.equipment)
            if item is None:
                problems.append(f"{t.key}: no equipment {t.equipment}")
                continue
            node |= {"kind": "equipment", "equipment": item.id, "icon": t.icon or topology.guess_icon(item)}
        elif t.site is not None:
            if system.site_by_slug(t.site) is None:
                problems.append(f"{t.key}: no site {t.site}")
                continue
            node |= {"kind": "site", "site": t.site, "icon": t.icon or "site"}
        else:
            usual = {"aftn": "aftn", "intranet": "server"}.get(t.kind or "", "box")
            node |= {"kind": t.kind or "free", "icon": t.icon or usual}
        nodes.append(node)
    keys = {t.key for t in doc.things}
    for link in doc.links:
        problems += [f"line {link[0]} - {link[1]}: no thing {end}" for end in link[:2] if end not in keys]
    if problems:
        raise ImportRefused(problems)
    try:
        return topology.Drawing.model_validate(
            {
                "areas": [{"id": f"a{i}", **a.model_dump()} for i, a in enumerate(doc.areas, 1)],
                "nodes": nodes,
                "links": [
                    {"id": f"l{i}", "a": x[0], "b": x[1], "type": x[2] if len(x) == 3 else "cable"}
                    for i, x in enumerate(doc.links, 1)
                ],
            }
        )
    except ValidationError as exc:
        # where it is wrong, without the value: an address could be in it
        raise ImportRefused(
            [f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors(include_input=False)]
        ) from exc


async def run_import(
    conn: AsyncConnection, systems: list[System], doc: TopologyDoc, *, actor: str, replace: bool
) -> dict[str, int]:
    system = next((s for s in systems if s.code == doc.system), None)
    if system is None:
        raise ImportRefused([f"{doc.system}: unknown system"])
    drawing = drawing_of(doc, system, await equipment.load(conn, system))
    saved = await topology.load(conn, system)
    if saved is not None and not replace:
        raise ImportRefused(
            [f"{doc.system}: has a saved drawing already; --replace puts this one in its place"]
        )
    try:
        await topology.save(conn, system, drawing, saved.version if saved else 0, actor=actor)
    except RecordError as exc:
        raise ImportRefused([f"{doc.system}: {exc.code}"]) from exc
    except topology.TopologyChanged as exc:
        raise ImportRefused([f"{doc.system}: somebody saved a drawing at this moment"]) from exc
    return {"areas": len(drawing.areas), "things": len(drawing.nodes), "links": len(drawing.links)}
