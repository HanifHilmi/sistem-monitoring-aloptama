"""The AWOS's own network, seen from inside it (FR-NET-005 to FR-NET-007, D:AWOSNET, docs/design/awos-network.md).

A small program on a computer inside that network pings the devices an Admin ticked in the topology, once a minute, and
hands the results in. What it is told to ping, and where a device stands, both come from the drawing:

- ``plan_of`` reads the drawing: which computer checks, which devices it checks, and which of them lie on the way to
  another. Only LAN cables and wireless LAN lines carry this network; serial cables, data radios and power don't.
- ``store`` keeps a minute per device. The first silent device on the way is the fault, what stands behind it is cut off
  with it, and when nothing answers at all the computer itself lost the network. That is decided once, by the drawing of
  that moment, so a later change to the drawing doesn't rewrite what happened.
- A minute without a row was not measured. It is never a device down, and no part of the share of time answered.

A device that SIMOLA's own Tailscale knows is not pinged at all: the worker writes down whether Tailscale calls it online
(``ingestion/tailnet.py``). It stands in the drawing by its Tailscale address.

None of this is part of SLA, OLA or laik operasi, and no other application gets it.
"""

from __future__ import annotations

import ipaddress
from collections import deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from itertools import takewhile
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import text as sql
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import equipment, network, topology
from simola.core.config import get_settings
from simola.core.timeutil import DAY, MINUTE, floor_minute
from simola.kpi import status
from simola.registry import System
from simola.topology import Check, Saved, Things

TAILSCALE = ipaddress.ip_network("100.64.0.0/10")  # the range Tailscale gives its devices
WAYS = ("cable", "wireless")  # the lines of a drawing that carry this network
FRESH = timedelta(minutes=3)  # a newest result older than this: not measured now
DEVICE_AFTER = 5  # minutes in a row without an answer before it is a problem (A5)
SILENT_AFTER = timedelta(minutes=10)  # the computer itself hasn't reported for this long
KEEP_LATE = timedelta(days=7)  # results may come this late, and no later
USUAL_MIN = 6 * 60  # minutes: a range from fewer says nothing
MAX_DEVICES = 60
MAX_ROUNDS = 60  # in one message

Cause = Literal["self", "before", "all"]


# ------------------------------------------------------------------------------------------ what the drawing says
@dataclass(frozen=True)
class Device:
    id: int  # the equipment's
    name: str
    icon: str
    mode: Check  # "alert" raises a problem, "quiet" doesn't
    cdp: str | None
    addresses: tuple[str, ...]  # the ones it can be asked at, for the computer that checks or for Tailscale
    via: Literal["computer", "tailscale"]
    area: str | None = None  # where the drawing puts it
    before: tuple[int, ...] = ()  # checked devices on every way to it, the one nearest the computer first
    group: int | None = (
        None  # the device that receives the last radio link on the way; none: cable all the way
    )
    over: str = "cable"  # how the last piece of the way goes, from the checked device before it


@dataclass(frozen=True)
class Plan:
    computer: equipment.Equipment | None = None  # the one that checks
    devices: tuple[Device, ...] = ()

    def by_id(self) -> dict[int, Device]:
        return {d.id: d for d in self.devices}

    def pinged(self) -> tuple[Device, ...]:
        return tuple(d for d in self.devices if d.via == "computer") if self.computer else ()

    def on_tailscale(self) -> tuple[Device, ...]:
        return tuple(d for d in self.devices if d.via == "tailscale")

    def behind(self, device_id: int) -> list[Device]:
        return [d for d in self.devices if device_id in d.before]


def off_limits() -> tuple[ipaddress.IPv4Network, ...]:
    return tuple(ipaddress.IPv4Network(n) for n in get_settings().forbidden_nets.split(",") if n)


def _ipv4(addresses: Iterable[str | None]) -> list[ipaddress.IPv4Address]:
    out = []
    for one in (a.strip() for each in addresses for a in (each or "").split(",")):
        try:
            out.append(ipaddress.IPv4Address(one))
        except ValueError:
            continue
    return list(dict.fromkeys(out))


def asked_at(
    addresses: Iterable[str | None], forbidden: Sequence[ipaddress.IPv4Network] = ()
) -> tuple[Literal["computer", "tailscale"], tuple[str, ...]] | None:
    """How a thing with these addresses can be checked, and at which of them. None: it has no address for it. A public
    one, or one in a range that is off limits, is never asked."""
    found = _ipv4(addresses)
    tail = tuple(str(a) for a in found if a in TAILSCALE)
    if tail:
        return "tailscale", tail
    inside = tuple(str(a) for a in found if a.is_private and not any(a in n for n in forbidden))
    return ("computer", inside) if inside else None


class _Ways:
    """The ways from one place of the drawing to every other, over the lines that carry the network. Two boxes of one
    piece of equipment are one place: a radio link drawn with both its ends is still one device."""

    def __init__(self, drawing: topology.Drawing) -> None:
        self.place = {
            n.id: f"e{n.equipment}" if n.equipment is not None else f"n{n.id}" for n in drawing.nodes
        }
        self.lines: dict[str, list[tuple[str, str]]] = {}
        for link in drawing.links:
            if link.type in WAYS:
                a, b = (self.place.get(x, f"n{x}") for x in (link.a, link.b))
                self.lines.setdefault(a, []).append((b, link.type))
                self.lines.setdefault(b, []).append((a, link.type))

    def reach(self, start: str, without: str | None = None) -> dict[str, tuple[int, str | None, str]]:
        """Every place that can be reached: how many lines away, from which place, and over which kind of line."""
        seen: dict[str, tuple[int, str | None, str]] = {start: (0, None, "")}
        todo = deque([start])
        while todo:
            at = todo.popleft()
            for to, kind in self.lines.get(at, []):
                if to not in seen and to != without:
                    seen[to] = (seen[at][0] + 1, at, kind)
                    todo.append(to)
        return seen


def _area_of(drawing: topology.Drawing, node: topology.Node) -> str | None:
    """The label of the smallest area a box stands in (its x and y are its middle)."""
    around = [
        a for a in drawing.areas if a.kind == "area" and a.x < node.x < a.x + a.w and a.y < node.y < a.y + a.h
    ]
    return min(around, key=lambda a: a.w * a.h).label if around else None


def plan_of(things: Things, saved: Saved | None, forbidden: Sequence[ipaddress.IPv4Network] = ()) -> Plan:
    """What is checked in a system, from its saved drawing."""
    if saved is None or not saved.checks:
        return Plan()
    drawing = topology.present(saved.drawing, things)
    boxes: dict[int, list[topology.Node]] = {}
    for n in drawing.nodes:
        if n.equipment is not None:
            boxes.setdefault(n.equipment, []).append(n)
    computer = next((i for i, c in saved.checks.items() if c == "from" and i in boxes), None)
    ways = _Ways(drawing)
    start = f"e{computer}"
    reach = ways.reach(start) if computer is not None else {}

    found: list[tuple[tuple[int, ...], Device]] = []
    for i, mode in saved.checks.items():
        asked = asked_at((n.address for n in boxes.get(i, [])), forbidden)
        if mode == "from" or asked is None or (asked[0] == "computer" and computer is None):
            continue
        item, first = things.items[i], boxes[i][0]
        found.append(
            (
                (reach.get(f"e{i}", (9_999,))[0], item.cdp is None, first.y, first.x, i),
                Device(
                    id=i,
                    name=item.name,
                    icon=first.icon,
                    mode=mode,
                    cdp=item.cdp,
                    addresses=asked[1],
                    via=asked[0],
                    area=_area_of(drawing, first),
                ),
            )
        )
    found.sort(key=lambda f: f[0])
    devices = [d for _, d in found][:MAX_DEVICES]
    checked = [d for d in devices if d.via == "computer" and f"e{d.id}" in reach]
    cut = {d.id: ways.reach(start, without=f"e{d.id}") for d in checked}
    out = []
    for d in devices:
        place = f"e{d.id}"
        if d not in checked:
            out.append(d)
            continue
        before = tuple(x.id for x in checked if x.id != d.id and place not in cut[x.id])
        # back along the shortest way: over radio since the checked device before it, and the last radio link's end
        over, group, passed = "cable", None, place
        own, at = True, place
        known = {f"e{x.id}": x.id for x in checked}
        while at != start:
            _, came_from, kind = reach[at]
            passed = at if at in known else passed
            if kind == "wireless":
                if own:
                    over = "wireless"
                group = known[passed]
                break
            own = own and came_from not in known
            at = came_from or start
        out.append(replace(d, before=before, group=group, over=over))
    return Plan(things.items[computer] if computer is not None else None, tuple(out))


async def plan(conn: AsyncConnection, system: System) -> Plan:
    saved = await topology.load(conn, system)
    if saved is None or not saved.checks:
        return Plan()
    return plan_of(Things(system, await equipment.load(conn, system)), saved, off_limits())


# ------------------------------------------------------------------------------------------ what is handed in
class Result(BaseModel):
    id: int
    up: bool
    ms: float | None = Field(None, ge=0, le=60_000)


# The computer's own clock, in milliseconds since 1970: any year up to 5138
Clock = Annotated[int, Field(ge=0, le=10**14)]


class Round(BaseModel):
    at: Clock
    results: list[Result] = Field(max_length=MAX_DEVICES)


class Message(BaseModel):
    version: str = Field("", max_length=20)  # the program's, for the log
    sent: Clock  # when the message left
    rounds: list[Round] = Field([], max_length=MAX_ROUNDS)


def causes(plan: Plan, up: Mapping[int, bool]) -> dict[int, tuple[Cause | None, int | None]]:
    """Why each device of one round didn't answer, and the device that took it along."""
    silent = {i for i, ok in up.items() if not ok}
    if len(up) > 1 and len(silent) == len(up):
        return dict.fromkeys(up, ("all", None))
    out: dict[int, tuple[Cause | None, int | None]] = {}
    for d in plan.devices:
        if d.id in silent:
            first = next((b for b in d.before if b in silent), None)
            out[d.id] = ("self", None) if first is None else ("before", first)
        elif d.id in up:
            out[d.id] = (None, None)
    return out


def minute_of(at: int, sent: int, now: datetime) -> datetime | None:
    """The minute a round was made, by SIMOLA's clock: as long before now as it was before the message left, by the
    computer's. So a wrong clock there does no harm. None: too long ago, or not yet."""
    age = timedelta(milliseconds=sent - at)
    return floor_minute(now - age) if timedelta(0) <= age <= KEEP_LATE else None


INSERT = sql("""
    INSERT INTO awos_minute (time, equipment_id, up, delay_ms, cause, before_id)
    VALUES (:time, :id, :up, :ms, :cause, :before) ON CONFLICT (equipment_id, time) DO NOTHING
""")


def rows_of(plan: Plan, message: Message, now: datetime) -> list[dict[str, Any]]:
    """A message as rows: only devices of the plan, and only minutes that can still be added."""
    known = {d.id for d in plan.pinged()}
    out: dict[tuple[datetime, int], dict[str, Any]] = {}
    for r in message.rounds:
        time = minute_of(r.at, message.sent, now)
        if time is None:
            continue
        results = {x.id: x for x in r.results if x.id in known}
        why = causes(plan, {i: x.up for i, x in results.items()})
        for i, x in results.items():
            cause, before = why[i]
            row = {
                "time": time,
                "id": i,
                "up": x.up,
                "ms": x.ms if x.up else None,
                "cause": cause,
                "before": before,
            }
            out.setdefault((time, i), row)
    return list(out.values())


async def store(conn: AsyncConnection, plan: Plan, message: Message, now: datetime) -> None:
    """Keeps the results. A minute that is there already stays as it is."""
    rows = rows_of(plan, message, now)
    if rows:
        await conn.execute(INSERT, rows)


def orders(plan: Plan) -> list[dict[str, Any]]:
    """What the computer is to check: names, and addresses it picks from its own network."""
    return [{"id": d.id, "name": d.name, "addresses": list(d.addresses)} for d in plan.pinged()]


# ------------------------------------------------------------------------------------------ the present state
LATEST = sql("""
    SELECT d.id, x.time, x.up, x.cause, x.before_id, x.delay_ms
    FROM unnest(CAST(:ids AS integer[])) AS d(id)
    JOIN LATERAL (
        SELECT * FROM awos_minute m WHERE m.equipment_id = d.id ORDER BY m.time DESC LIMIT 1
    ) x ON true
""")
# For devices that don't answer: the first silent minute since each last answered, and why its newest minutes were silent.
SINCE = sql("""
    SELECT d.id, (SELECT min(m.time) FROM awos_minute m
                  WHERE m.equipment_id = d.id AND m.time > coalesce(u.time, CAST(:back AS timestamptz))) AS since
    FROM unnest(CAST(:ids AS integer[])) AS d(id)
    LEFT JOIN LATERAL (
        SELECT m.time FROM awos_minute m
        WHERE m.equipment_id = d.id AND m.up AND m.time > CAST(:back AS timestamptz) ORDER BY m.time DESC LIMIT 1
    ) u ON true
""")
RECENT = sql("""
    SELECT d.id, x.cause FROM unnest(CAST(:ids AS integer[])) AS d(id)
    JOIN LATERAL (
        SELECT m.time, m.cause FROM awos_minute m WHERE m.equipment_id = d.id ORDER BY m.time DESC LIMIT :most
    ) x ON true ORDER BY d.id, x.time DESC
""")


@dataclass(frozen=True)
class Now:
    """What is known of a device at this moment."""

    state: str  # up | self | before | all | unknown (not measured now) | none (never measured)
    time: datetime | None = None
    delay_ms: float | None = None
    before_id: int | None = None
    since: datetime | None = None  # its first silent minute
    run: int = 0  # silent minutes in a row with this cause, counted up to DEVICE_AFTER


async def present(conn: AsyncConnection, devices: Sequence[Device], now: datetime) -> dict[int, Now]:
    if not devices:
        return {}
    rows = {r.id: r for r in await conn.execute(LATEST, {"ids": [d.id for d in devices]})}
    silent = [r.id for r in rows.values() if not r.up and now - r.time <= FRESH]
    since: dict[int, datetime] = {}
    recent: dict[int, list[str | None]] = {}
    if silent:
        found = await conn.execute(SINCE, {"ids": silent, "back": now - network.LOOK_BACK})
        since = {r.id: r.since for r in found}
        for r in await conn.execute(RECENT, {"ids": silent, "most": DEVICE_AFTER}):
            recent.setdefault(r.id, []).append(r.cause)

    def of(d: Device) -> Now:
        r = rows.get(d.id)
        if r is None:
            return Now("none")
        if now - r.time > FRESH:
            return Now("unknown", r.time)
        if r.up:
            return Now("up", r.time, r.delay_ms)
        run = sum(1 for _ in takewhile(lambda cause: cause == r.cause, recent[d.id]))
        return Now(r.cause, r.time, None, r.before_id, since[d.id], run)

    return {d.id: of(d) for d in devices}


def newest(states: Mapping[int, Now], devices: Sequence[Device]) -> datetime | None:
    return max((t for d in devices if (t := states[d.id].time) is not None), default=None)


# ------------------------------------------------------------------------------------------ the period
TOTALS = sql("""
    SELECT equipment_id AS id,
           CAST(floor(extract(epoch FROM time - CAST(:a AS timestamptz)) / 86400) AS integer) AS day,
           count(*) AS measured, count(*) FILTER (WHERE up) AS up, min(time) AS first, max(time) AS last
    FROM awos_minute WHERE equipment_id = ANY(:ids) AND time >= :a AND time < :b GROUP BY 1, 2 ORDER BY 1, 2
""")
STRETCHES = sql("""
    SELECT id, cause, before_id, min(time) AS first, max(time) AS last FROM (
        SELECT equipment_id AS id, time, cause, before_id,
               time - row_number() OVER (PARTITION BY equipment_id, cause, before_id ORDER BY time)
                      * INTERVAL '1 minute' AS run
        FROM awos_minute WHERE equipment_id = ANY(:ids) AND time >= :a AND time < :b AND NOT up
    ) d GROUP BY id, cause, before_id, run ORDER BY first
""")
GAPS = sql("""
    SELECT id, before, time FROM (
        SELECT equipment_id AS id, time, lag(time) OVER (PARTITION BY equipment_id ORDER BY time) AS before
        FROM awos_minute WHERE equipment_id = ANY(:ids) AND time >= :a AND time < :b
    ) g WHERE time - before > INTERVAL '1 minute' ORDER BY time
""")
USUAL = sql("""
    SELECT equipment_id AS id, count(*) AS n,
           percentile_cont(ARRAY[0.1, 0.9]) WITHIN GROUP (ORDER BY delay_ms) AS ms
    FROM awos_minute WHERE equipment_id = ANY(:ids) AND time >= :a AND time < :b AND delay_ms IS NOT NULL
    GROUP BY 1
""")


@dataclass
class _Period:
    start: datetime
    end: datetime
    totals: dict[int, list[Any]] = field(default_factory=dict)
    stretches: dict[int, list[Any]] = field(default_factory=dict)
    gaps: dict[int, list[Any]] = field(default_factory=dict)
    usual: dict[int, list[float]] = field(default_factory=dict)


async def _by_device(conn: AsyncConnection, query: Any, params: dict[str, Any]) -> dict[int, list[Any]]:
    out: dict[int, list[Any]] = {}
    for r in await conn.execute(query, params):
        out.setdefault(r.id, []).append(r)
    return out


def strip(p: _Period, device_id: int) -> list[dict[str, Any]]:
    """What isn't "answered" in a device's strip of minutes: its silence, with the cause, and what wasn't measured."""
    mine = p.totals.get(device_id)
    if not mine:
        return [{"kind": "off", "from": p.start, "to": p.end, "before": None}]
    first, last = mine[0].first, mine[-1].last
    out = [
        {"kind": r.cause, "from": r.first, "to": min(r.last + MINUTE, p.end), "before": r.before_id}
        for r in p.stretches.get(device_id, [])
    ]
    off = [(g.before + MINUTE, g.time) for g in p.gaps.get(device_id, [])]
    off += [(p.start, first)] if first > p.start else []
    off += [(last + MINUTE, p.end)] if last + MINUTE < p.end else []
    out += [{"kind": "off", "from": a, "to": b, "before": None} for a, b in off]
    return sorted(out, key=lambda r: r["from"])


# ------------------------------------------------------------------------------------------ the page
def simola_side(cdp: Mapping[str, Any], sources: Iterable[Mapping[str, Any]]) -> str:
    """How SIMOLA itself sees a CDP, over the station's LAN: gets its data, reaches it, or doesn't."""
    if (cdp.get("contact") or {}).get("state") == "lost" or cdp["reachability"] == "unreachable":
        return "lost"
    source = next((s for s in sources if s["cdp"] == cdp["code"]), None)
    if source is not None and not source["available"]:
        return "lost"
    if cdp["data_flow"] == "producing":
        return "data"
    return "unknown" if cdp["reachability"] == "unknown" else "answers"


async def _system_view(
    conn: AsyncConnection, system: System, p: Plan, period: network.Period, now: datetime
) -> dict[str, Any]:
    states = await present(conn, p.devices, now)
    last = newest(states, p.devices)
    start, end = network.span(period, now, last)
    ids = [d.id for d in p.devices]
    at = {"ids": ids, "a": start, "b": end}
    span = _Period(start, end, totals=await _by_device(conn, TOTALS, at))
    if period != "30d":  # 30 days are shown by day
        span.stretches = await _by_device(conn, STRETCHES, at)
        span.gaps = await _by_device(conn, GAPS, at)
    usual = await conn.execute(USUAL, {"ids": ids, "a": end - network.USUAL_DAYS * DAY, "b": end})
    span.usual = {r.id: r.ms for r in usual if r.n >= USUAL_MIN}
    pinged = p.pinged()
    reported = newest(states, pinged)
    first = (
        await conn.execute(
            sql("SELECT min(time) FROM awos_minute WHERE equipment_id = ANY(:ids)"), {"ids": ids}
        )
    ).scalar_one()

    def device_view(d: Device) -> dict[str, Any]:
        s, mine = states[d.id], span.totals.get(d.id, [])
        by_day: dict[int, Any] = {r.day: r for r in mine}
        return {
            "id": d.id,
            "name": d.name,
            "icon": d.icon,
            "cdp": d.cdp,
            "via": d.via,
            "alert": d.mode == "alert",
            "area": d.area,
            "group": d.group,
            "over": d.over,
            "before": list(d.before),
            "state": s.state,
            "since": s.since,
            "cut_by": s.before_id,
            "delay_ms": None if s.delay_ms is None else round(s.delay_ms, 1),
            "usual_ms": [round(v, 1) for v in span.usual[d.id]] if d.id in span.usual else None,
            "measured": sum(r.measured for r in mine),
            "up": sum(r.up for r in mine),
            **(
                {
                    "runs": [],
                    "days": [
                        {
                            "day": (start + i * DAY).date(),
                            "measured": by_day[i].measured if i in by_day else 0,
                            "up": by_day[i].up if i in by_day else 0,
                        }
                        for i in range(30)
                    ],
                }
                if period == "30d"
                else {"runs": strip(span, d.id)}
            ),
        }

    out: dict[str, Any] = {
        "system": system.code,
        "from": start,
        "to": end,
        "measuring_since": first,
        "computer": None,
        "devices": [device_view(d) for d in p.devices],
        "cdps": [],
    }
    if p.computer is not None and pinged:
        reporting = reported is not None and now - reported <= FRESH
        out["computer"] = {
            "id": p.computer.id,
            "name": p.computer.name,
            # none: it has never handed anything in
            "state": "none" if reported is None else "reporting" if reporting else "silent",
            "since": None if reporting or reported is None else reported + MINUTE,
        }
        watched = [d for d in pinged if d.cdp is not None]
        if watched:
            st = await status.system_status(conn, system, now)
            seen = {c["code"]: simola_side(c, st["ingestion"]) for c in st["cdps"]}
            out["cdps"] = [{"id": d.id, "code": d.cdp, "simola": seen.get(d.cdp or "")} for d in watched]
    return out


async def view(
    conn: AsyncConnection, systems: Sequence[System], period: network.Period, now: datetime
) -> dict[str, Any]:
    """Every system of which something is checked: for the page of their topology."""
    plans = [(s, await plan(conn, s)) for s in systems]
    return {
        "as_of": now,
        "period": period,
        "systems": [await _system_view(conn, s, p, period, now) for s, p in plans if p.devices],
    }


# ------------------------------------------------------------------------------------------ Problems panel
# The items that say SIMOLA itself can't get at a CDP; the other side tells more about them (A4). Of two about the same
# CDP the first kind gets the sentence.
CUT_OFF = ("cdp_unreachable", "source_unavailable")


def explain(problems: list[dict[str, Any]], plan: Plan, states: Mapping[int, Now]) -> set[str]:
    """Adds to the item about a CDP that SIMOLA doesn't reach whether it answers inside the AWOS network, and returns
    the CDPs such an item is about."""
    sides = {d.cdp: states[d.id].state for d in plan.pinged() if d.cdp is not None}
    told: set[str] = set()
    for code in CUT_OFF:
        for p in problems:
            cdp = p["params"].get("cdp")
            if p["code"] != code or cdp is None or cdp in told or plan.computer is None:
                continue
            told.add(cdp)
            if sides.get(cdp) in ("up", "self", "before"):
                inside = "answers" if sides[cdp] == "up" else "silent"
                p["params"] |= {"inside": inside, "pc": plan.computer.name}
    return told


def found(
    plan: Plan, states: Mapping[int, Now], told: set[str], now: datetime, link: str
) -> list[dict[str, Any]]:
    """What this network adds to the Problems panel. ``link``: where it is shown, under the system's topology."""
    pinged = plan.pinged()
    last = newest(states, pinged)
    if plan.computer is None or last is None:  # it has never reported: nothing is known, and nothing is wrong
        return []

    def item(code: str, severity: str, since: datetime | None, **params: Any) -> dict[str, Any]:
        return {"code": code, "severity": severity, "link": link, "params": {"since": since} | params}

    if now - last > SILENT_AFTER:
        return [item("awos_pc_silent", "minor", last + MINUTE, pc=plan.computer.name)]
    out = []
    lost = [states[d.id] for d in pinged if states[d.id].state == "all" and states[d.id].since is not None]
    if lost and max(s.run for s in lost) >= DEVICE_AFTER:
        begun = max(s.since for s in lost if s.since is not None)
        out.append(item("awos_all_silent", "major", begun, pc=plan.computer.name))
    for d in pinged:
        s, along = states[d.id], [x for x in plan.behind(d.id) if states[x.id].state == "before"]
        wanted = d.mode == "alert" or any(x.mode == "alert" for x in along)
        if s.state != "self" or s.run < DEVICE_AFTER or not wanted or d.cdp in told:
            continue
        code = "awos_cdp_silent" if d.cdp else "awos_cut_off" if along else "awos_device_silent"
        more = {"names": ", ".join(x.name for x in along)} if along and not d.cdp else {}
        out.append(item(code, "major", s.since, device=d.name, pc=plan.computer.name, **more))
    return out


async def add_problems(
    conn: AsyncConnection, system: System, problems: list[dict[str, Any]], now: datetime
) -> None:
    """FR-DSH-010, for signed-in users."""
    p = await plan(conn, system)
    if p.pinged():
        states = await present(conn, p.pinged(), now)
        problems += found(
            p, states, explain(problems, p, states), now, f"/systems/{system.code}/topology#awos-net"
        )
