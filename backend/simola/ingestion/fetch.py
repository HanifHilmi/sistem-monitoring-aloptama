"""Fetching a CDP's files from the AWOS's own web page (WIDB, FR-ING-016, docs/design/tambelan.md §4).

WIDB is on a remote island: Starlink, unstable electricity. A mounted share would hang whenever the link drops,
so SIMOLA asks the AWOS web page (AWI MetObserver, port 80, no login) for each file through its own Tailscale
device (an HTTP proxy), keeps a copy, and the usual readers read the copy:

- today's one-minute file every 2 minutes; the alarm, METAR, MET REPORT and TAF logs every 10 minutes; yesterday's
  again for the first hours of a new day [D:WIDB-T6];
- a missing file comes back as an empty answer (the connection is fine, there is just no file yet). Anything that
  isn't the expected file, an error page say, is a failed fetch [D:WIDB-P7];
- the latest copy of each day is kept. If a new answer is shorter than the copy (a file cut short by a power cut),
  both are kept and a warning is logged [D:WIDB-P6];
- every attempt is recorded (``contact.record_fetch``); when contact returns after a period without it, every
  missed day is fetched, oldest first, and read again (FR-ING-017);
- the history is fetched by a job that walks the web page's file lists, one file at a time with a pause between
  them, so the station's link is never busy [D:WIDB-T10].

The web page always sends the whole file (no partial downloads): about 111 KB for a full day's one-minute file.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import urllib.parse
import urllib.request
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from simola import contact
from simola.core.timeutil import day_start, iter_days
from simola.registry import Cdp, System

if TYPE_CHECKING:
    from simola.ingestion.cat3 import Cat3Ingestor

logger = logging.getLogger(__name__)

# What the web page serves: the page, its "type" and the folder the copy goes into (the share's layout).
KINDS: dict[str, tuple[str, str, str]] = {
    "oneminute": ("awilogs.php", "oneminute", "oneminute"),
    "alarm": ("awilogs.php", "alarm", "alarm"),
    "metar": ("awireportlogs.php", "metar", "reports"),
    "metreport": ("awireportlogs.php", "metreport", "reports"),
    "taf": ("awireportlogs.php", "taf", "reports"),
}
LOG_KINDS = ("alarm", "metar", "metreport", "taf")
DEFAULT_STATION = "000"  # the number before "OneMinute" and "ALARM" in WIDB's file names
_NAME_RE = re.compile(r"filename=([A-Za-z0-9_.\-]+)")
_STATION_RE = re.compile(r"^(\d+)OneMinute\.\d{8}\.dat$")
MAX_BYTES = 4_000_000  # a full day's one-minute file is about 111 KB


class FetchError(Exception):
    """The web page didn't answer, or answered with something that isn't the file."""


def file_name(kind: str, day: date, station: str = DEFAULT_STATION) -> str:
    d = day.strftime("%Y%m%d")
    return {
        "oneminute": f"{station}OneMinute.{d}.dat",
        "alarm": f"{station}ALARM.{d}.dat",
        "metar": f"METAR.{d}.log",
        "metreport": f"METREPORT.{d}.log",
        "taf": f"TAF.{d}.log",
    }[kind]


def check(kind: str, content: str, icao: str | None) -> None:
    """Raise FetchError unless a non-empty answer is the expected file (D:WIDB-P7). Empty means: no file."""
    if not content:
        return
    head = content.lstrip()[:200].lower()
    if head.startswith("<") or "<html" in head:
        raise FetchError(f"{kind}: an HTML page instead of the file")
    if kind == "oneminute":
        first = content.splitlines()[0].strip()
        if first != f"One Minute Report for {icao}":
            raise FetchError(f"oneminute: unexpected first line {first[:60]!r}")


def save(folder: Path, name: str, content: str, now: datetime) -> str:
    """Keep the copy (atomically). A shorter answer than the kept copy keeps both (D:WIDB-P6). Returns what happened."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    data = content.encode("utf-8")
    outcome = "new"
    if path.exists():
        old = path.read_bytes()
        if old == data:
            return "same"
        outcome = "changed"
        if len(data) < len(old):
            kept = folder / f"{name}.{now.strftime('%Y%m%dT%H%M%SZ')}.kept"
            path.replace(kept)
            logger.warning(
                "fetched file shorter than the kept copy: both kept",
                extra={"file": name, "kept": kept.name, "old": len(old), "new": len(data)},
            )
            outcome = "shorter"
    tmp = folder / f".{name}.part"
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return outcome


@dataclass(frozen=True)
class Target:
    cdp: Cdp
    base_url: str  # http://<the CDP's Tailscale address>, deployment configuration (fetch_urls)


class Fetcher:
    """One fetched system's CDPs. Created by its Cat3Ingestor when the system's source is "fetch"."""

    def __init__(self, ingestor: Cat3Ingestor) -> None:
        self.ing = ingestor
        self.settings = ingestor.settings
        urls = self.settings.fetch_urls
        self.targets = [
            Target(c, urls[f"{ingestor.system.code}:{c.code}"].rstrip("/"))
            for c in ingestor.system.cdps
            if f"{ingestor.system.code}:{c.code}" in urls
        ]
        handlers: list[urllib.request.BaseHandler] = [
            urllib.request.ProxyHandler(
                {"http": self.settings.fetch_proxy} if self.settings.fetch_proxy else {}
            )
        ]
        self._opener = urllib.request.build_opener(*handlers)
        self._station: dict[str, str] = {}
        self._lock = asyncio.Lock()  # one request at a time per system: the link is thin
        for t in self.targets:  # the readers expect the share's folders, even before the first fetch
            for kind in KINDS:
                try:
                    self.folder(t.cdp, kind).mkdir(parents=True, exist_ok=True)
                except OSError:
                    logger.warning(
                        "fetch folder not writable", extra={"folder": str(self.folder(t.cdp, kind))}
                    )

    @property
    def system(self) -> System:
        """The ingestor's current registry snapshot (reloaded when an Admin changes it)."""
        return self.ing.system

    def folder(self, cdp: Cdp, kind: str) -> Path:
        return self.ing.paths[cdp.code] / KINDS[kind][2]

    # ------------------------------------------------------------------ HTTP
    def _get(self, url: str) -> str:
        req = urllib.request.Request(url, headers={"User-Agent": "SIMOLA"})  # noqa: S310 - http only, from config
        with self._opener.open(req, timeout=self.settings.fetch_timeout_s) as resp:
            if resp.status != 200:
                raise FetchError(f"HTTP {resp.status}")
            body: bytes = resp.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise FetchError("answer too large")
        return body.decode("latin-1")

    async def get(self, target: Target, kind: str, name: str) -> str:
        page, typ, _ = KINDS[kind]
        query = urllib.parse.urlencode({"type": typ, "filename": name})
        url = f"{target.base_url}/{page}?{query}"
        async with self._lock:
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(self._get, url), self.settings.fetch_timeout_s + 5
                )
            except FetchError:
                raise
            except (TimeoutError, OSError, ValueError) as exc:
                raise FetchError(f"{type(exc).__name__}: {exc}") from exc

    async def list_files(self, target: Target, kind: str) -> list[str]:
        """The file names the web page lists for a kind (its list page)."""
        page, typ, _ = KINDS[kind]
        query = urllib.parse.urlencode({"html": "true", "type": typ, "filename": ""})
        url = f"{target.base_url}/{page}?{query}"
        async with self._lock:
            try:
                body = await asyncio.wait_for(
                    asyncio.to_thread(self._get, url), self.settings.fetch_timeout_s + 5
                )
            except (TimeoutError, OSError, ValueError) as exc:
                raise FetchError(f"{type(exc).__name__}: {exc}") from exc
        names = sorted(set(_NAME_RE.findall(body)))
        if kind == "oneminute":
            for n in names:
                m = _STATION_RE.match(n)
                if m:
                    self._station[target.cdp.code] = m.group(1)
        return names

    def station(self, target: Target) -> str:
        return self._station.get(target.cdp.code, DEFAULT_STATION)

    async def fetch_file(self, target: Target, kind: str, day: date, now: datetime) -> str:
        """Fetch one day's file of a kind and keep the copy. Returns new/same/changed/shorter/no-file."""
        name = file_name(kind, day, self.station(target))
        content = await self.get(target, kind, name)
        check(kind, content, self.system.icao)
        if not content:
            return "no-file"
        return await asyncio.to_thread(save, self.folder(target.cdp, kind), name, content, now)

    # ------------------------------------------------------------------ live cycles
    def days_now(self, now: datetime) -> list[date]:
        today = now.date()
        if now - day_start(today) < timedelta(hours=self.settings.rescan_previous_day_hours):
            return [today - timedelta(days=1), today]
        return [today]

    async def cycle(self, now: datetime | None = None) -> dict[str, str]:
        """Today's one-minute file from every CDP (every 2 min), read at once. Records contact; refills after
        a gap."""
        now = now or datetime.now(UTC)
        out: dict[str, str] = {}
        for t in self.targets:
            try:
                outcome = ""
                for d in self.days_now(now):
                    outcome = await self.fetch_file(t, "oneminute", d, now)
            except FetchError as exc:
                async with self.ing.engine.begin() as conn:
                    await contact.record_fetch(conn, self.system, t.cdp, False, now, str(exc)[:300])
                logger.info("fetch failed", extra={"cdp": t.cdp.code, "error": str(exc)[:200]})
                out[t.cdp.code] = "failed"
                continue
            # Read the copy before the fetch is recorded: the figures run up to the last recorded fetch
            # (contact.figures_now), so a minute fetched but not stored yet would count as missing.
            await self.ing.cycle(now)
            async with self.ing.engine.begin() as conn:
                gap_start = await contact.record_fetch(conn, self.system, t.cdp, True, now)
            out[t.cdp.code] = outcome
            if gap_start is not None:
                logger.info(
                    "contact back: fetching the missed days",
                    extra={"cdp": t.cdp.code, "since": gap_start.isoformat()},
                )
                await self.refill(t, gap_start.date(), now)
        return out

    async def logs_cycle(self, now: datetime | None = None) -> int:
        """The alarm and report logs of today (every 10 min), from CDPs in contact."""
        now = now or datetime.now(UTC)
        fetched = 0
        async with self.ing.engine.connect() as conn:
            opened = await contact.open_gaps(conn, self.system)
        for t in self.targets:
            if t.cdp.id in opened:
                continue
            for d in self.days_now(now):
                for kind in LOG_KINDS:
                    try:
                        if await self.fetch_file(t, kind, d, now) not in ("no-file", "same"):
                            fetched += 1
                    except FetchError as exc:
                        logger.info(
                            "log fetch failed", extra={"cdp": t.cdp.code, "kind": kind, "error": str(exc)}
                        )
        return fetched

    # ------------------------------------------------------------------ refill and history
    async def refill(self, t: Target, first: date, now: datetime) -> None:
        """After a period without contact: fetch every day since it began, oldest first, and read the older days
        again (the live readers look at today and yesterday only)."""
        live = set(self.days_now(now))
        days = list(iter_days(first, now.date()))
        for d in days:
            for kind in ("oneminute", *LOG_KINDS):
                try:
                    await self.fetch_file(t, kind, d, now)
                except FetchError as exc:
                    logger.warning(
                        "refill stopped", extra={"cdp": t.cdp.code, "day": d.isoformat(), "error": str(exc)}
                    )
                    return
        for d in days:
            if d in live:
                continue
            await self.ing.reprocess_day(d)
            await self.ing.alarms.reprocess_day(d)
            await self.ing.reports.reprocess_day(d)

    async def history(
        self,
        first: date,
        last: date,
        progress: Callable[[float, str], Awaitable[None]],
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Fetch every file the web page lists for [first, last], one at a time, pausing between them."""
        now = now or datetime.now(UTC)
        counts: dict[str, int] = {}
        for t in self.targets:
            wanted: list[tuple[str, date, str]] = []
            for kind in ("oneminute", *LOG_KINDS):
                for name in await self.list_files(t, kind):
                    m = re.search(r"\.(\d{8})\.", name)
                    if not m:
                        continue
                    d = datetime.strptime(m.group(1), "%Y%m%d").date()
                    if first <= d <= last:
                        wanted.append((kind, d, name))
            wanted.sort(key=lambda w: (w[1], w[0]))
            for i, (kind, _d, name) in enumerate(wanted, start=1):
                content = await self.get(t, kind, name)
                check(kind, content, self.system.icao)
                if content:
                    outcome = await asyncio.to_thread(save, self.folder(t.cdp, kind), name, content, now)
                    counts[outcome] = counts.get(outcome, 0) + 1
                await progress(i / (len(wanted) + 1), f"{t.cdp.code} {name}")
                await asyncio.sleep(self.settings.fetch_history_pause_s)
        return counts
