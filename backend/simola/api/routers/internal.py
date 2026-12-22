"""Viewer-level diagnostics (FR-ADM-004): signed-in Viewers and Admins only (R2.1). It is the only place
infrastructure details appear."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.api.deps import system_or_404, systems
from simola.api.security import require_viewer
from simola.core.config import get_settings
from simola.core.db import connection
from simola.dq import drift
from simola.kpi import status
from simola.registry import System

router = APIRouter(prefix="/api/v1/internal", tags=["internal"], dependencies=[Depends(require_viewer)])


@router.get("/health")
async def internal_health(conn: AsyncConnection = Depends(connection)) -> dict[str, Any]:
    settings = get_settings()
    now = datetime.now(UTC)
    workers = (
        (
            await conn.execute(
                text("SELECT worker, version, leader, last_beat FROM worker_heartbeat ORDER BY worker")
            )
        )
        .mappings()
        .all()
    )
    backups = (
        (
            await conn.execute(
                text(
                    "SELECT started_at, finished_at, ok, size_bytes, file_name, message FROM backup_run "
                    "ORDER BY started_at DESC LIMIT 5"
                )
            )
        )
        .mappings()
        .all()
    )
    jobs = (
        (
            await conn.execute(
                text(
                    "SELECT id, type, status, progress, message, created_at, started_at, finished_at FROM job "
                    "ORDER BY id DESC LIMIT 10"
                )
            )
        )
        .mappings()
        .all()
    )
    db_size = (await conn.execute(text("SELECT pg_database_size(current_database())"))).scalar_one()
    systems_out = []
    for system in await systems(conn):
        st = await status.system_status(conn, system, now)

        # A fetched system (WIDB) keeps its copies under fetch_root and is reached at its web page (FR-ING-016).
        def root(cdp: str | None, system: System = system) -> str | None:
            if system.fetched:
                return f"{settings.fetch_root}/{system.code}/{cdp}" if cdp else None
            return settings.cdp_paths.get(cdp or "")

        def address(cdp: str, system: System = system) -> str | None:
            if system.fetched:
                return settings.fetch_urls.get(f"{system.code}:{cdp}")
            return settings.cdp_addresses.get(cdp)

        systems_out.append(
            {
                "code": system.code,
                "source": system.source,
                "ingestion": [
                    {
                        **{k: v for k, v in src.items() if not k.startswith("_")},
                        "last_error": src["_error"],
                        "path": root(src["cdp"]),
                    }
                    for src in st["ingestion"]
                ],
                **{
                    f"{kind}_files": [
                        {**src, "path": f"{root(src['cdp'])}/{folder}" if root(src["cdp"]) else None}
                        for src in await status.file_sources(conn, system, now, source)
                    ]
                    for kind, source, folder in (
                        ("alarm", "alarms", "alarm"),
                        ("report", "reports", "reports"),
                        ("aftn", "aftn", "reports"),
                    )
                    if kind != "aftn" or system.aftn
                },
                # the web page of each fetched CDP: last fetch, its age, and the last error
                **(
                    {"fetch": await status.file_sources(conn, system, now, "fetch")} if system.fetched else {}
                ),
                "cdps": [{**c, "address": address(c["code"])} for c in st["cdps"]],
            }
        )
    return {
        "generated_at": now,
        "version": settings.version,
        "environment": settings.environment,
        "probe_method": "tcp:" + ",".join(str(p) for p in settings.probe_ports),
        "workers": [dict(w) for w in workers],
        "database": {"size_bytes": int(db_size)},
        "backups": [dict(b) for b in backups],
        "jobs": [dict(j) for j in jobs],
        "systems": systems_out,
    }


@router.get("/systems/{code}/drift")
async def site_drift(code: str, conn: AsyncConnection = Depends(connection)) -> dict[str, Any]:
    """FR-DQ-009: each sensor's daily offset from the system's other sites over a year, with the limit, the warnings
    and the calibrations. No fields when no spatial rule has a drift limit."""
    return await drift.view(conn, await system_or_404(conn, code))
