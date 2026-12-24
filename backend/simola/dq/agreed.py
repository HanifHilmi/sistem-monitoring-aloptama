"""The agreed rules of a station, counted and then turned on together (FR-DQ-010, D:DQ-D9).

The values the Product Owner agreed ship with SIMOLA, one file per station in ``agreed_rules/`` (the same files
`simola import-rules` reads). ``review`` compares a list with the stored rules and says which ones wait for an Admin.
``count`` works out what the waiting ones would raise over the whole history: it runs the detection's own code
(dq/detect.py), month by month, and merges the hits in memory as a run merges them into the table, so it changes
nothing and gives the number a run gives. ``turn_on`` saves the rules of the chosen sensors, all or none.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from simola.core.timeutil import DAY, day_start
from simola.dq import detect, store
from simola.dq import rules as R
from simola.dq.rules_import import RulesDoc, plan
from simola.registry import Component, System

FILES = Path(__file__).parent / "agreed_rules"
# on: turned on; limit: on already, gets the agreed value; none: on with it; kept: an Admin's own later decision
Action = Literal["on", "limit", "none", "kept"]


class RulesChanged(Exception):
    """A rule was saved after the count the Admin looked at."""


@cache
def _lists() -> dict[str, RulesDoc]:
    docs = [RulesDoc.model_validate_json(p.read_text(encoding="utf-8")) for p in sorted(FILES.glob("*.json"))]
    return {d.system: d for d in docs}


def document(code: str) -> RulesDoc | None:
    """The station's agreed list, or None."""
    return _lists().get(code)


@dataclass(frozen=True)
class Item:
    """One agreed rule beside the stored one."""

    action: Action
    component_type: str
    field: str
    type: str
    site_id: int | None
    params: dict[str, Any]
    old: R.RuleRow | None

    @property
    def waiting(self) -> bool:
        return self.action in ("on", "limit")


def _action(old: R.RuleRow | None, params: dict[str, Any], agreed_on: date) -> Action:
    if old is None:
        return "on"
    if old.enabled and old.params == params:
        return "none"
    if not old.proposed and old.created_at.date() > agreed_on:
        return "kept"  # an Admin saved it since the agreement, on or off: that is the newer decision
    return "limit" if old.enabled else "on"


def review(system: System, doc: RulesDoc, rules: list[R.RuleRow]) -> list[Item]:
    """Every rule of the list, in its order."""
    agreed_on = doc.agreed_on or date.min
    return [
        Item(
            _action(s.old, s.params, agreed_on), s.component_type, s.field, s.type, s.site_id, s.params, s.old
        )
        for s in plan(system, doc, rules)
        if s.params is not None
    ]


def fingerprint(doc: RulesDoc, rules: Sequence[R.RuleRow]) -> str:
    """Changes with every saved, added or deleted rule and with the list: a count holds for one fingerprint."""
    state = [doc.model_dump(mode="json"), sorted((r.id, r.version) for r in rules)]
    return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()[:20]


# ------------------------------------------------------------------------------------------ the count
class Tally:
    """The detections of a count, merged as a run merges them into the table (detect._store), but in memory."""

    def __init__(self) -> None:
        self.found: dict[tuple[int, int], dict[int, R.Existing]] = defaultdict(
            dict
        )  # (rule, component) -> id -> it
        self._last = 0

    def add(
        self, rule: R.RuleRow, comp: Component, hits: list[R.Hit], window: tuple[int, int], lb: int
    ) -> None:
        mine = self.found[(rule.id, comp.id)]
        near = [e for e in mine.values() if e.end >= window[0] - lb and e.start <= window[1]]
        change = R.merge(rule.type, sorted(near, key=lambda e: e.start), hits, window)
        for i in change.deletes:
            del mine[i]
        for i, h in change.updates.items():
            mine[i] = R.Existing(i, h.start, h.end, "suspect", h.evidence)
        for h in change.inserts:
            self._last += 1
            mine[self._last] = R.Existing(self._last, h.start, h.end, "suspect", h.evidence)

    def drop_spiked(self, rule: R.RuleRow, comp: Component, spikes: list[R.Hit]) -> None:
        """The step suspects that turned out to be a spike's jump away or back (detect._drop_spiked_steps)."""
        mine = self.found[(rule.id, comp.id)]
        n = int(rule.params.get("window", 1))
        for i in [e.id for e in mine.values() if any(R.in_spike(e.start, e.end, s, n) for s in spikes)]:
            del mine[i]

    def of(self, rule_id: int) -> dict[int, list[R.Existing]]:
        """A rule's detections by component."""
        return {c: list(v.values()) for (r, c), v in self.found.items() if r == rule_id and v}


def as_turned_on(rules: list[R.RuleRow], items: Iterable[Item]) -> tuple[list[R.RuleRow], dict[int, Item]]:
    """The rules as they will be, and the waiting ones by their id (a missing rule gets one below zero)."""
    after = {r.id: r for r in rules}
    waiting: dict[int, Item] = {}
    for n, i in enumerate(items, start=1):
        if not i.waiting:
            continue
        rule = (
            replace(i.old, version=i.old.version + 1, params=i.params, enabled=True, proposed=False)
            if i.old
            else R.RuleRow(-n, i.component_type, i.field, i.type, False, 1, i.site_id, i.params, True)
        )
        after[rule.id] = rule
        waiting[rule.id] = i
    return list(after.values()), waiting


async def _count_month(
    conn: AsyncConnection,
    system: System,
    sensor: str,
    rules: list[R.RuleRow],
    only: set[int],
    window: tuple[int, int],
    tally: Tally,
) -> None:
    """One sensor type over one stretch of days, as detect.run goes through it."""
    a_m, b_m = window
    for rule in rules:
        if rule.type == "spatial" and rule.id in only and rule.component_type == sensor:
            lb = R.lookback(rule.type, rule.params)
            hits = await detect.spatial_hits(
                conn, system, sensor, rule.field, rule.params, detect.at(a_m - lb), detect.at(b_m)
            )
            comps = detect.reporting(system, sensor, rule.field)
            for site_id, found in hits.items():
                new = [h for h in found if R.is_new(rule.type, h, a_m)]
                tally.add(rule, comps[site_id], new, window, lb)
    for site in system.sites:
        for comp in site.components:
            if comp.type_code != sensor or comp.is_dcp:
                continue
            for f in detect.checked_fields(system, comp):
                here = [r for r in R.effective(rules, sensor, site.id, f) if r.type != "spatial"]
                chosen = detect.together(here, only)
                if not chosen:
                    continue
                lb = max(R.lookback(r.type, r.params) for r in chosen)
                per_rule, spikes = await detect.field_hits(conn, system, comp, f, chosen, window)
                for rule, new in per_rule:
                    tally.add(rule, comp, new, window, lb)
                    if rule.type == "step" and spikes:
                        tally.drop_spiked(rule, comp, spikes)


async def _withdrawn(
    conn: AsyncConnection, rules: list[R.RuleRow], waiting: dict[int, Item], tally: Tally
) -> dict[int, int]:
    """Open suspects that go when the rules are turned on, by rule: those of its earlier versions, and the steps of a
    rule that is on already which turn out to be spikes of a rule turned on now."""
    rows = (
        await conn.execute(
            text("""
        SELECT rule_id, component_id, start_at, end_at FROM dq_detection
        WHERE status = 'suspect' AND rule_id = ANY(:ids)
    """),
            {"ids": [r.id for r in rules if r.id > 0]},
        )
    ).all()
    out: dict[int, int] = defaultdict(int)
    by_id = {r.id: r for r in rules}
    for rule_id, comp_id, start, end in rows:
        rule = by_id[int(rule_id)]
        if rule.id in waiting:
            out[rule.id] += 1
        elif rule.type == "step":
            span = detect.minute_no(start), detect.minute_no(end)
            n = int(rule.params.get("window", 1))
            for i, item in waiting.items():
                if (item.type, item.component_type, item.field) != ("spike", rule.component_type, rule.field):
                    continue
                spikes = [R.Hit(e.start, e.end, e.evidence) for e in tally.of(i).get(int(comp_id), [])]
                out[i] += any(R.in_spike(*span, s, n) for s in spikes)
    return out


def _summary(
    system: System, sensor: str, waiting: dict[int, Item], tally: Tally, withdrawn: dict[int, int]
) -> dict[str, Any]:
    comps = {c.id: c for s in system.sites for c in s.components}
    marks: dict[str, int] = defaultdict(int)
    bad: set[tuple[int, int]] = set()  # (component, minute) that a confirmed suspect would make unavailable
    rules = []
    for i, item in waiting.items():
        if item.component_type != sensor:
            continue
        found = tally.of(i)
        for comp_id, detections in found.items():
            decides = any(f in comps[comp_id].mandatory for f in R.marked_fields(item.field, item.params))
            for d in detections:
                marks[detect.at(d.start).date().isoformat()] += 1
                if decides:
                    bad.update((comp_id, m) for m in range(d.start, d.end))
        rules.append(
            {
                "field": item.field,
                "type": item.type,
                "site": store.slug(system, item.site_id),
                "suspects": sum(len(v) for v in found.values()),
                "withdrawn": withdrawn.get(i, 0),
            }
        )
    return {"component_type": sensor, "rules": rules, "days": sorted(marks.items()), "minutes": len(bad)}


Progress = Callable[[float, str | None], Awaitable[None]]


async def count(
    engine: AsyncEngine, system: System, chunks: Sequence[tuple[date, date]], key: str, progress: Progress
) -> dict[str, Any]:
    """What the waiting rules would raise over these stretches of days, sensor by sensor in the list's order. Only
    reads. Raises RulesChanged when the rules are no longer the ones asked about."""
    doc = document(system.code)
    if doc is None:
        raise ValueError(f"{system.code} has no agreed rules")
    async with engine.connect() as conn:
        rules = await detect.load_rules(conn, system)
    if fingerprint(doc, rules) != key:
        raise RulesChanged("the rules changed before they were counted: count again")
    after, waiting = as_turned_on(rules, review(system, doc, rules))
    sensors = list(dict.fromkeys(i.component_type for i in waiting.values()))
    tallies = {}
    for n, sensor in enumerate(sensors):
        tally = tallies[sensor] = Tally()
        only = {i for i, item in waiting.items() if item.component_type == sensor}
        for k, (a, b) in enumerate(chunks, start=1):
            window = detect.minute_no(day_start(a)), detect.minute_no(day_start(b) + DAY)
            async with engine.connect() as conn:
                await _count_month(conn, system, sensor, after, only, window, tally)
            last = k == len(chunks)
            line = f"{sensor}: {sum(len(v) for i in only for v in tally.of(i).values())} suspect(s)"
            await progress((n + k / len(chunks)) / len(sensors), line if last else None)
    out = []
    async with engine.connect() as conn:
        for sensor in sensors:
            mine = {i: item for i, item in waiting.items() if item.component_type == sensor}
            gone = await _withdrawn(conn, after, mine, tallies[sensor])
            out.append(_summary(system, sensor, mine, tallies[sensor], gone))
    return {"key": key, "from": chunks[0][0].isoformat(), "to": chunks[-1][1].isoformat(), "sensors": out}


# ------------------------------------------------------------------------------------------ turning on
async def turn_on(
    conn: AsyncConnection,
    system: System,
    sensors: Iterable[str],
    key: str,
    *,
    actor: str,
    source_ip: str | None = None,
) -> tuple[list[int], int]:
    """Saves the waiting rules of these sensor types, turned on, in the caller's transaction: (their ids, the open
    suspects withdrawn). Raises RulesChanged when a rule was saved after the count with this key."""
    doc = document(system.code)
    if doc is None:
        raise ValueError(f"{system.code} has no agreed rules")
    # An Admin's save of one of these rules waits, or this waits for it.
    await conn.execute(
        text("SELECT id FROM dq_rule WHERE system_id = :s ORDER BY id FOR UPDATE"), {"s": system.id}
    )
    rules = await detect.load_rules(conn, system)
    if fingerprint(doc, rules) != key:
        raise RulesChanged("a rule changed after the count")
    chosen = set(sensors)
    ids: list[int] = []
    withdrawn = 0
    for i in review(system, doc, rules):
        if not i.waiting or i.component_type not in chosen:
            continue
        if i.old is None:
            ids.append(
                await store.create(
                    conn,
                    system,
                    component_type=i.component_type,
                    field=i.field,
                    type=i.type,
                    site_id=i.site_id,
                    params=i.params,
                    enabled=True,
                    actor=actor,
                    source_ip=source_ip,
                )
            )
        else:
            withdrawn += await store.save(
                conn,
                system,
                i.old,
                site_id=i.site_id,
                params=i.params,
                enabled=True,
                actor=actor,
                source_ip=source_ip,
            )
            ids.append(i.old.id)
    return ids, withdrawn
