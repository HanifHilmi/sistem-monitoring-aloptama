"""The worker's part of the pictures (FR-PIC-001, FR-PIC-002, D:PIC): the filter between a page and its system, when a
picture is due, and what is kept.

SIMOLA only reads here: files with GET, and AWS Digi's public live values, over the connections the worker already has.
It signs in nowhere, follows no redirect and asks for nothing that ``pages`` doesn't list.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from simola.core.config import Settings
from simola.core.timeutil import day_start
from simola.pictures import wire
from simola.pictures.pages import PAGES, Page, Seen, fresh
from simola.registry import Cdp, System

logger = logging.getLogger("simola.pictures")

READ_TIMEOUT_S = 12.0  # one file of a page
DRAW_TIMEOUT_S = 30.0  # the whole picture; it usually takes two seconds
MAX_FILE = 5 * 1024 * 1024
MAX_IMAGE = 3 * 1024 * 1024
AT_ONCE = 4  # files of one page read at the same time
SAVE_UNTIL = timedelta(hours=1)  # the day's picture is looked for from 00:00 to 01:00 UTC (S3)
SAVE_AGAIN = timedelta(minutes=1)  # until the page shows the new day

State = Literal["ok", "old", "no_answer"]


class PageError(Exception):
    """The system's page didn't answer, or not with its page."""


class DrawError(Exception):
    """SIMOLA's own drawing service failed: this says nothing about the system."""


@dataclass(frozen=True)
class Shot:
    image: bytes
    taken_at: datetime
    shown_at: datetime
    cdp: Cdp


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


class Source:
    """One system's web server: its address and how it is reached. Reading only."""

    def __init__(self, base: str, proxy: str | None = None) -> None:
        self.base = base.rstrip("/")
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy} if proxy else {}), _NoRedirect()
        )

    def _get(self, path: str) -> tuple[int, str, bytes]:
        req = urllib.request.Request(self.base + path, headers={"User-Agent": "SIMOLA"})  # noqa: S310 - http only
        try:
            with self._opener.open(req, timeout=READ_TIMEOUT_S) as resp:
                body = resp.read(MAX_FILE + 1)
                status, kind = int(resp.status), str(resp.headers.get("Content-Type", ""))
        except urllib.error.HTTPError as exc:
            exc.close()
            return exc.code, "text/plain", b""
        if len(body) > MAX_FILE:
            raise PageError("file too large")
        return status, kind, body

    async def get(self, path: str) -> tuple[int, str, bytes]:
        try:
            return await asyncio.wait_for(asyncio.to_thread(self._get, path), READ_TIMEOUT_S + 3)
        except (OSError, TimeoutError, ValueError) as exc:
            raise PageError(type(exc).__name__) from exc

    async def listen(self, path: str, hear: Callable[[str], Any]) -> None:
        """Passes on what the server sends, until cancelled. Nothing is sent to it."""
        url = "ws" + self.base.removeprefix("http") + path
        try:
            async with connect(url, proxy=None, open_timeout=READ_TIMEOUT_S, max_size=1024 * 1024) as socket:
                async for message in socket:
                    if isinstance(message, str):
                        await hear(message)
        except (OSError, TimeoutError, WebSocketException) as exc:
            logger.warning("live values stopped", extra={"error": type(exc).__name__})


async def draw(drawer: Path, page: Page, source: Source) -> tuple[bytes, Seen]:
    """One picture. The start page is read first, so a system that doesn't answer never starts a browser."""
    seen = Seen()
    status, kind, body = await source.get(page.start)
    if status != 200:
        raise PageError(f"HTTP {status}")
    seen.files[page.start] = body
    start = (status, kind, body)
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_unix_connection(str(drawer), limit=wire.MAX_HEAD * 2), 5
        )
    except (OSError, TimeoutError) as exc:
        raise DrawError(type(exc).__name__) from exc
    few = asyncio.Semaphore(AT_ONCE)
    tasks: set[asyncio.Task[None]] = set()
    trouble: list[PageError] = []

    async def answer(number: int, path: str) -> None:
        if not page.may_read(path):
            logger.info("a page asked for something it may not read", extra={"path": path[:120]})
            await wire.send(writer, {"answer": number, "refused": True})
            return
        try:
            if path == page.start:
                got = start
            else:
                async with few:
                    got = await source.get(path)
        except PageError as exc:
            trouble.append(exc)
            await wire.send(writer, {"answer": number, "refused": True})
            return
        seen.files[path] = got[2]
        await wire.send(writer, {"answer": number, "status": got[0], "type": got[1]}, got[2])

    async def relay(number: int, path: str) -> None:
        async def hear(message: str) -> None:
            seen.messages.append(message)
            await wire.send(writer, {"say": number}, message.encode())

        if page.may_listen(path):
            await source.listen(path, hear)

    def start_task(coro: Any) -> None:
        task: asyncio.Task[None] = asyncio.create_task(coro)
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    try:
        await wire.send(
            writer,
            {
                "start": page.start,
                "width": page.width,
                "height": page.height,
                "ready": page.ready,
                "timeout_s": DRAW_TIMEOUT_S,
            },
        )
        async with asyncio.timeout(DRAW_TIMEOUT_S * 2):  # it may have to wait for its turn
            while (message := await wire.receive(reader)) is not None:
                head, body = message
                if "want" in head:
                    start_task(answer(int(head["want"]), str(head["path"])))
                elif "listen" in head:
                    start_task(relay(int(head["listen"]), str(head["path"])))
                elif "picture" in head:
                    if not body.startswith(b"\xff\xd8\xff") or len(body) > MAX_IMAGE:
                        raise DrawError("not a picture")
                    return body, seen
                elif "failed" in head:
                    # the values never came: a file that didn't arrive is the page's fault, and so is waiting in vain
                    if trouble or head["failed"] == "timeout":
                        raise PageError(str(trouble[0]) if trouble else "no values")
                    raise DrawError(str(head["failed"])[:40])
        raise DrawError("closed")
    except (ConnectionError, TimeoutError, wire.WireError, KeyError, ValueError) as exc:
        raise DrawError(type(exc).__name__) from exc
    finally:
        for task in list(tasks):
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        writer.close()
        with contextlib.suppress(ConnectionError):
            await writer.wait_closed()


def sources(system: System, settings: Settings) -> Iterator[tuple[Cdp, Source]]:
    """The web servers that can show the system, the CDP in use first (S4)."""
    for cdp in sorted(system.cdps, key=lambda c: c.preference):
        if system.type_code == "AWS":
            if settings.digi_url:
                yield cdp, Source(settings.digi_url)
        elif system.fetched:
            if url := settings.fetch_urls.get(f"{system.code}:{cdp.code}"):
                yield cdp, Source(url, settings.fetch_proxy)
        elif address := settings.cdp_addresses.get(cdp.code):
            yield cdp, Source(f"http://{address}")


def due(now: datetime, tried: datetime | None, saved: bool, every: timedelta) -> bool:
    """Whether a system's picture is due: every ``every`` on the clock and, from 00:00 to 01:00 UTC, every minute until
    the day's picture is there."""
    if tried is None:
        return True
    midnight = day_start(now.date())
    slot = midnight + (now - midnight) // every * every
    if tried < slot:
        return True
    return not saved and now < midnight + SAVE_UNTIL and now - tried >= SAVE_AGAIN


def day_picture(shot: Shot) -> bool:
    """Whether a good picture can be the day's (S3): taken before 01:00 UTC, of a page that shows the new day."""
    midnight = day_start(shot.taken_at.date())
    return shot.taken_at < midnight + SAVE_UNTIL and shot.shown_at >= midnight


class PictureTaker:
    def __init__(
        self,
        engine: AsyncEngine,
        settings: Settings,
        systems: Callable[[], Sequence[System]],
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.engine = engine
        self.settings = settings
        self.systems = systems
        self.clock = clock
        self.every = timedelta(seconds=settings.pictures_every_s)
        self._tried: dict[int, datetime] | None = None
        self._saved: dict[int, Any] = {}

    async def _remember(self) -> None:
        """After a restart: when each system was tried last, and its newest saved day."""
        async with self.engine.connect() as conn:
            tried = await conn.execute(text("SELECT system_id, tried_at FROM picture_latest"))
            saved = await conn.execute(
                text("SELECT system_id, max(day) AS day FROM picture_daily GROUP BY system_id")
            )
            self._tried = {r.system_id: r.tried_at for r in tried}
            self._saved = {r.system_id: r.day for r in saved}

    async def cycle(self) -> None:
        drawer = self.settings.pictures_socket
        if drawer is None:
            return
        if self._tried is None:
            await self._remember()
        assert self._tried is not None
        for system in self.systems():
            page = PAGES.get(system.type_code)
            now = self.clock()
            saved = self._saved.get(system.id) == now.date()
            if page is None or not due(now, self._tried.get(system.id), saved, self.every):
                continue
            places = list(sources(system, self.settings))
            if not places:
                continue  # not reachable from this environment
            self._tried[system.id] = now
            await self._take(system, page, places, drawer)

    async def _take(
        self, system: System, page: Page, places: Sequence[tuple[Cdp, Source]], drawer: Path
    ) -> None:
        behind: Shot | None = None
        for cdp, source in places:
            try:
                image, seen = await draw(drawer, page, source)
            except PageError as exc:
                logger.info(
                    "no picture: the page didn't answer",
                    extra={"system": system.code, "cdp": cdp.code, "error": str(exc)},
                )
                continue
            except DrawError as exc:
                # ours, not the system's: the page keeps its last picture, whose age the view tells
                logger.error("no picture: drawing failed", extra={"system": system.code, "error": str(exc)})
                return
            taken = self.clock()
            shown = page.clock(seen)
            if shown is None:
                logger.info("no picture: the page shows no time", extra={"system": system.code})
                continue
            shot = Shot(image, taken, shown, cdp)
            if fresh(shown, taken):
                await self._store(system, "ok", shot)
                return
            behind = behind or shot
        await self._store(system, "old" if behind else "no_answer", behind)

    async def _store(self, system: System, state: State, shot: Shot | None) -> None:
        async with self.engine.begin() as conn:
            if shot is None:
                await conn.execute(
                    text("""
                        INSERT INTO picture_latest (system_id, tried_at, state) VALUES (:s, :now, :state)
                        ON CONFLICT (system_id) DO UPDATE SET tried_at = EXCLUDED.tried_at, state = EXCLUDED.state
                    """),
                    {"s": system.id, "now": self.clock(), "state": state},
                )
                return
            values = {
                "s": system.id,
                "state": state,
                "taken": shot.taken_at,
                "shown": shot.shown_at,
                "cdp": shot.cdp.id,
                "image": shot.image,
            }
            await conn.execute(
                text("""
                    INSERT INTO picture_latest (system_id, tried_at, state, taken_at, shown_at, cdp_id, image)
                    VALUES (:s, :taken, :state, :taken, :shown, :cdp, :image)
                    ON CONFLICT (system_id) DO UPDATE SET tried_at = EXCLUDED.tried_at, state = EXCLUDED.state,
                        taken_at = EXCLUDED.taken_at, shown_at = EXCLUDED.shown_at, cdp_id = EXCLUDED.cdp_id,
                        image = EXCLUDED.image
                """),
                values,
            )
            if state == "ok" and day_picture(shot):
                await conn.execute(
                    text("""
                        INSERT INTO picture_daily (system_id, day, taken_at, shown_at, cdp_id, image)
                        VALUES (:s, :day, :taken, :shown, :cdp, :image) ON CONFLICT (system_id, day) DO NOTHING
                    """),
                    {**values, "day": shot.taken_at.date()},
                )
                self._saved[system.id] = shot.taken_at.date()
