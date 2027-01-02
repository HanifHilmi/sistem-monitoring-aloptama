"""The station's internet lines, checked every minute, and the BMKG intranet, every five (FR-NET-001 to FR-NET-003,
docs/design/network.md).

A small program of its own, in its own container on the server's own network: SIMOLA's other containers always leave
through the LAN, and only there can a program choose the line for each connection. So it is kept as small as it can
be: standard library only, no database, no password, no open port. It opens connections to the addresses below and in
its settings, and writes what it found to a folder, one file a day, that the worker reads (``ingestion/net_files.py``).
Every connection goes through ``dial``, which refuses the address ranges that are off limits for this server. One server
in such a range can be checked all the same, when the settings name it twice: as the server and as the exception.

A connection is tied to a line with SO_BINDTODEVICE, which needs no special right. Whether the router answers is
found by connecting to it: a refused connection is an answer too. When it drops them all, the server's own list of
neighbours tells (a ping would need a right this program doesn't have).

Coolify gives every container all of the application's variables. docker-compose.yml puts a word in place of the
passwords, and as a second safeguard the program first starts itself again with only the settings it needs, before it
opens a connection.

The public address a line leaves from is never written or logged: only a fingerprint, made with a secret that stays in
the folder, so that "the same as before" and "the same as the other line" can be told (FR-NET-003).

Run with: python -m simola.netcheck
"""

from __future__ import annotations

import array
import contextlib
import fcntl
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import signal
import socket
import ssl
import statistics
import struct
import sys
import termios
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from simola.core.logging import setup_logging

logger = logging.getLogger("simola.netcheck")

Cause = Literal["link", "router", "provider", "server"]
Server = tuple[str, int]

# Three public name servers of different owners, always on, answering on the web's own port as well.
INTERNET: tuple[Server, ...] = (("1.1.1.1", 443), ("8.8.8.8", 443), ("9.9.9.9", 443))
LOOKUP_NAME = "one.one.one.one"
LOOKUP_SERVERS = ("1.1.1.1", "8.8.8.8")
TRACE = ("one.one.one.one", "1.1.1.1", "/cdn-cgi/trace")  # Cloudflare: answers with the caller's address
SPEED_HOST = "speed.cloudflare.com"  # N4: it already carries SIMOLA's public site
ROUTER_PORTS = (80, 443, 53, 22)

CHECK_AT_S = 5.0  # seconds after the minute
INTRANET_EVERY = 5  # minutes: BMKG's servers are asked less often (N12); ``network.STEP`` counts with it
TIMEOUT_S = 5.0  # a line may be slow to open a connection without being down
RETRY_AFTER_S = 8.0  # N2: once more within the same minute before it counts as down
SPEED_AT_S = 30.0  # after the minute's check, so the two never overlap
SPEED_MINUTES: dict[str, tuple[int, ...]] = {"lan": (10, 40), "wlan": (11, 41)}  # N3
SPEED_LIMIT_S = 10.0
DOWN_BYTES = 25_000_000
UP_BYTES = 10_000_000
MIN_BYTES = 200_000  # less than this says nothing about the speed
KEEP_DAYS = 30  # the files; the database keeps every minute
ALIVE_FILE = Path(os.environ.get("SIMOLA_NETCHECK_ALIVE_FILE", "/tmp/simola-netcheck.alive"))  # noqa: S108
FILE_RE = re.compile(r"^net-(\d{4}-\d{2}-\d{2})\.jsonl$")


# ------------------------------------------------------------------------------------------ settings
@dataclass(frozen=True)
class Setup:
    lan: str | None = None  # the network connection's name on the server
    wlan: str | None = None
    intranet: tuple[Server, ...] = ()
    off_limits: tuple[ipaddress.IPv4Network, ...] = ()
    allowed: tuple[Server, ...] = ()  # intranet servers in a range that is off limits, named as exceptions
    speed: bool = False
    folder: Path = Path("/data/net")

    @property
    def lines(self) -> dict[str, str]:
        return {k: v for k, v in (("lan", self.lan), ("wlan", self.wlan)) if v}


class SetupError(ValueError):
    pass


def _device(value: str) -> str | None:
    value = value.strip()
    if value and not re.fullmatch(r"[A-Za-z0-9_.-]{1,15}", value):
        raise SetupError("the name of a network connection has at most 15 letters, digits, dots or dashes")
    return value or None


def read_setup(env: Mapping[str, str]) -> Setup:
    """The settings, from Coolify. An intranet server has to be an address: a name could later lead elsewhere. One in
    a range that is off limits is refused unless SIMOLA_NET_ALLOWED names it too, one address at a time. Without those
    ranges given any server is refused, so they can't be forgotten."""
    ranges = tuple(
        ipaddress.IPv4Network(n.strip()) for n in env.get("SIMOLA_FORBIDDEN_NETS", "").split(",") if n.strip()
    )
    try:
        exceptions = {
            ipaddress.IPv4Address(a.strip())
            for a in env.get("SIMOLA_NET_ALLOWED", "").split(",")
            if a.strip()
        }
    except ValueError:
        raise SetupError("SIMOLA_NET_ALLOWED: give single addresses, not names or ranges") from None
    servers: list[Server] = []
    allowed: list[Server] = []
    for entry in (e.strip() for e in env.get("SIMOLA_NET_INTRANET", "").split(",")):
        if not entry:
            continue
        host, _, port = entry.partition(":")
        try:
            address = ipaddress.IPv4Address(host)
            number = int(port or 443)
        except ValueError:
            raise SetupError(
                "SIMOLA_NET_INTRANET: give each server as <address>:<port>, not as a name"
            ) from None
        if not 0 < number < 65536:
            raise SetupError("SIMOLA_NET_INTRANET: a port is a number from 1 to 65535")
        if any(address in net for net in ranges):
            if address not in exceptions:
                raise SetupError("SIMOLA_NET_INTRANET: a server is in a range that is off limits")
            allowed.append((str(address), number))
        servers.append((str(address), number))
    if servers and not ranges:
        raise SetupError("SIMOLA_NET_INTRANET needs SIMOLA_FORBIDDEN_NETS, the ranges that are off limits")
    return Setup(
        lan=_device(env.get("SIMOLA_NET_LAN", "")),
        wlan=_device(env.get("SIMOLA_NET_WLAN", "")),
        intranet=tuple(servers),
        off_limits=ranges,
        allowed=tuple(allowed),
        speed=env.get("SIMOLA_NET_SPEED", "off").strip().lower() == "on",
        folder=Path(env.get("SIMOLA_NET_DIR", "/data/net")),
    )


# ------------------------------------------------------------------------------------------ one connection
_off_limits: tuple[ipaddress.IPv4Network, ...] = ()  # both are set once, before the first check
_allowed: tuple[Server, ...] = ()


def keep_away_from(ranges: tuple[ipaddress.IPv4Network, ...], allowed: tuple[Server, ...] = ()) -> None:
    global _off_limits, _allowed
    _off_limits, _allowed = ranges, allowed


def dial(device: str, server: Server, timeout: float = TIMEOUT_S) -> socket.socket:
    """A TCP connection to ``server`` that leaves through ``device``. Never to an address that is off limits, wherever
    it came from (the settings, a name lookup or the list of routes): that counts as a server that doesn't answer. The
    only exception is a server the settings allow, at its own port."""
    if server not in _allowed and any(ipaddress.IPv4Address(server[0]) in net for net in _off_limits):
        raise PermissionError("off limits")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, device.encode() + b"\0")
        sock.settimeout(timeout)
        sock.connect(server)
    except BaseException:
        sock.close()
        raise
    return sock


def answers(device: str, server: Server, *, refused_counts: bool = False) -> float | None:
    """How long the server took to answer, in ms; None when it didn't."""
    started = time.perf_counter()
    try:
        dial(device, server).close()
    except ConnectionRefusedError:
        if not refused_counts:
            return None
    except OSError:
        return None
    return round((time.perf_counter() - started) * 1000, 1)


def secure(device: str, name: str, address: str) -> ssl.SSLSocket:
    """An HTTPS connection to ``address`` through ``device`` that proves it is ``name``."""
    sock = dial(device, (address, 443))
    try:
        return ssl.create_default_context().wrap_socket(sock, server_hostname=name)
    except BaseException:
        sock.close()
        raise


def request(name: str, method: str, path: str, length: int | None = None) -> bytes:
    body = "" if length is None else f"Content-Length: {length}\r\nContent-Type: application/octet-stream\r\n"
    return (
        f"{method} {path} HTTP/1.1\r\nHost: {name}\r\nUser-Agent: speed-check/1.0\r\nAccept: */*\r\n"
        f"{body}Connection: close\r\n\r\n"
    ).encode()


def _status(head: bytes) -> int:
    m = re.match(rb"HTTP/1\.[01] (\d{3})", head)
    return int(m.group(1)) if m else 0


# ------------------------------------------------------------------------------------------ names and addresses
def lookup_packet(name: str, number: int) -> bytes:
    labels = b"".join(bytes([len(x)]) + x.encode() for x in name.split("."))
    return struct.pack("!HHHHHH", number, 0x0100, 1, 0, 0, 0) + labels + b"\0" + struct.pack("!HH", 1, 1)


def _skip_name(data: bytes, i: int) -> int:
    while data[i]:
        if data[i] & 0xC0:
            return i + 2
        i += data[i] + 1
    return i + 1


def lookup_answer(data: bytes, number: int) -> list[str]:
    """The IPv4 addresses in a name server's answer; empty for anything that isn't one."""
    try:
        got, flags, questions, count = struct.unpack("!HHHH", data[:8])
        if got != number or not flags & 0x8000 or flags & 0x000F:
            return []
        i = 12
        for _ in range(questions):
            i = _skip_name(data, i) + 4
        out = []
        for _ in range(count):
            i = _skip_name(data, i)
            kind, _cls, _ttl, size = struct.unpack("!HHIH", data[i : i + 10])
            i += 10
            if kind == 1 and size == 4:
                out.append(socket.inet_ntoa(data[i : i + 4]))
            i += size
        return out
    except (IndexError, struct.error, OSError):
        return []


def look_up(device: str, name: str, servers: Sequence[str] = LOOKUP_SERVERS) -> list[str]:
    """The addresses of ``name``, asked over ``device``."""
    for server in servers:
        number = secrets.randbelow(65536)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, device.encode() + b"\0")
                sock.settimeout(2.0)
                sock.connect((server, 53))
                sock.send(lookup_packet(name, number))
                found = lookup_answer(sock.recv(2048), number)
            except OSError:
                continue
        if found:
            return found
    return []


def public_address(device: str) -> str | None:
    """The address the internet sees when ``device`` is used. For ``fingerprint`` only: never written or logged."""
    name, address, path = TRACE
    try:
        with secure(device, name, address) as sock:
            sock.sendall(request(name, "GET", path))
            data = b""
            while len(data) < 16_384 and (part := sock.recv(4096)):
                data += part
    except OSError:
        return None
    m = re.search(rb"^ip=([0-9a-fA-F.:]+)\s*$", data, re.M)
    return m.group(1).decode() if m and _status(data) == 200 else None


def load_secret(folder: Path) -> bytes:
    """The secret of the fingerprints: made once, kept in the folder."""
    path = folder / ".secret"
    with contextlib.suppress(FileExistsError):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(secrets.token_bytes(32))
    return path.read_bytes()


def fingerprint(secret: bytes, address: str) -> str:
    return hmac.new(secret, address.encode(), hashlib.sha256).hexdigest()[:16]


# ------------------------------------------------------------------------------------------ why a line is down
def gateway(routes: str, device: str) -> str | None:
    """The router of ``device``, from the kernel's list of routes (/proc/net/route)."""
    for line in routes.splitlines()[1:]:
        f = line.split()
        if len(f) > 3 and f[0] == device and f[1] == "00000000" and f[2] != "00000000":
            return socket.inet_ntoa(struct.pack("<I", int(f[2], 16)))
    return None


def neighbour_answers(neighbours: str, address: str, device: str) -> bool:
    """Whether the kernel has a complete entry for ``address`` (/proc/net/arp)."""
    for line in neighbours.splitlines()[1:]:
        f = line.split()
        if len(f) > 5 and f[0] == address and f[5] == device:
            return bool(int(f[2], 16) & 0x2)
    return False


def connected(device: str, root: Path = Path("/sys/class/net")) -> bool:
    """Whether the cable or the Wi-Fi is connected."""
    try:
        return (root / device / "carrier").read_text().strip() == "1"
    except OSError:
        return False  # no such connection, or it is switched off


def find_cause(device: str) -> Cause:
    if not connected(device):
        return "link"
    router = gateway(Path("/proc/net/route").read_text(), device)
    if router is None:
        return "router"  # connected, but the router gave no address
    with ThreadPoolExecutor(len(ROUTER_PORTS)) as pool:
        got = pool.map(lambda p: answers(device, (router, p), refused_counts=True), ROUTER_PORTS)
        if any(ms is not None for ms in got):
            return "provider"
    if neighbour_answers(Path("/proc/net/arp").read_text(), router, device):
        return "provider"
    return "router"


# ------------------------------------------------------------------------------------------ the minute's check
@dataclass
class Result:
    up: bool
    cause: Cause | None = None
    ms: float | None = None
    names: bool | None = None
    exit: str | None = None


def reach(
    device: str,
    servers: Sequence[Server],
    *,
    refused_counts: bool = False,
    wait: Callable[[float], None] = time.sleep,
) -> float | None:
    """The middle response time of the servers that answer; None when none does, twice in a row."""
    for attempt in (1, 2):
        with ThreadPoolExecutor(len(servers)) as pool:
            got = [
                ms
                for ms in pool.map(lambda s: answers(device, s, refused_counts=refused_counts), servers)
                if ms is not None
            ]
        if got:
            return round(statistics.median(got), 1)
        if attempt == 1:
            wait(RETRY_AFTER_S)
    return None


def check_internet(device: str, secret: bytes) -> Result:
    ms = reach(device, INTERNET)
    if ms is None:
        return Result(False, cause=find_cause(device))
    with ThreadPoolExecutor(2) as pool:
        names = pool.submit(look_up, device, LOOKUP_NAME)
        seen = pool.submit(public_address, device)
        address = seen.result()
        return Result(
            True, ms=ms, names=bool(names.result()), exit=fingerprint(secret, address) if address else None
        )


def intranet_due(setup: Setup, minute: datetime) -> bool:
    return bool(setup.lan and setup.intranet) and minute.minute % INTRANET_EVERY == 0


def check_minute(setup: Setup, secret: bytes, minute: datetime) -> dict[str, Result]:
    """Every line at once. There is no result for the intranet in a minute it isn't due, or without a server set up."""
    with ThreadPoolExecutor(3) as pool:
        jobs = {k: pool.submit(check_internet, d, secret) for k, d in setup.lines.items()}
        intranet = (
            pool.submit(reach, setup.lan, setup.intranet, refused_counts=True)
            if setup.lan and intranet_due(setup, minute)
            else None
        )
        out = {k: j.result() for k, j in jobs.items()}
        if intranet is not None:
            ms = intranet.result()
            lan = out["lan"]
            # A LAN that is down takes the intranet with it: the same cause. Otherwise only the server is silent.
            out["intranet"] = (
                Result(True, ms=ms) if ms is not None else Result(False, cause=lan.cause or "server")
            )
    return out


# ------------------------------------------------------------------------------------------ the speed test
@dataclass
class Speed:
    down: float | None = None  # Mbps
    up: float | None = None
    failed: str | None = None  # down, connection, service or short


def mbps(size: int, seconds: float) -> float:
    return round(size * 8 / 1_000_000 / max(seconds, 1e-6), 2)


def _waiting(sock: ssl.SSLSocket) -> int:
    """Bytes handed to the kernel that the other side hasn't confirmed yet."""
    left = array.array("i", [0])
    fcntl.ioctl(sock.fileno(), termios.TIOCOUTQ, left)
    return left[0]


def download(sock: ssl.SSLSocket, size: int = DOWN_BYTES, limit: float = SPEED_LIMIT_S) -> float | str:
    """Counted from the first data on, so the wait for the server isn't part of the speed."""
    sock.sendall(request(SPEED_HOST, "GET", f"/__down?bytes={size}"))
    head = b""
    while b"\r\n\r\n" not in head:
        part = sock.recv(4096)
        if not part or len(head) > 65_536:
            return "service"
        head += part
    if _status(head) != 200:
        return "service"
    started = last = time.perf_counter()
    got = 0
    buffer = bytearray(262_144)
    while last - started < limit:
        try:
            n = sock.recv_into(buffer)
        except TimeoutError:
            break
        last = time.perf_counter()
        if not n:
            break
        got += n
    return mbps(got, last - started) if got >= MIN_BYTES else "short"


def upload(sock: ssl.SSLSocket, size: int = UP_BYTES, limit: float = SPEED_LIMIT_S) -> float | str:
    """Counted until the server confirms it all, or until the time is up: then only what it has confirmed."""
    sock.sendall(request(SPEED_HOST, "POST", "/__up", size))
    chunk = bytes(65_536)
    sent = 0
    started = time.perf_counter()
    while sent < size:
        if time.perf_counter() - started >= limit:
            arrived = sent - _waiting(sock)
            return mbps(arrived, time.perf_counter() - started) if arrived >= MIN_BYTES else "short"
        part = chunk[: size - sent]
        try:
            sock.sendall(part)
        except TimeoutError:
            return "short"
        sent += len(part)
    sock.settimeout(max(1.0, limit - (time.perf_counter() - started)))
    try:
        head = sock.recv(4096)
    except TimeoutError:
        arrived = size - _waiting(sock)
        return mbps(arrived, time.perf_counter() - started) if arrived >= MIN_BYTES else "short"
    return mbps(size, time.perf_counter() - started) if _status(head) == 200 else "service"


def test_speed(device: str) -> Speed:
    out = Speed()
    try:
        address = next(iter(look_up(device, SPEED_HOST)), None)
        if address is None:
            return Speed(failed="connection")
        for name, run in (("down", download), ("up", upload)):
            with secure(device, SPEED_HOST, address) as sock:
                got = run(sock)
            if isinstance(got, str):
                out.failed = got
                break
            setattr(out, name, got)
    except OSError:
        out.failed = "connection"
    return out


# ------------------------------------------------------------------------------------------ the results
def _stamp(minute: datetime) -> str:
    return minute.strftime("%Y-%m-%dT%H:%M:%SZ")


def check_lines(minute: datetime, results: Mapping[str, Result]) -> list[dict[str, Any]]:
    out = []
    for line, r in results.items():
        row = {"t": _stamp(minute), "line": line, "up": r.up, "cause": r.cause, "ms": r.ms}
        out.append({k: v for k, v in {**row, "names": r.names, "exit": r.exit}.items() if v is not None})
    return out


def speed_line(minute: datetime, line: str, s: Speed) -> dict[str, Any]:
    row = {"t": _stamp(minute), "speed": line, "down": s.down, "up": s.up, "failed": s.failed}
    return {k: v for k, v in row.items() if v is not None}


def write(folder: Path, minute: datetime, rows: Sequence[Mapping[str, Any]]) -> None:
    """Adds the rows to their day's file, in one piece, so the reader never sees half of them without a line end."""
    text = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)
    with (folder / f"net-{minute.date().isoformat()}.jsonl").open("a", encoding="utf-8") as f:
        f.write(text)


def clean_up(folder: Path, today: date) -> int:
    """Removes this program's own files once they are ``KEEP_DAYS`` old: the database has them."""
    gone = 0
    for path in folder.iterdir():
        m = FILE_RE.match(path.name)
        if m and date.fromisoformat(m.group(1)) < today - timedelta(days=KEEP_DAYS):
            path.unlink(missing_ok=True)
            gone += 1
    return gone


# ------------------------------------------------------------------------------------------ the program
@dataclass
class Checker:
    setup: Setup
    secret: bytes
    state: dict[str, tuple[bool, Cause | None]] = field(default_factory=dict)

    def note_changes(self, results: Mapping[str, Result]) -> None:
        """One log line when a line goes down, comes back or fails for another reason, and none in between."""
        for line, r in results.items():
            now = (r.up, r.cause)
            if self.state.get(line) != now:
                logger.log(
                    logging.INFO if r.up else logging.WARNING,
                    "line is up" if r.up else "line is down",
                    extra={"line": line, "cause": r.cause},
                )
            self.state[line] = now

    def minute(self, minute: datetime) -> None:
        results = check_minute(self.setup, self.secret, minute)
        write(self.setup.folder, minute, check_lines(minute, results))
        self.note_changes(results)
        if minute.hour == 0 and minute.minute == 0:
            clean_up(self.setup.folder, minute.date())

    def speed_due(self, minute: datetime) -> str | None:
        """The line whose speed is measured in this minute."""
        if self.setup.speed:
            for line, minutes in SPEED_MINUTES.items():
                if line in self.setup.lines and minute.minute in minutes:
                    return line
        return None

    def speed(self, minute: datetime, line: str) -> None:
        """Over a line that is down nothing is tried: the test is kept as failed."""
        up = self.state.get(line, (False, None))[0]
        result = test_speed(self.setup.lines[line]) if up else Speed(failed="down")
        write(self.setup.folder, minute, [speed_line(minute, line, result)])


def _sleep_until(moment: datetime) -> None:
    left = (moment - datetime.now(UTC)).total_seconds()
    if left > 0:
        time.sleep(left)


def next_minute(now: datetime, last: datetime | None) -> datetime:
    """The minute to check next. When a speed test ran late, the minute it ran into is still checked, a little late."""
    this = now.replace(second=0, microsecond=0)
    if last is None:
        return this + timedelta(minutes=1)
    return max(this, last + timedelta(minutes=1))


def run(setup: Setup) -> None:
    keep_away_from(setup.off_limits, setup.allowed)
    checker = Checker(setup, load_secret(setup.folder)) if setup.lines else None
    if checker is None:
        logger.warning("nothing to check: neither SIMOLA_NET_LAN nor SIMOLA_NET_WLAN is set")
    else:
        logger.info(
            "checking the lines",
            extra={"lines": list(setup.lines), "intranet_servers": len(setup.intranet), "speed": setup.speed},
        )
    minute: datetime | None = None
    while True:
        minute = next_minute(datetime.now(UTC), minute)
        _sleep_until(minute + timedelta(seconds=CHECK_AT_S))
        try:
            if checker is not None:
                checker.minute(minute)
                line = checker.speed_due(minute)
                if line is not None:
                    _sleep_until(minute + timedelta(seconds=SPEED_AT_S))
                    checker.speed(minute, line)
            ALIVE_FILE.touch()  # the container's health check reads its age (DOC-05)
        except Exception:
            logger.exception("check failed")


def needed_only(env: Mapping[str, str]) -> dict[str, str]:
    """The variables this program uses: its settings and what Python needs to start. No password is among them."""
    keep = ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "SIMOLA_LOG_LEVEL", "SIMOLA_FORBIDDEN_NETS")
    return {k: v for k, v in env.items() if k in keep or k.startswith(("SIMOLA_NET", "PYTHON"))}


def main(args: Sequence[str]) -> int:
    if "--clean" not in args:
        command = [sys.executable, "-m", "simola.netcheck", "--clean"]
        os.execve(sys.executable, command, needed_only(os.environ))  # noqa: S606 - replaces this process
    setup_logging(os.environ.get("SIMOLA_LOG_LEVEL", "INFO"))
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # as process 1 nothing stops it otherwise
    try:
        setup = read_setup(os.environ)
    except ValueError as exc:
        logger.error("the settings can't be used: %s", exc)
        return 2
    run(setup)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
