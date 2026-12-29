"""The rules of the page *Jaringan* that need no database (FR-NET-003, FR-NET-004)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as Row

import pytest

from simola import network
from simola.aftn import State
from simola.ingestion import net_files

NOW = datetime(2026, 12, 28, 8, 12, 20, tzinfo=UTC)
DAY = date(2026, 12, 28)


def at(hour: int, minute: int, day: int = 28) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


# ------------------------------------------------------------------------------------------ the period
def test_the_period_ends_with_the_newest_check() -> None:
    assert network.span("24h", NOW, at(8, 11)) == (at(8, 12, 27), at(8, 12))
    assert network.span("24h", NOW, at(8, 10))[1] == at(8, 11)  # this minute's check is still running
    assert network.span("7d", NOW, at(8, 11))[0] == at(8, 12, 21)
    assert network.span("24h", NOW, at(6, 0))[1] == at(
        8, 12
    )  # checks stopped: the time since is shown as missing
    assert network.span("24h", NOW, None)[1] == at(8, 12)


def test_thirty_days_are_whole_days() -> None:
    start, end = network.span("30d", NOW, at(8, 11))
    assert start == datetime(2026, 11, 29, tzinfo=UTC) and end == at(8, 12)
    # just after midnight the newest check belongs to the day before
    midnight = datetime(2026, 12, 29, 0, 0, 20, tzinfo=UTC)
    assert network.span("30d", midnight, at(23, 59))[0] == datetime(2026, 11, 29, tzinfo=UTC)


@pytest.mark.parametrize("period", ["24h", "7d", "30d"])
def test_a_period_is_cut_into_whole_parts(period: network.Period) -> None:
    shape = network.SHAPES[period]
    for part in (shape.delay, shape.speed, shape.aftn):
        assert shape.length % part == timedelta(0)


def test_the_state_of_a_line() -> None:
    assert network._state(None, NOW) == "none"

    def state(line: str, minute: int, up: bool = True) -> str:
        return network._state(Row(line=line, time=at(8, minute), up=up), NOW)

    assert (state("lan", 11), state("lan", 9, up=False)) == ("up", "down")
    assert state("lan", 7) == "unknown"  # up then, but nobody knows now
    assert (state("intranet", 5), state("intranet", 5, up=False)) == (
        "up",
        "down",
    )  # checked every five minutes
    assert network._state(Row(line="intranet", time=at(8, 0), up=True), NOW) == "unknown"


def test_what_is_not_up_in_a_line_s_strip() -> None:
    start, end = at(6, 0), at(8, 0)
    gap = Row(before=at(7, 9), time=at(7, 13))
    out = network.runs(
        start, end, at(6, 30), at(7, 57), [gap], [Row(first=at(7, 0), last=at(7, 4), cause="router")]
    )
    assert [(r["kind"], r["from"], r["to"]) for r in out] == [
        ("off", at(6, 0), at(6, 30)),  # before the first check
        ("down", at(7, 0), at(7, 5)),
        ("off", at(7, 10), at(7, 13)),
        ("off", at(7, 58), at(8, 0)),
    ]
    assert network.runs(start, end, start, at(7, 59), [], []) == []


def test_a_check_every_five_minutes_leaves_no_holes() -> None:
    five = network.STEP["intranet"]
    start, end = at(6, 2), at(8, 2)  # the first check in the period is at 06:05
    assert network.runs(start, end, at(6, 5), at(8, 0), [], [], five) == []
    down = [Row(first=at(7, 55), last=at(8, 0), cause="server")]
    out = network.runs(start, end, at(6, 10), at(8, 0), [Row(before=at(7, 0), time=at(7, 10))], down, five)
    assert [(r["kind"], r["from"], r["to"]) for r in out] == [
        ("off", at(6, 2), at(6, 10)),
        ("off", at(7, 5), at(7, 10)),
        ("down", at(7, 55), at(8, 2)),  # not beyond the period
    ]


def test_how_often_the_intranet_is_checked_is_the_same_everywhere() -> None:
    from simola import netcheck

    assert network.STEP["intranet"] == timedelta(minutes=netcheck.INTRANET_EVERY)
    assert f"INTERVAL '{netcheck.INTRANET_EVERY} minutes'" in network.STEP_SQL


# ------------------------------------------------------------------------------------------ the line a line uses
def test_the_usual_address_is_the_one_seen_most() -> None:
    e = network.usual_exits([("lan", "a", 900), ("lan", "b", 72), ("wlan", "b", 500), ("wlan", "c", 480)])
    assert (e.lan, e.wlan, e.shared) == ("a", ("b", "c"), False)
    both = network.usual_exits([("lan", "b", 900), ("wlan", "b", 900)])
    assert both.shared and both.wlan == ()
    assert network.usual_exits([]) == network.Exits(None, (), False)


# ------------------------------------------------------------------------------------------ AFTN
@pytest.mark.parametrize(
    ("now", "last", "due"),
    [
        (at(8, 12), at(7, 59), at(8, 30)),
        (at(8, 29), at(7, 59), at(8, 30)),
        (at(8, 29), at(8, 28), at(9, 0)),  # the half hour's reports are out: the full hour is next
        (at(8, 40), at(7, 59), at(9, 0)),
        (at(23, 45), at(23, 29), at(0, 0) + timedelta(days=1)),
        (at(8, 30), at(8, 0), at(8, 30)),
    ],
)
def test_when_the_next_message_is_due(now: datetime, last: datetime, due: datetime) -> None:
    assert network._due(now, last) == due


def test_reports_in_a_row_not_sent() -> None:
    def states(text: str) -> list[tuple[datetime, State]]:
        kinds: dict[str, State] = {
            "s": "sent",
            "n": "not_sent",
            "w": "waiting",
            "u": "unknown",
            "o": "not_checked",
        }
        return [(at(0, 0) + timedelta(minutes=30 * i), kinds[c]) for i, c in enumerate(text)]

    assert network.not_sent_runs(states("snssns")) == []  # one alone is a report not sent, not AFTN out
    assert network.not_sent_runs(states("snons")) == [{"from": at(0, 30), "to": at(2, 0), "reports": 2}]
    assert network.not_sent_runs(states("snnw")) == [{"from": at(0, 30), "to": None, "reports": 2}]
    assert network.not_sent_runs(states("nnusnn")) == [
        {"from": at(0, 0), "to": at(1, 0), "reports": 2},
        {"from": at(2, 0), "to": None, "reports": 2},
    ]


# ------------------------------------------------------------------------------------------ what happened
def test_the_events_newest_first_and_what_goes_on() -> None:
    outages = {
        "wlan": [
            Row(first=at(2, 34), last=at(2, 44), minutes=11, cause="router"),
            Row(first=at(7, 55), last=at(8, 11), minutes=17, cause="provider"),
        ]
    }
    detours = {"lan": [Row(kind="other_line", first=at(3, 10), last=at(4, 21), minutes=70)]}
    gaps = [Row(before=at(7, 40), time=at(7, 43))]
    aftn = {"runs": [{"from": at(5, 0), "to": at(6, 30), "reports": 4}]}
    out = network._events(outages, gaps, detours, aftn, at(8, 12), at(8, 11), at(8, 12, 27))
    assert [(e["kind"], e["line"], e["from"], e["to"], e["minutes"]) for e in out] == [
        ("down", "wlan", at(7, 55), None, 17),
        ("off", None, at(7, 41), at(7, 43), 2),
        ("aftn", None, at(5, 0), at(6, 30), 90),
        ("exit", "lan", at(3, 10), at(4, 22), 72),
        ("down", "wlan", at(2, 34), at(2, 45), 11),
    ]


def test_checks_that_stopped_are_named_and_end_nothing() -> None:
    outages = {"lan": [Row(first=at(6, 0), last=at(6, 9), minutes=10, cause="link")]}
    out = network._events(outages, [], {}, None, None, at(6, 9), at(8, 12, 27))
    assert [(e["kind"], e["from"], e["to"]) for e in out] == [
        ("off", at(6, 10), None),
        ("down", at(6, 0), at(6, 10)),
    ]


# ------------------------------------------------------------------------------------------ reading the files
UP = '{"t":"2026-12-28T08:11:00Z","line":"lan","up":true,"ms":5.1,"names":true,"exit":"0123456789abcdef"}'
DOWN = '{"t":"2026-12-28T08:11:00Z","line":"wlan","up":false,"cause":"provider"}'
SPEED = '{"t":"2026-12-28T08:10:00Z","speed":"lan","down":20.5,"up":19.0}'


def test_the_rows_of_a_file() -> None:
    rows = net_files.parse("\n".join((UP, DOWN, SPEED, "")), DAY, NOW)
    assert rows.bad == 0
    assert rows.minutes[0] == {
        "time": at(8, 11),
        "line": "lan",
        "up": True,
        "cause": None,
        "delay_ms": 5.1,
        "names_ok": True,
        "exit_id": "0123456789abcdef",
    }
    assert rows.minutes[1]["cause"] == "provider" and rows.minutes[1]["delay_ms"] is None
    assert rows.speeds == [
        {"time": at(8, 10), "line": "lan", "down_mbps": 20.5, "up_mbps": 19.0, "failed": None}
    ]


@pytest.mark.parametrize(
    "row",
    [
        "not json",
        "[1, 2]",
        UP.replace("08:11:00", "08:11:30"),  # not a whole minute
        UP.replace("12-28", "12-27"),  # another day's row
        UP.replace("08:11", "09:30"),  # in the future
        UP.replace('"lan"', '"vpn"'),
        UP.replace("5.1", "-1"),
        UP.replace("5.1", '"5"'),
        UP.replace("5.1", "NaN"),
        UP.replace("0123456789abcdef", "192.0.2.1"),  # an address must never get in
        DOWN.replace("provider", "sabotage"),
        DOWN.replace(',"cause":"provider"', ""),  # down without a cause
        UP.replace("true,", "false,", 1),  # down without a cause, with a time
        SPEED.replace(',"up":19.0', ""),  # half a result without saying why
        SPEED.replace("lan", "intranet"),
    ],
)
def test_a_row_that_cannot_be_right_is_left_out(row: str) -> None:
    rows = net_files.parse(f"{row}\n{SPEED}", DAY, NOW)
    assert (len(rows.minutes), len(rows.speeds), rows.bad) == (0, 1, 1)


def test_a_line_still_being_written_waits(tmp_path: Path) -> None:
    path = tmp_path / "net-2026-12-28.jsonl"
    path.write_text(f"{UP}\n{DOWN[:20]}")
    text, offset = net_files.new_lines(path, 0)
    assert text == f"{UP}\n"
    assert net_files.new_lines(path, offset) == ("", offset)
    path.write_text(f"{UP}\n{DOWN}\n")
    assert net_files.new_lines(path, offset)[0] == f"{DOWN}\n"
    path.write_text(f"{SPEED}\n")  # started anew
    assert net_files.new_lines(path, 500)[0] == f"{SPEED}\n"


def test_what_the_checker_writes_can_be_read(tmp_path: Path) -> None:
    from simola import netcheck as nc

    minute = at(8, 10)
    results = {
        "lan": nc.Result(True, ms=5.1, names=False, exit=nc.fingerprint(b"k", "192.0.2.1")),
        "wlan": nc.Result(False, cause="link"),
        "intranet": nc.Result(False, cause="server"),
    }
    nc.write(tmp_path, minute, nc.check_lines(minute, results))
    for speed in (nc.Speed(20.0, 9.5), nc.Speed(failed="down"), nc.Speed(20.0, None, "short")):
        nc.write(tmp_path, minute, [nc.speed_line(minute, "lan", speed)])
    rows = net_files.parse((tmp_path / "net-2026-12-28.jsonl").read_text(), DAY, NOW)
    assert (len(rows.minutes), len(rows.speeds), rows.bad) == (3, 3, 0)
    assert rows.minutes[0]["names_ok"] is False
