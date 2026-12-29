"""The program that checks the station's network lines (FR-NET-001 to FR-NET-003). No test opens a connection."""

from __future__ import annotations

import ipaddress
import json
import struct
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from simola import netcheck as nc

MINUTE = datetime(2026, 12, 28, 6, 10, tzinfo=UTC)
OFF_LIMITS = "198.51.100.0/24"  # documentation addresses only (RFC 5737)
SECRET = b"x" * 32


# ------------------------------------------------------------------------------------------ settings
def test_nothing_is_set_up_by_default() -> None:
    setup = nc.read_setup({})
    assert setup.lines == {} and setup.intranet == () and not setup.speed


def test_the_settings_of_both_lines_and_the_intranet() -> None:
    setup = nc.read_setup(
        {
            "SIMOLA_NET_LAN": "lan0",
            "SIMOLA_NET_WLAN": " wlan0 ",
            "SIMOLA_NET_INTRANET": "192.0.2.10:443, 192.0.2.11",
            "SIMOLA_FORBIDDEN_NETS": OFF_LIMITS,
            "SIMOLA_NET_SPEED": "on",
        }
    )
    assert setup.lines == {"lan": "lan0", "wlan": "wlan0"}
    assert setup.intranet == (("192.0.2.10", 443), ("192.0.2.11", 443))
    assert setup.speed and setup.off_limits == (ipaddress.IPv4Network(OFF_LIMITS),)


@pytest.mark.parametrize(
    ("intranet", "ranges", "why"),
    [
        ("198.51.100.7:443", OFF_LIMITS, "off limits"),
        ("192.0.2.10:443,198.51.100.7:80", OFF_LIMITS, "off limits"),
        ("192.0.2.10:443", "", "needs SIMOLA_FORBIDDEN_NETS"),  # the ranges can't be forgotten
        ("intranet.example:443", OFF_LIMITS, "not as a name"),
        ("192.0.2.10:0", OFF_LIMITS, "port"),
    ],
)
def test_an_intranet_server_that_is_refused(intranet: str, ranges: str, why: str) -> None:
    with pytest.raises(nc.SetupError, match=why) as error:
        nc.read_setup({"SIMOLA_NET_INTRANET": intranet, "SIMOLA_FORBIDDEN_NETS": ranges})
    assert intranet.split(":")[0] not in str(error.value)  # the message goes to the log: no address in it


def test_one_server_in_a_range_that_is_off_limits_can_be_allowed() -> None:
    env = {"SIMOLA_FORBIDDEN_NETS": OFF_LIMITS, "SIMOLA_NET_ALLOWED": "198.51.100.7"}
    setup = nc.read_setup({**env, "SIMOLA_NET_INTRANET": "198.51.100.7:80"})
    assert setup.intranet == setup.allowed == (("198.51.100.7", 80),)
    with pytest.raises(nc.SetupError, match="off limits"):  # only the address that is named
        nc.read_setup({**env, "SIMOLA_NET_INTRANET": "198.51.100.8:80"})
    assert nc.read_setup(env).allowed == ()  # an exception by itself opens nothing
    assert nc.read_setup({**env, "SIMOLA_NET_INTRANET": "192.0.2.10"}).allowed == ()
    for bad in ("198.51.100.0/24", "server.example"):
        with pytest.raises(nc.SetupError, match="single addresses"):
            nc.read_setup({**env, "SIMOLA_NET_ALLOWED": bad})


def test_a_connection_name_that_is_refused() -> None:
    with pytest.raises(nc.SetupError):
        nc.read_setup({"SIMOLA_NET_LAN": "lan0; reboot"})


def test_the_passwords_of_the_application_are_left_behind() -> None:
    env = {
        "PATH": "/bin",
        "PYTHONUNBUFFERED": "1",
        "SIMOLA_NET_LAN": "lan0",
        "SIMOLA_NETCHECK_ALIVE_FILE": "/tmp/x",
        "SIMOLA_FORBIDDEN_NETS": OFF_LIMITS,
        "SIMOLA_LOG_LEVEL": "INFO",
    }
    secret = {
        "POSTGRES_PASSWORD": "a",
        "SIMOLA_APP_DB_PASSWORD": "b",
        "SIMOLA_DATABASE_URL": "c",
        "SIMOLA_DIGI_PASSWORD": "d",
        "SIMOLA_TS_AUTHKEY": "e",
    }
    assert nc.needed_only(env | secret) == env


def test_it_starts_again_without_them(monkeypatch: pytest.MonkeyPatch) -> None:
    class Replaced(Exception):
        pass

    seen: list[Any] = []

    def execve(path: str, args: list[str], env: dict[str, str]) -> None:
        seen.extend([args, env])
        raise Replaced

    monkeypatch.setattr(nc.os, "execve", execve)
    monkeypatch.setenv("POSTGRES_PASSWORD", "made-up")
    with pytest.raises(Replaced):
        nc.main([])
    assert seen[0][1:] == ["-m", "simola.netcheck", "--clean"]
    assert "POSTGRES_PASSWORD" not in seen[1]


# ------------------------------------------------------------------------------------------ connections
def test_an_address_that_is_off_limits_is_never_contacted(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_socket(*_: Any) -> None:
        raise AssertionError("a connection was opened")

    monkeypatch.setattr(nc.socket, "socket", no_socket)
    nc.keep_away_from((ipaddress.IPv4Network(OFF_LIMITS),))
    try:
        assert nc.answers("lan0", ("198.51.100.7", 443), refused_counts=True) is None
        with pytest.raises(OSError):
            nc.secure("lan0", "name.example", "198.51.100.7")
    finally:
        nc.keep_away_from(())


def test_only_the_allowed_server_is_contacted_at_its_own_port(monkeypatch: pytest.MonkeyPatch) -> None:
    dialled: list[Any] = []

    class Sock:
        def __init__(self, *_: Any) -> None: ...
        def setsockopt(self, *_: Any) -> None: ...
        def settimeout(self, _: float) -> None: ...
        def connect(self, server: Any) -> None:
            dialled.append(server)

        def close(self) -> None: ...

    monkeypatch.setattr(nc.socket, "socket", Sock)
    nc.keep_away_from((ipaddress.IPv4Network(OFF_LIMITS),), (("198.51.100.7", 80),))
    try:
        nc.dial("lan0", ("198.51.100.7", 80), 1.0)
        for server in (("198.51.100.7", 443), ("198.51.100.8", 80)):
            with pytest.raises(PermissionError):
                nc.dial("lan0", server, 1.0)
    finally:
        nc.keep_away_from(())
    assert dialled == [("198.51.100.7", 80)]


@pytest.mark.parametrize(
    ("error", "refused_counts", "answered"),
    [
        (None, False, True),
        (ConnectionRefusedError(), True, True),  # only a working server refuses
        (ConnectionRefusedError(), False, False),
        (TimeoutError(), True, False),
        (OSError("unreachable"), True, False),
    ],
)
def test_what_counts_as_an_answer(
    monkeypatch: pytest.MonkeyPatch, error: Exception | None, refused_counts: bool, answered: bool
) -> None:
    class Sock:
        def close(self) -> None: ...

    def dial(*_: Any) -> Sock:
        if error:
            raise error
        return Sock()

    monkeypatch.setattr(nc, "dial", dial)
    ms = nc.answers("lan0", ("192.0.2.1", 443), refused_counts=refused_counts)
    assert (ms is not None) is answered


def _answer(number: int, addresses: list[str], flags: int = 0x8180) -> bytes:
    question = nc.lookup_packet("one.example", number)[12:]
    alias = b"\xc0\x0c" + struct.pack("!HHIH", 5, 1, 60, 2) + b"\xc0\x0c"  # an alias before the addresses
    rows = b"".join(
        b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 60, 4) + ipaddress.IPv4Address(a).packed for a in addresses
    )
    return struct.pack("!HHHHHH", number, flags, 1, 1 + len(addresses), 0, 0) + question + alias + rows


def test_the_answer_of_a_name_server() -> None:
    assert nc.lookup_answer(_answer(7, ["192.0.2.1", "192.0.2.2"]), 7) == ["192.0.2.1", "192.0.2.2"]
    assert nc.lookup_answer(_answer(7, ["192.0.2.1"]), 8) == []  # the answer to another question
    assert nc.lookup_answer(_answer(7, ["192.0.2.1"], flags=0x8183), 7) == []  # "no such name"
    whole = _answer(7, ["192.0.2.1"])
    for cut in range(len(whole)):
        assert nc.lookup_answer(whole[:cut], 7) == []  # a damaged answer is no answer, and never an error
    assert nc.lookup_answer(b"\x00\x07\x81\x80" + b"\xff" * 40, 7) == []


# ------------------------------------------------------------------------------------------ why a line is down
ROUTES = """Iface\tDestination\tGateway \tFlags\tRefCnt\tUse\tMetric\tMask\t\tMTU\tWindow\tIRTT
lan0\t00000000\t010200C0\t0003\t0\t0\t100\t00000000\t0\t0\t0
wlan0\t00000000\t016433C6\t0003\t0\t0\t600\t00000000\t0\t0\t0
lan0\t000200C0\t00000000\t0001\t0\t0\t100\t00FFFFFF\t0\t0\t0
"""
NEIGHBOURS = """IP address       HW type     Flags       HW address            Mask     Device
192.0.2.1        0x1         0x2         00:00:5e:00:53:01     *        lan0
198.51.100.1     0x1         0x0         00:00:00:00:00:00     *        wlan0
"""


def test_the_router_of_each_line() -> None:
    assert nc.gateway(ROUTES, "lan0") == "192.0.2.1"
    assert nc.gateway(ROUTES, "wlan0") == "198.51.100.1"
    assert nc.gateway(ROUTES, "other0") is None


def test_a_neighbour_that_answered() -> None:
    assert nc.neighbour_answers(NEIGHBOURS, "192.0.2.1", "lan0")
    assert not nc.neighbour_answers(NEIGHBOURS, "192.0.2.1", "wlan0")
    assert not nc.neighbour_answers(NEIGHBOURS, "198.51.100.1", "wlan0")  # asked, no answer


def test_whether_the_cable_is_connected(tmp_path: Path) -> None:
    for name, carrier in (("lan0", "1\n"), ("wlan0", "0\n")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "carrier").write_text(carrier)
    assert nc.connected("lan0", tmp_path)
    assert not nc.connected("wlan0", tmp_path)
    assert not nc.connected("other0", tmp_path)


@pytest.mark.parametrize(
    ("connected", "router", "answers", "neighbour", "cause"),
    [
        (False, "192.0.2.1", True, True, "link"),
        (True, None, False, False, "router"),  # connected, but the router gave no address
        (True, "192.0.2.1", True, False, "provider"),
        (True, "192.0.2.1", False, True, "provider"),  # it drops connections, but it is there
        (True, "192.0.2.1", False, False, "router"),
    ],
)
def test_the_cause(
    monkeypatch: pytest.MonkeyPatch,
    connected: bool,
    router: str | None,
    answers: bool,
    neighbour: bool,
    cause: str,
) -> None:
    monkeypatch.setattr(nc, "connected", lambda _: connected)
    monkeypatch.setattr(nc, "gateway", lambda *_: router)
    monkeypatch.setattr(nc, "answers", lambda *_, **__: 0.3 if answers else None)
    monkeypatch.setattr(nc, "neighbour_answers", lambda *_: neighbour)
    monkeypatch.setattr(nc.Path, "read_text", lambda *_: "")
    assert nc.find_cause("lan0") == cause


# ------------------------------------------------------------------------------------------ the minute's check
def _answering(times: dict[str, list[float | None]]) -> Callable[..., float | None]:
    """Each server answers its list of times, one per try."""
    left = {k: list(v) for k, v in times.items()}
    return lambda _device, server, **_: left[server[0]].pop(0)


THREE = (("192.0.2.1", 443), ("192.0.2.2", 443), ("192.0.2.3", 443))


def test_one_answering_server_is_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        nc, "answers", _answering({"192.0.2.1": [None], "192.0.2.2": [12.0], "192.0.2.3": [None]})
    )
    assert nc.reach("lan0", THREE, wait=lambda _: pytest.fail("no second try is needed")) == 12.0


def test_the_response_time_is_the_middle_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        nc, "answers", _answering({"192.0.2.1": [9.0], "192.0.2.2": [300.0], "192.0.2.3": [11.0]})
    )
    assert nc.reach("lan0", THREE) == 11.0


def test_no_answer_is_tried_once_more_in_the_same_minute(monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []
    monkeypatch.setattr(
        nc,
        "answers",
        _answering({"192.0.2.1": [None, None], "192.0.2.2": [None, 8.0], "192.0.2.3": [None, None]}),
    )
    assert nc.reach("lan0", THREE, wait=waits.append) == 8.0
    assert waits == [nc.RETRY_AFTER_S]
    monkeypatch.setattr(nc, "answers", lambda *_, **__: None)
    waits.clear()
    assert nc.reach("lan0", THREE, wait=waits.append) is None
    assert len(waits) == 1  # never a third time


def test_a_check_ends_before_the_speed_test_starts() -> None:
    worst = (
        nc.CHECK_AT_S + nc.TIMEOUT_S + nc.RETRY_AFTER_S + nc.TIMEOUT_S + nc.TIMEOUT_S
    )  # and the router's check
    assert worst < nc.SPEED_AT_S


def test_a_line_that_is_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(nc, "reach", lambda *_: 11.5)
    monkeypatch.setattr(nc, "look_up", lambda *_: [])
    monkeypatch.setattr(nc, "public_address", lambda _: "192.0.2.99")
    r = nc.check_internet("lan0", SECRET)
    assert (r.up, r.cause, r.ms, r.names) == (
        True,
        None,
        11.5,
        False,
    )  # a failed name lookup isn't a line down
    assert r.exit is not None and r.exit != "192.0.2.99" and len(r.exit) == 16
    monkeypatch.setattr(nc, "public_address", lambda _: None)
    assert nc.check_internet("lan0", SECRET).exit is None


def test_the_fingerprint_tells_addresses_apart_but_not_what_they_are() -> None:
    a, b = nc.fingerprint(SECRET, "192.0.2.1"), nc.fingerprint(SECRET, "192.0.2.2")
    assert a == nc.fingerprint(SECRET, "192.0.2.1") != b
    assert a != nc.fingerprint(b"y" * 32, "192.0.2.1")  # another environment's secret


def test_the_secret_is_made_once(tmp_path: Path) -> None:
    first = nc.load_secret(tmp_path)
    assert len(first) == 32 and nc.load_secret(tmp_path) == first
    assert (tmp_path / ".secret").stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize(
    ("lan", "intranet_ms", "expected"),
    [
        (nc.Result(True, ms=9.0), 4.0, (True, None)),
        (nc.Result(True, ms=9.0), None, (False, "server")),
        (nc.Result(False, cause="link"), None, (False, "link")),  # the LAN takes the intranet with it
        (nc.Result(False, cause="provider"), 4.0, (True, None)),  # the internet is out, the intranet isn't
    ],
)
def test_the_intranet(
    monkeypatch: pytest.MonkeyPatch,
    lan: nc.Result,
    intranet_ms: float | None,
    expected: tuple[bool, str | None],
) -> None:
    monkeypatch.setattr(nc, "check_internet", lambda *_: lan)
    monkeypatch.setattr(nc, "reach", lambda *_, **__: intranet_ms)
    setup = nc.Setup(lan="lan0", wlan="wlan0", intranet=(("192.0.2.10", 443),))
    due = datetime(2026, 12, 30, 8, 10, tzinfo=UTC)
    out = nc.check_minute(setup, SECRET, due)
    assert (out["intranet"].up, out["intranet"].cause) == expected
    assert set(nc.check_minute(nc.Setup(lan="lan0"), SECRET, due)) == {"lan"}  # no server set up: no result
    asked = [m for m in range(60) if "intranet" in nc.check_minute(setup, SECRET, due.replace(minute=m))]
    assert asked == list(range(0, 60, 5))  # BMKG's server is asked every five minutes, not every minute


# ------------------------------------------------------------------------------------------ the speed test
class Line:
    """A connection that hands out what it is given, on a clock of its own."""

    def __init__(
        self, parts: list[bytes | Exception], monkeypatch: pytest.MonkeyPatch, step: float = 0.5
    ) -> None:
        self.parts, self.sent, self.now, self.step = parts, 0, 100.0, step
        monkeypatch.setattr(nc.time, "perf_counter", lambda: self.now)

    def sendall(self, data: bytes) -> None:
        self.sent += len(data)
        self.now += self.step if len(data) >= 60_000 else 0

    def settimeout(self, _: float) -> None: ...

    def recv(self, _: int) -> bytes:
        part = self.parts.pop(0) if self.parts else b""
        if isinstance(part, Exception):
            raise part
        return part

    def recv_into(self, buffer: bytearray) -> int:
        part = self.recv(0)
        self.now += self.step
        return len(part)


OK = b"HTTP/1.1 200 OK\r\nContent-Type: x\r\n\r\n"


def test_the_download_speed(monkeypatch: pytest.MonkeyPatch) -> None:
    line: Any = Line([OK, *[b"x" * 250_000] * 4], monkeypatch)
    # 1 MB in 5 steps of half a second, the last of which brings the end
    assert nc.download(line) == nc.mbps(1_000_000, 2.5) == 3.2
    assert nc.download(Line([b"HTTP/1.1 429 Too Many\r\n\r\n"], monkeypatch)) == "service"  # type: ignore[arg-type]
    assert nc.download(Line([OK, b"x" * 1000], monkeypatch)) == "short"  # type: ignore[arg-type]
    assert nc.download(Line([b""], monkeypatch)) == "service"  # type: ignore[arg-type]


def test_a_slow_download_stops_when_the_time_is_up(monkeypatch: pytest.MonkeyPatch) -> None:
    line: Any = Line([OK, *[b"x" * 125_000] * 100], monkeypatch, step=1.0)
    assert nc.download(line) == 1.0  # 125 kB a second, for 10 seconds
    assert len(line.parts) == 90


def test_a_download_that_stalls_counts_what_arrived(monkeypatch: pytest.MonkeyPatch) -> None:
    line: Any = Line([OK, b"x" * 500_000, TimeoutError()], monkeypatch, step=1.0)
    assert nc.download(line) == 4.0


def test_the_upload_speed(monkeypatch: pytest.MonkeyPatch) -> None:
    line: Any = Line([OK], monkeypatch, step=0.1)
    size = 65_536 * 20
    assert nc.upload(line, size=size) == nc.mbps(size, 2.0)
    assert nc.upload(Line([b"HTTP/1.1 500 X\r\n\r\n"], monkeypatch, step=0.1), size=size) == "service"  # type: ignore[arg-type]


def test_a_slow_upload_counts_only_what_arrived(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(nc, "_waiting", lambda _: 65_536 * 5)  # handed over, not confirmed yet
    line: Any = Line([], monkeypatch, step=0.5)
    assert nc.upload(line, size=65_536 * 1000) == nc.mbps(65_536 * 15, 10.0)
    line = Line([TimeoutError()], monkeypatch, step=0.5)
    assert nc.upload(line, size=65_536 * 10) == nc.mbps(65_536 * 5, 5.0)


@pytest.mark.parametrize(
    ("addresses", "down", "up", "expected"),
    [
        (["192.0.2.5"], 20.0, 28.0, nc.Speed(20.0, 28.0)),
        ([], 20.0, 28.0, nc.Speed(failed="connection")),
        (["192.0.2.5"], "service", 28.0, nc.Speed(failed="service")),
        (["192.0.2.5"], 20.0, "short", nc.Speed(20.0, None, "short")),  # the half that worked is kept
        (["192.0.2.5"], 20.0, ConnectionResetError(), nc.Speed(20.0, None, "connection")),
    ],
)
def test_a_speed_test(
    monkeypatch: pytest.MonkeyPatch, addresses: list[str], down: Any, up: Any, expected: nc.Speed
) -> None:
    class Sock:
        def __enter__(self) -> Sock:
            return self

        def __exit__(self, *_: Any) -> None: ...

    def give(value: Any) -> Any:
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(nc, "look_up", lambda *_: addresses)
    monkeypatch.setattr(nc, "secure", lambda *_: Sock())
    monkeypatch.setattr(nc, "download", lambda _: give(down))
    monkeypatch.setattr(nc, "upload", lambda _: give(up))
    assert nc.test_speed("lan0") == expected


def test_a_request_says_nothing_about_who_asks() -> None:
    text = nc.request("speed.example", "GET", "/__down?bytes=5").decode()
    assert "simola" not in text.lower() and "User-Agent: speed-check/1.0" in text


# ------------------------------------------------------------------------------------------ results and schedule
def test_the_results_are_added_to_the_file_of_their_day(tmp_path: Path) -> None:
    results = {
        "lan": nc.Result(True, ms=9.1, names=True, exit="ab"),
        "wlan": nc.Result(False, cause="router"),
    }
    nc.write(tmp_path, MINUTE, nc.check_lines(MINUTE, results))
    nc.write(tmp_path, MINUTE, [nc.speed_line(MINUTE, "lan", nc.Speed(20.5, 28.0))])
    rows = [json.loads(x) for x in (tmp_path / "net-2026-12-28.jsonl").read_text().splitlines()]
    assert rows == [
        {"t": "2026-12-28T06:10:00Z", "line": "lan", "up": True, "ms": 9.1, "names": True, "exit": "ab"},
        {"t": "2026-12-28T06:10:00Z", "line": "wlan", "up": False, "cause": "router"},
        {"t": "2026-12-28T06:10:00Z", "speed": "lan", "down": 20.5, "up": 28.0},
    ]


def test_only_its_own_old_files_are_removed(tmp_path: Path) -> None:
    for name in ("net-2026-11-20.jsonl", "net-2026-12-01.jsonl", ".secret", "notes-2020-01-01.jsonl"):
        (tmp_path / name).write_text("")
    assert nc.clean_up(tmp_path, date(2026, 12, 28)) == 1
    assert not (tmp_path / "net-2026-11-20.jsonl").exists() and len(list(tmp_path.iterdir())) == 3


def test_when_the_speed_is_measured(tmp_path: Path) -> None:
    setup = nc.Setup(lan="lan0", wlan="wlan0", speed=True, folder=tmp_path)
    checker = nc.Checker(setup, SECRET)
    day = [MINUTE.replace(minute=0) + timedelta(minutes=i) for i in range(60)]
    due = {m.minute: line for m in day if (line := checker.speed_due(m))}
    assert due == {10: "lan", 11: "wlan", 40: "lan", 41: "wlan"}  # away from the full and half hour (N3)
    one = nc.Checker(nc.Setup(lan="lan0", speed=True, folder=tmp_path), SECRET)
    assert {m.minute for m in day if one.speed_due(m)} == {10, 40}
    off = nc.Checker(nc.Setup(lan="lan0", folder=tmp_path), SECRET)
    assert not any(off.speed_due(m) for m in day)


def test_no_speed_test_over_a_line_that_is_down(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(nc, "test_speed", lambda _: nc.Speed(20.0, 21.0))
    setup = nc.Setup(lan="lan0", wlan="wlan0", speed=True, folder=tmp_path)
    checker = nc.Checker(setup, SECRET, state={"lan": (True, None), "wlan": (False, "provider")})
    checker.speed(MINUTE, "lan")
    checker.speed(MINUTE, "wlan")
    rows = [json.loads(x) for x in (tmp_path / "net-2026-12-28.jsonl").read_text().splitlines()]
    assert rows[0]["down"] == 20.0 and "failed" not in rows[0]
    assert rows[1] == {"t": "2026-12-28T06:10:00Z", "speed": "wlan", "failed": "down"}


def test_the_next_minute() -> None:
    def at(second: int, minute: int = 10) -> datetime:
        return MINUTE.replace(minute=minute, second=second)

    assert nc.next_minute(at(2), None) == at(0, 11)  # the first one is a whole minute
    assert nc.next_minute(at(20), at(0)) == at(0, 11)
    assert nc.next_minute(at(12, 11), at(0)) == at(
        0, 11
    )  # a speed test ran late: the minute is still checked
    assert nc.next_minute(at(5, 30), at(0)) == at(0, 30)  # the server slept: what is missed stays missed


def test_a_line_is_logged_when_it_changes_only(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    checker = nc.Checker(nc.Setup(lan="lan0", folder=tmp_path), SECRET)
    down = nc.Result(False, cause="provider")
    with caplog.at_level("INFO", "simola.netcheck"):
        for r in (nc.Result(True), nc.Result(True), down, down, nc.Result(True)):
            checker.note_changes({"lan": r})
    assert [r.message for r in caplog.records] == ["line is up", "line is down", "line is up"]
