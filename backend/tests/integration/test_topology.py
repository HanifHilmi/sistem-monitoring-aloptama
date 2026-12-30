"""The drawing of a system's topology against a real database (FR-REG-010, D:TOPO). All names and addresses are made up."""

from __future__ import annotations

import argparse
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola.api.deps import clear_registry_cache
from simola.cli import _cmd_import_topology
from tests.integration.browser import Browser, _add_user

pytestmark = pytest.mark.integration

PAGE = "/api/v1/systems/WIDN-CAT3/topology"
SAVE = "/api/v1/admin/topology"
ADMIN = "/api/v1/admin/equipment"
SECRET = "192.0.2.17"
TOP = {"place": "server", "in_service_from": None, "in_service_to": None, "notes": "a note"}


class Admin(Browser):
    audited = 0


async def _user(engine: AsyncEngine, name: str, role: str) -> None:
    async with engine.connect() as conn:
        known = await conn.scalar(text("SELECT 1 FROM app_user WHERE username = :u"), {"u": name})
    if not known:
        await _add_user(engine, name, role)


@pytest_asyncio.fixture
async def admin(engine: AsyncEngine) -> AsyncIterator[Admin]:
    await _user(engine, "topo-admin", "admin")
    b = Admin()
    async with b:
        assert (await b.login("topo-admin")).status_code == 200
        async with engine.connect() as conn:
            b.audited = int(await conn.scalar(text("SELECT coalesce(max(id), 0) FROM audit_event")) or 0)
        for code, name in (("TOPO-1", "Test server"), ("TOPO-2", "Test box")):
            assert (await b.send("POST", ADMIN, TOP | {"code": code, "name": name})).status_code == 201
        yield b
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM topology"))
        await conn.execute(text("DELETE FROM equipment"))
    clear_registry_cache()


@pytest_asyncio.fixture
async def viewer(engine: AsyncEngine) -> AsyncIterator[Browser]:
    await _user(engine, "topo-viewer", "viewer")
    async with Browser() as b:
        assert (await b.login("topo-viewer")).status_code == 200
        yield b


def _body(v: dict[str, Any], **change: Any) -> dict[str, Any]:
    """What the page sends to save the drawing it was given."""
    keep = ("id", "kind", "site", "icon", "x", "y", "address")
    nodes = [
        {k: n[k] for k in keep}
        | {"equipment": n["equipment"] and n["equipment"]["id"]}
        | {"name": n["name"] if n["name"] != n["own_name"] else None}
        for n in v["nodes"]
    ]
    return {"version": v["version"], "areas": v["areas"], "nodes": nodes, "links": v["links"]} | change


async def _all_placed(admin: Admin) -> dict[str, Any]:
    """The first drawing of an Admin who puts everything that waits into it."""
    v = (await admin.get(PAGE)).json()
    assert v["nodes"] == [] and v["version"] == 0
    v["nodes"] = [
        w | {"id": f"n{i}", "x": 100 * i, "y": 100, "own_name": w["name"], "address": None}
        for i, w in enumerate(v["tray"], 1)
    ]
    return v


async def _audit(admin: Admin) -> list[dict[str, Any]]:
    events = (await admin.get("/api/v1/admin/audit?action=topology_saved")).json()["events"]
    return [e for e in events if e["id"] > admin.audited]


async def test_a_drawing_is_saved_and_everybody_gets_what_they_may_see(admin: Admin, viewer: Browser) -> None:
    first = await _all_placed(admin)
    assert (first["saved"], first["areas"], first["links"]) == (False, [], [])
    assert {"Test server", "Test box", "Runway 04"} <= {n["name"] for n in first["nodes"]}
    async with Browser() as visitor:
        before = (await visitor.get(PAGE)).json()
        assert (before["saved"], before["nodes"], before["areas"]) == (False, [], [])  # no name before a save
        assert (await visitor.get("/api/v1/systems/WIDN-CAT3")).json()["topology"] is False

        body = _body(first)
        [server, box] = [n for n in body["nodes"] if n["kind"] == "equipment"]
        server["address"] = SECRET
        body["nodes"] = [n for n in body["nodes"] if n is not box]  # left out: it waits in the tray
        hub = {"id": "hub", "kind": "free", "name": "Test hub", "icon": "hub", "x": 900, "y": 900}
        body["nodes"].append(hub)
        body["links"] = [{"id": "l1", "a": server["id"], "b": "hub", "type": "radio"}]
        saved = await admin.send("PUT", SAVE, body)
        assert saved.status_code == 200, saved.text
        assert (saved.json()["saved"], saved.json()["version"]) == (True, 1)
        assert (await admin.get(PAGE)).json() == saved.json()

        seen = await visitor.get(PAGE)
        assert set(seen.json()) == {"system", "saved", "areas", "nodes", "links"}
        assert all(set(n) == {"id", "name", "icon", "x", "y"} for n in seen.json()["nodes"])
        assert "Test hub" in seen.text and "Test server" in seen.text
        for hidden in (SECRET, "address", "TOPO-1", "Test box", "a note", "topo-admin"):
            assert hidden not in seen.text, hidden
        # the menus know at once that this system has one, and only this system
        shown = {s["code"]: s["topology"] for s in (await visitor.get("/api/v1/registry")).json()}
        assert shown["WIDN-CAT3"] is True and not any(v for k, v in shown.items() if k != "WIDN-CAT3")

    read = await viewer.get(PAGE)
    assert SECRET not in read.text and "address" not in read.text and "version" not in read.json()
    assert [t["name"] for t in read.json()["tray"] if t["kind"] == "equipment"] == ["Test box"]
    [event] = await _audit(admin)
    assert (event["entity_type"], event["entity_id"]) == ("topology", "WIDN-CAT3")
    assert "Test hub" in event["after"]["added"] and event["after"]["addresses_changed"] == 1
    assert SECRET not in json.dumps(event)


async def test_the_later_of_two_saves_is_refused(admin: Admin) -> None:
    first = await _all_placed(admin)
    assert (await admin.send("PUT", SAVE, _body(first))).json()["version"] == 1
    late = await admin.send("PUT", SAVE, _body(first))
    assert (late.status_code, late.json()["code"]) == (409, "topology_changed")
    now = (await admin.get(PAGE)).json()
    assert (await admin.send("PUT", SAVE, _body(now))).json()[
        "version"
    ] == 1  # nothing changed: no new version
    assert len(await _audit(admin)) == 1
    moved = _body(now)
    moved["nodes"][0]["x"] += 10
    assert (await admin.send("PUT", SAVE, moved)).json()["version"] == 2
    assert (await _audit(admin))[0]["after"] == {"moved": 1}


async def test_only_an_admin_saves_and_only_a_drawing(admin: Admin, viewer: Browser) -> None:
    body = _body((await admin.get(PAGE)).json())
    async with Browser() as visitor:
        assert (await visitor.send("PUT", SAVE, body)).status_code == 401
    assert (await viewer.send("PUT", SAVE, body)).status_code == 403
    assert (await admin.send("PUT", SAVE, body, csrf=False)).status_code == 403
    assert (await admin.send("PUT", f"{SAVE}?system=NOPE", body)).status_code == 404
    named = {"id": "x", "kind": "free", "name": f"Hub {SECRET}", "icon": "hub", "x": 0, "y": 0}
    r = await admin.send("PUT", SAVE, body | {"nodes": [named]})
    assert (r.status_code, r.json()["code"]) == (422, "name_is_address")
    assert (await admin.send("PUT", SAVE, body | {"html": "x"})).status_code == 422
    r = await admin.send("POST", ADMIN, TOP | {"code": "TOPO-3", "name": f"PC {SECRET}"})
    assert (r.status_code, r.json()["code"]) == (422, "name_is_address")  # its name could become public
    assert (await admin.get(PAGE)).json()["saved"] is False


async def test_deleted_equipment_leaves_the_drawing_and_a_new_name_shows(admin: Admin) -> None:
    body = _body(await _all_placed(admin))
    [server, box] = [n["id"] for n in body["nodes"] if n["kind"] == "equipment"]
    body["links"] = [{"id": "l1", "a": server, "b": box, "type": "cable"}]
    assert (await admin.send("PUT", SAVE, body)).status_code == 200
    await admin.send("PUT", f"{ADMIN}/TOPO-1", TOP | {"name": "New server"})
    await admin.send("DELETE", f"{ADMIN}/TOPO-2")
    async with Browser() as visitor:
        v = (await visitor.get(PAGE)).json()
    names = [n["name"] for n in v["nodes"]]
    assert "New server" in names and "Test server" not in names and "Test box" not in names
    assert v["links"] == []
    # a page opened before the deletion can still be saved: what is gone is left out
    late = await admin.send("PUT", SAVE, body | {"version": 1})
    assert late.status_code == 200, late.text
    assert box not in [n["id"] for n in late.json()["nodes"]]


async def test_a_new_name_in_the_drawing_is_the_new_name_of_the_equipment(admin: Admin) -> None:
    first = (await admin.send("PUT", SAVE, _body(await _all_placed(admin)))).json()

    def named(v: dict[str, Any], code: str) -> list[dict[str, Any]]:
        return [n for n in v["nodes"] if n["equipment"] and n["equipment"]["code"] == code]

    async def registry() -> dict[str, tuple[str, str]]:
        items = (await admin.get("/api/v1/systems/WIDN-CAT3/equipment")).json()
        return {e["code"]: (e["name"], e["notes"]) for e in items}

    body = _body(first)
    [box] = named(first, "TOPO-1")
    [mine] = [n for n in body["nodes"] if n["id"] == box["id"]]
    mine["name"] = "Radio 9"
    body["nodes"].append(mine | {"id": "twin", "x": 900})  # the same equipment, drawn twice
    saved = await admin.send("PUT", SAVE, body)
    assert saved.status_code == 200, saved.text
    assert {(n["name"], n["own_name"]) for n in named(saved.json(), "TOPO-1")} == {("Radio 9", "Radio 9")}
    assert await registry() == {"TOPO-1": ("Radio 9", "a note"), "TOPO-2": ("Test box", "a note")}
    assert (await _audit(admin))[0]["after"]["renamed"] == ["Test server → Radio 9"]
    changed = (await admin.get("/api/v1/admin/audit?action=equipment_changed")).json()["events"][0]
    assert (changed["before"], changed["after"]) == ({"name": "Test server"}, {"name": "Radio 9"})

    # a page that was opened before somebody renames it in the registry doesn't bring the old name back
    now = saved.json()
    await admin.send("PUT", f"{ADMIN}/TOPO-1", TOP | {"name": "Radio 10"})
    late = _body(now)
    late["nodes"][0]["x"] += 10
    assert {n["name"] for n in named((await admin.send("PUT", SAVE, late)).json(), "TOPO-1")} == {"Radio 10"}

    # two names for one piece are refused, and nothing is saved, not even the other new name
    now = (await admin.get(PAGE)).json()
    body = _body(now)
    for n, name in zip(
        [n for n in body["nodes"] if n["equipment"] == box["equipment"]["id"]], "AB", strict=True
    ):
        n["name"] = f"Radio {name}"
    [other] = named(now, "TOPO-2")
    next(n for n in body["nodes"] if n["id"] == other["id"])["name"] = "Another box"
    r = await admin.send("PUT", SAVE, body)
    assert (r.status_code, r.json()["code"]) == (422, "two_names")
    assert (await registry())["TOPO-2"][0] == "Test box" and (await admin.get(PAGE)).json() == now


async def test_an_empty_drawing_puts_no_page_into_the_public_menu(admin: Admin) -> None:
    body = _body((await admin.get(PAGE)).json())
    assert (await admin.send("PUT", SAVE, body)).json()["saved"] is True
    async with Browser() as visitor:
        shown = (await visitor.get("/api/v1/registry")).json()
    assert not any(s["topology"] for s in shown)


async def test_a_prepared_drawing_is_loaded_once(
    admin: Admin, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    doc = {
        "system": "WIDN-CAT3",
        "areas": [{"label": "Room", "x": 0, "y": 0, "w": 500, "h": 300}],
        "things": [
            {"key": "srv", "equipment": "TOPO-1", "x": 100, "y": 100},
            {"key": "s04", "site": "04", "x": 300, "y": 100},
        ],
        "links": [["s04", "srv", "radio"]],
    }
    path = tmp_path / "drawing.json"

    async def run(**more: Any) -> int:
        path.write_text(json.dumps(doc))
        flags = {"dry_run": False, "replace": False} | more
        return await _cmd_import_topology(argparse.Namespace(file=str(path), actor="importer", **flags))

    assert await run(dry_run=True) == 0
    assert (await admin.get(PAGE)).json()["saved"] is False
    assert await run() == 0
    v = (await admin.get(PAGE)).json()
    assert (v["version"], v["saved_by"], len(v["nodes"]), v["links"][0]["type"]) == (
        1,
        "importer",
        2,
        "radio",
    )
    capsys.readouterr()
    assert await run() == 2 and "--replace" in capsys.readouterr().err  # it never overwrites by itself
    doc["areas"][0]["label"] = "Other room"  # type: ignore[index]
    assert await run(replace=True) == 0
    assert (await admin.get(PAGE)).json()["areas"][0]["label"] == "Other room"
