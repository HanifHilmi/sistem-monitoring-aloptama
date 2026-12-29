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


def _outage(first: int, checks: int, whole: int | None = None, step: int = 1) -> Any:
    return SimpleNamespace(
        first=at(first),
        last=at(first + (checks - 1) * step),
        minutes=checks,
        cause="provider",
        whole=whole or checks,
    )


def test_a_problem_is_what_the_problems_panel_calls_one() -> None:
    def judged(line: str, *found: Any) -> list[tuple[int, bool]]:
        return [(o["minutes"], o["problem"]) for o in netfigures.outages_view(line, found, TO)]

    assert judged("lan", _outage(5, 2)) == [(2, False)]
    assert judged("lan", _outage(5, 3)) == [(3, True)]
    assert judged("wlan", _outage(5, 4)) == [(4, False)]
    assert judged("wlan", _outage(5, 5)) == [(5, True)]
    assert judged("lan", _outage(0, 1, whole=3)) == [(1, True)]  # the rest was before the period
    # the intranet is checked every five minutes: one check down isn't a problem yet, two in a row are
    assert judged("intranet", _outage(5, 1)) == [(5, False)]
    assert judged("intranet", _outage(5, 2, step=5)) == [(10, True)]


def test_a_check_of_the_intranet_stands_for_five_minutes() -> None:
    def minutes(checks: int, up: int, until: int, *down: Any, line: str = "intranet") -> tuple[int, int]:
        return netfigures.minutes_of(line, SimpleNamespace(measured=checks, up=up), down, FROM, at(until))

    assert minutes(12, 12, 60) == (60, 60)
    assert minutes(12, 10, 60, _outage(20, 2, step=5)) == (60, 50)
    assert minutes(3, 3, 12) == (12, 12)  # checked at 0, 5 and 10; twelve minutes have passed
    assert minutes(3, 2, 12, _outage(10, 1)) == (12, 10)
    assert minutes(3, 2, 12, _outage(0, 1)) == (12, 7)
    assert minutes(2, 0, 12, _outage(5, 2, step=5)) == (10, 0)  # the first one was missed
    assert minutes(12, 9, 12, _outage(3, 3), line="lan") == (12, 9)
    assert netfigures.outages_view("intranet", [_outage(10, 1)], at(12))[0]["to"] == at(12)


def test_problems_come_first_then_the_longest_and_a_flood_is_cut() -> None:
    found = [_outage(0, 4), _outage(10, 1, whole=6), _outage(20, 7), _outage(40, 2)]
    out = netfigures.outages_view("wlan", found, TO)
    assert [(o["minutes"], o["problem"]) for o in out] == [(7, True), (1, True), (4, False), (2, False)]
    assert (out[0]["from"], out[0]["to"], out[0]["cause"]) == (at(20), at(27), "provider")
    flood = netfigures.outages_view("lan", [_outage(2 * i, 1) for i in range(300)], TO)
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
