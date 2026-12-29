"""The drawing service: opens a page in a browser and sends back its picture (FR-PIC-001, D:PIC).

It runs in a container without any network. Everything the page asks for goes over a socket file to the worker, whose
filter decides (``pages``, ``taker``), so neither the browser nor a script in a page can reach anything by itself. One
picture at a time; the browser is started for it and stopped afterwards.

Run with: python -m simola.pictures.draw            the service
          python -m simola.pictures.draw --selftest one picture of a built-in page, for the image's own check
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import signal
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from simola.core.logging import setup_logging
from simola.pictures import wire

if TYPE_CHECKING:
    from playwright.async_api import Route, WebSocketRoute

logger = logging.getLogger("simola.pictures.draw")

ORIGIN = "http://page.invalid"  # no such host exists: a request that slips past the filter goes nowhere
ALIVE_FILE = Path(os.environ.get("SIMOLA_PICTURES_ALIVE_FILE", "/tmp/simola-pictures.alive"))  # noqa: S108
KEEP = ("PATH", "HOME", "LANG", "TZ", "PYTHONUNBUFFERED", "PYTHONDONTWRITEBYTECODE", "XDG_CACHE_HOME")
OURS = (
    "SIMOLA_LOG_LEVEL",
    "SIMOLA_PICTURES_SOCKET",
    "SIMOLA_PICTURES_ALIVE_FILE",
    "PLAYWRIGHT_BROWSERS_PATH",
)
MAX_ASKED = 300  # files one page may ask for
SETTLE_MS = 1200  # after the values are in: fonts, what the page draws itself, and AWS Digi's next clock tick
QUALITY = 85
BROWSER_ARGS = (
    # The container has no network, no capabilities, a read-only disk and no secret, and allows no new privileges; the
    # browser's own sandbox needs privileges that such a container doesn't give.
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
)


@dataclass(frozen=True)
class Order:
    start: str
    width: int
    height: int
    ready: str
    timeout_s: float

    @classmethod
    def read(cls, head: Mapping[str, Any]) -> Order:
        return cls(
            start=str(head["start"]),
            width=int(head["width"]),
            height=int(head["height"]),
            ready=str(head["ready"]),
            timeout_s=float(head["timeout_s"]),
        )


@dataclass(frozen=True)
class Answer:
    refused: bool
    status: int = 0
    type: str = ""
    body: bytes = b""


class Line:
    """The page's questions to the worker and the answers, over one connection."""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._reader = reader
        self._writer = writer
        self._waiting: dict[int, asyncio.Future[Answer]] = {}
        self._sockets: dict[int, WebSocketRoute] = {}
        self._asked = 0

    async def ask(self, path: str) -> Answer:
        self._asked += 1
        if self._asked > MAX_ASKED:
            return Answer(refused=True)
        number = self._asked
        self._waiting[number] = asyncio.get_running_loop().create_future()
        await wire.send(self._writer, {"want": number, "path": path})
        return await self._waiting[number]

    async def listen(self, path: str, socket: WebSocketRoute) -> None:
        self._asked += 1
        self._sockets[self._asked] = socket
        await wire.send(self._writer, {"listen": self._asked, "path": path})

    async def pump(self) -> None:
        """Hands the worker's messages to whoever waits for them, until it closes."""
        while (message := await wire.receive(self._reader)) is not None:
            head, body = message
            if "answer" in head:
                waiting = self._waiting.pop(int(head["answer"]), None)
                if waiting is not None and not waiting.done():
                    refused = bool(head.get("refused"))
                    waiting.set_result(
                        Answer(refused, int(head.get("status", 0)), str(head.get("type", "")), body)
                    )
            elif "say" in head and (socket := self._sockets.get(int(head["say"]))) is not None:
                socket.send(body.decode("utf-8", "replace"))


async def picture(order: Order, line: Line) -> bytes:
    from playwright.async_api import async_playwright

    listening: set[asyncio.Task[None]] = set()

    async def on_request(route: Route) -> None:
        parts = urlsplit(route.request.url)
        if route.request.method != "GET" or f"{parts.scheme}://{parts.netloc}" != ORIGIN:
            await route.abort()
            return
        answer = await line.ask(parts.path + (f"?{parts.query}" if parts.query else ""))
        if answer.refused:
            await route.abort()
        else:
            await route.fulfill(
                status=answer.status,
                content_type=answer.type or "application/octet-stream",
                body=answer.body,
            )

    def on_socket(socket: WebSocketRoute) -> None:
        socket.on_message(lambda _: None)  # whatever the page wants to send stays here
        task = asyncio.create_task(line.listen(urlsplit(socket.url).path, socket))
        listening.add(task)
        task.add_done_callback(listening.discard)

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=list(BROWSER_ARGS))
        try:
            context = await browser.new_context(
                viewport={"width": order.width, "height": order.height},
                timezone_id="Asia/Jakarta",  # AWS Digi's display shows the viewer's own clock beside UTC
                locale="id-ID",
                service_workers="block",
                accept_downloads=False,
            )
            await context.route("**/*", on_request)
            await context.route_web_socket("**/*", on_socket)
            page = await context.new_page()
            await page.goto(ORIGIN + order.start, wait_until="load")
            await page.wait_for_function(
                "re => new RegExp(re).test(document.body.innerText)", arg=order.ready
            )
            await page.evaluate("() => document.fonts.ready.then(() => true)")
            await page.wait_for_timeout(SETTLE_MS)
            image: bytes = await page.screenshot(type="jpeg", quality=QUALITY)
            return image
        finally:
            await browser.close()


class Service:
    def __init__(self) -> None:
        self._turn = asyncio.Lock()

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            async with self._turn:
                await self._one(reader, writer)
        except (ConnectionError, wire.WireError) as exc:
            logger.warning("the worker's connection broke off", extra={"error": type(exc).__name__})
        finally:
            writer.close()
            with contextlib.suppress(ConnectionError):
                await writer.wait_closed()

    async def _one(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        first = await wire.receive(reader)
        if first is None:
            return
        try:
            order = Order.read(first[0])
        except (KeyError, TypeError, ValueError):
            await wire.send(writer, {"failed": "order"})
            return
        line = Line(reader, writer)
        pump = asyncio.create_task(line.pump())
        drawing = asyncio.create_task(picture(order, line))
        try:
            # the worker gave up waiting: stop too
            await asyncio.wait({pump, drawing}, timeout=order.timeout_s, return_when=asyncio.FIRST_COMPLETED)
            if not drawing.done():
                if not pump.done():
                    await wire.send(writer, {"failed": "timeout"})
                return
            try:
                image = drawing.result()
            except Exception as exc:
                logger.warning(
                    "no picture", extra={"error": type(exc).__name__, "detail": str(exc).splitlines()[:1]}
                )
                await wire.send(writer, {"failed": "browser"})
                return
            await wire.send(writer, {"picture": True}, image)
        finally:
            for task in (drawing, pump):
                task.cancel()
            await asyncio.gather(drawing, pump, return_exceptions=True)


async def serve(path: Path) -> None:
    await asyncio.to_thread(path.unlink, missing_ok=True)  # left by the container before this one
    server = await asyncio.start_unix_server(Service().handle, path=str(path), limit=wire.MAX_HEAD * 2)
    logger.info("ready to draw")
    async with server:
        while True:
            await asyncio.to_thread(ALIVE_FILE.touch)
            await asyncio.sleep(20)


async def selftest() -> bytes:
    """A picture of a built-in page through the whole path but the worker's: an image that can't draw fails here."""
    page = b"<!doctype html><title>t</title><body style='font:40px sans-serif'><script>fetch('/value').then(r=>r.text()).then(t=>document.body.textContent=t)</script>"
    here = Path(os.environ.get("TMPDIR", "/tmp")) / "selftest.sock"  # noqa: S108
    here.unlink(missing_ok=True)
    async with await asyncio.start_unix_server(Service().handle, path=str(here), limit=wire.MAX_HEAD * 2):
        reader, writer = await asyncio.open_unix_connection(str(here))
        await wire.send(
            writer, {"start": "/", "width": 400, "height": 200, "ready": "value 42", "timeout_s": 40}
        )
        while (message := await wire.receive(reader)) is not None:
            head, body = message
            if "want" in head:
                body = {"/": page, "/value": b"value 42"}.get(head["path"], b"")
                kind = "text/html" if head["path"] == "/" else "text/plain"
                await wire.send(writer, {"answer": head["want"], "status": 200, "type": kind}, body)
            elif "picture" in head:
                writer.close()
                return body
            else:
                break
        raise RuntimeError(f"no picture: {message and message[0]}")


def needed_only(env: Mapping[str, str]) -> dict[str, str]:
    """Coolify passes every variable of the application to every container. A program that runs a page's scripts keeps
    none of the secrets."""
    return {k: v for k, v in env.items() if k in KEEP or k in OURS}


def tidy_up_after_children() -> None:
    """Splits this process in two: the child goes on as the service, and the parent, process 1 of the container, clears
    away the finished helper processes a browser leaves behind; without that they add up with every picture. Docker's
    own helper for this (``init``) would keep all of the application's variables in its memory."""
    child = os.fork()
    if child == 0:
        return
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda s, _: os.kill(child, s))
    while True:
        pid, status = os.wait()
        if pid == child:
            os._exit(max(os.waitstatus_to_exitcode(status), 0))


def main(args: Sequence[str]) -> int:
    if "--clean" not in args:
        command = [sys.executable, "-m", "simola.pictures.draw", "--clean", *args]
        os.execve(sys.executable, command, needed_only(os.environ))  # noqa: S606 - replaces this process
    setup_logging(os.environ.get("SIMOLA_LOG_LEVEL", "INFO"))
    if "--selftest" in args:
        image = asyncio.run(selftest())
        print(f"drew a picture of {len(image)} bytes")
        return 0 if image.startswith(b"\xff\xd8\xff") else 1
    tidy_up_after_children()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    asyncio.run(serve(Path(os.environ.get("SIMOLA_PICTURES_SOCKET", "/data/pictures/draw.sock"))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
