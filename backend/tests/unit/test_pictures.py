"""Pictures of the systems' own web pages (PRD v2.29, FR-PIC): what may be read, the page's own time, when a picture is
due, and the talk with the drawing service, here a stand-in without a browser."""

from __future__ import annotations

import asyncio
import json
import re
import threading
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from simola.core.config import Settings
from simola.pictures import draw as service
from simola.pictures import pages, taker, wire
from simola.pictures.pages import LIVE, TEXT, TV, Seen
from simola.pictures.view import state
from simola.registry import Cdp

JPEG = b"\xff\xd8\xff" + b"picture" * 10
FIVE = timedelta(minutes=5)


def at(hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2027, 1, 5, hour, minute, second, tzinfo=UTC)


# ------------------------------------------------------------------------------------------ what may be read
@pytest.mark.parametrize(
    ("page", "path"),
    [
        (LIVE, "/awiAwosNet.php"),
        (TEXT, "/text.php"),
        (TV, "/display/tv1"),
        (TV, "/_nuxt/7f8c5ab.js"),
        (TV, "/_nuxt/fonts/roboto.12ab.woff2"),
    ],
)
def test_a_pages_own_files_may_be_read(page: pages.Page, path: str) -> None:
    assert page.may_read(path)


@pytest.mark.parametrize(
    ("page", "path"),
    [
        (LIVE, "/awilogs.php?html=true&type=alarm&filename="),
        (LIVE, "/awiAwosNet.php?x=1"),
        (TEXT, "/"),
        (TV, "/api/login"),
        (TV, "/api/system-setting/meta"),
        (TV, "/system-settings"),
        (TV, "/display/main"),
        (TV, "/_nuxt/../system-settings/x.js"),
        (TV, "/_nuxt/x.js?next=/api/login"),
    ],
)
def test_nothing_else_may_be_read(page: pages.Page, path: str) -> None:
    assert not page.may_read(path)


def test_only_aws_digis_public_values_may_be_listened_to() -> None:
    assert TV.may_listen("/ws/public")
    assert not TV.may_listen("/ws/realtime")
    assert not LIVE.may_listen("/ws/public")


@pytest.mark.parametrize(
    ("page", "text", "ready"),
    [
        (LIVE, "WIDN\n29/12/2026 - 06:02 Z\nTwo Minute Average Wind", True),
        (LIVE, "Two Minute Average Wind (Magnetic)\nWind Gust (Knots)", False),
        (TEXT, "Update Time (UTC):\t29/12/2026 06:01:00", True),
        (TV, "Air Temperature - Avg 1 Min\n°C\n28.4\nDew Point\n°C\n--\nQNH\nmb\n--", True),
        # seen on the first try with the real page: the picture came before the values
        (
            TV,
            "13:03:22 UTC\nAir Temperature - Avg 1 Min\n°C\n--\nRelative Humidity\n%\n--\nQNH\nmb\n--",
            False,
        ),
    ],
)
def test_a_picture_waits_for_the_pages_values(page: pages.Page, text: str, ready: bool) -> None:
    assert bool(re.search(page.ready, text)) is ready


# ------------------------------------------------------------------------------------------ the page's own time
def test_the_live_page_shows_the_time_of_its_values() -> None:
    body = (
        b'<awosnet><date value="29/12/2026" time="1"></date><time value="04:59:00" units=""></time></awosnet>'
    )
    assert pages.live_clock(Seen({"/awiAwosNet.php": body})) == datetime(2026, 12, 29, 4, 59, tzinfo=UTC)
    assert pages.live_clock(Seen()) is None
    assert (
        pages.live_clock(Seen({"/awiAwosNet.php": b'<date value=""></date><time value=""></time>'})) is None
    )


def test_the_text_page_shows_its_update_time() -> None:
    body = b"<tr><td>Update Time (UTC):</td><td>29/12/2026 05:21:45</td></tr>"
    assert pages.text_clock(Seen({"/text.php": body})) == datetime(2026, 12, 29, 5, 21, 45, tzinfo=UTC)
    assert pages.text_clock(Seen({"/text.php": b"<td>Update Time (UTC):</td><td></td>"})) is None


def _values(until: datetime) -> str:
    return json.dumps(
        [
            {
                "from": "logger",
                "parameter": "qnh_avg_60",
                "value": 1013.6,
                "valid_until": until.timestamp() * 1000,
            }
        ]
    )


def _clock(t: datetime) -> str:
    return json.dumps([{"from": "time", "value": t.strftime("%Y-%m-%dT%H:%M:%SZ")}])


def test_aws_digis_time_is_its_servers_clock_while_values_come_in() -> None:
    seen = Seen(
        messages=[_values(at(5, 47)), _clock(at(5, 46, 35)), "not json", "[1]", _clock(at(5, 46, 36))]
    )
    assert pages.tv_clock(seen) == at(5, 46, 36)


def test_a_stopped_logger_is_told_from_its_servers_running_clock() -> None:
    seen = Seen(messages=[_values(at(3, 0)), _clock(at(5, 46, 35))])
    assert pages.tv_clock(seen) == at(3, 0)
    assert not pages.fresh(at(3, 0), at(5, 46, 36))
    assert pages.tv_clock(Seen(messages=[_clock(at(5, 46))])) is None  # no value at all


# ------------------------------------------------------------------------------------------ when
@pytest.mark.parametrize(
    ("now", "tried", "saved", "expected"),
    [
        (at(5, 40, 3), None, False, True),  # never tried
        (at(5, 40, 3), at(5, 35, 4), True, True),  # the next five minutes have begun
        (at(5, 39, 59), at(5, 35, 4), True, False),
        (at(5, 39, 59), at(5, 35, 4), False, False),  # no picture for the day, but it is too late for one
        (at(0, 0, 2), at(5, 0) - timedelta(hours=5, minutes=4), False, True),  # midnight
        (at(0, 0, 40), at(0, 0, 2), False, False),
        (at(0, 1, 3), at(0, 0, 2), False, True),  # the page still showed 23:59: again after a minute
        (at(0, 1, 3), at(0, 0, 2), True, False),
        (at(0, 59, 59), at(0, 58, 0), False, True),
        (at(1, 0, 30), at(1, 0, 1), False, False),
    ],
)
def test_when_a_picture_is_due(now: datetime, tried: datetime | None, saved: bool, expected: bool) -> None:
    assert taker.due(now, tried, saved, FIVE) is expected


def test_the_days_picture_shows_the_new_day_and_is_taken_before_one() -> None:
    cdp = Cdp(1, "CDP1", 1)
    before = at(0) - timedelta(minutes=1)
    assert not taker.day_picture(taker.Shot(JPEG, at(0, 0, 8), before, cdp))
    assert taker.day_picture(taker.Shot(JPEG, at(0, 1, 8), at(0, 0), cdp))
    assert taker.day_picture(taker.Shot(JPEG, at(0, 55), at(0, 54), cdp))
    assert not taker.day_picture(taker.Shot(JPEG, at(1, 0, 4), at(1, 0), cdp))


def test_staging_takes_a_picture_once_an_hour() -> None:
    def every(**more: Any) -> int:
        return Settings(database_url="postgresql+asyncpg://x", **more).pictures_every_s

    assert every(environment="production") == 300
    assert every(environment="staging") == 3600
    assert every(environment="staging", pictures_interval_s=600) == 600


def test_the_state_told_to_the_page() -> None:
    def row(s: str, taken: datetime | None) -> Any:
        return SimpleNamespace(state=s, taken_at=taken)

    assert state(row("ok", at(5, 40)), at(5, 44), FIVE) == "ok"
    assert state(row("ok", at(5, 40)), at(5, 53), FIVE) == "late"
    assert state(row("old", at(5, 40)), at(5, 41), FIVE) == "old"
    assert state(row("no_answer", None), at(5, 41), FIVE) == "no_answer"


# ------------------------------------------------------------------------------------------ where
def _system(type_code: str, source: str = "share") -> Any:
    cdps = (Cdp(2, "CDP2", 2), Cdp(1, "CDP1", 1))
    return SimpleNamespace(id=1, code="S", type_code=type_code, cdps=cdps, fetched=source == "fetch")


def test_the_cdp_in_use_is_asked_first() -> None:
    settings = Settings(
        database_url="postgresql+asyncpg://x",
        cdp_addresses={"CDP1": "one.test", "CDP2": "two.test"},
        fetch_urls={"S:CDP1": "http://far.test/"},
        fetch_proxy="http://proxy.test:1055",
        digi_url="http://digi.test:8000",
    )
    share = [(c.code, s.base) for c, s in taker.sources(_system("AWOS_CAT3"), settings)]
    assert share == [("CDP1", "http://one.test"), ("CDP2", "http://two.test")]
    fetched = [(c.code, s.base) for c, s in taker.sources(_system("AWOS_CAT1", "fetch"), settings)]
    assert fetched == [("CDP1", "http://far.test")]
    nothing = Settings(database_url="postgresql+asyncpg://x")
    assert list(taker.sources(_system("AWS"), nothing)) == []


# ------------------------------------------------------------------------------------------ one picture
FILES = {
    "/text.php": b"<td>Update Time (UTC):</td><td>05/01/2027 05:21:45</td>",
    "/": b"<html>live</html>",
    "/awiAwosNet.php": b"values",
}


@pytest.fixture
def web() -> Iterator[tuple[str, list[str]]]:
    """A stand-in for a system's web server; it keeps what it was asked."""
    asked: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked.append(self.path)
            if self.path == "/logo.gif":  # sends the reader elsewhere
                self.send_response(302)
                self.send_header("Location", "/secret")
                self.end_headers()
                return
            body = FILES.get(self.path)
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body or b"")

        def log_message(self, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", asked
    server.shutdown()
    server.server_close()


Script = Callable[[asyncio.StreamReader, asyncio.StreamWriter], Awaitable[None]]


@asynccontextmanager
async def drawer(tmp_path: Path, script: Script) -> AsyncIterator[Path]:
    """The drawing service's side of the talk, without a browser."""

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await wire.receive(reader)
        await script(reader, writer)
        writer.close()

    path = tmp_path / "draw.sock"
    async with await asyncio.start_unix_server(handle, path=str(path)):
        yield path


async def _ask(reader: Any, writer: Any, number: int, path: str) -> tuple[dict[str, Any], bytes]:
    await wire.send(writer, {"want": number, "path": path})
    got = await wire.receive(reader)
    assert got is not None and got[0]["answer"] == number
    return got


async def test_a_picture_from_the_pages_files_only(tmp_path: Path, web: tuple[str, list[str]]) -> None:
    base, asked = web
    answers: dict[str, tuple[dict[str, Any], bytes]] = {}

    async def script(reader: Any, writer: Any) -> None:
        for n, path in enumerate(("/", "/awiAwosNet.php", "/logo.gif", "/api/login", "/awiAwosNet.css")):
            answers[path] = await _ask(reader, writer, n, path)
        await wire.send(writer, {"picture": True}, JPEG)

    async with drawer(tmp_path, script) as path:
        image, seen = await taker.draw(path, LIVE, taker.Source(base))
    assert image == JPEG
    assert seen.files["/awiAwosNet.php"] == b"values"
    assert answers["/"][1] == FILES["/"]
    assert answers["/api/login"][0]["refused"] is True
    assert answers["/logo.gif"][0]["status"] == 302  # not followed
    assert answers["/awiAwosNet.css"][0]["status"] == 404
    assert asked.count("/") == 1  # the start page is read once
    assert "/api/login" not in asked and "/secret" not in asked


async def test_a_system_that_doesnt_answer_starts_no_drawing(
    tmp_path: Path, web: tuple[str, list[str]]
) -> None:
    with pytest.raises(taker.PageError):
        await taker.draw(tmp_path / "none.sock", TEXT, taker.Source("http://127.0.0.1:9"))
    with pytest.raises(taker.PageError, match="HTTP 404"):
        await taker.draw(tmp_path / "none.sock", TV, taker.Source(web[0]))
    with pytest.raises(taker.DrawError):  # it answers, but SIMOLA's own service isn't there
        await taker.draw(tmp_path / "none.sock", TEXT, taker.Source(web[0]))


@pytest.mark.parametrize(
    ("last", "error"),
    [
        ({"failed": "timeout"}, taker.PageError),  # the values never came
        ({"failed": "browser"}, taker.DrawError),
        ({"picture": True}, taker.DrawError),  # not a JPEG
        (None, taker.DrawError),  # it stopped in the middle
    ],
)
async def test_whose_fault_a_missing_picture_is(
    tmp_path: Path, web: tuple[str, list[str]], last: dict[str, Any] | None, error: type[Exception]
) -> None:
    async def script(reader: Any, writer: Any) -> None:
        if last is not None:
            await wire.send(writer, last, b"<html>")

    async with drawer(tmp_path, script) as path:
        with pytest.raises(error):
            await taker.draw(path, TEXT, taker.Source(web[0]))


async def test_live_values_are_passed_on_and_kept(tmp_path: Path) -> None:
    heard: list[bytes] = []

    class Values(taker.Source):
        async def get(self, path: str) -> tuple[int, str, bytes]:
            return 200, "text/html", b"<html>"

        async def listen(self, path: str, hear: Callable[[str], Any]) -> None:
            assert path == "/ws/public"
            for m in ("one", "two"):
                await hear(m)
            await asyncio.sleep(60)  # stays open until the picture is there

    async def script(reader: Any, writer: Any) -> None:
        await wire.send(writer, {"listen": 1, "path": "/ws/realtime"})  # needs a sign-in: never opened
        await wire.send(writer, {"listen": 2, "path": "/ws/public"})
        for _ in range(2):
            got = await wire.receive(reader)
            assert got is not None and got[0]["say"] == 2
            heard.append(got[1])
        await wire.send(writer, {"picture": True}, JPEG)

    async with drawer(tmp_path, script) as path:
        _, seen = await asyncio.wait_for(taker.draw(path, TV, Values("http://digi.test")), 5)
    assert heard == [b"one", b"two"]
    assert seen.messages == ["one", "two"]


# ------------------------------------------------------------------------------------------ the messages
async def test_messages_that_arent_messages_are_refused() -> None:
    async def read(data: bytes) -> Any:
        reader = asyncio.StreamReader(limit=wire.MAX_HEAD * 2)
        reader.feed_data(data)
        reader.feed_eof()
        return await wire.receive(reader)

    assert await read(b"") is None
    assert await read(b'{"a": 1, "size": 3}\nabc') == ({"a": 1, "size": 3}, b"abc")
    assert await read(b'{"a": 1, "size": 9}\nabc') is None  # cut off
    for bad in (
        b"hello\n",
        b"[]\n",
        b'{"a": 1}\n',
        b'{"size": -1}\n',
        b'{"size": 99999999999}\n',
        b"x" * 40000,
    ):
        with pytest.raises(wire.WireError):
            await read(bad)


# ------------------------------------------------------------------------------------------ the drawing service
def test_the_drawing_service_keeps_no_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    env = {
        "PATH": "/bin",
        "SIMOLA_PICTURES_SOCKET": "/s",
        "SIMOLA_DIGI_PASSWORD": "x",
        "POSTGRES_PASSWORD": "y",
    }
    assert service.needed_only(env) == {"PATH": "/bin", "SIMOLA_PICTURES_SOCKET": "/s"}
    seen: list[Any] = []

    def execve(path: str, args: list[str], env: dict[str, str]) -> None:
        seen.append((args, env))
        raise SystemExit

    monkeypatch.setattr(service.os, "execve", execve)
    monkeypatch.setenv("SIMOLA_APP_DB_PASSWORD", "z")
    with pytest.raises(SystemExit):
        service.main([])
    assert seen[0][0][1:] == ["-m", "simola.pictures.draw", "--clean"]
    assert not any("PASSWORD" in k for k in seen[0][1])


async def test_the_service_draws_one_at_a_time_and_tells_failures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    busy = 0

    async def picture(order: service.Order, line: service.Line) -> bytes:
        nonlocal busy
        busy += 1
        assert busy == 1
        try:
            answer = await line.ask(order.start)
            if answer.refused:
                raise RuntimeError("no page")
            if answer.body == b"slow":
                await asyncio.sleep(60)
            return JPEG + answer.body
        finally:
            busy -= 1

    monkeypatch.setattr(service, "picture", picture)
    path = tmp_path / "draw.sock"

    async def order(
        reply: dict[str, Any], body: bytes = b"", timeout_s: float = 5
    ) -> tuple[dict[str, Any], bytes]:
        reader, writer = await asyncio.open_unix_connection(str(path))
        await wire.send(
            writer, {"start": "/x", "width": 10, "height": 10, "ready": "a", "timeout_s": timeout_s}
        )
        want = await wire.receive(reader)
        assert want is not None and want[0]["path"] == "/x"
        await asyncio.sleep(0.05)
        await wire.send(writer, {"answer": want[0]["want"], **reply}, body)
        last = await wire.receive(reader)
        writer.close()
        assert last is not None
        return last

    async with await asyncio.start_unix_server(service.Service().handle, path=str(path)):
        ok = {"status": 200, "type": "text/html"}
        both = await asyncio.gather(order(ok, b"1"), order(ok, b"2"))
        assert sorted(b for _, b in both) == [JPEG + b"1", JPEG + b"2"]
        assert (await order({"refused": True}))[0]["failed"] == "browser"
        assert (await order(ok, b"slow", timeout_s=0.3))[0]["failed"] == "timeout"
        reader, writer = await asyncio.open_unix_connection(str(path))
        await wire.send(writer, {"start": "/x"})
        bad = await wire.receive(reader)
        assert bad is not None and bad[0]["failed"] == "order"
        writer.close()


def test_the_day_of_a_picture_is_the_utc_day() -> None:
    shot = taker.Shot(JPEG, at(0, 1), at(0, 0), Cdp(1, "CDP1", 1))
    assert shot.taken_at.date() == date(2027, 1, 5)
