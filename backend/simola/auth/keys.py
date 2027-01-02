"""Keys of other applications that read SIMOLA (FR-INT-001, D:KEY).

An Admin makes a key; it is shown once and only its SHA-256 is stored, like a session's token. It is random and long,
so a plain hash is enough. Each key is for one thing (``Scope``) and can change nothing. It is sent as
``Authorization: Bearer simola_...``; a key that was turned off is refused at once.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.auth.sessions import token_hash

# What a key is for: reading every component's calibration and records; reading the AWOS reports and whether AFTN sends
# them; or handing in what a computer inside the AWOS's network found there (FR-NET-005)
Scope = Literal["components", "reports", "awos-network"]
PREFIX = "simola_"
MAX_LENGTH = 200
TOUCH_EVERY = timedelta(minutes=1)  # last_used_at is refreshed at most this often


@dataclass(frozen=True)
class ApplicationKey:
    id: int
    name: str
    scope: str


def new_secret() -> str:
    return PREFIX + secrets.token_urlsafe(32)


def bearer(authorization: str | None) -> str | None:
    """The SIMOLA key in an ``Authorization`` header, or None: any other content is not one of ours."""
    scheme, _, value = (authorization or "").partition(" ")
    value = value.strip()
    return value if scheme.lower() == "bearer" and value.startswith(PREFIX) else None


async def lookup(conn: AsyncConnection, secret: str, scope: Scope, now: datetime) -> ApplicationKey | None:
    """The key in use behind a secret, or None. Notes when it was last used for what it may read; a request it is
    refused for doesn't count, so "in use" on the screen means the application gets its answer."""
    if len(secret) > MAX_LENGTH:
        return None
    row = (
        (
            await conn.execute(
                text("""
        SELECT id, name, scope, last_used_at FROM application_key WHERE token_hash = :h AND revoked_at IS NULL
    """),
                {"h": token_hash(secret)},
            )
        )
        .mappings()
        .first()
    )
    if row is None:
        return None
    last = row["last_used_at"]
    if row["scope"] == scope and (last is None or now - last >= TOUCH_EVERY):
        await conn.execute(
            text("UPDATE application_key SET last_used_at = :now WHERE id = :id"),
            {"now": now, "id": row["id"]},
        )
    return ApplicationKey(row["id"], row["name"], row["scope"])
