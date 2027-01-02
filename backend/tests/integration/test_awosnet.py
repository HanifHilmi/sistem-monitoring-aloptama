"""The AWOS's own network against a real database (FR-NET-005 to FR-NET-007, D:AWOSNET): the ticks in the drawing, what
the computer inside hands in with its key, what the page shows, and the Problems items."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola import awosnet
from simola.api.deps import clear_registry_cache
from simola.ingestion import tailnet
from simola.registry import load_systems
from tests.integration.browser import Browser, _add_user
from tests.integration.test_keys import KEYS, _auth, _make

pytestmark = pytest.mark.integration

ROUTE = "/api/v1/systems/WIDN-CAT3/awos-network"
PAGE = "/api/v1/network/awos"
PROBLEMS = "/api/v1/systems/WIDN-CAT3/problems"
TOPOLOGY = "/api/v1/systems/WIDN-CAT3/topology"
SAVE = "/api/v1/admin/topology"
TOP = {"place": "server", "in_service_from": None, "in_service_to": None, "notes": None}
THINGS = ("Inside PC", "Office PC", "Radio here", "Radio far", "Camera", "Remote PC")


class Admin(Browser):
    ids: dict[str, int]


async def _user(engine: AsyncEngine, name: str, role: str) -> None:
    async with engine.connect() as conn:
        known = await conn.scalar(text("SELECT 1 FROM app_user WHERE username = :u"), {"u": name})
    if not known:
        await _add_user(engine, name, role)


@pytest_asyncio.fixture
async def admin(engine: AsyncEngine) -> AsyncIterator[Admin]:
    await _user(engine, "awos-admin", "admin")
    b = Admin()
    async with b:
        assert (await b.login("awos-admin")).status_code == 200
        for i, name in enumerate(THINGS, 1):
            r = await b.send("POST", "/api/v1/admin/equipment", TOP | {"code": f"NET-{i}", "name": name})
            assert r.status_code == 201, r.text
        async with engine.connect() as conn:
            b.ids = {r.name: r.id for r in await conn.execute(text("SELECT id, name FROM equipment"))}
        yield b
        for k in (await b.get(KEYS)).json()["keys"]:
            await b.send("POST", f"{KEYS}/{k['id']}/revoke")
    async with engine.begin() as conn:
        for table in ("awos_minute", "topology", "equipment"):
            await conn.execute(text(f"DELETE FROM {table}"))
    clear_registry_cache()


def _drawing(ids: dict[str, int], **ticks: str) -> dict[str, Any]:
    """Inside PC – Office PC and Radio here; Radio here ~ Radio far – Camera."""
    nodes = [
        {"id": f"n{i}", "kind": "equipment", "equipment": ids[name], "icon": "pc", "x": 100 * i, "y": 0}
        | {"address": f"192.0.2.{i}" if name != "Remote PC" else "100.64.0.9"}
        | {"check": ticks.get(name.lower().replace(" ", "_"))}
        for i, name in enumerate(THINGS, 1)
    ]
    lines = [("n1", "n2", "cable"), ("n1", "n3", "cable"), ("n3", "n4", "wireless"), ("n4", "n5", "cable")]
    links = [{"id": f"l{i}", "a": a, "b": b, "type": kind} for i, (a, b, kind) in enumerate(lines)]
    return {"version": 0, "areas": [], "nodes": nodes, "links": links}


TICKS = {
    "inside_pc": "from",
    "office_pc": "quiet",
    "radio_here": "alert",
    "radio_far": "alert",
    "camera": "alert",
}


async def _early_in_a_minute() -> None:
    """So that all of a test falls into one minute."""
    second = datetime.now(UTC).second
    if second > 45:
        await asyncio.sleep(61 - second)


def _round(ids: dict[str, int], ago: int, sent: int, *silent: str) -> dict[str, Any]:
    """One round of the program, ``ago`` minutes before it is sent."""
    return {
        "at": sent - ago * 60_000,
        "results": [
            {"id": ids[n], "up": n not in silent, "ms": None if n in silent else 1.5} for n in THINGS[1:5]
        ],
    }


async def test_the_computer_inside_hands_in_and_the_page_shows_it(admin: Admin, engine: AsyncEngine) -> None:
    ids = admin.ids
    saved = await admin.send("PUT", SAVE, _drawing(ids, **TICKS))
    assert saved.status_code == 200, saved.text
    _, secret = await _make(admin, "Inside", "awos-network")
    assert (await admin.get(PAGE)).json()["systems"][0]["computer"]["state"] == "none"
    await _early_in_a_minute()
    sent = int((datetime.now(UTC) + timedelta(minutes=5)).timestamp() * 1000)  # its clock is wrong
    async with Browser() as program:
        r = await program.c.post(ROUTE, json={"version": "1", "sent": sent}, **_auth(secret))
        assert r.status_code == 200, r.text
        assert set(r.json()) == {"now", "devices"}  # the list and the time, nothing else
        assert abs(r.json()["now"] - datetime.now(UTC).timestamp() * 1000) < 60_000
        assert {d["name"]: d["addresses"] for d in r.json()["devices"]} == {
            "Office PC": ["192.0.2.2"],
            "Radio here": ["192.0.2.3"],
            "Radio far": ["192.0.2.4"],
            "Camera": ["192.0.2.5"],
        }
        # 20 minutes up to the last full one, two of them not measured: the far radio silent for the last five, a
        # computer switched off for the last eight. The minute that is running now would not be in the figures yet
        rounds = []
        for ago in range(20, 0, -1):
            silent = ("Radio far", "Camera") if ago < 6 else ()
            if ago not in (12, 13):
                rounds.append(_round(ids, ago, sent, *silent, *(("Office PC",) if ago < 9 else ())))
        for _ in range(2):  # the same message twice changes nothing
            r = await program.c.post(ROUTE, json={"sent": sent, "rounds": rounds}, **_auth(secret))
            assert r.status_code == 200, r.text
        again = _round(ids, 3, sent)  # a stored minute stays as it is
        await program.c.post(ROUTE, json={"sent": sent, "rounds": [again]}, **_auth(secret))
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM awos_minute")) == 18 * 4

    page = (await admin.get(PAGE)).json()
    [system] = page["systems"]
    assert (system["system"], system["computer"]["name"], system["computer"]["state"]) == (
        "WIDN-CAT3",
        "Inside PC",
        "reporting",
    )
    of = {d["name"]: d for d in system["devices"]}
    assert list(of) == ["Office PC", "Radio here", "Radio far", "Camera"]
    assert {n: d["state"] for n, d in of.items()} == {
        "Office PC": "self",
        "Radio here": "up",
        "Radio far": "self",
        "Camera": "before",
    }
    assert (of["Radio here"]["measured"], of["Radio here"]["up"], of["Radio here"]["delay_ms"]) == (
        18,
        18,
        1.5,
    )
    assert (of["Camera"]["measured"], of["Camera"]["up"], of["Camera"]["cut_by"]) == (
        18,
        13,
        ids["Radio far"],
    )
    assert [r["kind"] for r in of["Camera"]["runs"]] == ["off", "off", "before"]
    assert [r["kind"] for r in of["Radio far"]["runs"]] == ["off", "off", "self"]
    assert of["Camera"]["before"] == [ids["Radio here"], ids["Radio far"]]
    began = datetime.fromisoformat(of["Radio far"]["since"])
    assert timedelta(minutes=4) < datetime.now(UTC) - began < timedelta(minutes=8)
    for period in ("7d", "30d"):
        longer = (await admin.get(f"{PAGE}?period={period}")).json()["systems"][0]["devices"][1]
        assert (longer["measured"], longer["up"]) == (18, 18), period
    assert len(longer["days"]) == 30
    assert "192.0.2." not in (await admin.get(PAGE)).text  # no address on the page, not even for an Admin

    problems = (await admin.get(PROBLEMS)).json()["problems"]
    [item] = [p for p in problems if p["code"].startswith("awos_")]
    assert (item["code"], item["severity"]) == ("awos_cut_off", "major")
    assert (item["params"]["device"], item["params"]["names"]) == ("Radio far", "Camera")
    async with Browser() as visitor:
        assert (await visitor.get(PAGE)).status_code == 401
        assert "awos_" not in (await visitor.get(PROBLEMS)).text
        assert "check" not in (await visitor.get(TOPOLOGY)).text


async def test_only_a_key_of_this_kind_gets_in(admin: Admin) -> None:
    await admin.send("PUT", SAVE, _drawing(admin.ids, **TICKS))
    _, other = await _make(admin, "Other app", "components")
    key, secret = await _make(admin, "Inside", "awos-network")
    body = {"sent": 1}
    assert (await admin.c.post(ROUTE, json=body)).status_code == 401  # an Admin's session isn't a key
    async with Browser() as app:
        r = await app.c.post(ROUTE, json=body, **_auth(other))
        assert (r.status_code, r.json()["code"]) == (403, "key_not_allowed")
        assert (await app.c.post(ROUTE, json=body, **_auth(secret + "x"))).status_code == 401
        unknown = ROUTE.replace("WIDN-CAT3", "NOPE")
        assert (await app.c.post(unknown, json=body, **_auth(secret))).status_code == 404
        assert (await app.c.post(ROUTE, json={"rounds": "x"}, **_auth(secret))).status_code == 422
        # and it opens nothing else
        for path in (
            "/api/integration/v1/laik?on=2026-11-01",
            "/api/v1/systems/WIDN-CAT3/reports/latest",
        ):
            assert (await app.get(path, **_auth(secret))).status_code == 403, path
        for path in (PAGE, "/api/v1/network", "/api/v1/admin/users"):
            assert (await app.get(path, **_auth(secret))).status_code == 401, path
        assert (await app.c.post(ROUTE, json=body, **_auth(secret))).status_code == 200
        await admin.send("POST", f"{KEYS}/{key['id']}/revoke")
        assert (await app.c.post(ROUTE, json=body, **_auth(secret))).status_code == 401


async def test_ticks_are_checked_audited_and_kept_apart_from_the_drawing(
    admin: Admin, engine: AsyncEngine
) -> None:
    ids = admin.ids
    r = await admin.send("PUT", SAVE, _drawing(ids, camera="alert"))
    assert (r.status_code, r.json()["code"]) == (422, "check_needs_from")
    saved = (await admin.send("PUT", SAVE, _drawing(ids, **TICKS))).json()
    ticks = {n["name"]: n["check"] for n in saved["nodes"]}
    assert (ticks["Inside PC"], ticks["Camera"], ticks["Remote PC"]) == ("from", "alert", None)
    async with engine.connect() as conn:
        row = (await conn.execute(text("SELECT drawing::text AS d, checks FROM topology"))).one()
    assert "check" not in row.d and len(row.checks) == 5
    # one tick less is a change like any other; the same again is none
    body = _drawing(ids, **(TICKS | {"camera": "quiet"})) | {"version": 1}
    assert (await admin.send("PUT", SAVE, body)).json()["version"] == 2
    assert (await admin.send("PUT", SAVE, body | {"version": 2})).json()["version"] == 2
    events = (await admin.get("/api/v1/admin/audit?action=topology_saved")).json()["events"]
    assert events[0]["before"] == {"check Camera": "alert"}
    assert events[0]["after"] == {"check Camera": "quiet"}


async def test_deleted_equipment_is_checked_no_more(admin: Admin) -> None:
    await admin.send("PUT", SAVE, _drawing(admin.ids, **TICKS))
    _, secret = await _make(admin, "Inside", "awos-network")
    assert (await admin.send("DELETE", "/api/v1/admin/equipment/NET-5")).status_code in (200, 204)
    async with Browser() as program:
        r = await program.c.post(ROUTE, json={"sent": 1}, **_auth(secret))
    assert "Camera" not in {d["name"] for d in r.json()["devices"]}


async def test_what_tailscale_says_is_kept_by_the_minute(
    admin: Admin, engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No computer checks here: the remote PC is known from SIMOLA's own Tailscale alone."""
    assert (await admin.send("PUT", SAVE, _drawing(admin.ids, remote_pc="quiet"))).status_code == 200
    state = {"online": True}

    async def read(_socket: object) -> dict[str, Any]:
        peer = {"Online": state["online"], "TailscaleIPs": ["100.64.0.9"]}
        return {"BackendState": "Running", "Self": {"Online": True}, "Peer": {"x": peer}}

    monkeypatch.setattr(tailnet, "read_status", read)
    async with engine.connect() as conn:
        systems = await load_systems(conn)
    reader = tailnet.TailnetReader(engine, None)  # type: ignore[arg-type]
    now = datetime.now(UTC)
    assert await reader.cycle(systems, now - timedelta(minutes=2)) == 1
    state["online"] = False
    assert await reader.cycle(systems, now - timedelta(minutes=1)) == 1
    [system] = (await admin.get(PAGE)).json()["systems"]
    [device] = system["devices"]
    assert system["computer"] is None and system["cdps"] == []
    assert (device["via"], device["state"], device["measured"], device["up"]) == ("tailscale", "self", 2, 1)
    assert "awos_" not in (await admin.get(PROBLEMS)).text
    async with engine.connect() as conn:
        plan = await awosnet.plan(conn, systems[0])
    assert awosnet.orders(plan) == []
