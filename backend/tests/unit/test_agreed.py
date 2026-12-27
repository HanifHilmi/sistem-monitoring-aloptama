"""The agreed rules of a station, counted and turned on together (FR-DQ-010): which rules wait for an Admin, and that
the count finds what a detection run would, without writing. The database side is in
tests/integration/test_agreed_rules.py, in CI.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import Any

import pytest

from simola.dq import agreed, detect
from simola.dq import rules as R
from simola.dq.rules_import import RulesDoc
from simola.registry import System
from tests.unit.test_rules_import import DIGI, WIDB, WIDN, entry

AGREED = date(2026, 12, 23)
BEFORE, AFTER = datetime(2026, 11, 5, tzinfo=UTC), datetime(2026, 12, 24, 1, tzinfo=UTC)
QNH = entry("QNH", "range", {"min": 1000, "max": 1020})


def doc(*rules: dict[str, Any], system: str = "WIDB-CAT1") -> RulesDoc:
    return RulesDoc.model_validate({"system": system, "agreed_on": AGREED.isoformat(), "rules": list(rules)})


def stored(
    id: int,
    field: str,
    type: str,
    params: dict[str, Any],
    *,
    sensor: str = "BARO",
    enabled: bool = False,
    proposed: bool = False,
    at: datetime = BEFORE,
) -> R.RuleRow:
    return R.RuleRow(id, sensor, field, type, proposed, 2, None, params, enabled, "teknisi", at)


@pytest.mark.parametrize(
    ("rule", "action"),
    [
        (None, "on"),
        (stored(1, "QNH", "range", {"min": 1000, "max": 1020}, proposed=True, at=AFTER), "on"),
        (stored(1, "QNH", "range", {"min": 990, "max": 1030}, proposed=True), "on"),
        (stored(1, "QNH", "range", {"min": 990, "max": 1030}, enabled=True), "limit"),
        (stored(1, "QNH", "range", {"min": 1000, "max": 1020}, enabled=True), "none"),
        (stored(1, "QNH", "range", {"min": 1000, "max": 1020}, enabled=True, at=AFTER), "none"),
        # An Admin's decision since the agreement stands, whatever it was.
        (stored(1, "QNH", "range", {"min": 995, "max": 1025}, enabled=True, at=AFTER), "kept"),
        (stored(1, "QNH", "range", {"min": 1000, "max": 1020}, at=AFTER), "kept"),
        # One turned off before the agreement was agreed again since.
        (stored(1, "QNH", "range", {"min": 1000, "max": 1020}), "on"),
    ],
)
def test_which_rules_wait_for_an_admin(rule: R.RuleRow | None, action: str) -> None:
    items = agreed.review(WIDB, doc(QNH), [rule] if rule else [])
    assert [i.action for i in items] == [action]
    assert items[0].waiting == (action in ("on", "limit"))


@pytest.mark.parametrize(("system", "rules", "day"), [(WIDN, 42, 22), (WIDB, 28, 23), (DIGI, 26, 27)])
def test_the_lists_ship_with_simola_and_name_the_day_they_were_agreed(
    system: System, rules: int, day: int
) -> None:
    d = agreed.document(system.code)
    assert d is not None and d.system == system.code and d.agreed_on == date(2026, 12, day)
    assert [i.action for i in agreed.review(system, d, [])] == ["on"] * rules
    assert agreed.document("NEW-STATION") is None


def test_the_broken_level_sensor_of_aws_digi_is_not_offered() -> None:
    """Its values are agreed, but they wait for its repair (docs/design/dq-checks.md, section 12)."""
    d = agreed.document("DIGI-AWS")
    assert d is not None and "EVLEVEL" not in {r.component_type for r in d.rules}


def test_a_count_holds_until_any_rule_is_saved_added_or_deleted() -> None:
    rules = [
        stored(1, "QNH", "range", {"min": 990, "max": 1030}),
        stored(2, "QNH", "step", {"max_change": 1}),
    ]
    key = agreed.fingerprint(doc(QNH), rules)
    assert key == agreed.fingerprint(doc(QNH), rules[::-1])
    newer = R.RuleRow(**{**rules[0].__dict__, "version": 3})
    others = [[newer, rules[1]], rules[:1], [*rules, stored(3, "DA", "step", {"max_change": 1})]]
    assert key not in {agreed.fingerprint(doc(QNH), r) for r in others}
    assert key != agreed.fingerprint(doc(entry("QNH", "range", {"min": 1001, "max": 1020})), rules)


# ------------------------------------------------------------------------------------------ the count itself
class NoRows:
    def all(self) -> list[Any]:
        return []


class Conn:
    async def execute(self, sql: Any, params: Any = None) -> NoRows:
        assert str(sql).split()[0] == "SELECT"  # the count only reads
        return NoRows()

    async def __aenter__(self) -> Conn:
        return self

    async def __aexit__(self, *_: object) -> None: ...


class Engine:
    def connect(self) -> Conn:
        return Conn()


@pytest.fixture
def history(monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, dict[int, float]]]:
    """Minutes by field; whatever is not written is missing."""
    data: dict[str, dict[int, float]] = {}

    async def values(
        _c: Any, _s: System, _site: int, f: str, a: datetime, b: datetime
    ) -> tuple[list[int], list[float]]:
        lo, hi = detect.minute_no(a), detect.minute_no(b)
        got = sorted((m, v) for m, v in data.get(f, {}).items() if lo <= m < hi)
        return [m for m, _ in got], [v for _, v in got]

    monkeypatch.setattr(detect, "field_values", values)
    yield data


async def count(
    monkeypatch: pytest.MonkeyPatch, d: RulesDoc, rules: list[R.RuleRow], chunks: list[tuple[date, date]]
) -> tuple[dict[str, Any], list[tuple[float, str | None]]]:
    async def load(_c: Any, _s: System) -> list[R.RuleRow]:
        return rules

    monkeypatch.setattr(detect, "load_rules", load)
    monkeypatch.setattr(agreed, "document", lambda _code: d)
    steps: list[tuple[float, str | None]] = []

    async def progress(f: float, line: str | None) -> None:
        steps.append((round(f, 3), line))

    key = agreed.fingerprint(d, rules)
    return await agreed.count(Engine(), WIDB, chunks, key, progress), steps  # type: ignore[arg-type]


MONTHS = [(date(2026, 2, 1), date(2026, 2, 28)), (date(2026, 3, 1), date(2026, 3, 31))]
MIDNIGHT = detect.minute_no(datetime(2026, 3, 1, tzinfo=UTC))


async def test_a_stretch_over_a_month_boundary_is_one_suspect(
    monkeypatch: pytest.MonkeyPatch, history: dict[str, dict[int, float]]
) -> None:
    history["QNH"] = {MIDNIGHT + m: 990.0 if -10 <= m < 5 else 1010.0 + m % 2 for m in range(-600, 600)}
    d = doc(QNH, entry("DA", "range", {"min": -500, "max": 3000}))
    result, steps = await count(monkeypatch, d, [], MONTHS)
    [baro] = result["sensors"]
    assert baro["rules"] == [
        {"field": "QNH", "type": "range", "site": None, "suspects": 1, "withdrawn": 0},
        {"field": "DA", "type": "range", "site": None, "suspects": 0, "withdrawn": 0},
    ]
    assert baro["days"] == [("2026-02-28", 1)] and baro["minutes"] == 0  # no mandatory field in this registry
    assert (result["from"], result["to"]) == ("2026-02-01", "2026-03-31")
    assert steps == [(0.5, None), (1.0, "BARO: 1 suspect(s)")]


async def test_a_spike_counts_once_beside_a_step_rule_also_over_a_month_boundary(
    monkeypatch: pytest.MonkeyPatch, history: dict[str, dict[int, float]]
) -> None:
    # Away at 23:55 and back at 00:05: February sees a step, March sees that it was a spike.
    history["QNH"] = {MIDNIGHT + m: 1005.0 if -5 <= m < 5 else 1010.0 for m in range(-600, 600)}
    step, spike = (
        entry("QNH", "step", {"max_change": 2}),
        entry("QNH", "spike", {"max_change": 2, "back": 30}),
    )
    result, _ = await count(monkeypatch, doc(step, spike), [], MONTHS)
    assert {r["type"]: r["suspects"] for r in result["sensors"][0]["rules"]} == {"step": 0, "spike": 1}
    # The step rule is on already: only the spike rule waits, and is counted.
    on = stored(4, "QNH", "step", {"max_change": 2}, enabled=True)
    result, _ = await count(monkeypatch, doc(step, spike), [on], MONTHS)
    assert [(r["type"], r["suspects"]) for r in result["sensors"][0]["rules"]] == [("spike", 1)]


async def test_a_sites_own_rule_keeps_replacing_the_agreed_one_there(
    monkeypatch: pytest.MonkeyPatch, history: dict[str, dict[int, float]]
) -> None:
    history["QNH"] = {MIDNIGHT + m: 990.0 for m in range(30)}
    own = R.RuleRow(9, "BARO", "QNH", "range", False, 1, WIDB.sites[0].id, {"min": 900, "max": 1100}, True)
    result, _ = await count(monkeypatch, doc(QNH), [own], MONTHS)
    assert result["sensors"][0]["rules"][0]["suspects"] == 0


async def test_rules_that_changed_before_the_job_started_are_not_counted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def load(_c: Any, _s: System) -> list[R.RuleRow]:
        return []

    async def progress(f: float, line: str | None) -> None: ...

    monkeypatch.setattr(detect, "load_rules", load)
    with pytest.raises(agreed.RulesChanged):
        await agreed.count(Engine(), WIDB, MONTHS, "another", progress)  # type: ignore[arg-type]
