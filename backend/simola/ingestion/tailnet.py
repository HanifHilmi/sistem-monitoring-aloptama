"""Which devices SIMOLA's own Tailscale calls online (FR-NET-005 point 8, D:AWOSNET).

A client PC of AWOS CAT.I stands in another network, on the same Tailscale as SIMOLA. Tailscale keeps a list of its
devices by itself, so nothing is asked of the PC: the worker reads that list from the socket file of SIMOLA's own
Tailscale and writes down, once a minute, whether the devices ticked in a topology are online. The worker isn't root,
and Tailscale lets such a caller read and change nothing.

Online means that the device is on and connected. It doesn't say that its programs work.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from simola import awosnet
from simola.core.timeutil import floor_minute
from simola.registry import System

logger = logging.getLogger("simola.ingestion.tailnet")
TIMEOUT_S = 10.0


async def read_status(socket: Path) -> dict[str, Any]:
    """Tailscale's own state and its list of devices."""
    transport = httpx.AsyncHTTPTransport(uds=str(socket))
    async with httpx.AsyncClient(transport=transport, timeout=TIMEOUT_S) as client:
        r = await client.get("http://local-tailscaled.sock/localapi/v0/status")
        r.raise_for_status()
        status: dict[str, Any] = r.json()
        return status


def online(status: Mapping[str, Any]) -> dict[str, bool]:
    """Whether each device is online, by its address. Empty while SIMOLA's own Tailscale isn't connected: its list is
    old then, and says nothing."""
    if status.get("BackendState") != "Running" or not (status.get("Self") or {}).get("Online"):
        return {}
    return {
        str(address): bool(peer.get("Online"))
        for peer in (status.get("Peer") or {}).values()
        for address in peer.get("TailscaleIPs") or []
    }


def rows_of(
    devices: Sequence[awosnet.Device], known: Mapping[str, bool], now: datetime
) -> list[dict[str, Any]]:
    """A row per device that is in the list. One that isn't was not measured."""
    out = []
    for d in devices:
        seen = [known[a] for a in d.addresses if a in known]
        if seen:
            up = any(seen)
            row = {"id": d.id, "up": up, "ms": None, "cause": None if up else "self", "before": None}
            out.append(row | {"time": floor_minute(now)})
    return out


class TailnetReader:
    def __init__(self, engine: AsyncEngine, socket: Path) -> None:
        self.engine = engine
        self.socket = socket
        self.failing = False

    async def cycle(self, systems: Sequence[System], now: datetime) -> int:
        """Stores this minute of every ticked device; returns how many there were."""
        async with self.engine.connect() as conn:
            plans = [await awosnet.plan(conn, s) for s in systems]
        devices = [d for p in plans for d in p.on_tailscale()]
        if not devices:
            return 0
        try:
            known = online(await read_status(self.socket))
        except (httpx.HTTPError, ValueError) as exc:
            if not self.failing:  # once, not every minute
                logger.warning("the list of Tailscale's devices can't be read", extra={"error": repr(exc)})
            self.failing = True
            return 0
        self.failing = False
        rows = rows_of(devices, known, now)
        if rows:
            async with self.engine.begin() as conn:
                await conn.execute(awosnet.INSERT, rows)
        return len(rows)
