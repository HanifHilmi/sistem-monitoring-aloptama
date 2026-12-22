"""Validity rules (FR-DQ-001..003, R2.4, v2.11): parameters, boundaries, which rule applies, and merging runs into the
stored detections so the same data and rules always give the same detections and decisions are kept.

The SQL side (detection jobs, decisions changing the figures, the review queue) is in
tests/integration/test_detections.py, in CI.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from simola.dq import rules as R
from simola.dq.history import proposals


def ms(*pairs: tuple[int, float | None]) -> tuple[list[int], list[float]]:
    """Minutes with values; None leaves the minute out (missing)."""
    kept = [(m, v) for m, v in pairs if v is not None]
    return [m for m, _ in kept], [float(v) for _, v in kept]  # type: ignore[arg-type]


def spans(hits: list[R.Hit]) -> list[tuple[int, int]]:
    return [(h.start, h.end) for h in hits]


# ---------------------------------------------------------------------------- parameters
@pytest.mark.parametrize(
    ("rule_type", "params", "code"),
    [
        ("flat", {}, "invalid_rule_type"),
        ("range", {}, "range_needs_a_limit"),
        ("range", {"min": 5, "max": 5}, "invalid_range"),
        ("range", {"min": "5"}, "invalid_params"),
        ("stuck", {"minutes": 4}, "invalid_minutes"),
        ("stuck", {"minutes": 60.0}, "invalid_minutes"),
        ("stuck", {"minutes": 60, "ignore": "0"}, "invalid_ignore"),
        ("stuck", {"minutes": 60, "with": 5}, "invalid_second_field"),
        ("step", {"max_change": 0}, "invalid_change"),
        ("step", {"max_change": 2, "window": 61}, "invalid_window"),
        ("spike", {"max_change": -1}, "invalid_change"),
        ("spike", {"max_change": 2, "back": 61}, "invalid_back"),
        ("spike", {"max_change": 2, "back": 0}, "invalid_back"),
        ("spatial", {"minutes": 15}, "invalid_difference"),
        ("spatial", {"max_diff": 3, "minutes": 4}, "invalid_minutes"),
        ("spatial", {"max_diff": 3, "minutes": 15, "drift": 0}, "invalid_drift"),
    ],
)
def test_parameters_that_are_refused(rule_type: str, params: dict[str, Any], code: str) -> None:
    with pytest.raises(R.RuleError) as exc:
        R.normalize(rule_type, params)
    assert exc.value.code == code


def test_parameters_keep_only_what_the_rule_uses() -> None:
    assert R.normalize("range", {"max": 40, "minutes": 9}) == {"min": None, "max": 40.0}
    assert R.normalize("stuck", {"minutes": 120, "ignore": [0, 0, 100]}) == {
        "minutes": 120,
        "ignore": [0.0, 100.0],
    }
    assert R.normalize("stuck", {"minutes": 15, "ignore": [0], "with": "WD"}) == {
        "minutes": 15,
        "ignore": [0.0],
        "with": "WD",
    }
    assert R.normalize("step", {"max_change": 3, "window": 1, "back": 9}) == {"max_change": 3.0}
    assert R.normalize("step", {"max_change": 3, "window": 5}) == {"max_change": 3.0, "window": 5}
    assert R.normalize("spike", {"max_change": 3, "window": 5}) == {"max_change": 3.0, "back": 30}
    assert R.normalize("spatial", {"max_diff": 3, "minutes": 15, "drift": None}) == {
        "max_diff": 3.0,
        "minutes": 15,
    }
    assert R.normalize("spatial", {"max_diff": 1, "minutes": 15, "drift": 0.3})["drift"] == 0.3


# ---------------------------------------------------------------------------- boundaries (FR-DQ-001.2)
def test_range_fires_outside_its_limits_only() -> None:
    m, v = ms((0, 41), (1, 41))
    assert R.apply("range", {"max": 40}, m, v)[0].evidence == {"value": 41.0}  # one value: no low and high
    m, v = ms((0, 10), (1, 40), (2, 40.1), (3, 42), (4, None), (5, 50), (6, 9.9))
    hits = R.apply("range", {"min": 10, "max": 40}, m, v)
    assert spans(hits) == [
        (2, 4),
        (5, 7),
    ]  # a missing minute splits a stretch; too high then too low does not
    assert hits[0].evidence == {"value": 40.1, "low": 40.1, "high": 42.0}
    assert hits[1].evidence == {"value": 50.0, "low": 9.9, "high": 50.0}


def test_stuck_needs_the_whole_run_and_a_missing_minute_breaks_it() -> None:
    m, v = ms((0, 5), (1, 5), (2, 5), (3, 6))
    assert spans(R.apply("stuck", {"minutes": 3}, m, v)) == [(0, 3)]
    assert R.apply("stuck", {"minutes": 4}, m, v) == []
    m, v = ms((0, 5), (1, 5), (2, None), (3, 5), (4, 5))
    assert R.apply("stuck", {"minutes": 3}, m, v) == []
    m, v = ms((0, 0), (1, 0), (2, 0))
    assert R.apply("stuck", {"minutes": 3, "ignore": [0.0]}, m, v) == []


def test_step_compares_valid_minutes_only_and_exactly_the_limit_does_not_fire() -> None:
    m, v = ms((0, 10), (1, 12), (2, 14.5), (3, None), (4, 30), (5, 30))
    hits = R.apply("step", {"max_change": 2}, m, v)
    assert [(h.start, h.evidence["change"]) for h in hits] == [(2, 2.5)]
    m, v = ms((0, 10), (1, 11), (2, 12), (3, 13))
    assert [h.start for h in R.apply("step", {"max_change": 2.5, "window": 3}, m, v)] == [3]
    # 15.3 - 14.3 is 1.0000000000000018 in floating point: still exactly the limit
    assert R.apply("step", {"max_change": 1}, [0, 1], [14.3, 15.3]) == []


# ---------------------------------------------------------------------------- spike: away and back (D:DQ-D4)
SPIKE = {"max_change": 3.0, "back": 30}


def test_a_spike_is_the_whole_stretch_away_and_needs_a_return() -> None:
    m, v = ms((0, 30), (1, 30), *[(i, -31) for i in range(2, 12)], (12, 30.4), (13, 30))
    hits = R.apply("spike", SPIKE, m, v)
    assert spans(hits) == [(2, 12)] and hits[0].evidence == {"change": -61.0}
    # The QNH jump of 28 December 2025: it never came back, so it is a step and not a spike (FR-DQ-001.3).
    m, v = ms(*[(i, 1008.0) for i in range(5)], *[(i, 1011.4) for i in range(5, 90)])
    assert R.apply("spike", {"max_change": 1, "back": 30}, m, v) == []
    assert spans(R.apply("step", {"max_change": 1}, m, v)) == [(5, 6)]


def test_a_spike_is_back_within_the_set_minutes_and_exactly_the_limit_is_back() -> None:
    def away(n: int) -> list[tuple[int, int]]:
        m, v = ms((0, 20), *[(i, 26) for i in range(1, n + 1)], (n + 1, 23), (n + 2, 20))
        return spans(R.apply("spike", {"max_change": 3, "back": 5}, m, v))

    assert away(5) == [(1, 6)]
    assert away(6) == []


def test_missing_minutes_inside_do_not_end_a_spike_but_a_jump_across_a_gap_starts_none() -> None:
    # 12 July 2026, Middle's dew point: it went blank in the middle of a fault that began and ended with a jump.
    m, v = ms((0, 24), (1, -30), (2, -30), (3, None), (4, None), (5, None), (6, -29), (7, 24), (8, 24))
    assert spans(R.apply("spike", SPIKE, m, v)) == [(1, 7)]
    m, v = ms((0, 24), (1, None), (2, -30), (3, -30), (4, 24))
    assert R.apply("spike", SPIKE, m, v) == []


def test_the_good_minutes_between_two_spikes_are_no_spike() -> None:
    m, v = ms((0, 30), (1, 20), (2, 20), (3, 30), (4, 30), (5, 20), (6, 30), (7, 30))
    assert spans(R.apply("spike", SPIKE, m, v)) == [(1, 3), (5, 6)]


def test_step_hits_of_a_spike_belong_to_it() -> None:
    """FR-DQ-003.2: a 10-minute spike with both rules is one suspect, not three."""
    m, v = ms(
        (0, 30), *[(i, 20) for i in range(1, 11)], *[(i, 30) for i in range(11, 60)], (60, 38), (61, 38)
    )
    steps = R.apply("step", {"max_change": 3}, m, v)
    assert spans(steps) == [(1, 2), (11, 12), (60, 61)]
    spikes = R.apply("spike", SPIKE, m, v)
    assert spans(R.without_spikes(steps, spikes)) == [(60, 61)]
    # With a window the jump back is seen for that many minutes.
    wide = R.apply("step", {"max_change": 3, "window": 4}, m, v)
    assert spans(R.without_spikes(wide, spikes, 4)) == [(60, 62)]


# ---------------------------------------------------------------------------- stuck: two fields (D:DQ-D3)
def test_two_fields_count_as_stuck_only_together() -> None:
    p = {"minutes": 15, "ignore": [0.0], "with": "WD"}
    minutes = list(range(40))
    frozen = R.apply("stuck", p, minutes, [3.0] * 40, (minutes, [106.0] * 40))
    assert spans(frozen) == [(0, 40)] and frozen[0].evidence == {"value": 3.0, "with_value": 106.0}
    # A night of steady 1 kt wind with a changing direction raises nothing (FR-DQ-001.4); neither does calm.
    assert R.apply("stuck", p, minutes, [1.0] * 40, (minutes, [float(i % 7) for i in minutes])) == []
    assert R.apply("stuck", p, minutes, [0.0] * 40, (minutes, [360.0] * 40)) == []
    # A minute without the second field ends the run.
    gap = [i for i in minutes if i != 14]
    assert spans(R.apply("stuck", p, minutes, [3.0] * 40, (gap, [106.0] * 39))) == [(15, 40)]
    assert R.marked_fields("WS", p) == ("WS", "WD") and R.marked_fields("WS", {"minutes": 15}) == ("WS",)


# ---------------------------------------------------------------------------- spatial (D:DQ-D6)
def flat(value: float, n: int = 60) -> R.Series:
    return list(range(n)), [value] * n


def test_spatial_marks_the_site_away_from_the_middle_value() -> None:
    p = {"max_diff": 15.0, "minutes": 15}
    away = (list(range(60)), [70.0] * 10 + [45.0] * 14 + [44.0] + [70.0] * 35)
    hits = R.spatial(p, {1: away, 2: flat(71), 3: flat(72)})
    assert spans(hits[1]) == [(10, 25)] and hits[1][0].evidence == {"diff": -27.0}
    assert hits[2] == hits[3] == []
    assert R.spatial({**p, "minutes": 16}, {1: away, 2: flat(71), 3: flat(72)})[1] == []
    assert R.spatial({**p, "max_diff": 27.0}, {1: away, 2: flat(71), 3: flat(72)})[1] == []


def test_spatial_needs_three_sites_in_the_minute() -> None:
    p = {"max_diff": 3.0, "minutes": 5}
    gap = ([i for i in range(60) if i != 20], [30.0] * 59)
    hits = R.spatial(p, {1: flat(20), 2: gap, 3: flat(30)})
    assert spans(hits[1]) == [(0, 20), (21, 60)]
    assert R.spatial(p, {1: flat(20), 2: flat(30)}) == {1: [], 2: []}


# ---------------------------------------------------------------------------- which rule applies
def rule(rid: int, rtype: str, site: int | None, enabled: bool = True, field: str = "TEMP") -> R.RuleRow:
    return R.RuleRow(rid, "ATRH", field, rtype, False, 1, site, {}, enabled)


def test_a_site_rule_replaces_the_all_sites_rule_there_even_when_off() -> None:
    rules = [
        rule(1, "range", None),
        rule(2, "range", 7, enabled=False),
        rule(3, "step", None),
        rule(4, "range", 8),
    ]
    assert [r.id for r in R.effective(rules, "ATRH", 7, "TEMP")] == [3]
    assert [r.id for r in R.effective(rules, "ATRH", 8, "TEMP")] == [4, 3]
    assert [r.id for r in R.effective(rules, "ATRH", 9, "TEMP")] == [1, 3]
    assert R.effective(rules, "ATRH", 9, "RH") == []


# ---------------------------------------------------------------------------- merging into stored detections
def ex(i: int, a: int, b: int, status: str = "suspect", value: float = 1.0) -> R.Existing:
    return R.Existing(i, a, b, status, {"value": value})


def test_merge_extends_inserts_and_drops() -> None:
    plan = R.merge(
        "range",
        [ex(1, 10, 20), ex(2, 50, 55), ex(3, 200, 210)],
        [R.Hit(15, 30, {"value": 1.0}), R.Hit(80, 90, {"value": 2.0})],
        (0, 100),
    )
    assert plan.updates == {1: R.Hit(10, 30, {"value": 1.0})}
    assert plan.inserts == [R.Hit(80, 90, {"value": 2.0})]
    assert plan.deletes == {2}  # inside the window and no longer firing; 3 lies outside the window


def test_decisions_are_kept_and_absorb_suspects() -> None:
    plan = R.merge(
        "range",
        [ex(1, 10, 20, "rejected"), ex(2, 18, 40), ex(3, 60, 70, "confirmed")],
        [R.Hit(12, 35, {"value": 1.0})],
        (0, 100),
    )
    assert plan.inserts == []  # a rejected stretch is not raised again for this rule version
    assert plan.updates == {1: R.Hit(10, 40, {"value": 1.0})}
    assert plan.deletes == {2}  # the suspect it absorbed; the confirmed one is never deleted


def test_evidence_of_joined_stretches() -> None:
    far = R.merge(
        "spatial",
        [R.Existing(1, 0, 20, "suspect", {"diff": -16.0})],
        [R.Hit(10, 30, {"diff": -26.0})],
        (10, 60),
    )
    assert far.updates == {1: R.Hit(0, 30, {"diff": -26.0})}
    both = {"value": 3.0, "with_value": 106.0}
    longer = R.merge("stuck", [R.Existing(1, 0, 20, "suspect", both)], [R.Hit(5, 30, both)], (20, 60))
    assert longer.updates == {1: R.Hit(0, 30, both)}
    turned = R.Hit(20, 40, {"value": 3.0, "with_value": 107.0})
    assert R.merge("stuck", [R.Existing(1, 0, 20, "suspect", both)], [turned], (20, 60)).inserts == [turned]


def test_two_touching_stuck_runs_of_different_values_stay_apart() -> None:
    plan = R.merge("stuck", [ex(1, 0, 100, value=5)], [R.Hit(100, 200, {"value": 6.0})], (100, 300))
    assert plan.inserts == [R.Hit(100, 200, {"value": 6.0})] and not plan.updates


@st.composite
def series(draw: st.DrawFn) -> dict[str, Any]:
    n = draw(st.integers(10, 400))
    values = draw(
        st.lists(
            st.one_of(st.none(), st.sampled_from([1.0, 1.0, 1.0, 2.0, 7.5, 30.0])), min_size=n, max_size=n
        )
    )
    cut = draw(st.integers(1, n - 1))
    rule_type = draw(st.sampled_from(("range", "stuck", "step")))
    params = {
        "range": {"min": 0.5, "max": 7.0},
        "stuck": {"minutes": draw(st.integers(5, 40))},
        "step": {"max_change": 3.0, "window": draw(st.integers(1, 3))},
    }[rule_type]
    return {"values": values, "cut": cut, "type": rule_type, "params": params}


@st.composite
def jumpy(draw: st.DrawFn) -> dict[str, Any]:
    """A field that is quiet for a while between short bursts of jumps and gaps, as real sensors are."""
    values: list[float | None] = []
    for _ in range(draw(st.integers(1, 6))):
        values += [draw(st.sampled_from([20.0, 21.0, 30.0]))] * draw(st.integers(7, 30))
        values += draw(st.lists(st.sampled_from([None, -30.0, 20.0, 27.0, 30.0]), max_size=9))
    return {
        "values": values,
        "cut": draw(st.integers(1, len(values) - 1)),
        "type": "spike",
        "params": {"max_change": 3.0, "back": draw(st.integers(1, 6))},
    }


@settings(max_examples=400, deadline=None)
@given(st.one_of(series(), jumpy()))
def test_two_chunks_give_what_one_pass_gives(s: dict[str, Any]) -> None:
    """FR-DQ-003.1: the history is checked month by month, yet the detections equal a single pass over it."""
    m = [i for i, v in enumerate(s["values"]) if v is not None]
    v = [x for x in s["values"] if x is not None]
    rtype, params, cut, n = s["type"], s["params"], s["cut"], len(s["values"])
    whole = spans(R.apply(rtype, params, m, v))

    lb = R.lookback(rtype, params)
    stored: dict[int, R.Existing] = {}
    next_id = 1
    for a, b in ((0, cut), (cut, n)):
        part = [(mm, vv) for mm, vv in zip(m, v, strict=True) if a - lb <= mm < b]
        found = R.apply(rtype, params, [p[0] for p in part], [p[1] for p in part])
        hits = [h for h in found if R.is_new(rtype, h, a)]
        plan = R.merge(rtype, list(stored.values()), hits, (a, b))
        for i in plan.deletes:
            stored.pop(i)
        for i, h in plan.updates.items():
            stored[i] = R.Existing(i, h.start, h.end, "suspect", h.evidence)
        for h in plan.inserts:
            stored[next_id] = R.Existing(next_id, h.start, h.end, "suspect", h.evidence)
            next_id += 1
    assert sorted((e.start, e.end) for e in stored.values()) == whole
    # Checking the whole range again changes nothing at all, evidence included (FR-DQ-003.1).
    again = R.merge(rtype, list(stored.values()), R.apply(rtype, params, m, v), (0, n))
    assert (again.inserts, again.updates, again.deletes) == ([], {}, set())


# ---------------------------------------------------------------------------- proposed starting values (OPEN-08)
def test_proposals_from_a_history() -> None:
    stats = {
        "p001": 22.3,
        "p01": 23.3,
        "p999": 33.6,
        "min": -31.2,
        "max": 36.3,
        "run_p999_minutes": 18,
        "step_p9999": 0.7,
    }
    p = proposals("TEMP", "°C", stats)
    assert p["range"] == {"min": 19.5, "max": 36.4}
    assert p["stuck"] == {"minutes": 60}
    assert p["step"] == {"max_change": 1.4}
    assert p["spike"] == {"max_change": 1.4, "back": 30}
    assert "spatial" not in p  # fewer than three sites
    p = proposals("QNH", "hPa", {**stats, "spatial": {"limit": 1.0, "sites": []}})
    assert p["spatial"] == {"max_diff": 1.0, "minutes": 15, "drift": 0.3}
    wind = proposals("WS", "kt", {"run_p999_minutes": 30, "with": "WD"})
    assert wind == {"stuck": {"minutes": 15, "ignore": [0], "with": "WD"}}
    rain = proposals(
        "RA", "mm", {"p001": 0, "p01": 0, "p999": 4.2, "min": 0, "max": 9, "run_p999_minutes": 600}
    )
    assert (
        rain["range"]["min"] == 0
        and rain["stuck"] == {"minutes": 1200, "ignore": [0]}
        and not {"step", "spike"} & set(rain)
    )
    rh = proposals(
        "RH", "%", {"p001": 40, "p01": 45, "p999": 100, "min": 30, "max": 100, "run_p999_minutes": 30}
    )
    assert rh["range"]["max"] == 100
    wd = proposals(
        "WD", "°", {"p001": 2, "p01": 5, "p999": 360, "min": 1, "max": 360, "run_p999_minutes": 30}
    )
    assert wd["range"] == {"min": 0, "max": 360}  # a direction stays within the compass
