"""How the network figures for another application judge a period (FR-INT-005)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

from simola import aftn, netfigures

FROM = datetime(2026, 12, 29, tzinfo=UTC)
TO = FROM + timedelta(hours=12)


def at(minute: int) -> datetime:
    return FROM + timedelta(minutes=minute)


def _outage(first: int, minutes: int, whole: int | None = None) -> Any:
    return SimpleNamespace(
        first=at(first),
        last=at(first + minutes - 1),
        minutes=minutes,
        cause="provider",
        whole=whole or minutes,
    )


def test_a_problem_is_what_the_problems_panel_calls_one() -> None:
    def judged(line: str, *found: Any) -> list[tuple[int, bool]]:
        return [(o["minutes"], o["problem"]) for o in netfigures.outages_view(line, found)]

    assert judged("lan", _outage(5, 2)) == [(2, False)]
    assert judged("lan", _outage(5, 3)) == [(3, True)]
    assert judged("wlan", _outage(5, 4)) == [(4, False)]
    assert judged("wlan", _outage(5, 5)) == [(5, True)]
    assert judged("lan", _outage(0, 1, whole=3)) == [(1, True)]  # the rest was before the period


def test_problems_come_first_then_the_longest_and_a_flood_is_cut() -> None:
    found = [_outage(0, 4), _outage(10, 1, whole=6), _outage(20, 7), _outage(40, 2)]
    out = netfigures.outages_view("wlan", found)
    assert [(o["minutes"], o["problem"]) for o in out] == [(7, True), (1, True), (4, False), (2, False)]
    assert (out[0]["from"], out[0]["to"], out[0]["cause"]) == (at(20), at(27), "provider")
    flood = netfigures.outages_view("lan", [_outage(2 * i, 1) for i in range(300)])
    assert len(flood) == netfigures.MAX_OUTAGES


def _states(*pairs: tuple[int, aftn.State]) -> list[tuple[datetime, aftn.State]]:
    return [(at(minute), state) for minute, state in pairs]


def test_one_report_not_sent_is_no_stop_and_two_are() -> None:
    one = _states((0, "sent"), (30, "not_sent"), (60, "sent"))
    assert netfigures.stops_in(one, FROM, TO) == []
    two = _states((0, "sent"), (30, "not_sent"), (31, "not_checked"), (60, "not_sent"), (90, "sent"))
    assert netfigures.stops_in(two, FROM, TO) == [{"from": at(30), "to": at(90), "reports": 2}]


def test_a_stop_over_the_edge_of_the_period_is_told_whole() -> None:
    before = _states((-60, "sent"), (-30, "not_sent"), (0, "not_sent"), (30, "sent"))
    assert netfigures.stops_in(before, FROM, TO) == [{"from": at(-30), "to": at(30), "reports": 2}]
    after = _states((690, "sent"), (715, "not_sent"), (720, "not_sent"), (730, "waiting"))
    assert netfigures.stops_in(after, FROM, TO) == [{"from": at(715), "to": None, "reports": 2}]
    # one that ended before it, or begins with the report at its end, is not of this period
    outside = _states((-60, "not_sent"), (-30, "not_sent"), (0, "sent"), (720, "not_sent"), (750, "not_sent"))
    assert netfigures.stops_in(outside, FROM, TO) == []
