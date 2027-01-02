"""Where the computer inside an AWOS's network hands in what it found there (FR-NET-005, D:AWOSNET).

Through the public address, with a key of this kind only. The answer is the list of devices to check and SIMOLA's time,
and nothing else: the program takes no commands. Without a session and without a cookie, so no CSRF token.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends

from simola import awosnet
from simola.api.deps import system_or_404
from simola.api.security import require_key
from simola.core.db import get_engine

router = APIRouter(
    prefix="/api/v1/systems/{code}/awos-network",
    tags=["integration"],
    dependencies=[Depends(require_key("awos-network"))],
)


@router.post("")
async def hand_in(code: str, body: awosnet.Message) -> dict[str, Any]:
    async with get_engine().begin() as conn:
        plan = await awosnet.plan(conn, await system_or_404(conn, code))
        now = datetime.now(UTC)
        await awosnet.store(conn, plan, body, now)
    return {"now": int(now.timestamp() * 1000), "devices": awosnet.orders(plan)}
