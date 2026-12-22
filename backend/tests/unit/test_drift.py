"""Drift between sites (FR-DQ-009): when a warning starts and ends, and which days count.

The daily averages themselves (SQL) and the warning on the screens are in tests/integration/test_drift.py, in CI.
"""

from __future__ import annotations

from datetime import date, timedelta

from simola.dq.drift import AT_ONCE, DayOffset, Drift, _runs, drifts

FIRST = date(2026, 7, 16)


def days(*diffs: float | None, minutes: dict[int, int] | None = None) -> list[DayOffset]:
    return [
        DayOffset(FIRST + timedelta(days=i), (minutes or {}).get(i, 1440 if d is not None else 0), d)
        for i, d in enumerate(diffs)
    ]


def day(i: int) -> date:
    return FIRST + timedelta(days=i)


def test_three_days_running_start_a_warning_dated_from_the_first() -> None:
    assert drifts(days(0.1, -0.31, -0.31), 0.3) == []
    assert drifts(days(0.1, -0.31, -0.31, -0.32), 0.3) == [Drift(day(1), None)]
    assert drifts(days(-0.3, -0.3, -0.3), 0.3) == []  # exactly the limit is within it
    assert drifts(days(0.7, 0.1, 0.7, 0.7, 0.1), 0.3) == []  # RWY04's barometer, December 2025: no drift


def test_a_day_or_two_within_the_limit_do_not_end_it_and_three_do() -> None:
    # RWY04's QNH in July 2026 was just within the limit on two days running.
    going = [-0.31, -0.31, -0.32, -0.33, -0.29, -0.29, -0.33, -0.34]
    assert drifts(days(*going), 0.3) == [Drift(day(0), None)]
    # Calibrated: the drift's last day is the last one beyond the limit.
    assert drifts(days(*going, 0.03, 0.02, 0.03), 0.3) == [Drift(day(0), day(7))]
    again = drifts(days(*going, 0.03, 0.02, 0.03, 0.4, 0.4, 0.4), 0.3)
    assert again == [Drift(day(0), day(7)), Drift(day(11), None)]


def test_a_day_with_too_few_compared_minutes_is_skipped() -> None:
    few = {2: 719}
    assert drifts(days(-0.4, -0.4, 0.0, -0.4, minutes=few), 0.3) == [Drift(day(0), None)]
    assert drifts(days(-0.4, -0.4, -0.4, minutes=few), 0.3) == []
    assert drifts(days(-0.4, -0.4, None, -0.4), 0.3) == [Drift(day(0), None)]
    assert drifts(days(-0.4, -0.4, 0.0, -0.4, minutes={2: 720}), 0.3) == []


def test_days_are_worked_out_a_month_at_a_time() -> None:
    many = [day(i) for i in range(70) if i != 40]
    runs = _runs(many)
    assert [d for r in runs for d in r] == many
    assert [len(r) for r in runs] == [AT_ONCE, 9, 29]
    assert _runs([]) == []
