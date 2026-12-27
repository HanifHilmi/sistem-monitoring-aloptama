"""The figures of a shift for another application (FR-INT-004, D:SHIFT): how gaps are joined, ordered and cut off."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from simola import shift
from simola.kpi.outages import Outage

T0 = datetime(2026, 12, 27, 4, 0, tzinfo=UTC)


def at(minutes: int) -> datetime:
    return T0 + timedelta(minutes=minutes)


def lost(start: int, end: int, cause: str, reason: str | None = None, flag: int | None = None) -> Outage:
    return Outage(at(start), at(end), cause, "04", "CEL", reason=reason, flag=flag)


def test_the_longest_gap_comes_first_and_the_earlier_one_of_two_equal_ones() -> None:
    got = shift.gaps_view(
        [lost(0, 5, "field_missing"), lost(100, 140, "cdp_no_data"), lost(50, 55, "no_record")]
    )
    assert [(g["from"], g["minutes"], g["cause"]) for g in got] == [
        (at(100), 40, "cdp_no_data"),
        (at(0), 5, "field_missing"),
        (at(50), 5, "no_record"),
    ]


def test_touching_gaps_are_one_when_cause_and_reason_are_the_same() -> None:
    got = shift.gaps_view(
        [
            lost(20, 40, "flagged", "sensor_fault", 2),
            lost(0, 20, "flagged", "sensor_fault", 1),
            lost(40, 50, "flagged", "maintenance", 3),
            lost(50, 60, "field_missing"),
        ]
    )
    assert [(g["from"], g["to"], g["minutes"], g["cause"], g["reason"]) for g in got] == [
        (at(0), at(40), 40, "flagged", "sensor_fault"),
        (at(40), at(50), 10, "flagged", "maintenance"),
        (at(50), at(60), 10, "field_missing", None),
    ]


def test_a_period_without_contact_whose_data_came_later_is_no_gap() -> None:
    got = shift.gaps_view([lost(0, 20, "link_down"), lost(20, 25, "power_down"), lost(25, 40, "link_down")])
    assert [(g["from"], g["to"], g["cause"]) for g in got] == [(at(20), at(25), "power_down")]


def test_only_the_ten_longest_are_listed() -> None:
    got = shift.gaps_view(lost(i * 30, i * 30 + i + 1, "field_missing") for i in range(14))
    assert [g["minutes"] for g in got] == list(range(14, 4, -1))
    assert shift.gaps_view([]) == []
