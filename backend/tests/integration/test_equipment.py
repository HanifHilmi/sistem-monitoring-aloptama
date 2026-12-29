"""Supporting equipment against a real database (FR-REG-008, D:EQUIP).

It is in no count: laik operasi, the components other applications read and the Problems panel stay as they were while
equipment is added, moved, replaced, ended and deleted. The public sees none of it, a Viewer all of it. The names are
made up: the station's own list is loaded from a private file.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola.cli import _cmd_import_equipment
from tests.integration.browser import Browser, _add_user

pytestmark = pytest.mark.integration

SYS = "/api/v1/systems/WIDN-CAT3"
LIST = f"{SYS}/equipment"
ADMIN = "/api/v1/admin/equipment"
LAIK = "/api/integration/v1/laik"
NEW: dict[str, Any] = {
    "code": "TEST-UPS",
    "name": " Test  UPS ",
    "place": "server",
    "in_service_from": None,
    "in_service_to": None,
    "notes": "Second rack",
}
FIELDS = {k: v for k, v in NEW.items() if k != "code"} | {"name": "Test UPS"}


def _today() -> date:
    return datetime.now(UTC).date()


async def _user(engine: AsyncEngine, name: str, role: str) -> None:
    async with engine.connect() as conn:
        known = await conn.scalar(text("SELECT 1 FROM app_user WHERE username = :u"), {"u": name})
    if not known:
        await _add_user(engine, name, role)


class Admin(Browser):
    """An Admin who knows where the audit log ended when the test began: it keeps what earlier tests did."""

    audited = 0


@pytest_asyncio.fixture
async def admin(engine: AsyncEngine) -> AsyncIterator[Admin]:
    await _user(engine, "eq-admin", "admin")
    b = Admin()
    async with b:
        assert (await b.login("eq-admin")).status_code == 200
        async with engine.connect() as conn:
            b.audited = int(await conn.scalar(text("SELECT coalesce(max(id), 0) FROM audit_event")) or 0)
        yield b
    async with engine.begin() as conn:  # also the computers, which the API doesn't delete
        await conn.execute(text("DELETE FROM component_part WHERE equipment_id IS NOT NULL"))
        await conn.execute(text("DELETE FROM equipment"))


@pytest_asyncio.fixture
async def viewer(engine: AsyncEngine) -> AsyncIterator[Browser]:
    await _user(engine, "eq-viewer", "viewer")
    async with Browser() as b:
        assert (await b.login("eq-viewer")).status_code == 200
        yield b


async def _audit(admin: Admin, action: str, entity: str) -> list[dict[str, Any]]:
    """What this test wrote to the audit log, the newest first."""
    events = (await admin.get(f"/api/v1/admin/audit?action={action}")).json()["events"]
    return [e for e in events if e["entity_id"] == entity and e["id"] > admin.audited]


async def test_equipment_is_added_renamed_moved_and_ended(admin: Admin, viewer: Browser) -> None:
    added = await admin.send("POST", ADMIN, NEW)
    assert added.status_code == 201, added.text
    assert added.json() == FIELDS | {
        "code": "TEST-UPS",
        "place_name": "Server & Client",
        "cdp": None,
        "in_service": True,
        "parts": [],
    }
    [event] = await _audit(admin, "equipment_added", "WIDN-CAT3:TEST-UPS")
    assert (event["entity_type"], event["after"]["name"]) == ("equipment", "Test UPS")

    # the same code belongs to one piece in a system, but another system may use it too
    again = await admin.send("POST", ADMIN, NEW)
    assert (again.status_code, again.json()["code"]) == (409, "code_taken")
    assert (await admin.send("POST", f"{ADMIN}?system=WIDB-CAT1", NEW)).status_code == 201
    for change, why in (
        ({"code": "ups 2"}, "invalid_code"),
        ({"code": "ATRH"}, "code_is_a_sensor"),
        ({"code": "TEST-2", "name": "  "}, "name_required"),
        ({"code": "TEST-2", "place": "99"}, "place_required"),
    ):
        r = await admin.send("POST", ADMIN, NEW | change)
        assert (r.status_code, r.json()["code"]) == (422, why)

    # renamed and moved, without a word about the code: it stays
    moved = FIELDS | {"name": "Small UPS", "place": "middle"}
    r = await admin.send("PUT", f"{ADMIN}/TEST-UPS", moved)
    assert r.status_code == 200, r.text
    assert (r.json()["code"], r.json()["name"], r.json()["place"]) == ("TEST-UPS", "Small UPS", "middle")
    await admin.send("PUT", f"{ADMIN}/TEST-UPS", moved)  # nothing changed: nothing in the audit log
    [event] = await _audit(admin, "equipment_changed", "WIDN-CAT3:TEST-UPS")
    assert event["before"] == {"name": "Test UPS", "place": "server"}
    assert event["after"] == {"name": "Small UPS", "place": "middle"}

    ended = moved | {"in_service_to": "2026-01-02T00:00:30Z"}
    r = await admin.send("PUT", f"{ADMIN}/TEST-UPS", ended)
    assert (r.json()["in_service"], r.json()["in_service_to"][:16]) == (False, "2026-01-02T00:00")
    r = await admin.send("PUT", f"{ADMIN}/TEST-UPS", ended | {"in_service_from": "2026-01-03T00:00:00Z"})
    assert (r.status_code, r.json()["code"]) == (422, "invalid_period")

    [item] = (await viewer.get(LIST)).json()  # ended, but still in the list
    assert item["name"] == "Small UPS" and item["in_service"] is False
    missing = await admin.send("PUT", f"{ADMIN}/NO-SUCH-THING", FIELDS)
    assert (missing.status_code, missing.json()["code"]) == (404, "equipment_not_found")


async def _id(engine: AsyncEngine, code: str) -> int:
    """The id other applications go by; the screens don't show it."""
    async with engine.connect() as conn:
        found = await conn.scalar(text("SELECT id FROM equipment WHERE code = :c"), {"c": code})
    assert found is not None
    return int(found)


async def test_a_code_can_change_and_the_old_link_still_works(
    engine: AsyncEngine, admin: Admin, viewer: Browser
) -> None:
    await admin.send("POST", ADMIN, NEW)
    await admin.send("POST", f"{ADMIN}/TEST-UPS/parts", {"role": "Battery", "serial_number": "B-1"})
    known = await _id(engine, "TEST-UPS")
    r = await admin.send("PUT", f"{ADMIN}/TEST-UPS", FIELDS | {"code": "TEST-UPS-1"})
    assert (r.status_code, r.json()["code"]) == (200, "TEST-UPS-1"), r.text
    assert await _id(engine, "TEST-UPS-1") == known
    [event] = await _audit(admin, "equipment_changed", "WIDN-CAT3:TEST-UPS")
    assert (event["before"], event["after"]) == ({"code": "TEST-UPS"}, {"code": "TEST-UPS-1"})
    for code in ("TEST-UPS", "TEST-UPS-1"):  # the page says which code it has now
        page = (await viewer.get(f"{LIST}/{code}")).json()
        assert (page["code"], [p["serial_number"] for p in page["parts"]]) == ("TEST-UPS-1", ["B-1"])
        assert "former_codes" not in page
    assert len((await viewer.get(LIST)).json()) == 1

    # changed by its old address, and then back to the first code: every code it had leads to it
    r = await admin.send("PUT", f"{ADMIN}/TEST-UPS", FIELDS | {"code": "TEST-B"})
    assert r.json()["code"] == "TEST-B"
    r = await admin.send("PUT", f"{ADMIN}/TEST-B", FIELDS | {"code": "TEST-UPS"})
    assert r.json()["code"] == "TEST-UPS"
    for code in ("TEST-UPS", "TEST-UPS-1", "TEST-B"):
        assert (await viewer.get(f"{LIST}/{code}")).json()["code"] == "TEST-UPS", code

    # a code that other equipment uses now leads there, and can't be taken from it
    other = NEW | {"code": "TEST-B", "name": "Other"}
    assert (await admin.send("POST", ADMIN, other)).status_code == 201
    assert (await viewer.get(f"{LIST}/TEST-B")).json()["name"] == "Other"
    r = await admin.send("PUT", f"{ADMIN}/TEST-UPS", FIELDS | {"code": "TEST-B"})
    assert (r.status_code, r.json()["code"]) == (409, "code_taken")
    r = await admin.send("PUT", f"{ADMIN}/TEST-B", other | {"code": "TEST-UPS-1"})
    assert r.status_code == 200, r.text
    assert (await viewer.get(f"{LIST}/TEST-UPS-1")).json()["name"] == "Other"
    for refused, why in ((None, "code_required"), ("a b", "invalid_code"), ("ATRH", "code_is_a_sensor")):
        r = await admin.send("PUT", f"{ADMIN}/TEST-UPS", FIELDS | {"code": refused})
        assert (r.status_code, r.json()["code"]) == (422, why)


async def test_equipment_is_deleted_with_its_parts_and_the_audit_log_keeps_them(
    engine: AsyncEngine, admin: Admin, viewer: Browser
) -> None:
    battery = {"role": "Battery", "serial_number": "B-1"}
    await admin.send("POST", ADMIN, NEW)
    old = (await admin.send("POST", f"{ADMIN}/TEST-UPS/parts", battery)).json()
    swap = {"removed_on": "2026-02-03", "notes": "weak", "part": battery | {"serial_number": "B-2"}}
    await admin.send("POST", f"/api/v1/admin/parts/{old['id']}/replace", swap)
    first = await _id(engine, "TEST-UPS")
    assert (await viewer.send("DELETE", f"{ADMIN}/TEST-UPS")).status_code == 403
    r = await admin.send("DELETE", f"{ADMIN}/TEST-UPS")
    assert (r.status_code, r.json()) == (200, {"deleted": "TEST-UPS"}), r.text
    assert (await viewer.get(LIST)).json() == []
    assert (await viewer.get(f"{LIST}/TEST-UPS")).status_code == 404
    assert (await admin.send("DELETE", f"{ADMIN}/TEST-UPS")).status_code == 404
    [event] = await _audit(admin, "equipment_deleted", "WIDN-CAT3:TEST-UPS")
    assert (event["before"]["name"], event["before"]["notes"]) == ("Test UPS", "Second rack")
    gone = await _audit(admin, "part_deleted", "WIDN-CAT3:TEST-UPS")
    assert {(e["before"]["serial_number"], e["before"]["removed_reason"]) for e in gone} == {
        ("B-1", "weak"),
        ("B-2", None),
    }
    # entered again it is another one: other applications don't mistake it for the first
    assert (await admin.send("POST", ADMIN, NEW)).status_code == 201
    assert await _id(engine, "TEST-UPS") > first
    assert (await viewer.get(f"{LIST}/TEST-UPS")).json()["parts"] == []


async def test_a_part_entered_by_mistake_is_deleted(admin: Admin, viewer: Browser) -> None:
    async def swap(part_id: int, day: str, serial: str) -> int:
        body = {"removed_on": day, "notes": "x", "part": {"role": "Battery", "serial_number": serial}}
        r = await admin.send("POST", f"/api/v1/admin/parts/{part_id}/replace", body)
        assert r.status_code == 200, r.text
        return int(r.json()["added"]["id"])

    async def parts() -> list[tuple[str, str | None, bool]]:
        page = (await viewer.get(f"{LIST}/TEST-UPS")).json()
        return [(p["serial_number"], p["removed_on"], p["replaced_by"] is not None) for p in page["parts"]]

    await admin.send("POST", ADMIN, NEW)
    battery = {"role": "Battery", "serial_number": "A"}
    a = (await admin.send("POST", f"{ADMIN}/TEST-UPS/parts", battery)).json()["id"]
    b = await swap(a, "2026-01-01", "B")
    c = await swap(b, "2026-02-01", "C")
    assert (await viewer.send("DELETE", f"/api/v1/admin/parts/{c}")).status_code == 403

    # the one in the middle: the last one followed the first
    assert (await admin.send("DELETE", f"/api/v1/admin/parts/{b}")).json() == {"deleted": b}
    assert await parts() == [("A", "2026-01-01", True), ("C", None, False)]
    # the last one: the first is installed again
    await admin.send("DELETE", f"/api/v1/admin/parts/{c}")
    assert await parts() == [("A", None, False)]
    events = await _audit(admin, "part_deleted", "WIDN-CAT3:TEST-UPS")
    event = next(e for e in events if e["before"]["part_id"] == c)
    assert (event["after"]["part_id"], event["after"]["removed_on"]) == (a, None)
    # one that was taken out later: what it had replaced stays removed
    d = await swap(a, "2026-01-01", "D")
    await admin.send("POST", f"/api/v1/admin/parts/{d}/remove", {"removed_on": "2026-03-01"})
    await admin.send("DELETE", f"/api/v1/admin/parts/{d}")
    assert await parts() == [("A", "2026-01-01", False)]
    await admin.send("DELETE", f"/api/v1/admin/parts/{a}")
    assert await parts() == []
    assert (await admin.send("DELETE", f"/api/v1/admin/parts/{a}")).status_code == 404


async def test_a_sensors_part_is_not_deleted(engine: AsyncEngine, admin: Admin) -> None:
    """Its calibrations count by the parts it had (D:SWAP)."""
    async with engine.connect() as conn:
        sensor = await conn.scalar(text("SELECT min(id) FROM component"))
    part = (
        await admin.send("POST", f"/api/v1/admin/components/{sensor}/parts", {"role": "Test part"})
    ).json()
    try:
        r = await admin.send("DELETE", f"/api/v1/admin/parts/{part['id']}")
        assert (r.status_code, r.json()["code"]) == (422, "part_of_a_sensor")
    finally:
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM component_part WHERE id = :id"), {"id": part["id"]})


async def test_its_parts_keep_their_history(admin: Admin, viewer: Browser) -> None:
    await admin.send("POST", ADMIN, NEW)
    battery = {"role": "Battery", "model": "X-1", "serial_number": "SN-OLD", "installed_on": "2024-02-01"}
    r = await admin.send("POST", f"{ADMIN}/TEST-UPS/parts", battery)
    assert r.status_code == 201, r.text
    old = r.json()
    assert old["equipment_id"] and "component_id" not in old
    fixed = await admin.send("PATCH", f"/api/v1/admin/parts/{old['id']}", battery | {"model": "X-2"})
    assert fixed.json()["model"] == "X-2"
    swap = await admin.send(
        "POST",
        f"/api/v1/admin/parts/{old['id']}/replace",
        {
            "removed_on": "2026-02-03",
            "notes": "weak",
            "part": battery | {"serial_number": "SN-NEW", "installed_on": "2026-02-03"},
        },
    )
    assert swap.status_code == 200, swap.text
    new = swap.json()["added"]
    assert (new["replaces"], new["equipment_id"]) == (old["id"], old["equipment_id"])
    for action in ("part_added", "part_changed", "part_replaced"):
        [event] = await _audit(admin, action, "WIDN-CAT3:TEST-UPS")
        assert event["entity_type"] == "equipment", action

    page = (await viewer.get(f"{LIST}/TEST-UPS")).json()
    assert [(p["serial_number"], p["removed_on"]) for p in page["parts"]] == [
        ("SN-OLD", "2026-02-03"),
        ("SN-NEW", None),
    ]
    [item] = (await viewer.get(LIST)).json()
    assert [p["serial_number"] for p in item["parts"]] == ["SN-NEW"]
    gone = await admin.send("POST", f"/api/v1/admin/parts/{new['id']}/remove", {"removed_on": "2026-03-01"})
    assert gone.status_code == 200, gone.text
    assert (await viewer.get(LIST)).json()[0]["parts"] == []


async def test_the_public_sees_none_of_it_and_a_viewer_changes_nothing(admin: Admin, viewer: Browser) -> None:
    await admin.send("POST", ADMIN, NEW)
    part = (await admin.send("POST", f"{ADMIN}/TEST-UPS/parts", {"role": "Main unit"})).json()
    sensor = f"{SYS}/sites/04/components/ATRH"
    async with Browser() as visitor:
        for path in (LIST, f"{LIST}/TEST-UPS", sensor):
            assert (await visitor.get(path)).status_code == 401, path
        for path in (SYS, f"{SYS}/assets", f"{SYS}/status", f"{SYS}/problems", "/api/v1/registry"):
            assert "TEST-UPS" not in (await visitor.get(path)).text, path
    for method, path, body in (
        ("POST", ADMIN, NEW | {"code": "TEST-2"}),
        ("PUT", f"{ADMIN}/TEST-UPS", FIELDS | {"name": "Other"}),
        ("POST", f"{ADMIN}/TEST-UPS/parts", {"role": "Battery"}),
        ("PATCH", f"/api/v1/admin/parts/{part['id']}", {"role": "Other"}),
    ):
        assert (await viewer.send(method, path, body)).status_code == 403, path
    page = (await viewer.get(f"{LIST}/TEST-UPS")).json()
    assert (page["name"], [p["role"] for p in page["parts"]]) == ("Test UPS", ["Main unit"])
    unknown = await viewer.get(f"{LIST}/NO-SUCH-THING")
    assert (unknown.status_code, unknown.json()["code"]) == (404, "equipment_not_found")

    # one sensor's own page has the same record as the Admin list
    page = (await viewer.get(sensor)).json()
    assert (page["component"]["site"], page["component"]["type"]) == ("04", "ATRH")
    assert isinstance(page["parts"], list) and isinstance(page["calibrations"], list)
    assert (await viewer.get(f"{SYS}/sites/04/components/NOPE")).status_code == 404


async def test_no_count_moves_and_other_applications_get_a_list_of_its_own(
    engine: AsyncEngine, admin: Admin
) -> None:
    made = await admin.send("POST", "/api/v1/admin/keys", {"name": "Equipment test", "scope": "components"})
    key = {"headers": {"authorization": f"Bearer {made.json()['secret']}"}}
    async with Browser() as app:

        async def on(day: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
            """The equipment of the first system, and the whole answer without any equipment."""
            r = await app.get(f"{LAIK}?on={day}", **key)
            assert r.status_code == 200, r.text
            assert "Second rack" not in r.text and "worn" not in r.text  # notes and reasons stay here
            systems = r.json()["systems"]
            equipment = [s.pop("equipment") for s in systems]
            assert equipment[1:] == [[], []]
            return equipment[0], systems

        problems = (await admin.get(f"{SYS}/problems")).json()["problems"]
        none, before = await on(str(_today()))
        none_then, then = await on("2025-06-01")
        assert none == none_then == []
        await admin.send("POST", ADMIN, NEW)
        unit = {"role": "Main unit", "serial_number": "SN-1", "installed_on": "2025-01-01"}
        part = (await admin.send("POST", f"{ADMIN}/TEST-UPS/parts", unit)).json()
        await admin.send(
            "POST",
            f"/api/v1/admin/parts/{part['id']}/replace",
            {
                "removed_on": "2026-01-01",
                "notes": "worn",
                "part": unit | {"serial_number": "SN-2", "installed_on": "2026-01-01"},
            },
        )
        await admin.send("PUT", f"{ADMIN}/TEST-UPS", FIELDS | {"in_service_to": "2026-02-01T00:00:00Z"})

        [item], after = await on(str(_today()))
        assert after == before
        assert item["id"] == await _id(engine, "TEST-UPS")
        assert set(item) == {
            "id",
            "code",
            "name",
            "place",
            "place_name",
            "cdp",
            "in_service",
            "in_service_from",
            "in_service_to",
            "parts",
        }
        assert (item["code"], item["place"], item["in_service"]) == ("TEST-UPS", "server", False)
        assert [p["serial_number"] for p in item["parts"]] == ["SN-2"]
        assert set(item["parts"][0]) == {
            "role",
            "manufacturer",
            "model",
            "part_number",
            "serial_number",
            "firmware",
            "installed_on",
        }
        [then_item], after = await on("2025-06-01")  # as it stood on that day
        assert after == then
        assert (then_item["in_service"], [p["serial_number"] for p in then_item["parts"]]) == (True, ["SN-1"])

        # another code, the same id; deleted, it is gone, and the rest of the answer never moved
        r = await admin.send("PUT", f"{ADMIN}/TEST-UPS", FIELDS | {"code": "TEST-B"})
        assert r.status_code == 200, r.text
        [renamed], after = await on(str(_today()))
        assert (renamed["id"], renamed["code"], after) == (item["id"], "TEST-B", before)
        await admin.send("DELETE", f"{ADMIN}/TEST-B")
        assert await on(str(_today())) == ([], before)

        assert {p["code"] for p in (await admin.get(f"{SYS}/problems")).json()["problems"]} == {
            p["code"] for p in problems
        }
    await admin.send("POST", f"/api/v1/admin/keys/{made.json()['key']['id']}/revoke")


async def test_the_import_adds_what_is_missing_and_undoes_nothing(
    admin: Admin, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "equipment.json"

    async def load(entries: list[dict[str, Any]], *, dry_run: bool = False) -> tuple[int, dict[str, Any]]:
        path.write_text(json.dumps({"equipment": entries}))
        args = argparse.Namespace(file=str(path), actor="equipment-import", dry_run=dry_run)
        code = await _cmd_import_equipment(args)
        said = capsys.readouterr()
        return code, json.loads(said.out) if code == 0 else {"refused": said.err}

    computer = {"system": "WIDN-CAT3", "code": "TEST-PC", "name": "Test PC", "place": "server", "cdp": "CDP1"}
    solar = {"system": "WIDB-CAT1", "code": "TEST-SUN", "name": "Solar", "place": "21"}
    solar["parts"] = [{"role": "Battery", "serial_number": "B-1"}]  # type: ignore[assignment]
    tried, said = await load([computer, solar], dry_run=True)
    assert (tried, said["equipment_added"], said["parts_added"]) == (0, 2, 1)
    assert (await admin.get(LIST)).json() == []
    assert (await load([computer, solar]))[1]["equipment_added"] == 2
    [item] = (await admin.get(LIST)).json()
    assert (item["code"], item["cdp"]) == ("TEST-PC", "CDP1")
    [event] = await _audit(admin, "equipment_added", "WIDB-CAT1:TEST-SUN")
    assert event["actor"] == "equipment-import"

    # SIMOLA reads from this one, so it can't be ended; renaming it is fine and a second import keeps the new name
    tomorrow = (_today() + timedelta(days=1)).isoformat()
    renamed = FIELDS | {"name": "Computer 1", "notes": None}
    r = await admin.send("PUT", f"{ADMIN}/TEST-PC", renamed | {"in_service_to": f"{tomorrow}T00:00:00Z"})
    assert (r.status_code, r.json()["code"]) == (422, "equipment_is_read")
    assert (await admin.send("PUT", f"{ADMIN}/TEST-PC", renamed)).json()["cdp"] == "CDP1"
    said = (await load([computer, solar]))[1]
    assert (said["equipment_added"], said["equipment_unchanged"], said["parts_unchanged"]) == (0, 2, 1)
    assert (await admin.get(LIST)).json()[0]["name"] == "Computer 1"

    # nor is it deleted; its code may change, and the file with the old code adds no second one
    r = await admin.send("DELETE", f"{ADMIN}/TEST-PC")
    assert (r.status_code, r.json()["code"]) == (422, "equipment_is_read")
    r = await admin.send("PUT", f"{ADMIN}/TEST-PC", renamed | {"code": "TEST-PC-1"})
    assert r.status_code == 200, r.text
    assert (await load([computer, solar]))[1]["equipment_added"] == 0
    assert [e["code"] for e in (await admin.get(LIST)).json()] == ["TEST-PC-1"]
    # what was deleted since comes back
    assert (await admin.send("DELETE", f"{ADMIN}/TEST-SUN?system=WIDB-CAT1")).status_code == 200
    said = (await load([computer, solar]))[1]
    assert (said["equipment_added"], said["parts_added"]) == (1, 1)

    # one refusal and nothing is written
    other = computer | {"code": "TEST-3", "cdp": None}
    refused, said = await load([other, other, other | {"system": "NOPE"}, other | {"code": "x"}])
    assert refused == 2
    assert "names code TEST-3 twice" in said["refused"] and "unknown system" in said["refused"]
    assert "invalid_code" in said["refused"]
    assert len((await admin.get(LIST)).json()) == 1
