"""Lost minutes and alarms for another application (FR-INT-003, D:EVT): the split, how an alarm ended, its text."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from simola import events
from simola.kpi.engine import Counts
from simola.registry import Cdp, Component, Site, System

DAY = date(2026, 1, 10)
NOW = datetime(2026, 1, 12, 9, 0, tzinfo=UTC)


def _system() -> System:
    types = ("DCP", "CEL", "ANEM")
    sites = tuple(
        Site(
            sid,
            slug,
            slug,
            slug,
            slug,
            slug,
            sid,
            tuple(
                Component(sid * 10 + i, sid, t, t == "DCP", t, t, i, (), (), None, None)
                for i, t in enumerate(types)
            ),
        )
        for sid, slug in ((1, "04"), (2, "22"))
    )
    start = datetime(2025, 12, 24, tzinfo=UTC)
    return System(
        1, "WIDN-CAT3", "AWOS_CAT3", "sla_ola", "x", "x", "WIDN", start, (Cdp(1, "CDP1", 1),), sites
    )


def _counts(lost: dict[int, int], system_lost: int = 0, expected: int = 1440) -> Counts:
    counts = Counts()
    counts.add(("sla", 1), expected - system_lost, expected)
    for cid in (10, 11, 12, 20, 21, 22):
        counts.add(("component", cid), expected - lost.get(cid, 0), expected)
    return counts


def _split(counts: Counts) -> dict[str, tuple[int, int]]:
    return {
        f"{e['site']}:{e['type']}": (e["lost_shared"], e["lost_own"])
        for e in events.lost_days(_system(), {DAY: counts})
    }


def test_a_stop_of_the_whole_system_is_nobodys_own() -> None:
    every = dict.fromkeys((10, 11, 12, 20, 21, 22), 300)
    assert set(_split(_counts(every, system_lost=300)).values()) == {(300, 0)}


def test_a_dcp_that_stops_is_its_own_loss_and_shared_by_its_sensors_only() -> None:
    split = _split(_counts({10: 100, 11: 100, 12: 130, 21: 5}, system_lost=40))
    assert split == {
        "04:DCP": (40, 60),
        "04:CEL": (100, 0),
        "04:ANEM": (100, 30),
        "22:CEL": (0, 5),  # the other site's DCP kept going
    }


def test_the_split_adds_up_and_days_without_a_loss_are_left_out() -> None:
    per_day = {DAY + timedelta(days=1): _counts({12: 7}), DAY: _counts({11: 62}, expected=1000)}
    got = events.lost_days(_system(), per_day)
    assert [(e["day"], e["type"]) for e in got] == [(DAY, "CEL"), (DAY + timedelta(days=1), "ANEM")]
    assert got[0] == {
        "site": "04",
        "type": "CEL",
        "day": DAY,
        "expected": 1000,
        "lost_shared": 0,
        "lost_own": 62,
    }
    assert events.lost_days(_system(), {DAY: _counts({})}) == []


def test_a_sensor_out_of_service_loses_nothing_while_its_dcp_does() -> None:
    counts = Counts()
    counts.add(("sla", 1), 1440, 1440)
    counts.add(("component", 10), 1340, 1440)
    counts.add(("component", 11), 0, 0)
    assert _split(counts) == {"04:DCP": (0, 100)}


def test_how_an_alarm_ended() -> None:
    t = NOW - timedelta(days=3)
    assert events.alarm_status(t, False, NOW, NOW) == ("ended", t)
    assert events.alarm_status(t, True, NOW, NOW) == ("no_end_logged", None)  # raised again first
    assert events.alarm_status(None, None, NOW - timedelta(hours=24), NOW) == ("active", None)
    assert events.alarm_status(None, None, NOW - timedelta(hours=24, seconds=1), NOW) == (
        "no_end_logged",
        None,
    )


@pytest.mark.parametrize(
    ("message", "shown"),
    [
        ("Ceilometer 04 Dirty Window", True),
        ("DCP 04M Communication Error - check connections", True),
        ("Visibility Sensor 22 Mode 1 Indirect Failure, version 1.2.3", True),
        ("Raised 12:34:56 by sensor", True),
        ("No answer from 192.0.2.7:4001", False),
        ("No answer from 2001:db8:0:1:2:3:4:5", False),
        ("No answer from 00-00-5e-00-53-01", False),
        ("", False),
    ],
)
def test_a_text_with_a_network_address_stays_in_simola(message: str, shown: bool) -> None:
    assert events.shown_text(message) == (message if shown else None)
