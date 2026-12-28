"""Stores what ``netcheck`` found about the station's network lines (FR-NET-001 to FR-NET-003).

``netcheck`` runs in a container of its own without a database, and leaves its results in a folder: one file per UTC
day, one JSON row per line. The worker reads the rows added since the last look. After it was off it starts again at
the last stored day, so nothing is lost as long as the files are there (30 days). A row stored twice stays one row.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

logger = logging.getLogger("simola.ingestion.net")

FILE_RE = re.compile(r"^net-(\d{4}-\d{2}-\d{2})\.jsonl$")
_EXIT_RE = re.compile(r"^[0-9a-f]{16}$")
_CAUSES = ("link", "router", "provider", "server")
_FAILED = ("down", "connection", "service", "short")
AHEAD = timedelta(minutes=2)  # as for the other sources (E5)

MINUTES = text("""
    INSERT INTO network_minute (time, line, up, cause, delay_ms, names_ok, exit_id)
    VALUES (:time, :line, :up, :cause, :delay_ms, :names_ok, :exit_id)
    ON CONFLICT (line, time) DO NOTHING
""")
SPEEDS = text("""
    INSERT INTO network_speed (time, line, down_mbps, up_mbps, failed)
    VALUES (:time, :line, :down_mbps, :up_mbps, :failed)
    ON CONFLICT (line, time) DO NOTHING
""")


@dataclass
class Rows:
    minutes: list[dict[str, Any]] = field(default_factory=list)
    speeds: list[dict[str, Any]] = field(default_factory=list)
    bad: int = 0

    def __len__(self) -> int:
        return len(self.minutes) + len(self.speeds)


class _Bad(ValueError):
    pass


def _number(row: dict[str, Any], key: str, top: float) -> float | None:
    v = row.get(key)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, int | float) or not 0 <= v <= top:
        raise _Bad(key)
    return float(v)


def _one_of(row: dict[str, Any], key: str, allowed: tuple[str, ...]) -> str | None:
    v = row.get(key)
    if v is not None and v not in allowed:
        raise _Bad(key)
    return v


def _time(row: dict[str, Any], day: date, now: datetime) -> datetime:
    try:
        t = datetime.strptime(str(row.get("t")), "%Y-%m-%dT%H:%M:00Z").replace(tzinfo=UTC)
    except ValueError:
        raise _Bad("t") from None
    if t.date() != day or t > now + AHEAD:
        raise _Bad("t")
    return t


def _minute(row: dict[str, Any], time: datetime) -> dict[str, Any]:
    line, up, names, seen = (
        _one_of(row, "line", ("lan", "wlan", "intranet")),
        row.get("up"),
        row.get("names"),
        row.get("exit"),
    )
    cause = _one_of(row, "cause", _CAUSES)
    if (
        line is None
        or not isinstance(up, bool)
        or up != (cause is None)
        or not isinstance(names, bool | None)
    ):
        raise _Bad("line")
    if seen is not None and not (isinstance(seen, str) and _EXIT_RE.match(seen)):
        raise _Bad("exit")
    delay = _number(row, "ms", 60_000)
    return {
        "time": time,
        "line": line,
        "up": up,
        "cause": cause,
        "delay_ms": delay,
        "names_ok": names,
        "exit_id": seen,
    }


def _speed(row: dict[str, Any], time: datetime) -> dict[str, Any]:
    line, failed = _one_of(row, "speed", ("lan", "wlan")), _one_of(row, "failed", _FAILED)
    down, up = _number(row, "down", 100_000), _number(row, "up", 100_000)
    if line is None or (failed is None and (down is None or up is None)):
        raise _Bad("speed")
    return {"time": time, "line": line, "down_mbps": down, "up_mbps": up, "failed": failed}


def parse(content: str, day: date, now: datetime) -> Rows:
    """The rows of (a part of) one day's file. One that can't be read is left out and counted."""
    out = Rows()
    for raw in content.splitlines():
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
            if not isinstance(row, dict):
                raise _Bad("row")
            time = _time(row, day, now)
            if "speed" in row:
                out.speeds.append(_speed(row, time))
            else:
                out.minutes.append(_minute(row, time))
        except ValueError:  # json's own error is one too
            out.bad += 1
    return out


def new_lines(path: Path, offset: int) -> tuple[str, int]:
    """What was added to the file after ``offset``, whole lines only: one still being written waits for the next look.
    A file that became shorter was started anew, so it is read from the beginning."""
    with path.open("rb") as f:
        size = f.seek(0, 2)
        if size < offset:
            offset = 0
        f.seek(offset)
        data = f.read()
    end = data.rfind(b"\n") + 1
    return data[:end].decode("utf-8", errors="replace"), offset + end


class NetReader:
    def __init__(self, engine: AsyncEngine, folder: Path) -> None:
        self.engine = engine
        self.folder = folder
        self.start: date | None = None
        self.offsets: dict[date, int] = {}

    def _files(self, since: date) -> list[tuple[date, Path]]:
        if not self.folder.is_dir():
            return []
        found = ((m, p) for p in self.folder.iterdir() if (m := FILE_RE.match(p.name)))
        return sorted((d, p) for m, p in found if (d := date.fromisoformat(m.group(1))) >= since)

    async def _last_stored(self) -> date:
        async with self.engine.connect() as conn:
            last = (await conn.execute(text("SELECT max(time) FROM network_minute"))).scalar_one()
        return last.astimezone(UTC).date() if last is not None else date.min

    async def cycle(self, now: datetime) -> int:
        """Stores the rows added since the last look; returns how many there were."""
        if self.start is None:
            self.start = await self._last_stored()
        stored = 0
        for day, path in await asyncio.to_thread(self._files, self.start):
            content, offset = await asyncio.to_thread(new_lines, path, self.offsets.get(day, 0))
            rows = parse(content, day, now)
            if rows.bad:
                logger.warning(
                    "rows of a network file could not be read", extra={"day": str(day), "count": rows.bad}
                )
            if len(rows):
                async with self.engine.begin() as conn:
                    if rows.minutes:
                        await conn.execute(MINUTES, rows.minutes)
                    if rows.speeds:
                        await conn.execute(SPEEDS, rows.speeds)
            self.offsets[day] = offset
            stored += len(rows)
        # Yesterday's file stays in view: a speed test that began before midnight ends up in it.
        self.start = max(self.start, now.date() - timedelta(days=1))
        self.offsets = {d: o for d, o in self.offsets.items() if d >= self.start}
        return stored
