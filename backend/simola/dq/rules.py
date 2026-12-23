"""Validity rules (FR-DQ-001..003): range, step, stuck, spike and spatial over minute values. Pure functions.

Minutes are whole minutes since the Unix epoch, ascending, and only minutes with a value are given: a missing value
never fires a rule, and a missing minute ends a stuck run or a spatial stretch and is never compared by a step rule.
Inside a spike it does not count: the spike runs from the jump away until the value is back (FR-DQ-001.1).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from statistics import median
from typing import Any

RULE_TYPES = ("range", "step", "stuck", "spike", "spatial")
# The parameters each kind knows (``normalize`` checks their values)
PARAMS: Mapping[str, frozenset[str]] = {
    "range": frozenset({"min", "max"}),
    "step": frozenset({"max_change", "window"}),
    "stuck": frozenset({"minutes", "ignore", "with"}),
    "spike": frozenset({"max_change", "back"}),
    "spatial": frozenset({"max_diff", "minutes", "drift"}),
}
# What a spatial rule may compare, and what drift is watched on (FR-DQ-001, FR-DQ-009): wind, rain and light differ
# from site to site by nature.
SPATIAL_FIELDS = frozenset({"TEMP", "RH", "DEWP", "QNH"})
DRIFT_FIELDS = frozenset({"TEMP", "RH", "QNH"})
SPATIAL_SITES = 3  # fewer sites have no middle value
SPIKE_BACK = 30  # minutes
SPIKE_LOOKBACK = 6  # times the minutes a spike may last
STATUSES = ("suspect", "confirmed", "rejected")


class RuleError(ValueError):
    """A rule the API refuses; ``code`` is the stable error code the screens translate."""

    def __init__(self, code: str, detail: str | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail or f"invalid rule: {code}"


def _number(v: Any) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v):
        raise RuleError("invalid_params")
    return float(v)


def _whole(v: Any, lo: int, hi: int, code: str) -> int:
    if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
        raise RuleError(code)
    return v


def normalize(rule_type: str, params: dict[str, Any]) -> dict[str, Any]:
    """The parameters a rule of this type keeps, checked; RuleError otherwise."""
    if rule_type not in RULE_TYPES:
        raise RuleError("invalid_rule_type")
    if rule_type == "range":
        lo, hi = _number(params.get("min")), _number(params.get("max"))
        if lo is None and hi is None:
            raise RuleError("range_needs_a_limit")
        if lo is not None and hi is not None and lo >= hi:
            raise RuleError("invalid_range")
        return {"min": lo, "max": hi}
    if rule_type == "stuck":
        n = _whole(params.get("minutes"), 5, 1440, "invalid_minutes")
        ignore = params.get("ignore") or []
        if not isinstance(ignore, list) or len(ignore) > 10:
            raise RuleError("invalid_ignore")
        values = sorted({_number(v) for v in ignore} - {None})  # type: ignore[type-var]
        second = params.get("with")
        if second is not None and (not isinstance(second, str) or not second):
            raise RuleError("invalid_second_field")
        return {
            "minutes": n,
            **({"ignore": values} if values else {}),
            **({"with": second} if second else {}),
        }
    if rule_type == "spatial":
        diff = _number(params.get("max_diff"))
        if diff is None or diff <= 0:
            raise RuleError("invalid_difference")
        n = _whole(params.get("minutes"), 5, 1440, "invalid_minutes")
        drift = _number(params.get("drift"))
        if drift is not None and drift <= 0:
            raise RuleError("invalid_drift")
        return {"max_diff": diff, "minutes": n, **({"drift": drift} if drift is not None else {})}
    change = _number(params.get("max_change"))
    if change is None or change <= 0:
        raise RuleError("invalid_change")
    if rule_type == "spike":
        return {"max_change": change, "back": _whole(params.get("back", SPIKE_BACK), 1, 60, "invalid_back")}
    window = _whole(params.get("window", 1), 1, 60, "invalid_window")
    return {"max_change": change, **({"window": window} if window > 1 else {})}


def lookback(rule_type: str, params: dict[str, Any]) -> int:
    """Minutes before a range that a rule needs to see a stretch whole: a run's start, a step's earlier minute.

    A spike needs more than its own length. Read from the middle of a spike, its return looks like a jump away; the
    reading is right again after ``back`` minutes without a jump, so several times that is read."""
    if rule_type in ("stuck", "spatial"):
        return int(params["minutes"])
    if rule_type == "spike":
        return SPIKE_LOOKBACK * int(params["back"])
    if rule_type == "step":
        return int(params.get("window", 1))
    return 0


@dataclass(frozen=True)
class Hit:
    start: int  # minute number
    end: int  # exclusive
    evidence: dict[str, float] = field(default_factory=dict)


def _r(v: float) -> float:
    return round(v, 3)


Series = tuple[Sequence[int], Sequence[float]]  # minutes with a value, and the values


def apply(
    rule_type: str,
    params: Mapping[str, Any],
    minutes: Sequence[int],
    values: Sequence[float],
    second: Series | None = None,
) -> list[Hit]:
    """The stretches one rule fires on, in time order. ``second`` is the other field of a stuck rule with two. A
    spatial rule compares sites: see ``spatial``."""
    if rule_type == "range":
        return _range(params.get("min"), params.get("max"), minutes, values)
    if rule_type == "stuck":
        n, ignore = int(params["minutes"]), set(params.get("ignore", []))
        if params.get("with"):
            return _stuck_together(n, ignore, (minutes, values), second or ((), ()))
        return _stuck(n, ignore, minutes, values)
    if rule_type == "spike":
        return _spike(float(params["max_change"]), int(params["back"]), minutes, values)
    if rule_type == "step":
        return _step(float(params["max_change"]), int(params.get("window", 1)), minutes, values)
    raise ValueError(f"{rule_type!r} does not check one site alone")


def _range(lo: float | None, hi: float | None, minutes: Sequence[int], values: Sequence[float]) -> list[Hit]:
    out: list[Hit] = []
    for m, v in zip(minutes, values, strict=True):
        if not ((lo is not None and v < lo) or (hi is not None and v > hi)):
            continue
        last = out[-1] if out else None
        if last is not None and last.end == m:
            # Same shape as _merge_evidence: low and high only once the stretch has more than one value.
            out[-1] = Hit(last.start, m + 1, _merge_evidence(last.evidence, {"value": _r(v)}))
        else:
            out.append(Hit(m, m + 1, {"value": _r(v)}))
    return out


def _stuck(n: int, ignore: set[float], minutes: Sequence[int], values: Sequence[float]) -> list[Hit]:
    out: list[Hit] = []
    i = 0
    while i < len(minutes):
        j = i + 1
        while j < len(minutes) and minutes[j] == minutes[j - 1] + 1 and values[j] == values[i]:
            j += 1
        if values[i] not in ignore and j - i >= n:
            out.append(Hit(minutes[i], minutes[j - 1] + 1, {"value": _r(values[i])}))
        i = j
    return out


def _stuck_together(n: int, ignore: set[float], first: Series, second: Series) -> list[Hit]:
    """A minute counts only when both fields are unchanged; ``ignore`` holds the first field's values."""
    other = dict(zip(*second, strict=True))
    both = [(m, v, other[m]) for m, v in zip(*first, strict=True) if m in other]
    out: list[Hit] = []
    i = 0
    while i < len(both):
        start, a, b = both[i]
        j = i + 1
        while j < len(both) and both[j] == (start + j - i, a, b):
            j += 1
        if a not in ignore and j - i >= n:
            out.append(Hit(start, start + j - i, {"value": _r(a), "with_value": _r(b)}))
        i = j
    return out


def _spike(limit: float, back: int, minutes: Sequence[int], values: Sequence[float]) -> list[Hit]:
    """Away and back [D:DQ-D4]: from a jump over the limit until the first value within the limit of the value before
    the jump, at most ``back`` minutes later. Missing minutes on the way don't end it. No return, no spike."""

    def away(k: int, base: float) -> bool:
        return abs(_r(values[k] - base)) > limit

    out: list[Hit] = []
    i = 1
    while i < len(minutes):
        base = values[i - 1]
        if minutes[i] != minutes[i - 1] + 1 or not away(i, base):
            i += 1
            continue
        j = i + 1
        while j < len(minutes) and minutes[j] - minutes[i] <= back and away(j, base):
            j += 1
        if j == len(minutes) or minutes[j] - minutes[i] > back:
            i += 1
            continue
        far = max((v - base for v in values[i:j]), key=abs)
        out.append(Hit(minutes[i], minutes[j], {"change": _r(far)}))
        i = j + 1  # the value it came back to is a good one: the return itself is no jump away
    return out


def without_spikes(steps: Iterable[Hit], spikes: Sequence[Hit], window: int = 1) -> list[Hit]:
    """The step hits that are not part of a spike (FR-DQ-003): those at its ends and inside it belong to it. The jump
    back is seen for ``window`` minutes from the minute the value is back."""
    return [h for h in steps if not any(in_spike(h.start, h.end, s, window) for s in spikes)]


def in_spike(start: int, end: int, spike: Hit, window: int = 1) -> bool:
    return start >= spike.start and end <= spike.end + window


def middle_values(sites: Mapping[int, Series]) -> dict[int, float]:
    """The middle value of the sites for every minute that at least three of them report."""
    at: dict[int, list[float]] = {}
    for ms, vs in sites.values():
        for m, v in zip(ms, vs, strict=True):
            at.setdefault(m, []).append(v)
    return {m: median(vs) for m, vs in at.items() if len(vs) >= SPATIAL_SITES}


def spatial(params: Mapping[str, Any], sites: Mapping[int, Series]) -> dict[int, list[Hit]]:
    """Per site, the stretches in which it is away from the sites' middle value by more than the limit for long
    enough (FR-DQ-001). A minute that fewer than three sites report is not compared, and ends a stretch."""
    limit, n = float(params["max_diff"]), int(params["minutes"])
    mid = middle_values(sites)
    out: dict[int, list[Hit]] = {}
    for site, (ms, vs) in sites.items():
        found: list[Hit] = []
        for m, v in zip(ms, vs, strict=True):
            # Rounded first: 15.3 - 14.3 is 1.0000000000000009 in floating point.
            diff = _r(v - mid[m]) if m in mid else 0.0
            if abs(diff) <= limit:
                continue
            last = found[-1] if found else None
            if last is not None and last.end == m:
                found[-1] = Hit(last.start, m + 1, _merge_evidence(last.evidence, {"diff": diff}))
            else:
                found.append(Hit(m, m + 1, {"diff": diff}))
        out[site] = [h for h in found if h.end - h.start >= n]
    return out


def _step(limit: float, window: int, minutes: Sequence[int], values: Sequence[float]) -> list[Hit]:
    at = dict(zip(minutes, values, strict=True))
    out: list[Hit] = []
    for m, v in zip(minutes, values, strict=True):
        before = at.get(m - window)
        if before is None:
            continue
        change = _r(v - before)  # rounded first: 15.3 - 14.3 is just over 1 in floating point
        if abs(change) <= limit:
            continue
        last = out[-1] if out else None
        if last is not None and last.end == m:
            biggest = change if abs(change) > abs(last.evidence["change"]) else last.evidence["change"]
            out[-1] = Hit(last.start, m + 1, {"change": biggest})
        else:
            out.append(Hit(m, m + 1, {"change": change}))
    return out


# ---------------------------------------------------------------------------- which rule applies
@dataclass(frozen=True)
class RuleRow:
    """A rule with its latest version."""

    id: int
    component_type: str
    field: str
    type: str
    proposed: bool
    version: int
    site_id: int | None
    params: dict[str, Any]
    enabled: bool
    created_by: str = ""
    created_at: Any = None


def effective(rules: Sequence[RuleRow], component_type: str, site_id: int, field_code: str) -> list[RuleRow]:
    """The enabled rules that check this field at this site. A rule for the site replaces the all-sites rule of
    the same type there, even when the site's rule is off."""
    chosen: dict[str, RuleRow] = {}
    for r in rules:
        if r.component_type != component_type or r.field != field_code:
            continue
        if r.site_id is not None and r.site_id != site_id:
            continue
        current = chosen.get(r.type)
        if current is None or (current.site_id is None and r.site_id is not None):
            chosen[r.type] = r
    return [r for r in chosen.values() if r.enabled]


def marked_fields(field_code: str, params: Mapping[str, Any]) -> tuple[str, ...]:
    """The fields a detection marks (FR-DQ-005): its own, and the second one of a stuck rule with two."""
    second = params.get("with")
    return (field_code, str(second)) if second else (field_code,)


# ---------------------------------------------------------------------------- merging a run into what is stored
@dataclass(frozen=True)
class Existing:
    id: int
    start: int
    end: int
    status: str
    evidence: dict[str, float]


@dataclass
class Plan:
    inserts: list[Hit] = field(default_factory=list)
    updates: dict[int, Hit] = field(default_factory=dict)  # id -> new span and evidence
    deletes: set[int] = field(default_factory=set)


def _merge_evidence(a: dict[str, float], b: dict[str, float]) -> dict[str, float]:
    for key in ("change", "diff"):  # how far it went: the furthest counts
        if key in a or key in b:
            ka, kb = a.get(key, 0.0), b.get(key, 0.0)
            return {key: ka if abs(ka) >= abs(kb) else kb}
    if "with_value" in a:  # two fields unchanged together: only runs of the same values are joined
        return a
    values = [x for e in (a, b) for x in (e.get("low"), e.get("high"), e.get("value")) if x is not None]
    out = {"value": a.get("value", b.get("value", 0.0))}
    if len(set(values)) > 1:
        out |= {"low": min(values), "high": max(values)}
    return out


_RANK = {"confirmed": 0, "rejected": 1, "suspect": 2}


def _joins(rule_type: str, a: Hit, b: Hit) -> bool:
    """Whether two stretches are one: overlapping, or touching (a stretch cut at a month boundary) unless they
    are two stuck runs of different values that happen to meet."""
    if a.start < b.end and b.start < a.end:
        return True
    if a.start != b.end and b.start != a.end:
        return False
    return rule_type != "stuck" or a.evidence == b.evidence


def is_new(rule_type: str, hit: Hit, start: int) -> bool:
    """Whether a run over minutes from ``start`` reports this hit, or an earlier run could already see all of it. A
    spike is only known in the minute the value is back, the one after its last."""
    return hit.end > start or (rule_type == "spike" and hit.end == start)


def merge(rule_type: str, existing: Sequence[Existing], hits: Sequence[Hit], window: tuple[int, int]) -> Plan:
    """How one run of one rule version on one component changes the stored detections.

    - A hit touching stored detections extends one of them (a decided one first, so a decision covers the whole
      stretch and a rejected stretch is never raised again for this rule version); suspects it absorbs go.
    - A hit touching nothing is a new suspect.
    - A suspect inside the evaluated window that no hit touches no longer holds (the data changed) and goes.
    Decided detections are never deleted.
    """
    a, b = window
    plan = Plan()
    spans = {e.id: Hit(e.start, e.end, e.evidence) for e in existing}
    status = {e.id: e.status for e in existing}
    touched: set[int] = set()
    for h in sorted(hits, key=lambda x: x.start):
        near = [i for i, s in spans.items() if i not in plan.deletes and _joins(rule_type, s, h)]
        if not near:
            plan.inserts.append(h)
            continue
        near.sort(key=lambda i: (_RANK[status[i]], spans[i].start, i))
        target = near[0]
        cur = spans[target]
        new = Hit(min(cur.start, h.start), max(cur.end, h.end), _merge_evidence(cur.evidence, h.evidence))
        for other in near[1:]:
            if status[other] == "suspect":
                o = spans[other]
                new = Hit(
                    min(new.start, o.start), max(new.end, o.end), _merge_evidence(new.evidence, o.evidence)
                )
                plan.deletes.add(other)
                plan.updates.pop(other, None)
                touched.add(other)
        if new != cur:
            plan.updates[target] = new
        spans[target] = new
        touched.add(target)
    for e in existing:
        if e.status == "suspect" and e.id not in touched and e.start >= a and e.end <= b:
            plan.deletes.add(e.id)
    return plan
