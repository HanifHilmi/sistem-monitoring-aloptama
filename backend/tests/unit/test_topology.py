"""The drawing of a system's topology (FR-REG-010, D:TOPO): what each role gets, and what can be saved."""

from __future__ import annotations

import inspect
import json
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from simola import equipment, topology
from simola.api.routers.topology import TopologyBody
from simola.equipment import Equipment
from simola.records import RecordError
from simola.records_import import ImportRefused
from simola.registry import Site, System
from simola.topology import Drawing, Saved, Things
from simola.topology_import import TopologyDoc, drawing_of

TODAY = date(2026, 12, 30)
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
SECRET = "192.0.2.17"


def _item(id_: int, code: str, name: str, place: str = "server", **more: Any) -> Equipment:
    fields = {"cdp": None, "in_service_from": None, "in_service_to": None, "notes": "a note"} | more
    return Equipment(id_, 1, code, name, place, "Runway 04" if place == "04" else "Server & Client", **fields)


ITEMS = [_item(11, "SRV-1", "Server one", cdp="CDP1"), _item(12, "UPS-9", "Battery box")]
THINGS = Things(SYSTEM, ITEMS)
DRAWING: dict[str, Any] = {
    "areas": [
        {"id": "rw", "kind": "runway", "left": "22", "right": "04", "x": 0, "y": 0, "w": 900, "h": 80},
        {"id": "a1", "label": "Server room", "x": 0, "y": 200, "w": 500, "h": 300},
    ],
    "nodes": [
        {"id": "n1", "kind": "equipment", "equipment": 11, "icon": "server", "x": 100, "y": 300}
        | {"address": SECRET},
        {"id": "n2", "kind": "site", "site": "04", "icon": "site", "x": 100, "y": 150},
        {"id": "n3", "kind": "free", "name": "Hub", "icon": "hub", "x": 300, "y": 300, "address": SECRET},
        {"id": "n4", "kind": "aftn", "icon": "aftn", "x": 500, "y": 300},
    ],
    "links": [
        {"id": "l1", "a": "n1", "b": "n3", "type": "cable"},
        {"id": "l2", "a": "n2", "b": "n3", "type": "radio"},
    ],
}


def _drawing(**change: Any) -> Drawing:
    return Drawing.model_validate(json.loads(json.dumps(DRAWING)) | change)


def _saved(drawing: Drawing | None = None) -> Saved:
    return Saved(drawing or _drawing(), 3, "someone", datetime(2026, 12, 30, 1, tzinfo=UTC))


def _nodes(*nodes: dict[str, Any]) -> Drawing:
    full = [{"id": f"n{i}", "kind": "free", "icon": "box", "x": 0, "y": 0} | n for i, n in enumerate(nodes)]
    return Drawing.model_validate({"areas": [], "nodes": full, "links": []})


# ------------------------------------------------------------------------------------------ who sees what
def test_the_public_gets_names_areas_and_lines_and_nothing_else() -> None:
    v = topology.view(THINGS, _saved(), "public", TODAY)
    assert set(v) == {"system", "saved", "areas", "nodes", "links"}
    assert all(set(n) == {"id", "name", "icon", "x", "y"} for n in v["nodes"])
    assert [n["name"] for n in v["nodes"]] == ["Server one", "Runway 04", "Hub", "AFTN"]
    said = json.dumps(v)
    for hidden in (
        SECRET,
        "address",
        "SRV-1",
        "CDP1",
        "a note",
        "Battery box",
        "someone",
        "tray",
        "in_service",
    ):
        assert hidden not in said, hidden


def test_a_viewer_gets_the_details_without_a_single_address() -> None:
    v = topology.view(THINGS, _saved(), "viewer", TODAY, {11: [{}, {}]})
    server = v["nodes"][0]
    assert (server["kind"], server["equipment"]["code"], server["equipment"]["parts"]) == (
        "equipment",
        "SRV-1",
        2,
    )
    assert [(t["kind"], t["name"]) for t in v["tray"]] == [
        ("equipment", "Battery box"),
        ("intranet", "Intranet BMKG"),
    ]
    said = json.dumps(v, default=str)
    assert SECRET not in said and "address" not in said and "version" not in v and "saved_by" not in v
    assert "a note" not in said


def test_only_an_admin_gets_addresses_and_the_version() -> None:
    v = topology.view(THINGS, _saved(), "admin", TODAY)
    assert [n["address"] for n in v["nodes"]] == [SECRET, None, SECRET, None]
    assert (v["version"], v["saved_by"]) == (3, "someone")
    assert topology.view(THINGS, None, "admin", TODAY)["version"] == 0


def test_a_name_with_an_address_from_before_is_not_shown_to_the_public() -> None:
    things = Things(SYSTEM, [replace(ITEMS[0], name=f"Server {SECRET}")])
    nodes = topology.view(things, _saved(), "public", TODAY)["nodes"]
    assert nodes[0]["name"] == "Server …"


# ------------------------------------------------------------------------------------------ what it names
def test_new_names_show_at_once_and_deleted_equipment_leaves_with_its_lines() -> None:
    renamed = Things(SYSTEM, [replace(ITEMS[0], name="Main server"), ITEMS[1]])
    assert topology.view(renamed, _saved(), "public", TODAY)["nodes"][0]["name"] == "Main server"
    without = topology.view(Things(SYSTEM, [ITEMS[1]]), _saved(), "admin", TODAY)
    assert [n["id"] for n in without["nodes"]] == ["n2", "n3", "n4"]
    assert [x["id"] for x in without["links"]] == ["l2"]
    no_aftn = Things(replace(SYSTEM, aftn=False), ITEMS)
    assert "n4" not in [n["id"] for n in topology.view(no_aftn, _saved(), "public", TODAY)["nodes"]]
    # what is no longer used stays in the drawing until an Admin takes it out, but isn't offered again
    ended = datetime(2026, 5, 1, tzinfo=UTC)
    old = Things(SYSTEM, [replace(e, in_service_to=ended) for e in ITEMS])
    v = topology.view(old, _saved(), "viewer", TODAY)
    assert v["nodes"][0]["equipment"]["in_service"] is False
    assert "Battery box" not in [t["name"] for t in v["tray"]]


def test_equipment_has_one_name_and_only_other_things_have_one_of_their_own() -> None:
    d = topology.checked(
        _nodes(
            {"kind": "equipment", "equipment": 11, "name": " Server  at Stamet "},
            {
                "kind": "equipment",
                "equipment": 12,
                "name": "Battery box",
            },  # the name it has: it follows a new one
            {"kind": "intranet", "name": "Test server"},
        ),
        THINGS,
    )
    assert [n.name for n in d.nodes] == ["Server at Stamet", None, "Test server"]
    assert topology.new_names(d) == {
        11: "Server at Stamet"
    }  # for the registry; the intranet's stays in the drawing


def test_a_thing_can_have_several_addresses() -> None:
    def address(value: str | None) -> str | None:
        return _nodes({"kind": "free", "name": "Hub", "address": value}).nodes[0].address

    assert address("192.0.2.1") == "192.0.2.1"  # as it was saved before v2.37
    assert address(" 192.0.2.1 ,198.51.100.1,, 192.0.2.1") == "192.0.2.1, 198.51.100.1"
    assert address(",") is None and address(None) is None
    assert address(", ".join(f"192.0.2.{i}" for i in range(6))) is not None
    for wrong in (", ".join(f"192.0.2.{i}" for i in range(7)), "a" * 61):
        with pytest.raises(ValidationError):
            address(wrong)


def test_two_boxes_of_one_piece_of_equipment_cannot_have_two_names() -> None:
    def boxes(*names: str | None) -> Drawing:
        return topology.checked(
            _nodes(*({"kind": "equipment", "equipment": 11, "name": n} for n in names)), THINGS
        )

    assert topology.new_names(boxes("Radio", "Radio")) == {11: "Radio"}
    assert topology.new_names(boxes(None, "Server one")) == {}
    with pytest.raises(RecordError, match="two_names"):
        topology.new_names(boxes("Radio, tower", "Radio, server"))


def test_the_kinds_of_lines() -> None:
    link = {"id": "l1", "a": "n1", "b": "n3"}
    for kind in ("cable", "wireless", "serial", "radio", "power", "cloud"):
        [line] = _drawing(links=[link | {"type": kind}]).links
        assert line.type == kind
    with pytest.raises(ValidationError):
        _drawing(links=[link | {"type": "string"}])


# ------------------------------------------------------------------------------------------ what can be saved
@pytest.mark.parametrize(
    "name",
    [
        "PC 192.0.2.17",
        "192.0.2.17",
        "Hub 10.0.0",
        "Hub (192.168.0)",
        "aa:bb:cc:dd:ee:ff",
        "http://hub",
        "172.16.1 hub",
    ],
)
def test_a_public_name_that_looks_like_an_address_is_refused(name: str) -> None:
    with pytest.raises(RecordError, match="name_is_address"):
        topology.checked(_nodes({"name": name}), THINGS)
    area = [{"id": "a", "label": name, "x": 0, "y": 0, "w": 100, "h": 100}]
    with pytest.raises(RecordError, match="name_is_address"):
        topology.checked(Drawing(areas=area, nodes=[], links=[]), THINGS)  # type: ignore[arg-type]
    fields = {"name": name, "place": "server", "in_service_from": None, "in_service_to": None}
    with pytest.raises(RecordError, match="name_is_address"):
        equipment.check_fields(SYSTEM, fields, cdp=None)


@pytest.mark.parametrize(
    "name", ["Runway 04", "Hub 1.2.3", "AWOS CAT.III", "PC-1 (lantai 2)", "Radio 5.8 GHz", "22/04"]
)
def test_an_ordinary_name_is_not_an_address(name: str) -> None:
    assert topology.checked(_nodes({"name": name}), THINGS).nodes[0].name == name


def test_a_drawing_that_does_not_hold_together_is_refused() -> None:
    ends = {"id": "l1", "a": "n1", "b": "n1"}
    for change in (
        {"nodes": [*DRAWING["nodes"], DRAWING["nodes"][0]]},
        {"links": [ends]},
        {"links": [ends | {"b": "nowhere"}]},
        {"links": [DRAWING["links"][0], DRAWING["links"][0]]},
    ):
        with pytest.raises(RecordError, match="invalid_drawing"):
            topology.checked(_drawing(**change), THINGS)
    with pytest.raises(RecordError, match="name_required"):
        topology.checked(_nodes({"name": "  "}), THINGS)


@pytest.mark.parametrize(
    "change",
    [
        {"icon": "skull"},
        {"x": 99_999},
        {"name": "x" * 61},
        {"address": "<script>"},
        {"id": "a b"},
        {"password": "x"},
        {"kind": "other"},
    ],
)
def test_the_body_takes_only_what_a_drawing_has(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        _nodes({"name": "Hub"} | change)
    with pytest.raises(ValidationError):
        TopologyBody.model_validate(DRAWING)  # without the version it was opened with


def test_what_vanished_meanwhile_and_double_lines_are_left_out_of_a_save() -> None:
    more = [
        {"id": "l3", "a": "n3", "b": "n1", "type": "cable"},  # the first one, the other way round
        {"id": "l4", "a": "n3", "b": "n1", "type": "power"},
    ]
    d = topology.checked(_drawing(links=DRAWING["links"] + more), Things(SYSTEM, ITEMS))
    assert [x.id for x in d.links] == ["l1", "l2", "l4"]
    gone = topology.checked(_drawing(), Things(SYSTEM, []))
    assert ([n.id for n in gone.nodes], [x.id for x in gone.links]) == (["n2", "n3", "n4"], ["l2"])


def test_the_audit_log_gets_names_and_counts_but_no_address() -> None:
    before = topology.checked(_drawing(), THINGS)
    after = before.model_copy(deep=True)
    after.nodes[0].address = "198.51.100.4"
    after.nodes[2].name, after.nodes[2].x = "Main hub", 320
    after.nodes = after.nodes[:3]
    after.links = after.links[:1]
    was, now = topology.changes(before, after, THINGS)
    assert was == {"things": 4, "links": 2}
    assert now == {
        "things": 3,
        "links": 1,
        "taken_out": ["AFTN"],
        "renamed": ["Hub → Main hub"],
        "moved": 1,
        "addresses_changed": 1,
    }
    assert SECRET not in json.dumps([was, now]) and "198.51" not in json.dumps([was, now])


# ------------------------------------------------------------------------------------------ before the first save
def test_a_system_nobody_has_drawn_starts_empty_with_everything_waiting() -> None:
    for role in ("public", "viewer", "admin"):
        v = topology.view(THINGS, None, role, TODAY)
        assert (v["saved"], v["areas"], v["nodes"], v["links"]) == (False, [], [], [])
    assert {"Battery box", "Runway 04", "AFTN"} <= {w["name"] for w in v["tray"]}
    assert "tray" not in topology.view(THINGS, None, "public", TODAY)


@pytest.mark.parametrize(
    ("name", "icon"),
    [
        ("UPS", "ups"),
        ("PC Client 2", "pc"),
        ("CDP1", "server"),
        ("PC Server", "server"),
        ("Radio Link", "ap"),
        ("Radio (Antenna Omni)", "radio"),
        ("Router Starlink", "cloud"),
        ("Solar Panel", "solar"),
        ("Something", "box"),
    ],
)
def test_the_first_picture(name: str, icon: str) -> None:
    assert topology.guess_icon(_item(1, "X-1", name)) == icon


# ------------------------------------------------------------------------------------------ the file
DOC: dict[str, Any] = {
    "system": "TEST",
    "areas": [{"label": "Room", "x": 0, "y": 200, "w": 500, "h": 300}],
    "things": [
        {"key": "srv", "equipment": "SRV-1", "x": 100, "y": 300},
        {"key": "s", "site": "04", "x": 100, "y": 100},
        {"key": "net", "kind": "intranet", "name": "Test server", "x": 300, "y": 100},
        {"key": "hub", "name": "Hub", "icon": "hub", "x": 300, "y": 300},
    ],
    "links": [["s", "hub"], ["hub", "srv", "radio"]],
}


def test_a_prepared_drawing_goes_by_codes() -> None:
    d = drawing_of(TopologyDoc.model_validate(DOC), SYSTEM, ITEMS)
    assert [(n.kind, n.equipment, n.site, n.icon) for n in d.nodes] == [
        ("equipment", 11, None, "server"),
        ("site", None, "04", "site"),
        ("intranet", None, None, "server"),
        ("free", None, None, "hub"),
    ]
    assert [(x.a, x.b, x.type) for x in d.links] == [("s", "hub", "cable"), ("hub", "srv", "radio")]
    old = [replace(ITEMS[0], code="SRV-2", former_codes=("SRV-1",))]
    assert drawing_of(TopologyDoc.model_validate(DOC), SYSTEM, old).nodes[0].equipment == 11


def test_a_prepared_drawing_says_everything_that_is_wrong_with_it() -> None:
    bad = DOC | {
        "things": [
            {"key": "x", "equipment": "NOPE", "x": 0, "y": 0},
            {"key": "y", "site": "99", "x": 0, "y": 0},
            {"key": "z", "site": "04", "kind": "aftn", "x": 0, "y": 0},
        ],
        "links": [["x", "q"]],
    }
    with pytest.raises(ImportRefused) as e:
        drawing_of(TopologyDoc.model_validate(bad), SYSTEM, ITEMS)
    assert e.value.problems == [
        "x: no equipment NOPE",
        "y: no site 99",
        "z: give one of kind, equipment and site",
        "line x - q: no thing q",
    ]
    wrong = DOC | {
        "things": [{"key": "h", "name": "Hub", "x": 0, "y": 0, "address": "<192.0.2.9>"}],
        "links": [],
    }
    with pytest.raises(ImportRefused) as e:
        drawing_of(TopologyDoc.model_validate(wrong), SYSTEM, ITEMS)
    assert "192.0.2.9" not in str(e.value.problems)  # the address isn't repeated


def test_nothing_that_counts_or_leaves_simola_reads_the_drawing() -> None:
    from simola import netfigures, network
    from simola.api.routers import integration
    from simola.kpi import engine

    for module in (engine, network, netfigures, integration):
        assert "topology" not in inspect.getsource(module), module.__name__
