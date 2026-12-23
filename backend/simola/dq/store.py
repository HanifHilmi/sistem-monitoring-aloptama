"""Checking and writing validity rules, for the Admin screens and `simola import-rules` alike (FR-DQ-002).

A change is a new version, and the undecided suspects of the versions before it go. Every write is audited in the
same transaction. Running the rule over the history afterwards is up to the caller.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.auth import audit
from simola.dq import detect
from simola.dq import rules as R
from simola.registry import System


def slug(system: System, site_id: int | None) -> str | None:
    return next((s.slug for s in system.sites if s.id == site_id), None) if site_id is not None else None


def check(
    system: System,
    *,
    component_type: str,
    field: str,
    type: str,
    params: dict[str, Any],
    site: str | None = None,
) -> tuple[int | None, dict[str, Any]]:
    """(site id or None, normalized parameters), or RuleError with a code the screens translate."""
    comps = [(s, c) for s in system.sites for c in s.components if c.type_code == component_type]
    if not comps or all(c.is_dcp for _, c in comps):
        raise R.RuleError("component_type_not_found", "unknown component type")
    owners = [s for s, c in comps if field in c.fields]
    if not owners:
        raise R.RuleError("unknown_field", "this component does not report this field")
    if system.fields[field].is_text or field in detect.SKIP_FIELDS:
        raise R.RuleError("text_field", "rules work on numeric measurements only")
    if type == "spatial":
        # One rule for all of the sites: it compares them with each other (FR-DQ-001).
        if field not in R.SPATIAL_FIELDS:
            raise R.RuleError("spatial_field", "this measurement differs between sites by nature")
        if len(owners) < R.SPATIAL_SITES:
            raise R.RuleError("spatial_needs_sites", "comparing takes three sites that report the field")
        if site:
            raise R.RuleError("spatial_all_sites", "a spatial rule covers all sites together")
    site_id = None
    if site:
        owner = next((s for s in owners if s.slug == site), None)
        if owner is None:
            raise R.RuleError("site_has_no_field", "that site does not report this field")
        site_id = owner.id
    normalized = R.normalize(type, params)
    second = normalized.get("with")
    if second is not None:
        # The second field of a stuck rule: another measurement of the same sensor, wherever the rule applies.
        where = [c for s, c in comps if field in c.fields and (site_id is None or s.id == site_id)]
        numeric = second in system.fields and not system.fields[second].is_text
        if (
            second == field
            or not numeric
            or second in detect.SKIP_FIELDS
            or any(second not in c.fields for c in where)
        ):
            raise R.RuleError("invalid_second_field", "the second field is not one of this sensor's")
    if normalized.get("drift") is not None and field not in R.DRIFT_FIELDS:
        raise R.RuleError("drift_field", "drift is watched on temperature, humidity and QNH only")
    return site_id, normalized


def find(
    rules: list[R.RuleRow], component_type: str, field: str, type: str, site_id: int | None
) -> R.RuleRow | None:
    """The rule of this kind for this field and scope: there is at most one."""
    return next(
        (
            r
            for r in rules
            if (r.component_type, r.field, r.type, r.site_id) == (component_type, field, type, site_id)
        ),
        None,
    )


def audit_view(system: System, site_id: int | None, params: dict[str, Any], enabled: bool) -> dict[str, Any]:
    return {"site": slug(system, site_id), "params": params, "enabled": enabled}


async def _add_version(
    conn: AsyncConnection,
    rule_id: int,
    version: int,
    site_id: int | None,
    params: dict[str, Any],
    enabled: bool,
    actor: str,
) -> None:
    await conn.execute(
        text("""
        INSERT INTO dq_rule_version (rule_id, version, site_id, params, enabled, created_by)
        VALUES (:id, :v, :site, CAST(:p AS jsonb), :on, :by)
    """),
        {
            "id": rule_id,
            "v": version,
            "site": site_id,
            "p": json.dumps(params),
            "on": enabled,
            "by": actor,
        },
    )


async def create(
    conn: AsyncConnection,
    system: System,
    *,
    component_type: str,
    field: str,
    type: str,
    site_id: int | None,
    params: dict[str, Any],
    enabled: bool,
    actor: str,
    proposed: bool = False,
    source_ip: str | None = None,
) -> int:
    rule_id = int(
        await conn.scalar(
            text("""
            INSERT INTO dq_rule (system_id, component_type_code, field_code, type, proposed)
            VALUES (:s, :t, :f, :ty, :pr) RETURNING id
        """),
            {"s": system.id, "t": component_type, "f": field, "ty": type, "pr": proposed},
        )
    )
    await _add_version(conn, rule_id, 1, site_id, params, enabled, actor)
    await audit.record(
        conn,
        "rule_created",
        actor=actor,
        entity_type="rule",
        entity_id=f"{rule_id} {component_type}:{field}:{type}",
        after=audit_view(system, site_id, params, enabled) | ({"proposed": True} if proposed else {}),
        source_ip=source_ip,
    )
    return rule_id


async def save(
    conn: AsyncConnection,
    system: System,
    old: R.RuleRow,
    *,
    site_id: int | None,
    params: dict[str, Any],
    enabled: bool,
    actor: str,
    approve: bool = True,
    source_ip: str | None = None,
) -> int:
    """A new version of ``old``, whose row the caller has locked; returns how many open suspects were withdrawn.
    With ``approve`` a proposed rule counts as reviewed from now on, as a save in the screens does (OPEN-08)."""
    before = audit_view(system, old.site_id, old.params, old.enabled)
    after = audit_view(system, site_id, params, enabled)
    await _add_version(conn, old.id, old.version + 1, site_id, params, enabled, actor)
    if approve:
        await conn.execute(text("UPDATE dq_rule SET proposed = false WHERE id = :id"), {"id": old.id})
    # The new version replaces the old ones: their undecided suspects go (decided ones keep their version and, when
    # confirmed, keep counting). Turning a rule off withdraws its suspects the same way.
    withdrawn = len(
        (
            await conn.execute(
                text("""
            DELETE FROM dq_detection WHERE rule_id = :id AND status = 'suspect' AND rule_version <= :v
            RETURNING id
        """),
                {"id": old.id, "v": old.version},
            )
        ).all()
    )
    changed_before, changed_after = audit.diff(before, after)
    if withdrawn:
        changed_after["withdrawn_suspects"] = withdrawn
    await audit.record(
        conn,
        "rule_changed",
        actor=actor,
        entity_type="rule",
        entity_id=f"{old.id} {old.component_type}:{old.field}:{old.type}",
        before=changed_before or {"proposed": True},
        after=changed_after or {"proposed": False},
        source_ip=source_ip,
    )
    return withdrawn
