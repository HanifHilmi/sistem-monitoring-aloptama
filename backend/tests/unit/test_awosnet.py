"""The AWOS's own network (FR-NET-005 to FR-NET-007, D:AWOSNET): what the drawing says is checked, why a device didn't
answer, whose clock counts, and what the Problems panel says."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Network
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from simola import awosnet, topology
from simola.awosnet import Message, Now, Plan
from simola.equipment import Equipment
from simola.ingestion import tailnet
from simola.records import RecordError
from simola.registry import Site, System
from simola.topology import Check, Drawing, Saved, Things

NOW = datetime(2027, 1, 2, 3, 0, 20, tzinfo=UTC)
SYSTEM = System(
    id=1,
    code="TEST",
    type_code="AWOS_CAT3",
    kpi_profile="cat3",
    name_en="Test",
    name_id="Uji",
    icao=None,
    coverage_start=datetime(2026, 1, 1, tzinfo=UTC),
    cdps=(),
    sites=(Site(3, "RWY04", "R04", "04", "Runway 04", "Runway 04", 1, ()),),
)
PC, CDP1, CDP2, OFFICE, RADIO, FAR, CAMERA, TOWER, DESK, REMOTE = range(1, 11)
NAMES = {
    PC: "Checking PC",
    CDP1: "CDP1",
    CDP2: "CDP2",
    OFFICE: "Office PC",
    RADIO: "Radio here",
    FAR: "Radio far",
    CAMERA: "Camera",
    TOWER: "Radio tower",
    DESK: "Tower PC",
    REMOTE: "Remote PC",
}
CHECKS: dict[int, Check] = {
    PC: "from",
    CDP1: "alert",
    CDP2: "alert",
    OFFICE: "quiet",
    RADIO: "alert",
    FAR: "alert",
    CAMERA: "alert",
    TOWER: "alert",
    DESK: "quiet",
}
THINGS = Things(
    SYSTEM,
    [
        Equipment(
            i,
            1,
            f"E-{i}",
            name,
            "server",
            "Server & Client",
            name if name.startswith("CDP") else None,
            None,
            None,
            None,
        )
        for i, name in NAMES.items()
    ],
)


def _drawing(**change: Any) -> Drawing:
    """A hub joins what stands here; a radio link leads to a camera, another to the tower."""
    at = {PC: (0, 0), CDP1: (0, 50), CDP2: (0, 100), OFFICE: (0, 200), RADIO: (300, 0)}
    at |= {FAR: (600, 0), CAMERA: (600, 100), TOWER: (900, 0), DESK: (900, 100), REMOTE: (0, 900)}
    boxes: list[dict[str, Any]] = [
        {"id": f"e{i}", "kind": "equipment", "equipment": i, "icon": "pc", "x": x, "y": y}
        | {"address": f"192.0.2.{i}" if i != REMOTE else "100.64.0.9"}
        for i, (x, y) in at.items()
    ]
    boxes.append({"id": "hub", "kind": "free", "name": "Hub", "icon": "hub", "x": 100, "y": 0})
    boxes.append({"id": "poe", "kind": "free", "name": "Small hub", "icon": "hub", "x": 600, "y": 50})
    lines = [("e1", "hub"), ("e2", "hub"), ("e3", "hub"), ("e4", "hub"), ("e5", "hub")]
    lines += [("e6", "poe"), ("poe", "e7"), ("e8", "e9")]
    links = [{"id": f"c{i}", "a": a, "b": b} for i, (a, b) in enumerate(lines)]
    links += [
        {"id": "w1", "a": "e5", "b": "e6", "type": "wireless"},
        {"id": "w2", "a": "e5", "b": "e8", "type": "wireless"},
        # neither carries the network: a serial cable and the power would be shorter ways
        {"id": "s1", "a": "e1", "b": "e7", "type": "serial"},
        {"id": "p1", "a": "e1", "b": "e6", "type": "power"},
    ]
    areas = [{"id": "a1", "label": "Runway", "x": 500, "y": -100, "w": 250, "h": 300}]
    return Drawing.model_validate({"areas": areas, "nodes": boxes, "links": links} | change)


def _plan(checks: dict[int, Check] | None = None, drawing: Drawing | None = None) -> Plan:
    saved = Saved(drawing or _drawing(), 1, "someone", NOW, checks or CHECKS)
    return awosnet.plan_of(THINGS, saved)


def _up(*silent: int) -> dict[int, bool]:
    return {d.id: d.id not in silent for d in _plan().devices}


# ------------------------------------------------------------------------------------------ what the drawing says
def test_the_drawing_says_who_checks_what_and_what_lies_on_the_way() -> None:
    plan = _plan()
    assert plan.computer is not None and plan.computer.name == "Checking PC"
    assert [d.name for d in plan.devices] == [
        "CDP1",
        "CDP2",
        "Radio here",
        "Office PC",
        "Radio far",
        "Radio tower",
        "Tower PC",
        "Camera",
    ]  # by how far away it is, the CDPs first
    of = plan.by_id()
    assert of[CDP1].before == () and of[CDP1].group is None and of[CDP1].cdp == "CDP1"
    assert (of[RADIO].before, of[RADIO].group, of[RADIO].over) == ((), None, "cable")
    assert (of[FAR].before, of[FAR].group, of[FAR].over) == ((RADIO,), FAR, "wireless")
    assert (of[CAMERA].before, of[CAMERA].group, of[CAMERA].over) == ((RADIO, FAR), FAR, "cable")
    assert (of[DESK].before, of[DESK].group) == ((RADIO, TOWER), TOWER)
    assert (of[FAR].area, of[CDP1].area) == ("Runway", None)
    assert [d.name for d in plan.behind(FAR)] == ["Camera"]


def test_a_second_way_keeps_a_device_from_being_cut_off() -> None:
    drawing = _drawing()
    drawing.links.append(topology.Link(id="x", a="hub", b="poe"))
    assert _plan(drawing=drawing).by_id()[CAMERA].before == ()


def test_two_boxes_of_one_device_are_one_place() -> None:
    """A radio link drawn with both its ends: what hangs on the far one is still reached through it."""
    drawing = _drawing()
    far = next(n for n in drawing.nodes if n.id == "e6")
    drawing.nodes.append(far.model_copy(update={"id": "e6b", "address": None}))
    drawing.links = [
        x.model_copy(update={"a": "e6b"}) if x.a == "e6" and x.b == "poe" else x for x in drawing.links
    ]
    assert _plan(drawing=drawing).by_id()[CAMERA].before == (RADIO, FAR)


def test_nothing_is_checked_without_a_tick_or_without_a_computer() -> None:
    assert awosnet.plan_of(THINGS, None) == Plan()
    assert awosnet.plan_of(THINGS, Saved(_drawing(), 1, "someone", NOW)) == Plan()
    assert _plan({CDP1: "alert"}).devices == ()
    # equipment that was deleted, or taken out of the drawing, is checked no more
    assert [d.id for d in _plan({PC: "from", CDP1: "alert", 999: "alert"}).devices] == [CDP1]
    assert awosnet.orders(_plan({PC: "from", CDP1: "alert"})) == [
        {"id": CDP1, "name": "CDP1", "addresses": ["192.0.2.2"]}
    ]


@pytest.mark.parametrize(
    ("addresses", "expected"),
    [
        (["192.0.2.5, 198.51.100.7"], ("computer", ("192.0.2.5", "198.51.100.7"))),
        (["192.0.2.5", "192.0.2.5", None], ("computer", ("192.0.2.5",))),
        (["100.64.0.9, 192.0.2.5"], ("tailscale", ("100.64.0.9",))),
        (["8.8.8.8"], None),  # on the internet
        (["203.0.113.4"], None),  # off limits
        (["COM3, 192.0.2.0/24, somewhere.example"], None),
        ([None], None),
    ],
)
def test_only_addresses_inside_are_given_out(addresses: list[str | None], expected: Any) -> None:
    assert awosnet.asked_at(addresses, [IPv4Network("203.0.113.0/24")]) == expected


def test_a_device_on_tailscale_is_never_given_to_the_computer() -> None:
    plan = _plan(CHECKS | {REMOTE: "quiet"})
    assert REMOTE not in {o["id"] for o in awosnet.orders(plan)}
    assert [d.id for d in plan.on_tailscale()] == [REMOTE]
    # and it needs no computer that checks
    assert [d.id for d in _plan({REMOTE: "quiet"}).devices] == [REMOTE]


# ------------------------------------------------------------------------------------------ the ticks of a drawing
def _ticked(**ticks: Check) -> Drawing:
    drawing = _drawing()
    for n in drawing.nodes:
        n.check = ticks.get(n.id)
    return drawing


def test_ticks_are_kept_beside_the_drawing() -> None:
    drawing = _ticked(e1="from", e2="alert", e4="quiet")
    assert topology.take_checks(drawing) == {PC: "from", CDP1: "alert", OFFICE: "quiet"}
    assert "check" not in drawing.model_dump_json(exclude_none=True)  # earlier releases can still read it


@pytest.mark.parametrize(
    ("ticks", "error"),
    [
        ({"e2": "alert"}, "check_needs_from"),
        ({"e1": "from", "e4": "from"}, "check_one_from"),
        ({"e1": "from", "e2": "alert", "no": "x"}, "check_needs_address"),
    ],
)
def test_ticks_that_cannot_work_are_refused(ticks: dict[str, Any], error: str) -> None:
    drawing = _ticked(**ticks)
    if error == "check_needs_address":
        next(n for n in drawing.nodes if n.id == "e2").address = "COM3"
    with pytest.raises(RecordError) as refused:
        topology.take_checks(drawing)
    assert refused.value.code == error


def test_a_tick_on_what_is_no_equipment_is_dropped() -> None:
    drawing = _ticked(hub="alert")
    assert topology.take_checks(drawing) == {}


def test_who_sees_the_ticks() -> None:
    saved = Saved(_drawing(), 1, "someone", NOW, CHECKS)
    day = NOW.date()
    assert "check" not in str(topology.view(THINGS, saved, "public", day))
    seen = {n["id"]: n["check"] for n in topology.view(THINGS, saved, "viewer", day)["nodes"]}
    assert (seen["e1"], seen["e2"], seen["e4"], seen["e10"], seen["hub"]) == (
        "from",
        "alert",
        "quiet",
        None,
        None,
    )


# ------------------------------------------------------------------------------------------ why a device was silent
def test_the_first_silent_device_on_the_way_is_the_fault() -> None:
    plan = _plan()
    why = awosnet.causes(plan, _up(FAR, CAMERA))
    assert (why[FAR], why[CAMERA], why[CDP1]) == (("self", None), ("before", FAR), (None, None))
    why = awosnet.causes(plan, _up(RADIO, FAR, CAMERA, TOWER, DESK))
    assert why[RADIO] == ("self", None)
    assert {why[i] for i in (FAR, CAMERA, TOWER, DESK)} == {("before", RADIO)}
    # a camera alone, and one whose radio link came back
    assert awosnet.causes(plan, _up(CAMERA))[CAMERA] == ("self", None)


def test_nothing_answering_at_all_is_the_computers_own_connection() -> None:
    plan = _plan()
    assert set(awosnet.causes(plan, _up(*_up())).values()) == {("all", None)}
    # one device alone says nothing about the computer
    assert awosnet.causes(plan, {CDP1: False}) == {CDP1: ("self", None)}


# ------------------------------------------------------------------------------------------ whose clock counts
def test_a_wrong_clock_on_the_computer_does_no_harm() -> None:
    for wrong in (timedelta(0), timedelta(minutes=5), timedelta(days=-400)):
        sent = int((NOW + wrong).timestamp() * 1000)
        assert awosnet.minute_of(sent - 10_000, sent, NOW) == NOW.replace(second=0)
        assert awosnet.minute_of(sent - 190_000, sent, NOW) == NOW.replace(minute=57, hour=2, second=0)
        assert awosnet.minute_of(sent + 1, sent, NOW) is None  # measured after it was sent
        week = 7 * 86_400_000
        assert awosnet.minute_of(sent - week, sent, NOW) is not None
        assert awosnet.minute_of(sent - week - 60_000, sent, NOW) is None


def test_a_message_becomes_rows_of_ticked_devices_only() -> None:
    result = [
        {"id": CDP1, "up": True, "ms": 1.0},
        {"id": CAMERA, "up": False, "ms": 3},
        {"id": 77, "up": True},
    ]
    message = Message.model_validate(
        {
            "sent": 600_000,
            "rounds": [
                {"at": 590_000, "results": result},
                {"at": 589_000, "results": [{"id": CDP1, "up": False}]},  # the same minute once more
                {"at": 700_000, "results": result},  # from the future
            ],
        }
    )
    rows = awosnet.rows_of(_plan(), message, NOW)
    assert [(r["id"], r["up"], r["ms"], r["cause"]) for r in rows] == [
        (CDP1, True, 1.0, None),
        (CAMERA, False, None, "self"),
    ]
    assert {r["time"] for r in rows} == {NOW.replace(second=0)}


@pytest.mark.parametrize(
    "wrong",
    [
        {"sent": 10**18},  # no date a clock can show
        {"rounds": []},
        {"sent": "yesterday"},
        {"sent": 1, "rounds": [{"at": 1, "results": [{"id": 1, "up": True, "ms": -1}]}]},
        {"sent": 1, "rounds": [{"at": 1, "results": []}] * (awosnet.MAX_ROUNDS + 1)},
        {"sent": 1, "rounds": [{"at": 1, "results": [{"id": 1, "up": True}] * (awosnet.MAX_DEVICES + 1)}]},
    ],
)
def test_a_message_that_is_not_one_is_refused(wrong: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Message.model_validate(wrong)


# ------------------------------------------------------------------------------------------ the Problems panel
MIN = NOW.replace(second=0)
SINCE = MIN - timedelta(minutes=20)


def _states(**silent: tuple[str, int]) -> dict[int, Now]:
    """Every device answers, except the named ones: (the cause, the minutes in a row)."""
    ids = {name.lower(): i for name, i in globals().items() if name.isupper() and isinstance(i, int)}
    out = {d.id: Now("up", MIN, 1.0) for d in _plan().devices}
    for name, (cause, run) in silent.items():
        out[ids[name]] = Now(cause, MIN, since=SINCE, run=run)
    return out


def _found(states: dict[int, Now], problems: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    told = awosnet.explain(problems or [], _plan(), states)
    return awosnet.found(_plan(), states, told, NOW, "/there")


def test_a_silent_device_is_a_problem_after_five_minutes_and_takes_others_along() -> None:
    assert _found(_states()) == []
    assert _found(_states(camera=("self", 4))) == []
    [item] = _found(_states(camera=("self", 5)))
    assert item == {
        "code": "awos_device_silent",
        "severity": "major",
        "link": "/there",
        "params": {"since": SINCE, "device": "Camera", "pc": "Checking PC"},
    }
    [item] = _found(_states(far=("self", 5), camera=("before", 5)))
    assert (item["code"], item["params"]["device"], item["params"]["names"]) == (
        "awos_cut_off",
        "Radio far",
        "Camera",
    )


def test_a_computer_somebody_may_switch_off_is_no_problem() -> None:
    assert _found(_states(office=("self", 5), desk=("self", 5))) == []


def test_nothing_answering_is_one_problem() -> None:
    names = ("cdp1", "cdp2", "office", "radio", "far", "camera", "tower", "desk")
    [item] = _found(_states(**dict.fromkeys(names, ("all", 5))))
    assert (item["code"], item["severity"], item["params"]["since"]) == ("awos_all_silent", "major", SINCE)
    assert _found(_states(**dict.fromkeys(names, ("all", 2)))) == []


def test_a_computer_that_stopped_reporting_is_a_small_problem() -> None:
    def old(minutes: int) -> dict[int, Now]:
        return {d.id: Now("unknown", MIN - timedelta(minutes=minutes)) for d in _plan().devices}

    assert _found(old(6)) == []  # nothing is known, and it may only be starting again
    [item] = _found(old(14))
    assert (item["code"], item["severity"]) == ("awos_pc_silent", "minor")
    assert item["params"] == {"since": MIN - timedelta(minutes=13), "pc": "Checking PC"}
    assert _found({d.id: Now("none") for d in _plan().devices}) == []  # it was never installed


def test_a_cdp_is_told_apart_from_the_way_to_it() -> None:
    def cut(*codes: str) -> list[dict[str, Any]]:
        return [{"code": c, "severity": "major", "link": "/", "params": {"cdp": "CDP1"}} for c in codes]

    # SIMOLA doesn't reach it, the computer inside does: only the way is broken. One of two items says so
    problems = cut("source_unavailable", "cdp_unreachable")
    assert _found(_states(), problems) == []
    assert [p["params"].get("inside") for p in problems] == [None, "answers"]
    assert problems[1]["params"]["pc"] == "Checking PC"
    # nobody reaches it: one item, not two
    problems = cut("cdp_unreachable")
    assert _found(_states(cdp1=("self", 5)), problems) == []
    assert problems[0]["params"]["inside"] == "silent"
    # only the computer inside doesn't: an item of its own
    [item] = _found(_states(cdp1=("self", 5)))
    assert (item["code"], item["params"]["device"]) == ("awos_cdp_silent", "CDP1")
    # nothing is measured: nothing is said
    problems = cut("cdp_unreachable")
    _found({d.id: Now("unknown", MIN - timedelta(minutes=5)) for d in _plan().devices}, problems)
    assert "inside" not in problems[0]["params"]


def test_how_simola_itself_sees_a_cdp() -> None:
    fine = {"code": "CDP1", "reachability": "reachable", "data_flow": "producing"}
    source = {"cdp": "CDP1", "available": True}
    assert awosnet.simola_side(fine, [source]) == "data"
    assert awosnet.simola_side(fine | {"data_flow": "not_producing"}, [source]) == "answers"
    assert awosnet.simola_side(fine | {"reachability": "unreachable"}, [source]) == "lost"
    assert awosnet.simola_side(fine, [source | {"available": False}]) == "lost"
    assert awosnet.simola_side(fine | {"contact": {"state": "lost"}}, []) == "lost"
    unknown = fine | {"data_flow": "unknown", "reachability": "unknown"}
    assert awosnet.simola_side(unknown, [source]) == "unknown"


# ------------------------------------------------------------------------------------------ Tailscale's list
LIST = {
    "BackendState": "Running",
    "Self": {"Online": True},
    "Peer": {
        "a": {"HostName": "x", "Online": True, "TailscaleIPs": ["100.64.0.9", "fd7a::9"]},
        "b": {"HostName": "y", "Online": False, "TailscaleIPs": ["100.64.0.10"]},
    },
}


def test_tailscales_list_says_who_is_online() -> None:
    assert tailnet.online(LIST) == {"100.64.0.9": True, "fd7a::9": True, "100.64.0.10": False}
    # while SIMOLA's own Tailscale isn't connected, its list says nothing
    assert tailnet.online(LIST | {"Self": {"Online": False}}) == {}
    assert tailnet.online(LIST | {"BackendState": "NeedsLogin", "Self": None, "Peer": None}) == {}


def test_a_device_in_the_list_gets_its_minute_and_another_none() -> None:
    [remote] = _plan({REMOTE: "quiet"}).on_tailscale()
    minute = {"time": MIN, "id": REMOTE, "ms": None, "before": None}
    assert tailnet.rows_of([remote], {"100.64.0.9": True}, NOW) == [minute | {"up": True, "cause": None}]
    assert tailnet.rows_of([remote], {"100.64.0.9": False}, NOW) == [minute | {"up": False, "cause": "self"}]
    assert tailnet.rows_of([remote], {"100.64.0.77": True}, NOW) == []


async def test_the_list_is_read_from_the_socket_file(tmp_path: Path) -> None:
    import asyncio
    import json

    asked: list[bytes] = []

    async def answer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        asked.append(await reader.readuntil(b"\r\n\r\n"))
        body = json.dumps(LIST).encode()
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
        await writer.drain()
        writer.close()

    socket = tmp_path / "t.sock"
    server = await asyncio.start_unix_server(answer, path=str(socket))
    async with server:
        assert await tailnet.read_status(socket) == LIST
    assert asked[0].startswith(b"GET /localapi/v0/status ") and b"Host: local-tailscaled.sock" in asked[0]


@pytest.mark.parametrize(
    "said",
    [
        b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n",
        b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\nnope",
        b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n[]",
        b"what?\r\n\r\n",
        b"",
        None,
    ],
)
async def test_a_list_that_cannot_be_read_stops_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, said: bytes | None
) -> None:
    """Whatever Tailscale answers, or when its socket file isn't there: no minute is written, and the worker goes on."""
    import asyncio

    async def answer(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.readuntil(b"\r\n\r\n")
        writer.write(said or b"")
        await writer.drain()
        writer.close()

    class Engine:
        def connect(self) -> Engine:
            return self

        async def __aenter__(self) -> None: ...
        async def __aexit__(self, *_: object) -> None: ...

    async def plan(*_: object) -> awosnet.Plan:
        return _plan({REMOTE: "quiet"})

    monkeypatch.setattr(awosnet, "plan", plan)
    path = tmp_path / "t.sock"
    reader = tailnet.TailnetReader(Engine(), path)  # type: ignore[arg-type]
    if said is None:
        assert await reader.cycle([object()], NOW) == 0  # type: ignore[list-item]
    else:
        async with await asyncio.start_unix_server(answer, path=str(path)):
            assert await reader.cycle([object()], NOW) == 0  # type: ignore[list-item]
    assert reader.failing
