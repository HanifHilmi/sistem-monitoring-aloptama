"""Loading agreed rules from a file (FR-DQ-002): what is added, changed, left alone or refused, and that the two
stations' own files are valid. Writing them is in tests/integration/test_rules_import.py, in CI.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from simola.cli import build_parser
from simola.dq import rules as R
from simola.dq.agreed import FILES
from simola.dq.rules_import import RulesDoc, RulesRefused, Step, counts, plan, report
from simola.registry import Component, MetricField, Site, System

T0 = datetime(2026, 12, 1, tzinfo=UTC)
FIELDS: dict[str, tuple[str, ...]] = {
    "DCP": (),
    "ANEM": ("WS", "WD", "WGS", "WGD"),
    "ATRH": ("TEMP", "DEWP", "RH"),
    "BARO": ("QNH", "DA"),
    "CEL": ("LR1",),
    "PWX": ("PW", "RA"),
    "RAIN": ("RA",),
    "RVR": ("RVR", "VIS", "ALS"),
    "SOLR": ("SOL",),
}
DIGI_FIELDS = {
    "LOGGER": (),
    "ANEM": ("wind_speed_avg_60", "wind_direction_prevailing_60"),
    "ATRH": ("temperature_avg_60", "humidity_avg_60"),
    "BARO": ("pressure_avg_60",),
    "RAIN": ("precipitation_accum_3600",),
    "SOLR": ("solar_radiation_avg_60",),
    "EVLEVEL": ("ev_water_level_avg_60",),
    "EVTEMP": ("ev_water_temperature_avg_60",),
    "EVWIND": ("ev_wind_speed_avg_60",),
}


def station(
    code: str, sites: dict[str, tuple[str, ...]], fields: dict[str, tuple[str, ...]] = FIELDS
) -> System:
    """The sites with their sensors, as the registry has them."""
    metrics = {
        f: MetricField(f, f.lower(), "text" if f == "PW" else "numeric", None, f, f, i)
        for i, f in enumerate(sorted({f for fs in fields.values() for f in fs}))
    }
    made = []
    for n, (slug, types) in enumerate(sites.items(), start=1):
        comps = tuple(
            Component(n * 100 + i, n, t, t == "DCP", t, t, i, fields[t], (), None, None)
            for i, t in enumerate(types)
        )
        made.append(Site(n, slug, slug, slug, slug, slug, n, comps))
    return System(1, code, "AWOS", "sla_ola", code, code, code[:4], T0, (), tuple(made), metrics)


WIDN = station(
    "WIDN-CAT3",
    {
        "04": ("DCP", "ANEM", "ATRH", "BARO", "CEL", "PWX", "RAIN", "RVR", "SOLR"),
        "22": ("DCP", "ANEM", "ATRH", "BARO", "CEL", "RVR"),
        "middle": ("DCP", "ANEM", "ATRH", "BARO", "RVR"),
    },
)
WIDB = station("WIDB-CAT1", {"21": ("DCP", "ANEM", "ATRH", "BARO", "RAIN", "SOLR")})
DIGI = station("DIGI-AWS", {"aws": tuple(DIGI_FIELDS)}, DIGI_FIELDS)


def doc(*rules: dict[str, Any], system: str = "WIDB-CAT1") -> RulesDoc:
    return RulesDoc.model_validate({"system": system, "rules": list(rules)})


def entry(field: str, type: str, params: dict[str, Any], sensor: str = "BARO", **more: Any) -> dict[str, Any]:
    return {"component_type": sensor, "field": field, "type": type, "params": params, **more}


def stored(
    id: int,
    field: str,
    type: str,
    params: dict[str, Any],
    *,
    enabled: bool = False,
    site_id: int | None = None,
) -> R.RuleRow:
    return R.RuleRow(id, "BARO", field, type, not enabled, 1, site_id, params, enabled, "system", T0)


QNH = entry("QNH", "range", {"min": 1000, "max": 1020})
STUCK = entry("QNH", "stuck", {"minutes": 180})


def actions(steps: list[Step]) -> list[str]:
    return [s.action for s in steps]


def test_each_rule_is_added_changed_kept_or_left_alone() -> None:
    rules = [
        stored(1, "QNH", "range", {"min": 1001.9, "max": 1018.7}),
        stored(2, "QNH", "stuck", {"minutes": 180}),
        stored(3, "DA", "stuck", {"minutes": 810}, enabled=True),
        stored(4, "DA", "range", {"min": 925.0, "max": 3175.0}),
    ]
    steps = plan(
        WIDB,
        doc(QNH, STUCK, entry("DA", "stuck", {"minutes": 1200}), entry("QNH", "step", {"max_change": 1})),
        rules,
    )
    assert actions(steps) == ["changed", "same", "on", "added", "not_in_file"]
    assert counts(steps) == {"added": 1, "changed": 1, "same": 1, "on": 1, "not_in_file": 1}
    assert report(WIDB, steps) == [
        "changed (off)     BARO:QNH:range: max 1018.7, min 1001.9 -> max 1020, min 1000",
        "ON, left alone    BARO:DA:stuck: minutes 810 (the file has: minutes 1200)",
        "added (off)       BARO:QNH:step: max_change 1",
        "not in the file   BARO:DA:range: max 3175, min 925, left as it is",
    ]


def test_a_rule_that_is_on_with_the_same_values_needs_nothing() -> None:
    assert actions(plan(WIDB, doc(STUCK), [stored(2, "QNH", "stuck", {"minutes": 180}, enabled=True)])) == [
        "same"
    ]


def test_a_rule_for_one_site_is_another_rule_than_the_one_for_all_sites() -> None:
    everywhere = stored(1, "QNH", "stuck", {"minutes": 120})
    steps = plan(WIDB, doc({**STUCK, "site": "21"}), [everywhere])
    assert [(s.action, s.site_id) for s in steps] == [("added", 1), ("not_in_file", None)]
    assert report(WIDB, steps)[0] == "added (off)       BARO:QNH:stuck at 21: minutes 180"


def test_one_station_never_gets_the_other_ones_rules() -> None:
    with pytest.raises(RulesRefused, match="the file is for WIDN-CAT3, not WIDB-CAT1"):
        plan(WIDB, doc(QNH, system="WIDN-CAT3"), [])


@pytest.mark.parametrize(
    ("bad", "problem"),
    [
        (entry("QNH", "range", {"min": 1000, "maks": 1020}), "BARO:QNH:range: unknown parameter maks"),
        (entry("QNH", "stuck", {"minute": 180}), "BARO:QNH:stuck: unknown parameter minute"),
        (entry("QNH", "stuck", {"minutes": 2}), "BARO:QNH:stuck: invalid_minutes"),
        (entry("QNH", "flat", {}), "BARO:QNH:flat: invalid_rule_type"),
        (entry("TEMP", "range", {"min": 1}), "BARO:TEMP:range: unknown_field"),
        (entry("QNH", "range", {"min": 1}, sensor="DCP"), "DCP:QNH:range: component_type_not_found"),
        (entry("QNH", "range", {"min": 1}, site="04"), "BARO:QNH:range at 04: site_has_no_field"),
        (entry("WGS", "range", {"max": 60}, sensor="ANEM"), "ANEM:WGS:range: text_field"),
        (entry("QNH", "spatial", {"max_diff": 1, "minutes": 15}), "BARO:QNH:spatial: spatial_needs_sites"),
        (
            entry("WS", "stuck", {"minutes": 15, "with": "TEMP"}, sensor="ANEM"),
            "ANEM:WS:stuck: invalid_second_field",
        ),
        (QNH, "BARO:QNH:range: named twice"),
    ],
)
def test_one_wrong_entry_refuses_the_whole_file_and_is_named(bad: dict[str, Any], problem: str) -> None:
    with pytest.raises(RulesRefused) as exc:
        plan(WIDB, doc(QNH, bad, STUCK), [])
    assert exc.value.problems == [problem]


@pytest.mark.parametrize(
    "bad",
    [
        {"system": "WIDB-CAT1", "rules": []},
        {"rules": [QNH]},
        {"system": "WIDB-CAT1", "rules": [{**QNH, "enabled": True}]},  # a file can't turn a rule on
        {"system": "WIDB-CAT1", "enabled": True, "rules": [QNH]},
    ],
)
def test_a_file_names_its_station_and_never_turns_a_rule_on(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        RulesDoc.model_validate(bad)


@pytest.mark.parametrize(("system", "rules"), [(WIDN, 42), (WIDB, 28), (DIGI, 26)])
def test_the_agreed_lists_are_valid_and_loading_one_twice_changes_nothing(system: System, rules: int) -> None:
    d = RulesDoc.model_validate_json((FILES / f"{system.code}.json").read_text(encoding="utf-8"))
    steps = plan(system, d, [])
    assert actions(steps) == ["added"] * rules
    after = [
        # as they come back from the database: JSON, whole numbers and all
        R.RuleRow(
            i,
            s.component_type,
            s.field,
            s.type,
            True,
            1,
            s.site_id,
            json.loads(json.dumps(s.params)),
            False,
            "x",
            T0,
        )
        for i, s in enumerate(steps)
    ]
    again = plan(system, d, after)
    assert actions(again) == ["same"] * rules and report(system, again) == []


def test_the_command_needs_a_name_for_the_audit_log() -> None:
    a = build_parser().parse_args(["import-rules", "-", "--actor", "rules-import", "--dry-run"])
    assert (a.cmd, a.file, a.actor, a.dry_run) == ("import-rules", "-", "rules-import", True)
    with pytest.raises(SystemExit):
        build_parser().parse_args(["import-rules", "-"])
