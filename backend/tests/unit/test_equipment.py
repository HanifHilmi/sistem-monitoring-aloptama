"""Supporting equipment (FR-REG-008, D:EQUIP): what is accepted, and that it is not in any count."""

from __future__ import annotations

import inspect
from datetime import UTC, date, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from simola import equipment, records
from simola.equipment import Equipment, check_code, check_fields
from simola.equipment_import import EquipmentDoc
from simola.records import RecordError
from simola.registry import Cdp, Site, System

SYSTEM = System(
    id=1,
    code="TEST",
    type_code="AWOS_CAT3",
    kpi_profile="cat3",
    name_en="Test",
    name_id="Uji",
    icao=None,
    coverage_start=datetime(2026, 1, 1, tzinfo=UTC),
    cdps=(Cdp(7, "CDP1", 1),),
    sites=(Site(3, "RWY04", "R04", "04", "Runway 04", "Runway 04", 1, ()),),
)
OK: dict[str, Any] = {
    "name": "UPS",
    "place": "server",
    "in_service_from": None,
    "in_service_to": None,
    "notes": None,
}


def _t(day: int) -> datetime:
    return datetime(2026, 5, day, tzinfo=UTC)


@pytest.mark.parametrize("code", ["UPS", "CDP1", "PC-1", "A-B-2", "X" * 20])
def test_a_code_is_capitals_digits_and_hyphens(code: str) -> None:
    assert check_code(code, {"ATRH"}) == code


@pytest.mark.parametrize(
    ("code", "why"),
    [
        (None, "code_required"),
        ("", "code_required"),
        ("ups", "invalid_code"),
        ("PC 1", "invalid_code"),
        ("-UPS", "invalid_code"),
        ("UPS-", "invalid_code"),
        ("PC--1", "invalid_code"),
        ("UPS\n", "invalid_code"),
        ("PC/1", "invalid_code"),
        ("X" * 21, "invalid_code"),
        ("ATRH", "code_is_a_sensor"),
    ],
)
def test_a_code_that_would_break_a_link_or_a_history_is_refused(code: str | None, why: str) -> None:
    with pytest.raises(RecordError) as refused:
        check_code(code, {"ATRH"})
    assert refused.value.code == why


@pytest.mark.parametrize(
    ("change", "cdp", "why"),
    [
        ({"name": ""}, None, "name_required"),
        ({"place": "99"}, None, "place_required"),
        ({"place": None}, None, "place_required"),
        ({"in_service_from": _t(2), "in_service_to": _t(2)}, None, "invalid_period"),
        ({"in_service_to": _t(2)}, "CDP1", "equipment_is_read"),
    ],
)
def test_refused_fields(change: dict[str, Any], cdp: str | None, why: str) -> None:
    with pytest.raises(RecordError) as refused:
        check_fields(SYSTEM, OK | change, cdp=cdp)
    assert refused.value.code == why


def test_accepted_fields() -> None:
    check_fields(SYSTEM, OK, cdp="CDP1")
    check_fields(SYSTEM, OK | {"place": "04", "in_service_from": _t(1), "in_service_to": _t(2)}, cdp=None)


def test_the_page_shows_whether_it_is_in_service() -> None:
    ended = Equipment(1, 1, "UPS", "UPS", "server", "Server & Client", None, None, _t(2), None)
    assert equipment.view(ended, date(2026, 5, 1))["in_service"] is True
    assert equipment.view(ended, date(2026, 5, 2))["in_service"] is False
    assert equipment.where(SYSTEM, ended) == "TEST:UPS"


def test_an_import_file_with_an_unknown_field_is_refused() -> None:
    entry = {"system": "TEST", "code": "UPS", "name": "UPS", "place": "server"}
    assert EquipmentDoc.model_validate({"equipment": [entry]}).equipment[0].parts == []
    for bad in ({"equipment": []}, {"equipment": [entry | {"serial_number": "1"}]}):
        with pytest.raises(ValidationError):
            EquipmentDoc.model_validate(bad)


def test_the_counts_do_not_read_equipment() -> None:
    """What counts laik operasi and calibrations goes by component ids, so equipment can't get into it."""
    for fn in (records.laik_on, records.summaries, records.calibration_on, records.overdue_problems):
        assert "equipment" not in inspect.getsource(fn)
