"""Loading a list of agreed validity rules from a file (FR-DQ-002), so nobody has to type them in one by one.

`simola import-rules <file.json> --actor <name> [--dry-run]` takes a JSON document that names its own station:

    {"system": "WIDB-CAT1", "note": "where the values come from",
     "rules": [{"component_type": "BARO", "field": "QNH", "type": "range", "params": {"min": 1000, "max": 1020}},
               {"component_type": "BARO", "field": "QNH", "type": "stuck", "params": {"minutes": 180}}, ...]}

- It never turns a rule on: a rule it adds is off and proposed, and a rule it changes stays off. Approving and
  turning on is an Admin's decision, in the screens (OPEN-08, dq/agreed.py).
- A rule that is on is left alone, also when the file has other values: changing it would withdraw its open
  suspects and check the whole history again. The report names it.
- Rules the file doesn't name stay as they are. A second run of the same file changes nothing.
- Everything is checked first, with the same rules as the Admin screens; one refusal stops the whole import and
  nothing is written. Every change is a new version and audited under ``actor``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.dq import detect, store
from simola.dq import rules as R
from simola.registry import System


class RuleEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")  # "enabled" too: the file can't turn a rule on

    component_type: str = Field(max_length=20)
    field: str = Field(max_length=40)  # AWS Digi's names are its server's own, up to 30 characters
    type: str = Field(max_length=20)
    params: dict[str, Any]
    site: str | None = Field(None, max_length=40)


class RulesDoc(BaseModel):
    model_config = ConfigDict(extra="forbid")

    system: str = Field(max_length=40)
    agreed_on: date | None = None  # the day the Product Owner agreed the values (FR-DQ-010)
    note: str | None = Field(None, max_length=500)
    rules: list[RuleEntry] = Field(min_length=1)


class RulesRefused(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


Action = Literal["added", "changed", "same", "on", "not_in_file"]


@dataclass(frozen=True)
class Step:
    """What the import does with one rule. ``old`` is the rule as stored, ``params`` what the file says."""

    action: Action
    component_type: str
    field: str
    type: str
    site_id: int | None
    old: R.RuleRow | None
    params: dict[str, Any] | None


def plan(system: System, doc: RulesDoc, rules: list[R.RuleRow]) -> list[Step]:
    """Every rule of the file, then the stored ones it doesn't name. Raises RulesRefused when any entry is
    refused."""
    if doc.system != system.code:
        raise RulesRefused([f"the file is for {doc.system}, not {system.code}"])
    problems: list[str] = []
    steps: list[Step] = []
    seen: set[tuple[str, str, str, int | None]] = set()
    for e in doc.rules:
        where = f"{e.component_type}:{e.field}:{e.type}" + (f" at {e.site}" if e.site else "")
        # The screens only send the right names; in a file a misspelled one would silently lose a limit.
        if unknown := sorted(set(e.params) - R.PARAMS.get(e.type, set(e.params))):
            problems.append(f"{where}: unknown parameter {', '.join(unknown)}")
            continue
        try:
            site_id, params = store.check(
                system,
                component_type=e.component_type,
                field=e.field,
                type=e.type,
                params=e.params,
                site=e.site,
            )
        except R.RuleError as exc:
            problems.append(f"{where}: {exc.code}")
            continue
        key = (e.component_type, e.field, e.type, site_id)
        if key in seen:
            problems.append(f"{where}: named twice")
            continue
        seen.add(key)
        old = store.find(rules, *key)
        action: Action = (
            "added" if old is None else "same" if old.params == params else "on" if old.enabled else "changed"
        )
        steps.append(Step(action, *key, old, params))
    if problems:
        raise RulesRefused(problems)
    for r in rules:
        key = (r.component_type, r.field, r.type, r.site_id)
        if key not in seen:
            steps.append(Step("not_in_file", *key, r, None))
    return steps


async def run_import(
    conn: AsyncConnection, system: System, doc: RulesDoc, *, actor: str, dry_run: bool = False
) -> list[Step]:
    """Checks every entry, then writes. A dry run only reads."""
    if not dry_run:
        # An Admin's save of one of these rules waits, or this waits for it.
        await conn.execute(
            text("SELECT id FROM dq_rule WHERE system_id = :s ORDER BY id FOR UPDATE"), {"s": system.id}
        )
    steps = plan(system, doc, await detect.load_rules(conn, system))
    if dry_run:
        return steps
    for s in steps:
        if s.params is None:
            continue
        if s.action == "added":
            await store.create(
                conn,
                system,
                component_type=s.component_type,
                field=s.field,
                type=s.type,
                site_id=s.site_id,
                params=s.params,
                enabled=False,
                proposed=True,
                actor=actor,
            )
        elif s.action == "changed" and s.old is not None:
            await store.save(
                conn,
                system,
                s.old,
                site_id=s.site_id,
                params=s.params,
                enabled=False,
                approve=False,
                actor=actor,
            )
    return steps


def _said(params: dict[str, Any]) -> str:
    def one(v: Any) -> str:
        if isinstance(v, list):
            return "/".join(one(x) for x in v)
        return f"{v:g}" if isinstance(v, int | float) else str(v)

    return ", ".join(f"{k} {one(v)}" for k, v in sorted(params.items()) if v is not None)


def report(system: System, steps: list[Step]) -> list[str]:
    """One line per rule that needs a look; the ones that are the same already are only counted."""
    out = []
    for s in steps:
        site = store.slug(system, s.site_id)
        name = f"{s.component_type}:{s.field}:{s.type}" + (f" at {site}" if site else "")
        was = _said(s.old.params) if s.old else ""
        new = _said(s.params) if s.params is not None else ""
        if s.action == "added":
            out.append(f"added (off)       {name}: {new}")
        elif s.action == "changed":
            out.append(f"changed (off)     {name}: {was} -> {new}")
        elif s.action == "on":
            out.append(f"ON, left alone    {name}: {was} (the file has: {new})")
        elif s.action == "not_in_file":
            out.append(f"not in the file   {name}: {was}, left as it is")
    return out


def counts(steps: list[Step]) -> dict[str, int]:
    names: tuple[Action, ...] = ("added", "changed", "same", "on", "not_in_file")
    return {n: sum(s.action == n for s in steps) for n in names}
