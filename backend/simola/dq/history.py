"""What a field's history looks like, and the rule values proposed from it (OPEN-08, FR-DQ-001).

The statistics cover every stored minute of every site whose component of the type reports the field (on staging
about 1.4 million minutes, ~7 s), so they are stored per field and refreshed when older than a week.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.dq import rules as R
from simola.kpi.engine import MINUTE_TABLE
from simola.registry import System

MAX_AGE = timedelta(days=7)
# Slow-changing measurements get a step and a spike rule; direction wraps around and rain or light jump by nature.
STEP_FIELDS = frozenset({"TEMP", "DEWP", "RH", "QNH", "DA"})
# Between sites (FR-DQ-001, -009), from a year of WIDN's data (docs/design/dq-checks.md §3.1): the largest normal
# difference, and the daily offset that is a drift.
SPATIAL_START: dict[str, tuple[float, float | None]] = {
    "TEMP": (3.0, 1.0),
    "RH": (15.0, 8.0),
    "DEWP": (4.0, None),
    "QNH": (1.0, 0.3),
}
SPATIAL_MINUTES = 15
# An ultrasonic anemometer that freezes keeps both its speed and its direction (D:DQ-D3).
STUCK_TOGETHER: dict[str, str] = {"WS": "WD"}
STUCK_TOGETHER_MINUTES = 15


def sites_reporting(system: System, component_type: str, field_code: str) -> list[int]:
    return [
        s.id
        for s in system.sites
        for c in s.components
        if c.type_code == component_type and field_code in c.fields and not c.is_dcp
    ]


async def compute(
    conn: AsyncConnection, system: System, component_type: str, field_code: str
) -> dict[str, Any]:
    """Percentiles of the values, of unchanged runs and of minute-to-minute changes, over the whole history."""
    col = system.column(field_code)
    sites = sites_reporting(system, component_type, field_code)
    row = (
        (
            await conn.execute(
                text(f"""
        WITH v AS MATERIALIZED (
            SELECT site_id, time, {col} AS v FROM {MINUTE_TABLE[system.type_code]}
            WHERE site_id = ANY(:sites) AND {col} IS NOT NULL
        ),
        s AS (
            SELECT abs(v - lag(v) OVER w) AS step, time - lag(time) OVER w AS gap
            FROM v WINDOW w AS (PARTITION BY site_id ORDER BY time)
        ),
        r AS (
            SELECT count(*) AS n FROM (
                SELECT site_id, v,
                       time - (row_number() OVER (PARTITION BY site_id, v ORDER BY time)) * interval '1 minute' AS k
                FROM v
            ) x GROUP BY site_id, v, k
        )
        SELECT (SELECT count(*) FROM v) AS minutes,
               (SELECT min(time) FROM v) AS first, (SELECT max(time) FROM v) AS last,
               (SELECT percentile_disc(ARRAY[0.001, 0.01, 0.999]) WITHIN GROUP (ORDER BY v) FROM v) AS pv,
               (SELECT min(v) FROM v) AS lo, (SELECT max(v) FROM v) AS hi,
               (SELECT max(n) FROM r) AS run_max,
               (SELECT percentile_disc(ARRAY[0.99, 0.999]) WITHIN GROUP (ORDER BY n) FROM r) AS pr,
               (SELECT max(step) FROM s WHERE gap = interval '1 minute') AS step_max,
               (SELECT percentile_disc(ARRAY[0.999, 0.9999]) WITHIN GROUP (ORDER BY step)
                  FROM s WHERE gap = interval '1 minute') AS ps
    """),
                {"sites": sites},
            )
        )
        .mappings()
        .one()
    )
    pv, pr, ps = row["pv"] or [None] * 3, row["pr"] or [None] * 2, row["ps"] or [None] * 2
    return {
        "minutes": int(row["minutes"]),
        "from": row["first"].isoformat() if row["first"] else None,
        "to": row["last"].isoformat() if row["last"] else None,
        "p001": pv[0],
        "p01": pv[1],
        "p999": pv[2],
        "min": row["lo"],
        "max": row["hi"],
        "longest_run_minutes": int(row["run_max"] or 0),
        "run_p99_minutes": int(pr[0] or 0),
        "run_p999_minutes": int(pr[1] or 0),
        "largest_step": round(float(row["step_max"] or 0), 3),
        "step_p999": round(float(ps[0] or 0), 3),
        "step_p9999": round(float(ps[1] or 0), 3),
    }


async def compute_spatial(
    conn: AsyncConnection, system: System, component_type: str, field_code: str
) -> dict[str, Any] | None:
    """How far each site was from the sites' middle value over the whole history; None when a spatial rule can't
    check the field."""
    sites = sites_reporting(system, component_type, field_code)
    if field_code not in SPATIAL_START or len(sites) < R.SPATIAL_SITES:
        return None
    limit = SPATIAL_START[field_code][0]
    col = system.column(field_code)
    rows = (
        (
            await conn.execute(
                text(f"""
        WITH v AS MATERIALIZED (
            SELECT site_id, time, {col}::float8 AS v FROM {MINUTE_TABLE[system.type_code]}
            WHERE site_id = ANY(:sites) AND {col} IS NOT NULL
        ),
        mid AS MATERIALIZED (
            SELECT time, percentile_cont(0.5) WITHIN GROUP (ORDER BY v) AS v FROM v GROUP BY time
            HAVING count(*) >= :need
        ),
        d AS MATERIALIZED (
            SELECT v.site_id, v.time, round((v.v - mid.v)::numeric, 3)::float8 AS d FROM v JOIN mid USING (time)
        ),
        usual AS (
            SELECT site_id, percentile_disc(0.99) WITHIN GROUP (ORDER BY abs(d)) AS p99 FROM d GROUP BY site_id
        ),
        days AS (
            SELECT site_id, max(abs(m)) AS day_max FROM (
                SELECT site_id, avg(d) AS m FROM d GROUP BY site_id, (time AT TIME ZONE 'UTC')::date
                HAVING count(*) >= 720
            ) x GROUP BY site_id
        ),
        far AS (
            SELECT DISTINCT ON (site_id) site_id, min(time) AS start, count(*) AS n FROM (
                SELECT site_id, time,
                       time - (row_number() OVER (PARTITION BY site_id ORDER BY time)) * interval '1 minute' AS k
                FROM d WHERE abs(d) > :limit
            ) x GROUP BY site_id, k ORDER BY site_id, count(*) DESC, min(time) DESC
        )
        SELECT u.site_id, u.p99, days.day_max, far.start, far.n
        FROM usual u LEFT JOIN days USING (site_id) LEFT JOIN far USING (site_id)
    """),
                {"sites": sites, "need": R.SPATIAL_SITES, "limit": limit},
            )
        )
        .mappings()
        .all()
    )
    slug = {s.id: s.slug for s in system.sites}
    return {
        "limit": limit,
        "sites": [
            {
                "site": slug[r["site_id"]],
                "p99": round(float(r["p99"]), 3),
                "largest_day": None if r["day_max"] is None else round(float(r["day_max"]), 3),
                "longest_minutes": int(r["n"] or 0),  # beyond the limit
                "longest_start": r["start"].isoformat() if r["start"] else None,
            }
            for r in sorted(rows, key=lambda r: sites.index(r["site_id"]))
        ],
    }


def _round(v: float, spread: float) -> float:
    digits = 0 if spread >= 50 else 1
    return round(v, digits)


def proposals(field_code: str, unit: str | None, stats: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Starting values from the history, for the Product Owner to review before any rule is turned on.

    - range: the middle 99.8 % of values widened by a quarter of their spread on each side (never below 0 for a
      field that never goes below 0, never above 100 for a percentage, within 0–360 for a direction);
    - stuck: twice the 99.9th percentile of unchanged runs, at least an hour, in half hours; values seen in more
      than 1 % of minutes at the bottom of the range (0 for rain or night-time sun) may stay unchanged;
    - step: twice the 99.99th percentile of minute-to-minute changes (slow-changing fields only);
    - spike: the same change, back within 30 minutes;
    - spatial: the values found for WIDN, where three sites report the field;
    - wind speed: stuck together with the direction, calm left out, instead of the speed alone.
    """
    out: dict[str, dict[str, Any]] = {}
    lo, hi = stats.get("p001"), stats.get("p999")
    if lo is not None and hi is not None:
        spread = max(float(hi) - float(lo), 1e-9)
        low = float(lo) - spread / 4
        high = float(hi) + spread / 4
        if stats.get("min") is not None and float(stats["min"]) >= 0:
            low = max(0.0, low)
        if unit == "%":
            high = min(100.0, high)
        if unit == "°":  # a direction stays within the compass
            low, high = max(0.0, low), min(360.0, high)
        out["range"] = {"min": _round(low, spread), "max": _round(high, spread)}
    run = max(60, 2 * int(stats.get("run_p999_minutes") or 0))
    stuck: dict[str, Any] = {"minutes": min(1440, int(math.ceil(run / 30) * 30))}
    if stats.get("p01") is not None and stats.get("min") is not None and stats["p01"] == stats["min"]:
        stuck["ignore"] = [stats["min"]]
    if stats.get("with") is not None:
        stuck = {"minutes": STUCK_TOGETHER_MINUTES, "ignore": [0], "with": stats["with"]}
    out["stuck"] = stuck
    step = float(stats.get("step_p9999") or 0)
    if field_code in STEP_FIELDS and step > 0:
        change = round(max(2 * step, 0.1), 1)
        out["step"] = {"max_change": change}
        out["spike"] = {"max_change": change, "back": R.SPIKE_BACK}
    if stats.get("spatial"):
        diff, drift = SPATIAL_START[field_code]
        out["spatial"] = {
            "max_diff": diff,
            "minutes": SPATIAL_MINUTES,
            **({"drift": drift} if drift is not None else {}),
        }
    return out


async def field_history(
    conn: AsyncConnection, system: System, component_type: str, field_code: str, *, refresh: bool = False
) -> dict[str, Any]:
    """The stored statistics of a field (worked out and stored when missing or older than a week)."""
    row = (
        await conn.execute(
            text("""
        SELECT stats, computed_at FROM dq_field_history
        WHERE system_id = :s AND component_type_code = :t AND field_code = :f
    """),
            {"s": system.id, "t": component_type, "f": field_code},
        )
    ).first()
    now = datetime.now(UTC)
    stats = (row[0] if isinstance(row[0], dict) else json.loads(row[0])) if row is not None else {}
    # Statistics stored before the checks between sites existed have no "spatial": worked out again.
    if row is not None and not refresh and now - row[1] < MAX_AGE and "spatial" in stats:
        computed = row[1]
    else:
        stats = await compute(conn, system, component_type, field_code)
        stats["spatial"] = await compute_spatial(conn, system, component_type, field_code)
        computed = now
        await conn.execute(
            text("""
            INSERT INTO dq_field_history (system_id, component_type_code, field_code, computed_at, stats)
            VALUES (:s, :t, :f, :at, CAST(:stats AS jsonb))
            ON CONFLICT (system_id, component_type_code, field_code)
            DO UPDATE SET computed_at = EXCLUDED.computed_at, stats = EXCLUDED.stats
        """),
            {"s": system.id, "t": component_type, "f": field_code, "at": now, "stats": json.dumps(stats)},
        )
    unit = system.fields[field_code].unit if field_code in system.fields else None
    second = STUCK_TOGETHER.get(field_code)
    if second is not None and all(
        second in c.fields
        for s in system.sites
        for c in s.components
        if c.type_code == component_type and field_code in c.fields
    ):
        stats = {**stats, "with": second}
    return {
        "component_type": component_type,
        "field": field_code,
        "unit": unit,
        "computed_at": computed,
        **stats,
        "proposed": proposals(field_code, unit, stats),
    }


async def propose_rules(
    conn: AsyncConnection, system: System, *, refresh: bool = False
) -> list[dict[str, Any]]:
    """Creates the proposed rules (off, waiting for approval) for every measured field of every component type,
    from its history (OPEN-08). A rule of a kind that already exists for the field is left alone."""
    from simola.auth import audit
    from simola.dq.detect import checked_fields, load_rules

    existing = {
        (r.component_type, r.field, r.type) for r in await load_rules(conn, system) if r.site_id is None
    }
    types: dict[str, set[str]] = {}
    for s in system.sites:
        for c in s.components:
            if not c.is_dcp:
                types.setdefault(c.type_code, set()).update(checked_fields(system, c))
    made: list[dict[str, Any]] = []
    for ctype in sorted(types):
        for f in sorted(types[ctype]):
            hist = await field_history(conn, system, ctype, f, refresh=refresh)
            if not hist.get("minutes"):
                continue
            for rtype, params in hist["proposed"].items():
                if (ctype, f, rtype) in existing:
                    continue
                rule_id = await conn.scalar(
                    text("""
                    INSERT INTO dq_rule (system_id, component_type_code, field_code, type, proposed)
                    VALUES (:s, :t, :f, :ty, true) RETURNING id
                """),
                    {"s": system.id, "t": ctype, "f": f, "ty": rtype},
                )
                await conn.execute(
                    text("""
                    INSERT INTO dq_rule_version (rule_id, version, site_id, params, enabled, created_by)
                    VALUES (:id, 1, NULL, CAST(:p AS jsonb), false, 'system')
                """),
                    {"id": rule_id, "p": json.dumps(params)},
                )
                await audit.record(
                    conn,
                    "rule_created",
                    actor="cli",
                    entity_type="rule",
                    entity_id=f"{rule_id} {ctype}:{f}:{rtype}",
                    after={"site": None, "params": params, "enabled": False, "proposed": True},
                )
                made.append(
                    {"id": rule_id, "component_type": ctype, "field": f, "type": rtype, "params": params}
                )
    return made
