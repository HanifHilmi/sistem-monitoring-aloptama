"""Manual flags (R2.3): the rules a flag must meet, the days it recalculates, and how flagged minutes are counted
in the validity clause, the minute view and the outage breakdown (pure functions).

The SQL side (the flag tables, the recompute, U4's "60 minutes flagged = 60 minutes lost") is covered by
tests/integration/test_flags.py in CI.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from simola.api.deps import ApiError
from simola.api.routers.flags import (
    RUNNING_UNTIL,
    FlagBody,
    changed_days,
    check_flag,
    flag_days,
    union_days,
)
from simola.kpi.engine import Invalid, component_condition
from simola.kpi.minutes import apply_invalid, intervals
from simola.kpi.outages import Outage, flagged_outages
from simola.kpi.status import component_state
from tests.unit.test_matrix_minutes import _system

T0 = datetime(2026, 11, 3, tzinfo=UTC)
NOW = datetime(2026, 11, 5, 12, 30, 20, tzinfo=UTC)


def m(i: int) -> datetime:
    return T0 + timedelta(minutes=i)


def flag(fid: int, a: int, b: int, reason: str = "sensor_fault") -> Invalid:
    return Invalid(m(a), m(b), "flag", fid, reason)


def body(**kw: Any) -> FlagBody:
    base: dict[str, Any] = {
        "component_ids": [11],
        "start": "2026-11-03T10:00:30Z",
        "end": "2026-11-03T11:00:59Z",
        "reason": "maintenance",
        "note": "  Cable replaced.  ",
    }
    return FlagBody.model_validate(base | kw)


# ---------------------------------------------------------------------------- rules
def test_a_valid_flag_is_cut_to_whole_minutes_and_its_note_trimmed() -> None:
    d = check_flag(_system(), body(), NOW)
    assert (d.start, d.end) == (m(600), m(660))
    assert [c.type_code for c in d.components] == ["ATRH"]
    assert (d.reason, d.note) == ("maintenance", "Cable replaced.")


def test_a_flag_may_end_in_the_current_minute() -> None:
    assert check_flag(_system(), body(end="2026-11-05T12:31:00Z"), NOW).end == datetime(
        2026, 11, 5, 12, 31, tzinfo=UTC
    )


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"component_ids": []}, "no_components"),
        ({"component_ids": [99]}, "component_not_found"),
        ({"component_ids": [11, 10]}, "dcp_cannot_be_flagged"),
        ({"start": "2026-11-03T10:00:00"}, "invalid_time"),
        ({"end": "2026-11-03T10:00:40Z"}, "invalid_period"),  # same minute as the start
        ({"end": "2026-11-05T12:32:00Z"}, "flag_in_future"),
        ({"start": "2025-12-23T23:00:00Z"}, "before_coverage"),
        ({"reason": "bird"}, "invalid_reason"),
        ({"note": "  ok "}, "note_required"),
        ({"note": "x" * 501}, "note_too_long"),
    ],
)
def test_flags_that_are_refused(change: dict[str, Any], code: str) -> None:
    with pytest.raises(ApiError) as exc:
        check_flag(_system(), body(**change), NOW)
    assert exc.value.code == code and exc.value.status_code == 422


def test_a_flag_may_run_without_an_end() -> None:
    """PRD v2.23 [D:MARK]: a sensor that stays broken. The end must be said to be open, never just left out."""
    d = check_flag(_system(), body(end=None), NOW)
    assert (d.start, d.end) == (m(600), None)
    sent = body().model_dump(mode="json")
    del sent["end"]
    with pytest.raises(ValidationError):
        FlagBody.model_validate(sent)


@pytest.mark.parametrize(
    ("start", "code"),
    [
        ("2026-11-05T12:31:00Z", "flag_in_future"),
        ("2025-12-23T23:00:00Z", "before_coverage"),
        ("2026-11-03T10:00:00", "invalid_time"),
    ],
)
def test_a_running_flag_meets_the_same_rules(start: str, code: str) -> None:
    with pytest.raises(ApiError) as exc:
        check_flag(_system(), body(start=start, end=None), NOW)
    assert exc.value.code == code


COVERAGE, TODAY = date(2025, 12, 24), date(2026, 11, 5)


@pytest.mark.parametrize(
    ("start", "end", "days"),
    [
        (m(600), m(660), (date(2026, 11, 3), date(2026, 11, 3))),
        (m(1380), m(1500), (date(2026, 11, 3), date(2026, 11, 4))),  # across midnight
        (
            m(600),
            m(1440),
            (date(2026, 11, 3), date(2026, 11, 3)),
        ),  # ends at midnight: the next day is untouched
        (m(2000), m(4000), (date(2026, 11, 4), TODAY)),  # into today: later days do not exist yet
        (
            datetime(2025, 12, 1, tzinfo=UTC),
            datetime(2025, 12, 25, tzinfo=UTC),
            (COVERAGE, date(2025, 12, 24)),
        ),
        (m(600), None, (date(2026, 11, 3), TODAY)),  # still running: every day up to today
    ],
)
def test_the_days_a_flag_recalculates(start: datetime, end: datetime | None, days: tuple[date, date]) -> None:
    assert flag_days(start, end, COVERAGE, TODAY) == days


def test_moving_a_flag_recalculates_both_places() -> None:
    a = (date(2026, 10, 2), date(2026, 10, 2))
    b = (date(2026, 10, 20), date(2026, 10, 21))
    assert union_days(a, b) == (date(2026, 10, 2), date(2026, 10, 21))
    assert union_days(None, b) == b and union_days(None, None) is None


SPRING = datetime(2026, 4, 9, 1, 43, tzinfo=UTC)


@pytest.mark.parametrize(
    ("old", "new", "days"),
    [
        # ended after months: only the days from its end on count as usual again
        ((SPRING, None), (SPRING, m(600)), (date(2026, 11, 3), TODAY)),
        ((SPRING, m(600)), (SPRING, None), (date(2026, 11, 3), TODAY)),
        # its start moved while it runs: the days between the two starts
        ((SPRING, None), (SPRING + timedelta(days=2), None), (date(2026, 4, 9), date(2026, 4, 11))),
        ((m(0), m(60)), (m(0), m(90)), (date(2026, 11, 3), date(2026, 11, 3))),
        # moved somewhere else: both places
        ((SPRING, SPRING + timedelta(hours=1)), (m(0), m(60)), (date(2026, 4, 9), date(2026, 11, 3))),
        ((m(0), None), (SPRING, SPRING + timedelta(hours=1)), (date(2026, 4, 9), TODAY)),
        ((m(0), m(60)), (m(0), m(60)), None),
    ],
)
def test_the_days_that_change_when_a_range_moves(
    old: tuple[datetime, datetime | None],
    new: tuple[datetime, datetime | None],
    days: tuple[date, date] | None,
) -> None:
    assert changed_days(old, new, COVERAGE, TODAY) == days


@settings(max_examples=300, deadline=None)
@given(*[st.tuples(st.integers(0, 8000), st.one_of(st.none(), st.integers(1, 4000))) for _ in range(2)])
def test_no_day_that_changes_is_left_out(x: tuple[int, int | None], y: tuple[int, int | None]) -> None:
    """Every minute that only one of the two ranges covers lies on a day that is recalculated."""
    now = m(2 * 1440 + 750)
    ranges = [(m(a), None if n is None else m(a + n)) for a, n in (x, y)]
    days = changed_days(ranges[0], ranges[1], COVERAGE, TODAY)
    t = T0
    while t < now:
        inside = [a <= t and (b is None or t < b) for a, b in ranges]
        if inside[0] != inside[1]:
            assert days is not None and days[0] <= t.date() <= days[1], t
        t += timedelta(minutes=7)


# ---------------------------------------------------------------------------- the validity clause
def test_without_flags_the_condition_is_r1s() -> None:
    system = _system()
    atrh = system.sites[0].components[1]
    r1: dict[str, Any] = {}
    assert component_condition(system, atrh, r1) == component_condition(system, atrh, {}, {})
    assert component_condition(system, atrh, {}, {99: [flag(1, 0, 60)]}) == component_condition(
        system, atrh, {}
    )  # flags on another component change nothing here


def test_a_flagged_component_leaves_out_the_merged_ranges() -> None:
    system = _system()
    dcp, atrh = system.sites[0].components
    params: dict[str, Any] = {}
    cond = component_condition(
        system, atrh, params, {11: [flag(1, 0, 60), flag(2, 30, 90), flag(3, 200, 210)]}
    )
    assert cond.endswith(
        "NOT ((time >= :iv11_0a AND time < :iv11_0b) OR (time >= :iv11_1a AND time < :iv11_1b))"
    )
    assert (params["iv11_0a"], params["iv11_0b"], params["iv11_1a"]) == (m(0), m(90), m(200))
    assert "iv" not in component_condition(system, dcp, {}, {10: [flag(1, 0, 60)]})  # DCPs are never flagged


def test_a_running_flag_leaves_out_every_minute_from_its_start() -> None:
    """Its interval ends in the year 9999, so the engine reads it like any other (also after a rollback)."""
    running = Invalid(m(5), RUNNING_UNTIL, "flag", 7, "sensor_fault")
    params: dict[str, Any] = {}
    system = _system()
    component_condition(system, system.sites[0].components[1], params, {11: [running, flag(1, 0, 10)]})
    assert (params["iv11_0a"], params["iv11_0b"]) == (m(0), RUNNING_UNTIL)
    codes, owners = apply_invalid(T0, "vvvvvvnvvu", [running])
    assert codes == "vvvvvgnggu" and owners == [0, 0, 0, 0, 0, 7, 0, 7, 7, 0]
    got = flagged_outages(window=(m(0), m(1440)), lost=[], invalid=[running], site="04", component="ATRH")
    assert [(o.start, o.end, o.flag, o.reason) for o in got] == [(m(5), m(1440), 7, "sensor_fault")]


# ---------------------------------------------------------------------------- live status
def test_a_running_flag_names_the_sensors_status() -> None:
    now: dict[str, bool] = {
        "is_dcp": False,
        "in_service": True,
        "lost": False,
        "stale": False,
        "site_no_data": False,
        "fresh": True,
        "marked": False,
    }

    def state(**kw: bool) -> str:
        return component_state(**(now | kw))

    assert (state(), state(fresh=False)) == ("valid", "field_missing")
    # known to be broken, whether or not it still sends a value
    assert (state(marked=True), state(marked=True, fresh=False)) == ("flagged", "flagged")
    # what is about more than this sensor comes first
    assert state(marked=True, in_service=False) == "not_in_service"
    assert state(marked=True, lost=True) == "unknown"
    assert state(marked=True, stale=True) == "stale"
    assert state(marked=True, site_no_data=True) == "no_data"
    assert (state(is_dcp=True, marked=True), state(is_dcp=True, fresh=False)) == ("valid", "no_data")


# ---------------------------------------------------------------------------- minute view
def test_only_valid_minutes_become_flagged_and_name_their_flag() -> None:
    codes = "vvvvnnffvvuu"
    got, owners = apply_invalid(T0, codes, [flag(4, 2, 10), flag(5, 0, 4)])
    assert got == "ggggnnffgguu"  # n, f and u keep their cause
    assert owners == [5, 5, 4, 4, 0, 0, 0, 0, 4, 4, 0, 0]  # 2-3 are under both: flag 4 came first
    runs = intervals(T0, got, owners, {4: "calibration", 5: "other"})
    flagged = sorted((r for r in runs if r["cause"] == "flagged"), key=lambda r: r["start"])
    assert [(r["minutes"], r["flags"]) for r in flagged] == [
        (2, [{"id": 5, "reason": "other"}]),
        (2, [{"id": 4, "reason": "calibration"}]),
        (2, [{"id": 4, "reason": "calibration"}]),
    ]


def test_runs_of_different_flags_stay_apart() -> None:
    got, owners = apply_invalid(T0, "vvvv", [flag(1, 0, 2), flag(2, 2, 4)])
    assert got == "gggg"
    assert [r["flags"][0]["id"] for r in sorted(intervals(T0, got, owners), key=lambda r: r["start"])] == [
        1,
        2,
    ]


# ---------------------------------------------------------------------------- outage breakdown
def test_flagged_outages_skip_minutes_already_lost() -> None:
    lost = [Outage(m(10), m(20), "field_missing", "04", "ATRH", ("RH",))]
    got = flagged_outages(
        window=(m(0), m(100)), lost=lost, invalid=[flag(7, 5, 30, "maintenance")], site="04", component="ATRH"
    )
    assert [(o.start, o.end, o.cause, o.flag, o.reason) for o in got] == [
        (m(5), m(10), "flagged", 7, "maintenance"),
        (m(20), m(30), "flagged", 7, "maintenance"),
    ]


def test_flagged_outages_stay_inside_the_window() -> None:
    got = flagged_outages(
        window=(m(50), m(60)), lost=[], invalid=[flag(1, 0, 100)], site="04", component="ATRH"
    )
    assert [(o.start, o.end) for o in got] == [(m(50), m(60))]
    assert (
        flagged_outages(window=(m(5), m(5)), lost=[], invalid=[flag(1, 0, 9)], site="04", component="X") == []
    )


@st.composite
def flagged_day(draw: st.DrawFn) -> dict[str, Any]:
    n = draw(st.integers(1, 120))
    codes = draw(st.lists(st.sampled_from("vvvfn"), min_size=n, max_size=n))
    lo = draw(st.integers(0, n))
    hi = draw(st.integers(lo, n))
    spans = draw(st.lists(st.tuples(st.integers(0, n), st.integers(1, 60)), max_size=4))
    return {
        "codes": codes,
        "window": (lo, hi),
        "flags": [flag(i + 1, a, a + w) for i, (a, w) in enumerate(spans)],
    }


@settings(max_examples=300, deadline=None)
@given(flagged_day())
def test_flags_cost_exactly_their_otherwise_valid_minutes(day: dict[str, Any]) -> None:
    """Minute view and outage breakdown agree minute by minute, and the KPI drops by exactly the flagged minutes."""
    lo, hi = day["window"]
    base = "".join(c if lo <= i < hi else "u" for i, c in enumerate(day["codes"]))
    flags: list[Invalid] = day["flags"]

    codes, owners = apply_invalid(T0, base, flags)
    lost = [Outage(m(i), m(i + 1), "no_record", "04", "ATRH") for i, c in enumerate(base) if c in "fn"]
    got = flagged_outages(window=(m(lo), m(hi)), lost=lost, invalid=flags, site="04", component="ATRH")

    per_minute: dict[int, int] = {}
    for o in got:
        for i in range(int((o.start - T0).total_seconds()) // 60, int((o.end - T0).total_seconds()) // 60):
            assert i not in per_minute, "flagged intervals overlap"
            assert o.flag is not None
            per_minute[i] = o.flag
    assert per_minute == {i: owners[i] for i, c in enumerate(codes) if c == "g"}
    for i, c in enumerate(codes):
        under = [f.source_id for f in flags if f.start <= m(i) < f.end]
        assert (c == "g") == (base[i] == "v" and bool(under))
        if c == "g":
            assert owners[i] == under[0]  # the older flag
    assert codes.count("v") == base.count("v") - sum(o.minutes for o in got)


# ---------------------------------------------------------------------------- confirmed detections and suspects (R2.4)
def det(did: int, a: int, b: int) -> Invalid:
    return Invalid(m(a), m(b), "detection", did, None, "RH", "stuck")


def test_flags_come_before_confirmed_detections_and_suspects_stay_valid() -> None:
    from simola.kpi.minutes import apply_suspects

    codes, owners = apply_invalid(T0, "vvvvvvnv", [flag(3, 0, 2), det(9, 1, 5)])
    assert codes == "ggdddvnv"  # minute 1 is under both: the flag owns it
    assert owners[:5] == [3, 3, -9, -9, -9]
    runs = intervals(T0, codes, owners, {3: "maintenance"}, {9: {"id": 9, "field": "RH", "type": "stuck"}})
    d = next(r for r in runs if r["cause"] == "detection")
    assert (d["minutes"], d["detections"]) == (3, [{"id": 9, "field": "RH", "type": "stuck"}])
    shown = apply_suspects(T0, codes, [(m(3), m(8))])
    assert shown == "ggdddsns"  # only valid minutes become suspect; lost ones keep their cause


def test_detection_outages_name_their_detection() -> None:
    got = flagged_outages(
        window=(m(0), m(60)), lost=[], invalid=[flag(1, 0, 10), det(4, 5, 20)], site="04", component="ATRH"
    )
    assert [(o.start, o.end, o.cause, o.flag, o.detection, o.field) for o in got] == [
        (m(0), m(10), "flagged", 1, None, None),
        (m(10), m(20), "detection", None, 4, "RH"),
    ]
