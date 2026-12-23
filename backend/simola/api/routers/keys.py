"""Admin area: the keys of other applications (FR-INT-001, D:KEY). Every change is audited in its transaction."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.api.deps import ApiError
from simola.api.security import client_ip, csrf, require_admin
from simola.auth import audit, keys
from simola.auth.sessions import Principal, token_hash
from simola.core.config import get_settings
from simola.core.db import get_engine

router = APIRouter(
    prefix="/api/v1/admin/keys", tags=["admin"], dependencies=[Depends(require_admin), Depends(csrf)]
)

# Never the hash: a key can only be replaced, not read back.
COLUMNS = """k.id, k.name, k.scope, k.created_at, coalesce(c.display_name, k.created_by) AS created_by,
    k.last_used_at, k.revoked_at, coalesce(r.display_name, k.revoked_by) AS revoked_by"""
FROM = """application_key k LEFT JOIN app_user c ON c.username = k.created_by
    LEFT JOIN app_user r ON r.username = k.revoked_by"""


class NewKey(BaseModel):
    name: str = Field(max_length=60)
    scope: keys.Scope


async def _key(conn: AsyncConnection, key_id: int) -> dict[str, Any]:
    row = (
        (await conn.execute(text(f"SELECT {COLUMNS} FROM {FROM} WHERE k.id = :id"), {"id": key_id}))
        .mappings()
        .first()
    )
    if row is None:
        raise ApiError(404, "key_not_found", "no such key")
    return dict(row)


@router.get("")
async def list_keys() -> dict[str, Any]:
    """Keys in use first, newest first, then the ones that were turned off. ``open_access``: some address may still
    read the latest reports without a key (SIMOLA_REPORTS_OPEN_TO); which one is not shown."""
    async with get_engine().connect() as conn:
        rows = (
            await conn.execute(
                text(f"""
            SELECT {COLUMNS} FROM {FROM}
            ORDER BY k.revoked_at IS NOT NULL, coalesce(k.revoked_at, k.created_at) DESC, k.id DESC
        """)
            )
        ).mappings()
        settings = get_settings()
        return {
            "keys": [dict(r) for r in rows],
            "open_access": bool(settings.reports_open_to),
            "environment": settings.environment,
        }


@router.post("", status_code=201)
async def create_key(
    body: NewKey, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    """Makes a key. Its secret is in this answer only."""
    name = " ".join(body.name.split())
    if not name:
        raise ApiError(422, "name_required", "a key needs a name")
    secret = keys.new_secret()
    try:
        async with get_engine().begin() as conn:
            key_id = await conn.scalar(
                text("""
                INSERT INTO application_key (name, scope, token_hash, created_by)
                VALUES (:n, :s, :h, :by) RETURNING id
            """),
                {"n": name, "s": body.scope, "h": token_hash(secret), "by": admin.username},
            )
            await audit.record(
                conn,
                "key_created",
                actor=admin.username,
                entity_type="key",
                entity_id=name,
                after={"name": name, "scope": body.scope},
                source_ip=client_ip(request),
            )
            key = await _key(conn, int(key_id))
    except IntegrityError as exc:
        raise ApiError(409, "name_taken", "a key in use already has this name") from exc
    return {"key": key, "secret": secret}


@router.post("/{key_id}/revoke")
async def revoke_key(
    key_id: int, request: Request, admin: Principal = Depends(require_admin)
) -> dict[str, Any]:
    """Turns a key off, for good and at once. Turning it off again changes nothing."""
    async with get_engine().begin() as conn:
        done = await conn.scalar(
            text("""
            UPDATE application_key SET revoked_at = now(), revoked_by = :by
            WHERE id = :id AND revoked_at IS NULL RETURNING id
        """),
            {"by": admin.username, "id": key_id},
        )
        key = await _key(conn, key_id)
        if done is not None:
            await audit.record(
                conn,
                "key_revoked",
                actor=admin.username,
                entity_type="key",
                entity_id=key["name"],
                before={"scope": key["scope"], "last_used_at": key["last_used_at"]},
                source_ip=client_ip(request),
            )
        return key
