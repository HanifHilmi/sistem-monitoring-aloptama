"""AWS Digi: its history files fetched, kept and read (FR-ING-018, FR-ING-002, docs/design/aws-digi.md).

The AWS Digi server keeps one CSV file per UTC day: a header that starts with ``ts``, then one row per minute,
``ts`` in epoch seconds and 61 parameters [V]. SIMOLA counts the server as the system's only CDP and the logger as
its DCP [D:DIGI-D1]:

- **Every minute**, today's file is asked for from where the kept copy ends (HTTP Range): about 290 bytes. The whole
  file comes at the day's first download, after a period without contact, when the server sends the whole file or
  says the range doesn't fit, and once for yesterday early each day to check the copy [D:DIGI-D5].
- **The kept copy** is the latest of each day. A reprocess reads it without downloading again; a whole file shorter
  than the copy is kept beside it with a warning [D:DIGI-P4].
- **Reading** (P2): columns by name from the header; an unknown column is logged, a known one that's absent is missing
  in every row. An empty cell, or one that isn't a number, is missing. NUL bytes (a write cut off by a power cut) are
  removed and counted with a warning, and the row after them is read (E21). Rows of another day are dropped and
  counted (E20); a minute that appears twice keeps its last row. Today's last line is read only once it's complete.
- **Contact** is recorded on every fetch (``simola.contact``): a failure or a refused sign-in opens a period
  without contact [D:DIGI-D6] [D:DIGI-P7]; when contact returns, the missed days are fetched whole and read again.
- **History** (D9): a job fetches one day at a time with a pause, so the server is never busy. Days without a file
  are listed, never invented (E23); coverage moves to the first file when the server has none from the coverage start on.

A minute with a row counts as data flow (the SLA's "data availability"). A row with no sensor value at all is the
logger or its sensors down: ``all_missing`` (the logger's own power columns aside, as they were always empty).
"""

from __future__ import annotations

import asyncio
import csv
import logging
import math
import os
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from simola import contact
from simola.core.config import Settings
from simola.core.timeutil import DAY, day_start, iter_days
from simola.ingestion.cat3 import MARK_DIRTY, MARK_FLOW
from simola.ingestion.digi_client import Answer, DigiClient, DigiError, SignInRefused
from simola.registry import Cdp, Site, System

logger = logging.getLogger(__name__)

# The 61 parameters, in the order of aws_minute's columns (migration 0016) and of PRD §9.2.2's instruments.
LOGGER_COLUMNS: tuple[str, ...] = (
    "battery_voltage_avg_60",
    "battery_current_avg_60",
    "logger_temperature_avg_60",
    "logger_voltage_avg_60",
    "pv_input_voltage_avg_60",
    "backup_input_voltage_avg_60",
)
SENSOR_COLUMNS: tuple[str, ...] = (
    "temperature_avg_60",
    "humidity_avg_60",
    "temperature_avg_600",
    "temperature_max_600",
    "temperature_min_600",
    "temperature_max_86400",
    "temperature_min_86400",
    "dewpoint_avg_60",
    "wetbulb_avg_60",
    "health_temperature",
    "health_humidity",
    "pressure_avg_60",
    "qnh_avg_60",
    "qfe_avg_60",
    "qff_avg_60",
    "pressure_diff_10800",
    "pressure_diff_43200",
    "pressure_diff_86400",
    "health_pressure",
    "wind_speed_avg_60",
    "wind_direction_prevailing_60",
    "wind_speed_avg_600",
    "wind_speed_max_60",
    "wind_speed_min_60",
    "wind_speed_max_600",
    "wind_speed_min_600",
    "wind_speed_pick_10",
    "wind_direction_prevailing_600",
    "wind_direction_max_60",
    "wind_direction_min_60",
    "wind_direction_max_600",
    "wind_direction_min_600",
    "wind_direction_pick_10",
    "health_wind_speed",
    "health_wind_direction",
    "precipitation_accum_3600",
    "precipitation_accum_10800",
    "precipitation_accum_21600",
    "precipitation_accum_86400",
    "health_precipitation",
    "solar_radiation_avg_60",
    "solar_radiation_joule_86400",
    "sunshine_duration_accum_86400",
    "health_radiation",
    "ev_water_level_avg_60",
    "ev_water_level_00",
    "evaporation_accum_86400",
    "health_ev_water_level",
    "ev_water_temperature_avg_60",
    "ev_water_temperature_max_86400",
    "ev_water_temperature_min_86400",
    "health_ev_water_temperature",
    "ev_wind_speed_avg_60",
    "ev_wind_speed_accum_86400",
    "health_ev_wind_speed",
)
COLUMNS: tuple[str, ...] = LOGGER_COLUMNS + SENSOR_COLUMNS
_SENSOR_IDX = tuple(COLUMNS.index(c) for c in SENSOR_COLUMNS)
_NAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\.csv$")
# On 15 April 2026 at 00:33 UTC the server began to write these six cells at the end of its rows, under that day's old
# header. A row with exactly them added is read with their names; any other extra cell makes the row unreadable.
ADDED_COLUMNS = (
    "battery_voltage_avg_60",
    "battery_current_avg_60",
    "logger_temperature_avg_60",
    "pv_input_voltage_avg_60",
    "backup_input_voltage_avg_60",
    "logger_voltage_avg_60",
)
NO_FILE = (204, 404)  # the server's answers for a day without a file (204 seen on 3 August 2024's)

_COLS = ", ".join(COLUMNS)
UPSERT = text(f"""
    INSERT INTO aws_minute (time, site_id, all_missing, {_COLS})
    VALUES (:time, :site_id, :all_missing, {", ".join(":" + c for c in COLUMNS)})
    ON CONFLICT (site_id, time) DO UPDATE
       SET all_missing = EXCLUDED.all_missing, {", ".join(f"{c} = EXCLUDED.{c}" for c in COLUMNS)}
     WHERE (aws_minute.all_missing, {", ".join("aws_minute." + c for c in COLUMNS)})
           IS DISTINCT FROM (EXCLUDED.all_missing, {", ".join("EXCLUDED." + c for c in COLUMNS)})
""")

Values = tuple[float | None, ...]  # in COLUMNS order


class NotHistory(DigiError):
    """An answer that isn't a history file (a sign-in page or an error page, say): a failed fetch, nothing kept."""


# ---------------------------------------------------------------------------- reading a file (pure)
def number(cell: str | None) -> float | None:
    """A cell's value; empty, not a number, NaN or infinite is missing (P2)."""
    if cell is None:
        return None
    cell = cell.strip()
    if not cell:
        return None
    try:
        v = float(cell)
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def all_missing(values: Values) -> bool:
    """No sensor value in the row: the logger or its sensors gave nothing that minute."""
    return all(values[i] is None for i in _SENSOR_IDX)


@dataclass
class ParsedFile:
    rows: dict[datetime, Values] = field(default_factory=dict)
    nul_bytes: int = 0
    other_day: int = 0
    duplicates: int = 0
    unreadable: int = 0  # rows with the wrong number of cells or a ts that isn't a number
    unknown_columns: tuple[str, ...] = ()
    absent_columns: tuple[str, ...] = ()
    unfinished: bool = False  # today's last line was still being written: read next time

    @property
    def warnings(self) -> int:
        return (1 if self.nul_bytes else 0) + self.other_day + self.unreadable


def is_history(data: bytes) -> bool:
    """A history file's header starts with ``ts,`` (FR-ING-018); anything else is a failed fetch."""
    return data.startswith(b"ts,")


def parse(data: bytes, day: date, *, complete: bool) -> ParsedFile:
    """Read one day's file. ``complete``: a past day's file, whose last line counts even without a newline."""
    if not is_history(data):
        raise NotHistory("not a history file")
    out = ParsedFile(nul_bytes=data.count(b"\x00"))
    content = data.replace(b"\x00", b"").decode("utf-8", errors="replace")
    lines = content.splitlines(keepends=True)
    if lines and not lines[-1].endswith(("\n", "\r")) and not complete:
        lines.pop()
        out.unfinished = True
    header = [h.strip() for h in next(csv.reader([lines[0]]))]
    index = {name: i for i, name in enumerate(header)}
    out.unknown_columns = tuple(h for h in header[1:] if h not in COLUMNS)
    out.absent_columns = tuple(c for c in COLUMNS if c not in index)
    where = {len(header): [index.get(c) for c in COLUMNS]}  # cells in a row -> where each parameter is
    if not any(c in index for c in ADDED_COLUMNS):
        longer = index | {c: len(header) + i for i, c in enumerate(ADDED_COLUMNS)}
        where[len(longer)] = [longer.get(c) for c in COLUMNS]
    start = day_start(day)
    end = start + DAY
    for cells in csv.reader(lines[1:]):
        if not cells or (len(cells) == 1 and not cells[0].strip()):
            continue
        places = where.get(len(cells))
        if places is None:
            out.unreadable += 1
            continue
        ts = number(cells[0])
        if ts is None:
            out.unreadable += 1
            continue
        minute = datetime.fromtimestamp(int(ts) // 60 * 60, UTC)
        if not start <= minute < end:
            out.other_day += 1
            continue
        if minute in out.rows:
            out.duplicates += 1
        out.rows[minute] = tuple(number(cells[i]) if i is not None else None for i in places)
    return out


# ---------------------------------------------------------------------------- the kept copies
def file_name(day: date) -> str:
    return f"{day.isoformat()}.csv"


def keep_whole(folder: Path, name: str, data: bytes, now: datetime) -> str:
    """Keep a whole file (atomically). One shorter than the kept copy keeps both [D:DIGI-P4]."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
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
                "AWS Digi file shorter than the kept copy: both kept",
                extra={"file": name, "kept": kept.name, "old": len(old), "new": len(data)},
            )
            outcome = "shorter"
    tmp = folder / f".{name}.part"
    tmp.write_bytes(data)
    os.replace(tmp, path)
    return outcome


def append(path: Path, chunk: bytes) -> None:
    """The bytes the server added since the copy ends: they belong exactly there, so a cut-off append is completed
    by the next request."""
    with path.open("ab") as fh:
        fh.write(chunk)


_RANGE_RE = re.compile(r"bytes\s+(\d+|\*)(?:-(\d+))?/(\d+|\*)")


def content_range(answer: Answer) -> tuple[int | None, int | None]:
    """(first byte, whole length) from Content-Range, None where the server didn't say."""
    m = _RANGE_RE.match(answer.headers.get("Content-Range", "") or "")
    if not m:
        return None, None
    first = int(m.group(1)) if m.group(1) != "*" else None
    total = int(m.group(3)) if m.group(3) != "*" else None
    return first, total


def day_ranges(days: list[date]) -> str:
    """'2024-08-01..2024-08-31, 2024-10-02' for a job's message."""
    out: list[str] = []
    run: list[date] = []
    for d in sorted(days):
        if run and d - run[-1] == DAY:
            run.append(d)
            continue
        if run:
            out.append(run[0].isoformat() if len(run) == 1 else f"{run[0]}..{run[-1]}")
        run = [d]
    if run:
        out.append(run[0].isoformat() if len(run) == 1 else f"{run[0]}..{run[-1]}")
    return ", ".join(out)


# ---------------------------------------------------------------------------- the ingestor
def source_name(system: System, cdp: Cdp) -> str:
    return f"{system.code}:{cdp.code}:oneminute"


class DigiIngestor:
    """The AWS Digi system: fetch, keep and read its server's history files."""

    sources = ("minutes",)  # what a reprocess reads again: no alarms, reports or AFTN

    def __init__(
        self, engine: AsyncEngine, system: System, settings: Settings, client: DigiClient | None = None
    ) -> None:
        self.engine = engine
        self.system = system
        self.settings = settings
        if client is None and settings.digi_configured:
            assert settings.digi_url and settings.digi_username and settings.digi_password
            client = DigiClient(
                settings.digi_url, settings.digi_username, settings.digi_password, settings.digi_timeout_s
            )
        self.client = client
        self.folder = Path(settings.fetch_root) / system.code / self.cdp.code / "history"
        self._call_lock = asyncio.Lock()  # one request at a time; the client also holds a thread lock
        self._write_lock = asyncio.Lock()
        self._file_sig: dict[date, tuple[int, int]] = {}
        self._row_sig: dict[datetime, int] = {}
        self._warned: dict[date, int] = {}
        self._checked_yesterday: date | None = None
        self._said_unconfigured = False
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            logger.warning("AWS Digi copy folder not writable", extra={"folder": str(self.folder)})

    @property
    def cdp(self) -> Cdp:
        return self.system.cdps[0]

    @property
    def site(self) -> Site:
        return self.system.sites[0]

    def path(self, day: date) -> Path:
        return self.folder / file_name(day)

    # ------------------------------------------------------------------ fetching
    async def _history(self, day: date, start: int) -> Answer:
        assert self.client is not None
        limit = 4 * self.settings.digi_timeout_s + 5  # sign-in, refresh and two tries of the file at most
        async with self._call_lock:
            try:
                return await asyncio.wait_for(asyncio.to_thread(self.client.history, day, start), limit)
            except TimeoutError as exc:
                raise DigiError("no answer in time") from exc

    async def fetch_day(self, day: date, now: datetime, *, whole: bool = False) -> str:
        """Fetch one day's file into the kept copy: only the new bytes unless ``whole``. Returns what happened:
        new / changed / shorter / same / appended / no-file."""
        path = self.path(day)
        have = 0 if whole or not path.exists() else path.stat().st_size
        answer = await self._history(day, have)
        if have and answer.status == 206:
            first, _total = content_range(answer)
            if first != have or answer.body[:1] == b"<":
                return await self.fetch_day(day, now, whole=True)
            if not answer.body:
                return "same"
            await asyncio.to_thread(append, path, answer.body)
            return "appended"
        if have and answer.status == 416:
            _first, total = content_range(answer)
            if total == have:
                return "same"  # nothing new since the last minute
            return await self.fetch_day(day, now, whole=True)  # the file got shorter or was written anew
        if answer.status == 200:
            if not is_history(answer.body):
                raise NotHistory(f"{day}: the answer is not a history file")
            return await asyncio.to_thread(keep_whole, self.folder, file_name(day), answer.body, now)
        if answer.status in NO_FILE:
            return "no-file"
        raise DigiError(f"history file: HTTP {answer.status}")

    async def _record(self, ok: bool, now: datetime, error: str | None = None) -> datetime | None:
        async with self.engine.begin() as conn:
            return await contact.record_fetch(conn, self.system, self.cdp, ok, now, error)

    async def cycle(self, now: datetime | None = None) -> str:
        """Every minute: today's new rows (and yesterday's whole file once, early in the day), then read them."""
        now = now or datetime.now(UTC)
        if self.client is None:
            if not self._said_unconfigured:
                logger.info("AWS Digi is not fetched here: its address, username or password is not set")
                self._said_unconfigured = True
            return "not-configured"
        today = now.date()
        plan: list[tuple[date, bool]] = [(today, False)]
        early = now - day_start(today) < timedelta(hours=self.settings.rescan_previous_day_hours)
        if early and self._checked_yesterday != today:
            plan.insert(0, (today - DAY, True))
        outcomes: list[str] = []
        try:
            for d, whole in plan:
                outcomes.append(await self.fetch_day(d, now, whole=whole))
        except SignInRefused as exc:
            await self._record(False, now, f"{contact.SIGN_IN_REFUSED}: {exc}")
            logger.warning("AWS Digi refuses SIMOLA's sign-in: update the password in Coolify")
            return "sign-in refused"
        except DigiError as exc:
            await self._record(False, now, str(exc)[:300])
            logger.info("AWS Digi fetch failed", extra={"error": str(exc)[:200]})
            return "failed"
        if len(plan) == 2:
            self._checked_yesterday = today
        gap_start = await self._record(True, now)
        if gap_start is not None:
            logger.info(
                "AWS Digi contact back: fetching the missed days", extra={"since": gap_start.isoformat()}
            )
            await self.refill(gap_start.date(), now)
        for d, _ in plan:
            await self.read_day(d, now)
        await self._status(now)
        return " ".join(outcomes)

    async def refill(self, first: date, now: datetime) -> None:
        """After a period without contact: every day since it began, whole, oldest first, read again."""
        days = list(iter_days(first, now.date()))
        for d in days:
            try:
                await self.fetch_day(d, now, whole=True)
            except DigiError as exc:
                logger.warning(
                    "AWS Digi refill stopped", extra={"day": d.isoformat(), "error": str(exc)[:200]}
                )
                return
        for d in days:
            await self.read_day(d, now, full=True)

    # ------------------------------------------------------------------ reading the copies
    def _row(self, minute: datetime, values: Values) -> dict[str, Any]:
        row: dict[str, Any] = dict(zip(COLUMNS, values, strict=True))
        row.update(time=minute, site_id=self.site.id, all_missing=all_missing(values))
        return row

    async def read_day(self, day: date, now: datetime, *, full: bool = False) -> dict[str, Any]:
        """Store a day's kept copy: the changed rows, or (``full``) the whole day, removing minutes no longer in
        the file. A missing copy changes nothing (it may not be fetched yet)."""
        path = self.path(day)
        summary: dict[str, Any] = {"file": False}
        if not path.exists():
            return summary
        st = path.stat()
        sig = (st.st_size, st.st_mtime_ns)
        if not full and self._file_sig.get(day) == sig:
            return {"file": True, "minutes": None}
        data = await asyncio.to_thread(path.read_bytes)
        try:
            parsed = await asyncio.to_thread(parse, data, day, complete=day < now.date())
        except NotHistory:
            logger.warning("AWS Digi copy is not a history file", extra={"file": path.name})
            return summary
        not_after = now + timedelta(seconds=self.settings.future_tolerance_s)
        rows = [self._row(m, v) for m, v in sorted(parsed.rows.items()) if m <= not_after]
        present = [r["time"] for r in rows]
        if full:
            changed = rows
        else:
            changed = [r for r in rows if self._row_sig.get(r["time"]) != hash(tuple(parsed.rows[r["time"]]))]
        async with self._write_lock, self.engine.begin() as conn:
            if full:
                await self._remove_absent(conn, day, present)
            if changed:
                await conn.execute(UPSERT, changed)
                await conn.execute(MARK_FLOW, {"cdp_id": self.cdp.id, "times": [r["time"] for r in changed]})
            if (changed or full) and day < now.date():
                await conn.execute(MARK_DIRTY, {"system_id": self.system.id, "days": [day]})
            new_warnings = parsed.warnings - self._warned.get(day, 0) if not full else parsed.warnings
            if new_warnings > 0:
                await conn.execute(
                    text("UPDATE ingest_status SET parse_warnings = parse_warnings + :w WHERE source = :s"),
                    {"w": new_warnings, "s": source_name(self.system, self.cdp)},
                )
        for r in changed:
            self._row_sig[r["time"]] = hash(tuple(parsed.rows[r["time"]]))
        if parsed.warnings != self._warned.get(day, 0) or parsed.unknown_columns:
            if parsed.nul_bytes or parsed.unknown_columns or parsed.unreadable or parsed.other_day:
                logger.warning(
                    "AWS Digi file read with warnings",
                    extra={
                        "file": path.name,
                        "nul_bytes": parsed.nul_bytes,
                        "unreadable_rows": parsed.unreadable,
                        "other_day_rows": parsed.other_day,
                        "unknown_columns": list(parsed.unknown_columns)[:10],
                    },
                )
        self._warned[day] = parsed.warnings
        self._file_sig[day] = sig
        self._prune(now)
        return {
            "file": True,
            "minutes": len(present),
            "warnings": parsed.warnings,
            "duplicates": parsed.duplicates,
            "nul_bytes": parsed.nul_bytes,
        }

    async def _remove_absent(self, conn: AsyncConnection, day: date, present: list[datetime]) -> None:
        start, end = day_start(day), day_start(day) + DAY
        params = {"site": self.site.id, "cdp": self.cdp.id, "start": start, "end": end, "present": present}
        await conn.execute(
            text("""
            DELETE FROM aws_minute WHERE site_id = :site AND time >= :start AND time < :end
              AND NOT (time = ANY(CAST(:present AS timestamptz[])))
        """),
            params,
        )
        await conn.execute(
            text("""
            UPDATE cdp_minute_fact SET data_flow = false
            WHERE cdp_id = :cdp AND time >= :start AND time < :end AND data_flow
              AND NOT (time = ANY(CAST(:present AS timestamptz[])))
        """),
            params,
        )

    async def _status(self, now: datetime) -> None:
        """The reader's own source row (the copies are local: they are always readable once fetched)."""
        async with self.engine.begin() as conn:
            last = (
                await conn.execute(
                    text("SELECT max(time) FROM aws_minute WHERE site_id = :s AND time >= :since"),
                    {"s": self.site.id, "since": now - timedelta(days=2)},
                )
            ).scalar()
            await conn.execute(
                text("""
                INSERT INTO ingest_status (source, system_id, cdp_id, available, last_attempt_at, last_success_at,
                                           last_record_time, last_error, updated_at)
                VALUES (:src, :s, :c, true, :now, :now, :last, NULL, now())
                ON CONFLICT (source) DO UPDATE SET available = true, last_attempt_at = :now, last_success_at = :now,
                    last_record_time = coalesce(:last, ingest_status.last_record_time), last_error = NULL,
                    updated_at = now()
            """),
                {
                    "src": source_name(self.system, self.cdp),
                    "s": self.system.id,
                    "c": self.cdp.id,
                    "now": now,
                    "last": last,
                },
            )

    def _prune(self, now: datetime) -> None:
        cutoff = now - timedelta(days=3)
        self._row_sig = {k: v for k, v in self._row_sig.items() if k >= cutoff}
        keep = {now.date(), now.date() - DAY}
        self._file_sig = {k: v for k, v in self._file_sig.items() if k in keep}
        self._warned = {k: v for k, v in self._warned.items() if k in keep}

    # ------------------------------------------------------------------ reprocess and history
    async def reprocess_day(self, day: date, now: datetime | None = None) -> dict[str, Any]:
        """Read a day's kept copy again, whole (FR-ING-010). Idempotent; a missing copy deletes nothing."""
        now = now or datetime.now(UTC)
        found = await self.read_day(day, now, full=True)
        return {"day": day.isoformat(), "cdps": {self.cdp.code: found}}

    async def history(
        self,
        first: date,
        last: date,
        progress: Callable[[float, str], Awaitable[None]],
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Fetch [first, last] one day at a time, whole, with a pause between them [D:DIGI-D9]. Three failures in a
        row stop the job (the server is likely unreachable); days without a file are listed."""
        if self.client is None:
            raise ValueError(f"{self.system.code}: the server's address, username or password is not set")
        now = now or datetime.now(UTC)
        days = list(iter_days(first, last))
        counts: dict[str, int] = {}
        no_file: list[date] = []
        failed: list[date] = []
        in_a_row = 0
        for i, d in enumerate(days, start=1):
            try:
                outcome = await self.fetch_day(d, now, whole=True)
                in_a_row = 0
            except SignInRefused:
                raise
            except DigiError as exc:
                failed.append(d)
                in_a_row += 1
                outcome = "failed"
                logger.info(
                    "AWS Digi history fetch failed", extra={"day": d.isoformat(), "error": str(exc)[:200]}
                )
                if in_a_row >= 3:
                    raise DigiError(f"stopped at {d}: three days in a row failed ({exc})") from exc
            counts[outcome] = counts.get(outcome, 0) + 1
            if outcome == "no-file":
                no_file.append(d)
            await progress(i / (len(days) + 1), f"{d} {outcome}")
            if i < len(days):
                await asyncio.sleep(self.settings.digi_history_pause_s)
        moved = await self._coverage_from_first_file(first, days, no_file)
        return {"counts": counts, "no_file": no_file, "failed": failed, "coverage_moved_to": moved}

    async def _coverage_from_first_file(
        self, first: date, days: list[date], no_file: list[date]
    ) -> datetime | None:
        """Coverage starts with the first sensor reading, 8 August 2024 [D:DIGI-D13], or at the server's earliest
        file if that is later [D:DIGI-D9]: when
        the walk began at the coverage start and its first days had no file, coverage moves to the first row of the
        first file found."""
        if first != self.system.coverage_start.date() or not no_file or no_file[0] != first:
            return None
        missing = set(no_file)
        first_file = next((d for d in days if d not in missing and self.path(d).exists()), None)
        if first_file is None:
            return None
        parsed = await asyncio.to_thread(parse, self.path(first_file).read_bytes(), first_file, complete=True)
        if not parsed.rows:
            return None
        start = min(parsed.rows)
        async with self.engine.begin() as conn:
            moved = (
                await conn.execute(
                    text(
                        "UPDATE system SET coverage_start = :t WHERE id = :s AND coverage_start < :t RETURNING id"
                    ),
                    {"t": start, "s": self.system.id},
                )
            ).first()
            if moved is None:
                return None
            await conn.execute(
                text("""
                INSERT INTO setting (key, value, updated_by) VALUES ('registry_version', '1', 'system')
                ON CONFLICT (key) DO UPDATE SET value = to_jsonb((setting.value #>> '{}')::int + 1), updated_at = now()
            """)
            )
        logger.info("AWS Digi coverage moved to the server's first file", extra={"start": start.isoformat()})
        return start

    def kept_days(self) -> list[date]:
        """The days a copy is kept for (the share's listing, for the health page)."""
        try:
            names = os.listdir(self.folder)
        except OSError:
            return []
        return sorted(date.fromisoformat(n[:10]) for n in names if _NAME_RE.match(n))


def history_message(found: dict[str, Any]) -> str:
    counts = ", ".join(f"{n} {k}" for k, n in sorted(found["counts"].items())) or "nothing"
    parts = [f"fetched days: {counts}"]
    if found["no_file"]:
        parts.append(f"no file on the server: {day_ranges(found['no_file'])}")
    if found["failed"]:
        parts.append(f"failed (run again for them): {day_ranges(found['failed'])}")
    if found["coverage_moved_to"] is not None:
        parts.append(f"coverage now starts at the first file, {found['coverage_moved_to'].isoformat()}")
    return "; ".join(parts)
