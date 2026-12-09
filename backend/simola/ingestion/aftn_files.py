"""Reads every CDP's AFTN log (FR-ING-015), on the same share threads and schedule as the report logs.

- Every cycle: today's ``reports/AFTN.<date>.log``, and yesterday's for the first hours of the day, re-read only when
  its size or time changed. Each look at the folder is recorded (``aftn_file``), even when the file is unchanged or
  absent, so a report can be called "not sent" only when its time was covered by a read (E16, E17).
- The history is loaded by a reprocess job with the source "aftn" that an Admin starts (FR-ING-010).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from sqlalchemy import text

from simola import aftn
from simola.core.timeutil import day_start
from simola.ingestion.report_files import ReportFolderMissing
from simola.registry import Cdp, System

if TYPE_CHECKING:
    from simola.ingestion.cat3 import Cat3Ingestor

logger = logging.getLogger(__name__)


def source_name(system: System, cdp: Cdp) -> str:
    return f"{system.code}:{cdp.code}:aftn"


class AftnReader:
    def __init__(self, ingestor: Cat3Ingestor) -> None:
        self.ing = ingestor
        self._sig: dict[tuple[str, date], tuple[int, int]] = {}  # (CDP, day) -> (size, mtime) as last stored
        self._lock = asyncio.Lock()

    @property
    def system(self) -> System:
        return self.ing.system  # follows registry reloads

    def folder(self, cdp_code: str) -> Path:
        return self.ing.paths[cdp_code] / "reports"

    # ------------------------------------------------------------------ files
    def _stat_if_there(self, cdp_code: str, name: str) -> tuple[int, int] | None:
        folder = self.folder(cdp_code)
        try:
            st = (folder / name).stat()
        except FileNotFoundError:
            if not folder.is_dir():
                raise ReportFolderMissing(f"{cdp_code}: reports folder not readable") from None
            return None
        return (st.st_size, st.st_mtime_ns)

    async def _read(self, cdp_code: str, day: date) -> tuple[aftn.AftnParse, tuple[int, int]]:
        path = self.folder(cdp_code) / aftn.file_name_for(day)

        def _do() -> tuple[str, tuple[int, int]]:
            st = path.stat()
            return path.read_text(encoding="utf-8", errors="replace"), (st.st_size, st.st_mtime_ns)

        content, sig = await self.ing.on_share(cdp_code, _do)
        return await asyncio.to_thread(aftn.parse_text, content, day), sig

    async def _look(self, cdp: Cdp, day: date, now: datetime, *, force: bool) -> dict[str, Any]:
        """Reads one CDP's log of one day if it changed (always when ``force``), and records the look."""
        sig = await self.ing.on_share(
            cdp.code, partial(self._stat_if_there, cdp.code, aftn.file_name_for(day))
        )
        if sig is None:
            async with self._lock, self.ing.engine.begin() as conn:
                await aftn.mark_read(conn, self.system, cdp, day, found=False, messages=0, now=now)
            self._sig.pop((cdp.code, day), None)
            return {"file": False, "messages": 0, "new": 0, "warnings": 0}
        if not force and self._sig.get((cdp.code, day)) == sig:
            async with self._lock, self.ing.engine.begin() as conn:
                await aftn.touch(conn, cdp, day, now)
            return {"file": True, "messages": None, "new": 0, "warnings": 0}
        parsed, read_sig = await self._read(cdp.code, day)
        async with self._lock, self.ing.engine.begin() as conn:
            new = await aftn.store(conn, self.system, cdp, day, parsed, now)
        self._sig[(cdp.code, day)] = read_sig  # only after the messages are safely stored
        newest = max((m.filed_at for m in parsed.messages if m.filed_at is not None), default=None)
        return {
            "file": True,
            "messages": len(parsed.messages),
            "new": new,
            "warnings": parsed.warnings,
            "newest": newest,
        }

    async def _status(self, cdp: Cdp, **fields: Any) -> None:
        cols = ", ".join(fields)
        vals = ", ".join(f":{k}" for k in fields)
        sets = ", ".join(f"{k} = EXCLUDED.{k}" for k in fields)
        async with self.ing.engine.begin() as conn:
            await conn.execute(
                text(f"""
                INSERT INTO ingest_status (source, system_id, cdp_id, {cols}, updated_at)
                VALUES (:source, :system_id, :cdp_id, {vals}, now())
                ON CONFLICT (source) DO UPDATE SET {sets}, updated_at = now()
            """),
                {
                    "source": source_name(self.system, cdp),
                    "system_id": self.system.id,
                    "cdp_id": cdp.id,
                    **fields,
                },
            )

    # ------------------------------------------------------------------ live cycle
    async def cycle(self, now: datetime | None = None) -> dict[str, int]:
        """One pass over every CDP's AFTN logs. Returns new messages per CDP (-1 when the folder failed)."""
        now = now or datetime.now(UTC)
        results = await asyncio.gather(
            *(self._cycle_cdp(c, now) for c in self.system.cdps), return_exceptions=True
        )
        out: dict[str, int] = {}
        for cdp, res in zip(self.system.cdps, results, strict=True):
            if isinstance(res, BaseException):
                logger.error("AFTN cycle failed", extra={"cdp": cdp.code, "error": repr(res)})
                out[cdp.code] = -1
            else:
                out[cdp.code] = res
        keep = {now.date(), now.date() - timedelta(days=1)}
        self._sig = {k: v for k, v in self._sig.items() if k[1] in keep}
        return out

    async def _cycle_cdp(self, cdp: Cdp, now: datetime) -> int:
        new = warnings = 0
        newest: datetime | None = None
        try:
            if cdp.code not in self.ing.paths:
                raise ReportFolderMissing(f"{cdp.code}: no share path configured")
            for day in self.ing.days_to_scan(now):
                found = await self._look(cdp, day, now, force=False)
                new += found["new"]
                warnings += found["warnings"]
                if found.get("newest") is not None:
                    newest = found["newest"] if newest is None else max(newest, found["newest"])
            fields: dict[str, Any] = {
                "available": True,
                "last_attempt_at": now,
                "last_success_at": now,
                "last_error": None,
            }
            if newest is not None:
                fields["last_record_time"] = newest
            await self._status(cdp, **fields)
            if warnings:
                async with self.ing.engine.begin() as conn:
                    await conn.execute(
                        text(
                            "UPDATE ingest_status SET parse_warnings = parse_warnings + :w WHERE source = :s"
                        ),
                        {"w": warnings, "s": source_name(self.system, cdp)},
                    )
        except (OSError, TimeoutError) as exc:
            await self._status(cdp, available=False, last_attempt_at=now, last_error=str(exc)[:500])
            raise
        if new:
            logger.info("AFTN messages stored", extra={"cdp": cdp.code, "rows": new})
        return new

    # ------------------------------------------------------------------ reprocess (FR-ING-010)
    async def reprocess_day(self, day: date, now: datetime | None = None) -> dict[str, Any]:
        """Re-reads one UTC day's AFTN log from every CDP. Stored messages are kept; missing ones are added."""
        now = now or datetime.now(UTC)
        out: dict[str, Any] = {"day": day.isoformat(), "cdps": {}}
        if day_start(day) + timedelta(days=1) <= self.system.coverage_start:
            return out
        for cdp in self.system.cdps:
            if cdp.code not in self.ing.paths:
                raise ReportFolderMissing(f"{cdp.code}: no share path configured")
            found = await self._look(cdp, day, now, force=True)
            found.pop("newest", None)
            out["cdps"][cdp.code] = found
        return out
