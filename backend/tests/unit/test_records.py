"""Records, parts and calibration rules (R2.5, R3.7, FR-REG-004/005, PRD §9.5)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from simola import records
from simola.records import (
    LAIK_STATES,
    MAIN_PART,
    RecordError,
    add_months,
    calibrated,
    calibrated_parts,
    calibration_status,
    certificate_says,
    check_calibration,
    check_installed,
    check_place,
    check_removal,
    check_replacement,
    deciding_calibration,
    in_service_on,
    laik_count,
    laik_state,
    public_part,
    same_part_name,
)
from simola.records_import import ImportDoc
from simola.registry import Component, Site, System

TODAY = date(2026, 11, 5)


@pytest.mark.parametrize(
    ("start", "months", "expected"),
    [
        (date(2026, 1, 31), 1, date(2026, 2, 28)),
        (date(2028, 1, 31), 1, date(2028, 2, 29)),  # leap year
        (date(2026, 11, 30), 3, date(2027, 2, 28)),
        (date(2026, 12, 15), 1, date(2027, 1, 15)),
        (date(2026, 3, 31), 12, date(2027, 3, 31)),
        (date(2026, 5, 10), 120, date(2036, 5, 10)),
    ],
)
def test_add_months_keeps_the_day_or_takes_the_last_one(start: date, months: int, expected: date) -> None:
    assert add_months(start, months) == expected


@given(st.dates(min_value=date(1950, 1, 1), max_value=date(2100, 1, 1)), st.integers(1, 120))
def test_add_months_lands_in_the_right_month_and_never_rolls_over(start: date, months: int) -> None:
    out = add_months(start, months)
    assert (out.year - start.year) * 12 + out.month - start.month == months
    assert out.day <= start.day
    assert out > start


def test_status_follows_the_due_date_and_window() -> None:
    last = date(2025, 11, 1)

    def status(due: date, window: int = 30) -> str:
        return str(calibration_status(due, last, TODAY, window)["status"])

    assert calibration_status(None, None, TODAY, 30) == {
        "status": "unknown",
        "last": None,
        "next_due": None,
        "days_left": None,
        "validated_on": None,
        "pending": False,
        "result": None,
        "state": "none",
        "laik": False,
    }
    assert status(TODAY - timedelta(days=1)) == "overdue"  # overdue starts the day after the due date
    assert status(TODAY) == "due_soon"
    assert status(TODAY + timedelta(days=30)) == "due_soon"
    assert status(TODAY + timedelta(days=31)) == "ok"
    assert status(TODAY + timedelta(days=31), window=60) == "due_soon"
    out = calibration_status(TODAY - timedelta(days=4), last, TODAY, 30)
    assert out == {
        "status": "overdue",
        "last": last,
        "next_due": TODAY - timedelta(days=4),
        "days_left": -4,
        "validated_on": None,
        "pending": True,  # done, certificate not validated yet
        "result": None,
        "state": "overdue",
        "laik": False,
    }
    validated = calibration_status(TODAY + timedelta(days=90), last, TODAY, 30, last + timedelta(days=4))
    assert validated["status"] == "ok" and validated["pending"] is False


def test_a_component_is_laik_operasi_as_agreed() -> None:
    """FR-REG-005 [D:LAIK]: the latest calibration in date, and a certificate that does not say tidak laik."""
    due, validated = date(2027, 10, 8), date(2027, 1, 12)
    before, after = validated - timedelta(days=1), validated + timedelta(days=1)

    assert laik_state(None, TODAY, None, None) == "none"
    # from the calibration day on, while the certificate is in process
    assert laik_state(due, date(2026, 10, 8), None, None) == "process"
    assert laik_state(due, before, validated, "laik") == "process"
    # the certificate counts from the day it was validated
    assert laik_state(due, validated, validated, "laik") == "laik"
    assert laik_state(due, before, validated, "tidak_laik") == "process"
    assert laik_state(due, validated, validated, "tidak_laik") == "tidak_laik"
    assert laik_state(due, due + timedelta(days=1), validated, "tidak_laik") == "tidak_laik"
    # a certificate entered before v2.15 has no result: it does not say tidak laik
    assert laik_state(due, after, validated, None) == "laik"
    # the due day still counts, the day after does not
    assert laik_state(due, due, validated, "laik") == "laik"
    assert laik_state(due, due + timedelta(days=1), validated, "laik") == "overdue"
    assert laik_state(due, due + timedelta(days=1), None, None) == "overdue"

    states = [
        calibration_status(due, date(2026, 10, 8), after, 30, v, r)
        for v, r in (
            (validated, "laik"),
            (None, None),
            (validated, "tidak_laik"),
        )
    ]
    states += [
        calibration_status(None, None, after, 30),
        calibration_status(before, date(2026, 1, 1), after, 30),
    ]
    assert [s["laik"] for s in states] == [True, True, False, False, False]
    assert laik_count(states) == {
        "laik": 2,
        "total": 5,
        "n_laik": 1,
        "n_process": 1,
        "n_tidak_laik": 1,
        "n_overdue": 1,
        "n_replaced": 0,
        "n_none": 1,
    }


def _part(id_: int, role: str, installed: date | None, removed: date | None = None) -> dict[str, Any]:
    return {"id": id_, "role": role, "installed": installed, "removed_on": removed}


def test_a_calibration_counts_only_while_its_sensor_is_installed() -> None:
    """D:SWAP: the sensor was calibrated on 8 October and replaced on 14 October."""
    main = MAIN_PART["ATRH"]
    swap = date(2026, 10, 14)
    parts = [
        _part(2, "Thermohygrometer", date(2025, 12, 23), swap),
        _part(40, "MARS", date(2025, 12, 23)),
        _part(41, "thermohygrometer ", swap),
    ]
    old = ("old", date(2026, 10, 8), None)

    def on(day: date, *cals: tuple[str, date, int | None]) -> tuple[object, bool]:
        return deciding_calibration([c for c in cals if c[1] <= day], parts, main, day)

    assert on(date(2026, 10, 13), old) == ("old", False)
    assert on(swap, old) == (None, True)  # from the day it came out
    assert on(date(2026, 12, 31), old) == (None, True)
    # the new sensor's own calibration, done after it went in
    new = ("new", date(2026, 11, 20), None)
    assert on(date(2026, 11, 19), new, old) == (None, True)
    assert on(date(2026, 11, 20), new, old) == ("new", False)
    # or before it was sent: older than the old sensor's, it names its part and counts from the day it went in
    lab = ("lab", date(2026, 9, 1), 41)
    assert on(date(2026, 10, 13), old, lab) == ("old", False)
    assert on(swap, old, lab) == ("lab", False)
    # without naming it, that date belongs to the sensor before
    assert on(swap, old, ("lab", date(2026, 9, 1), None)) == (None, True)
    # one done on the day of the swap is the new sensor's
    assert on(swap, ("same day", swap, None), old) == ("same day", False)
    # one that names an accessory was still done with the sensor of that day: it does not cover the new one
    assert on(date(2026, 10, 13), ("shield", date(2026, 10, 8), 40)) == ("shield", False)
    assert on(swap, ("shield", date(2026, 10, 8), 40)) == (None, True)
    assert on(swap, ("shield", swap, 40)) == ("shield", False)


def test_an_accessory_or_an_unknown_sensor_changes_nothing() -> None:
    day, cal = date(2026, 12, 1), ("cal", date(2026, 10, 8), None)
    # a new shield, or a component without any part on record (Tambelan, AWS Digi)
    shields = [_part(1, "Barometer", None), _part(2, "Quadplate", None, date(2026, 11, 1))]
    assert deciding_calibration([cal], shields, MAIN_PART["BARO"], day) == ("cal", False)
    assert deciding_calibration([cal], [], MAIN_PART["BARO"], day) == ("cal", False)
    assert deciding_calibration([], shields, MAIN_PART["BARO"], day) == (None, False)
    # one that names an accessory counts while that is installed
    assert deciding_calibration([(*cal[:2], 2)], shields, MAIN_PART["BARO"], day) == (None, True)
    # a type whose sensor has no name of its own here
    assert deciding_calibration([cal], shields, None, day) == ("cal", False)
    # calibrated before it first went in: it counts from that day, and nothing came out before
    first = [_part(1, "Barometer", date(2026, 11, 1))]
    assert calibrated_parts(cal[1], None, first, "Barometer") == first
    assert deciding_calibration([cal], first, "Barometer", date(2026, 10, 31)) == (None, False)
    assert deciding_calibration([cal], first, "Barometer", date(2026, 11, 1)) == ("cal", False)
    # taken out without another in its place
    gone = [_part(1, "Barometer", None, date(2026, 11, 1))]
    assert deciding_calibration([cal], gone, "Barometer", day) == (None, True)


def test_components_out_of_service_are_not_counted() -> None:
    """D:LAIK, v2.18: a component counts on a day it was in service for any moment of."""
    march = [date(2026, 3, d) for d in (9, 10, 11)]
    noon = datetime(2026, 3, 10, 12, tzinfo=UTC)
    midnight = datetime(2026, 3, 10, tzinfo=UTC)

    def on(frm: datetime | None, to: datetime | None) -> list[bool]:
        c = Component(1, 1, "ATRH", False, "ATRH", "ATRH", 1, (), (), frm, to)
        return [in_service_on(c, d) for d in march]

    assert on(None, None) == [True, True, True]
    assert on(noon, None) == [False, True, True]
    assert on(None, noon) == [True, True, False]
    assert on(midnight, None) == [False, True, True]
    assert on(None, midnight) == [True, False, False]  # it left service as the day began

    states = [
        {"state": "laik"},
        {"state": "none", "in_service": False},
        {"state": "overdue", "in_service": True},
    ]
    counts = laik_count(states)
    assert (counts["laik"], counts["total"], counts["n_none"]) == (1, 2, 0)


def test_what_a_certificate_says_to_another_application() -> None:
    due, last, day = date(2027, 10, 8), date(2026, 10, 8), date(2026, 12, 1)
    validated = date(2026, 11, 1)

    def says(next_due: date | None, v: date | None, r: str | None) -> str | None:
        return certificate_says(calibration_status(next_due, last if next_due else None, day, 30, v, r))

    assert says(None, None, None) is None
    assert says(due, None, None) == "in_process"
    assert says(due, validated, "laik") == "laik"
    assert says(due, validated, "tidak_laik") == "not_laik"
    assert says(due, validated, None) is None  # entered before results were kept
    replaced = calibration_status(None, None, day, 30) | {"state": "replaced"}
    assert certificate_says(replaced) is None


def _code(fn: Callable[..., object], *args: object) -> str | None:
    try:
        fn(*args)
    except RecordError as exc:
        return exc.code
    return None


def test_calibration_checks_as_the_prd_says() -> None:
    d = date(2026, 10, 1)
    assert check_calibration(d, "Lab", date(2027, 10, 1), None, TODAY) == date(2027, 10, 1)
    assert check_calibration(d, "Lab", None, 12, TODAY) == date(2027, 10, 1)
    assert check_calibration(d, "Lab", date(2030, 1, 1), 6, TODAY) == date(2027, 4, 1)  # the interval wins
    assert check_calibration(TODAY, "Lab", None, 1, TODAY) == date(2026, 12, 5)  # today is allowed
    assert _code(check_calibration, TODAY + timedelta(days=1), "Lab", None, 12, TODAY) == "date_in_future"
    assert _code(check_calibration, d, "  ", None, 12, TODAY) == "performed_by_required"
    assert _code(check_calibration, d, "Lab", None, 0, TODAY) == "invalid_interval"
    assert _code(check_calibration, d, "Lab", None, 121, TODAY) == "invalid_interval"
    assert _code(check_calibration, d, "Lab", None, None, TODAY) == "next_due_required"
    assert _code(check_calibration, d, "Lab", d, None, TODAY) == "next_due_before_date"
    # the certificate's validation date: optional, not before the calibration, not in the future
    assert check_calibration(d, "Lab", None, 12, TODAY, date(2026, 10, 4)) == date(2027, 10, 1)
    assert check_calibration(d, "Lab", None, 12, TODAY, d) == date(2027, 10, 1)  # validated the same day
    assert _code(check_calibration, d, "Lab", None, 12, TODAY, date(2026, 9, 30)) == "validated_before_date"
    assert _code(check_calibration, d, "Lab", None, 12, TODAY, TODAY + timedelta(days=1)) == "date_in_future"
    # what the certificate says needs the day it was validated (D:LAIK)
    assert check_calibration(d, "Lab", None, 12, TODAY, d, "tidak_laik") == date(2027, 10, 1)
    assert _code(check_calibration, d, "Lab", None, 12, TODAY, None, "laik") == "validated_on_required"
    assert _code(check_calibration, d, "Lab", None, 12, TODAY, d, "ok") == "invalid_result"
    assert _code(check_installed, TODAY + timedelta(days=1), TODAY) == "date_in_future"
    assert _code(check_installed, TODAY, TODAY) is None and _code(check_installed, None, TODAY) is None


def test_place_checks() -> None:
    ok = {"lat": -1.5, "lon": 100.25, "procurement_year": 2019, "wmo_number": "12345"}
    assert _code(check_place, ok, TODAY) is None
    assert _code(check_place, {"lat": None, "lon": None}, TODAY) is None
    assert _code(check_place, {"lat": 90.5}, TODAY) == "invalid_lat"
    assert _code(check_place, {"lon": -180.1}, TODAY) == "invalid_lon"
    assert _code(check_place, {"procurement_year": 2027}, TODAY) == "year_in_future"
    assert _code(check_place, {"procurement_year": 1949}, TODAY) == "year_in_future"
    assert _code(check_place, {"wmo_number": "9674"}, TODAY) == "invalid_wmo"
    assert _code(check_place, {"wmo_number": "9674a"}, TODAY) == "invalid_wmo"


def test_serial_and_part_numbers_are_for_signed_in_users() -> None:
    part = {
        "role": "Ceilometer",
        "model": "CL51",
        "serial_number": "S123",
        "part_number": "P9",
        "firmware": "2.1",
        "notes": "spare in the store",
        "removed_reason": None,
        "created_by": "andi",
        "created_at": None,
        "updated_by": None,
        "updated_at": None,
    }
    assert public_part(part, full=True) == part
    assert public_part(part, full=False) == {"role": "Ceilometer", "model": "CL51", "firmware": "2.1"}


def test_a_part_comes_out_once_and_not_before_it_went_in() -> None:
    part = {"installed_on": date(2025, 12, 24), "removed_on": None}
    assert _code(check_removal, part, date(2026, 10, 14), TODAY) is None
    assert _code(check_removal, part, date(2025, 12, 24), TODAY) is None  # the same day
    assert _code(check_removal, part, date(2025, 12, 23), TODAY) == "removed_before_installed"
    assert _code(check_removal, part, TODAY + timedelta(days=1), TODAY) == "date_in_future"
    assert (
        _code(check_removal, {**part, "removed_on": date(2026, 1, 1)}, TODAY, TODAY) == "part_already_removed"
    )
    assert _code(check_removal, {**part, "installed_on": None}, date(2001, 1, 1), TODAY) is None
    # the new part goes in on or after the day the old one came out
    assert _code(check_replacement, date(2026, 10, 14), date(2026, 10, 14)) is None
    assert _code(check_replacement, date(2026, 10, 14), None) is None
    assert _code(check_replacement, date(2026, 10, 14), date(2026, 10, 13)) == "installed_before_removed"


def test_part_names_match_without_case_or_extra_spaces() -> None:
    assert same_part_name("Receiver  1", " receiver 1")
    assert not same_part_name("Receiver 1", "Receiver 2")


def test_an_import_file_names_only_known_fields_and_blank_means_empty() -> None:
    doc = ImportDoc.model_validate_json(
        """{"components": [{"site": "04", "type": "ATRH", "installed_on": "2025-12-23", "notes": "  "}],
            "calibrations": [{"site": "04", "type": "ATRH", "date": "2025-12-27", "performed_by": " BMKG ",
                              "interval_months": 12, "validated_on": "2025-12-31"}]}"""
    )
    [c] = doc.components
    assert c.model_fields_set == {"site", "type", "installed_on", "notes"} and c.notes is None
    assert doc.calibrations[0].performed_by == "BMKG" and doc.calibrations[0].validated_on == date(
        2025, 12, 31
    )
    # R3.7: parts per sensor, and the older form whose model and numbers go to the main part
    doc = ImportDoc.model_validate_json(
        """{"components": [{"site": "04", "type": "CEL", "parts": [{"role": " Blower ", "serial_number": "B1"}]},
                           {"site": "04", "type": "DCP", "model": "1192-240"}],
            "calibrations": [{"site": "04", "type": "CEL", "date": "2025-12-27", "performed_by": "BMKG",
                              "interval_months": 12, "part": "Ceilometer"}]}"""
    )
    assert doc.components[0].parts[0].role == "Blower" and doc.components[1].model == "1192-240"
    assert doc.calibrations[0].part == "Ceilometer"
    for bad in (
        '{"component": []}',  # a typo is refused, not ignored
        '{"components": [{"site": "04", "type": "CEL", "parts": [{"serial_number": "x"}]}]}',  # no part name
        '{"components": [{"site": "04", "type": "CEL", "parts": [{"role": "Blower", "serial": "x"}]}]}',
        '{"components": [{"site": "04", "type": "ATRH", "serial": "x"}]}',
        '{"calibrations": [{"site": "04", "type": "ATRH"}]}',  # no date
    ):
        with pytest.raises(ValueError):
            ImportDoc.model_validate_json(bad)


def test_the_public_only_learns_whether_a_component_is_calibrated() -> None:
    """D:LAIK, v2.16: the same rule as laik operasi, without the reason; None says there is no record."""
    assert {s: calibrated(s) for s in LAIK_STATES} == {
        "laik": True,
        "process": True,
        "tidak_laik": False,
        "overdue": False,
        "replaced": False,
        "none": None,
    }


# ---------------------------------------------------------------- overdue calibrations among the problems (v2.42)
def _component(id_: int, type_code: str, to: datetime | None = None) -> Component:
    return Component(id_, 1, type_code, type_code == "DCP", type_code, type_code, id_, (), (), None, to)


async def test_overdue_calibrations_are_one_problem_per_system(monkeypatch: pytest.MonkeyPatch) -> None:
    today = date(2027, 1, 1)
    first = Site(
        1, "RWY04", "WIDN", "04", "Runway 04", "Runway 04", 1, (_component(1, "DCP"), _component(2, "ATRH"))
    )
    retired = _component(4, "RAIN", to=datetime(2026, 1, 1, tzinfo=UTC))
    second = Site(2, "RWY22", "WIDN", "22", "Runway 22", "Runway 22", 2, (_component(3, "CEL"), retired))
    system = System(
        1,
        "TEST",
        "AWOS",
        "widn",
        "Test",
        "Test",
        "WIDN",
        datetime(2026, 1, 1, tzinfo=UTC),
        (),
        (first, second),
    )
    due: dict[int, date] = {}

    async def summaries(_conn: Any, ids: list[int], _today: date, _soon: int) -> dict[int, dict[str, Any]]:
        return {i: {"status": "overdue" if i in due else "ok", "next_due": due.get(i)} for i in ids}

    async def soon(_conn: Any) -> int:
        return 30

    monkeypatch.setattr(records, "summaries", summaries)
    monkeypatch.setattr(records, "due_soon_days", soon)

    async def found() -> list[dict[str, Any]]:
        return await records.overdue_problems(None, system, today)  # type: ignore[arg-type]

    assert await found() == []
    due[4] = date(2026, 2, 1)  # out of service: not counted
    assert await found() == []
    due[2] = date(2026, 6, 1)  # one: named
    assert await found() == [
        {
            "code": "calibration_overdue",
            "severity": "minor",
            "link": "/systems/TEST/sites/04",
            "params": {"site": "RWY04", "component": "ATRH", "due": "2026-06-01"},
        }
    ]
    due[3] = date(2026, 3, 1)  # several: their number, the earliest date, and that one's site
    assert await found() == [
        {
            "code": "calibrations_overdue",
            "severity": "minor",
            "link": "/systems/TEST/sites/22",
            "params": {"n": 2, "due": "2026-03-01"},
        }
    ]
