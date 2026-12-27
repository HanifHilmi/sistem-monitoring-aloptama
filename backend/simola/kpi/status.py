"""Current status and the Problems panel (FR-DSH-003/004/010, FR-ING-013).

Status vocabulary (UX-002): valid, field_missing, no_data, stale, not_in_service, unknown, flagged.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from simola import contact
from simola.core.config import get_settings
from simola.core.timeutil import floor_minute
from simola.kpi.engine import MINUTE_TABLE, component_condition, grace_minutes
from simola.registry import Component, System, get_setting

LOOKBACK = timedelta(hours=6)
SEVERITY_ORDER = {"critical": 0, "major": 1, "minor": 2, "info": 3}

DEFAULT_THRESHOLDS = {
    "cdp_no_data_min": 2,
    "cdp_unreachable_min": 2,
    "site_no_data_min": 2,
    "field_missing_min": 5,
    "ingest_lag_min": 5,
    "backup_overdue_h": 26,
    # A fetched CDP (WIDB) sends data every 2 minutes, 2-4 minutes old: its own limits [D:WIDB-P2].
    "fetch_no_data_min": 6,
    "fetch_lag_min": 8,
}


@dataclass
class Thresholds:
    cdp_no_data_min: int
    cdp_unreachable_min: int
    site_no_data_min: int
    field_missing_min: int
    ingest_lag_min: int
    backup_overdue_h: int
    fetch_no_data_min: int
    fetch_lag_min: int


async def thresholds(conn: AsyncConnection) -> Thresholds:
    raw = await get_setting(conn, "problem_thresholds", {}) or {}
    merged = {**DEFAULT_THRESHOLDS, **{k: int(v) for k, v in raw.items() if k in DEFAULT_THRESHOLDS}}
    return Thresholds(**merged)


def _in_service(comp: Component, now: datetime) -> bool:
    if comp.in_service_from is not None and now < comp.in_service_from:
        return False
    return not (comp.in_service_to is not None and now >= comp.in_service_to)


def component_state(
    *,
    is_dcp: bool,
    in_service: bool,
    lost: bool,
    stale: bool,
    site_no_data: bool,
    fresh: bool,
    marked: bool,
) -> str:
    """A component's word now. A mark that is still running (D:MARK) says the sensor is known to be broken, so it
    comes before whether its fields are there: nothing new to look into. No contact, stale files and a site without
    data come first, because they are about more than this sensor."""
    if not in_service:
        return "not_in_service"
    if lost:
        return "unknown"  # no contact: what the sensors do now is unknown
    if stale:
        return "stale"
    if site_no_data:
        return "no_data"
    if marked and not is_dcp:
        return "flagged"
    if fresh:
        return "valid"
    return "no_data" if is_dcp else "field_missing"


async def running_marks(conn: AsyncConnection, system: System) -> dict[int, str]:
    """The components under a mark that is still running, with its reason; the oldest mark's when there are two."""
    rows = await conn.execute(
        text("""
        SELECT DISTINCT ON (fc.component_id) fc.component_id, f.reason
        FROM flag f JOIN flag_component fc ON fc.flag_id = f.id
        WHERE f.system_id = :s AND f.end_at IS NULL AND f.removed_at IS NULL
        ORDER BY fc.component_id, f.start_at, f.id
    """),
        {"s": system.id},
    )
    return {int(r[0]): str(r[1]) for r in rows}


async def system_status(conn: AsyncConnection, system: System, now: datetime) -> dict[str, Any]:
    g = await grace_minutes(conn)
    th = await thresholds(conn)
    # A fetched system (WIDB): contact with its CDPs; without it, what they do now is unknown (FR-ING-017).
    reach = await contact.state(conn, system, now)
    lost = any(v["state"] == "lost" for v in reach.values())
    base = floor_minute(now)
    since = base - LOOKBACK

    # --- ingestion sources
    sources = (
        (
            await conn.execute(
                text("""
        SELECT i.source, n.code AS cdp, i.available, i.last_success_at, i.last_record_time, i.last_error,
               i.parse_warnings, i.oldest_file_date
        FROM ingest_status i LEFT JOIN cdp_node n ON n.id = i.cdp_id
        WHERE i.system_id = :s AND i.source LIKE :kind ORDER BY i.source
    """),
                {"s": system.id, "kind": "%:oneminute"},
            )
        )
        .mappings()
        .all()
    )
    ingest = []
    for r in sources:
        lag = (now - r["last_success_at"]).total_seconds() / 60 if r["last_success_at"] else None
        stale = lag is None or lag > th.ingest_lag_min
        ingest.append(
            {
                "cdp": r["cdp"],
                "available": r["available"],
                "stale": stale,
                "lag_min": round(lag, 1) if lag is not None else None,
                "last_record_time": r["last_record_time"],
                "parse_warnings": r["parse_warnings"],
                "oldest_file_date": r["oldest_file_date"],
                "_error": r["last_error"],
            }
        )
    if system.fetched:
        # The copies are read locally every minute: how fresh the data is depends on the last fetch.
        for src in ingest:
            last = (reach.get(src["cdp"]) or {}).get("last_fetch")
            lag = (now - last).total_seconds() / 60 if last else None
            src["lag_min"] = round(lag, 1) if lag is not None else None
            src["stale"] = lag is None or lag > th.fetch_lag_min
    ingestion_stale = not ingest or all(s["stale"] or not s["available"] for s in ingest)

    # --- CDPs
    cdp_rows = (
        (
            await conn.execute(
                text("""
        SELECT cdp_id, max(time) FILTER (WHERE data_flow) AS last_flow
        FROM cdp_minute_fact WHERE cdp_id = ANY(:ids) AND time >= :since GROUP BY cdp_id
    """),
                {"ids": [c.id for c in system.cdps], "since": since},
            )
        )
        .mappings()
        .all()
    )
    last_flow = {r["cdp_id"]: r["last_flow"] for r in cdp_rows}
    cdps = []
    for c in system.cdps:
        probes = (
            (
                await conn.execute(
                    text("""
            SELECT time, probes_attempted, probes_ok, rtt_min_ms FROM cdp_minute_fact
            WHERE cdp_id = :c AND probes_attempted > 0 AND time >= :lo AND time < :hi
            ORDER BY time DESC LIMIT :n
        """),
                    {"c": c.id, "lo": base - timedelta(minutes=10), "hi": base, "n": th.cdp_unreachable_min},
                )
            )
            .mappings()
            .all()
        )
        if not probes:
            reachability = "unknown"
        elif len(probes) >= th.cdp_unreachable_min and all(p["probes_ok"] == 0 for p in probes):
            reachability = "unreachable"
        else:
            reachability = "reachable" if probes[0]["probes_ok"] > 0 else "degraded"
        lf = last_flow.get(c.id)
        no_data_min = th.fetch_no_data_min if system.fetched else th.cdp_no_data_min
        if ingestion_stale or lost:
            flow = "unknown"
        elif lf is not None and lf >= base - timedelta(minutes=g + no_data_min):
            flow = "producing"
        else:
            flow = "not_producing"
        cdps.append(
            {
                "code": c.code,
                "data_flow": flow,
                "last_data_minute": lf,
                "reachability": reachability,
                "rtt_ms": probes[0]["rtt_min_ms"] if probes else None,
                **({"contact": reach[c.code]} if c.code in reach else {}),
            }
        )

    # --- sites and components
    params: dict[str, Any] = {"since": since, "sites": [s.id for s in system.sites]}
    selects = [f"max(time) FILTER (WHERE site_id = {int(s.id)}) AS s{s.id}" for s in system.sites]
    comps = [c for s in system.sites for c in s.components]
    selects += [
        f"max(time) FILTER (WHERE {component_condition(system, c, params)}) AS c{c.id}" for c in comps
    ]
    row = (
        (
            await conn.execute(
                text(
                    f"SELECT {', '.join(selects)} FROM {MINUTE_TABLE[system.type_code]} "
                    "WHERE site_id = ANY(:sites) AND time >= :since"
                ),
                params,
            )
        )
        .mappings()
        .one()
    )
    marks = await running_marks(conn, system)
    sites = []
    for s in system.sites:
        last_rec = row[f"s{s.id}"]
        site_no_data = last_rec is None or last_rec < base - timedelta(minutes=g + th.site_no_data_min)
        comp_out = []
        for comp in s.components:
            last_valid = row[f"c{comp.id}"]
            late = g + (th.site_no_data_min if comp.is_dcp else th.field_missing_min)
            status = component_state(
                is_dcp=comp.is_dcp,
                in_service=_in_service(comp, now),
                lost=lost,
                stale=ingestion_stale,
                site_no_data=site_no_data,
                fresh=last_valid is not None and last_valid >= base - timedelta(minutes=late),
                marked=comp.id in marks,
            )
            comp_out.append(
                {
                    "type": comp.type_code,
                    "is_dcp": comp.is_dcp,
                    "status": status,
                    "last_valid_minute": last_valid,
                    **({"reason": marks[comp.id]} if status == "flagged" else {}),
                }
            )
        online = sum(1 for c in comp_out if c["status"] == "valid")
        sites.append(
            {
                "code": s.code,
                "slug": s.slug,
                "last_data_minute": last_rec,
                "no_data": site_no_data,
                "components_online": online,
                "components_total": len(comp_out),
                "components": comp_out,
            }
        )

    backup = (
        (
            await conn.execute(
                text(
                    "SELECT max(finished_at) FILTER (WHERE ok) AS last_ok, max(started_at) AS last_run FROM backup_run"
                )
            )
        )
        .mappings()
        .one()
    )

    return {
        "generated_at": now,
        "grace_minutes": g,
        "ingestion": ingest,
        "ingestion_stale": ingestion_stale,
        "cdps": cdps,
        "sites": sites,
        "last_data_minute": max(
            (s["last_data_minute"] for s in sites if s["last_data_minute"]), default=None
        ),
        "backup": {"last_ok": backup["last_ok"], "last_run": backup["last_run"]},
        "thresholds": th.__dict__,
    }


async def file_sources(
    conn: AsyncConnection, system: System, now: datetime, kind: str = "alarms"
) -> list[dict[str, Any]]:
    """The alarm (R3.1), report (R3.2) or AFTN (R3.12) file readers, one per CDP, for the health page. An alarm file exists only
    on days with an alarm, so the last row may be days old: only the last successful read says whether it works."""
    th = await thresholds(conn)
    rows = (
        await conn.execute(
            text("""
        SELECT n.code AS cdp, i.available, i.last_success_at, i.last_record_time, i.last_error, i.parse_warnings
        FROM ingest_status i LEFT JOIN cdp_node n ON n.id = i.cdp_id
        WHERE i.system_id = :s AND i.source LIKE :kind ORDER BY i.source
    """),
            {"s": system.id, "kind": f"%:{kind}"},
        )
    ).mappings()
    out = []
    for r in rows:
        lag = (now - r["last_success_at"]).total_seconds() / 60 if r["last_success_at"] else None
        out.append(
            {
                "cdp": r["cdp"],
                "available": r["available"],
                "stale": lag is None or lag > th.ingest_lag_min,
                "lag_min": round(lag, 1) if lag is not None else None,
                "last_record_time": r["last_record_time"],
                "parse_warnings": r["parse_warnings"],
                "last_error": r["last_error"],
            }
        )
    return out


def problems_from_status(system: System, status: dict[str, Any], now: datetime) -> list[dict[str, Any]]:
    """Derive the Problems panel. Parameters are public-safe codes only (FR-AUTH-006)."""
    out: list[dict[str, Any]] = []
    sys_link = f"/systems/{system.code}"

    def add(code: str, severity: str, link: str, **params: Any) -> None:
        out.append({"code": code, "severity": severity, "link": link, "params": params})

    # A fetched system without contact (WIDB, D:WIDB-T9): one item replaces the CDP, data and source items, after
    # an hour (Major) or a day (Critical); its screens say so from 15 minutes on.
    # AWS Digi says "no connection with the server", or "sign-in refused" when the server answers but refuses
    # SIMOLA's sign-in (E24, D:DIGI-P7), with the same severities.
    lost = [c for c in status["cdps"] if (c.get("contact") or {}).get("state") == "lost"]
    if lost:
        for c in lost:
            severity = contact.problem_severity(c["contact"]["since"], now)
            if severity is None:
                continue
            if system.type_code == "AWS":
                refused = c["contact"].get("reason") == contact.SIGN_IN_REFUSED
                code = "sign_in_refused" if refused else "server_no_connection"
                add(code, severity, sys_link, system=system.name_en, since=c["contact"]["since"])
            else:
                add(
                    "no_connection",
                    severity,
                    sys_link,
                    system=system.icao or system.code,
                    since=c["contact"]["since"],
                )
        out.sort(key=lambda p: SEVERITY_ORDER[p["severity"]])
        return out

    for src in status["ingestion"]:
        if not src["available"]:
            add("source_unavailable", "major", sys_link, cdp=src["cdp"])
        elif src["stale"]:
            add("ingest_stale", "major", sys_link, cdp=src["cdp"], lag_min=src["lag_min"])

    cdps = status["cdps"]
    not_producing = [c for c in cdps if c["data_flow"] == "not_producing"]
    all_down = bool(cdps) and len(not_producing) == len(cdps)
    if all_down and len(cdps) == 1:
        # One CDP (WIDB): "both CDPs" would be wrong; its CDP not producing data is the whole system down.
        add("cdp_no_data", "critical", sys_link, cdp=cdps[0]["code"], since=cdps[0]["last_data_minute"])
    elif all_down:
        add("cdp_all_no_data", "critical", sys_link)
    else:
        for c in not_producing:
            add("cdp_no_data", "major", sys_link, cdp=c["code"], since=c["last_data_minute"])
    for c in cdps:
        if c["reachability"] == "unreachable":
            add("cdp_unreachable", "major", sys_link, cdp=c["code"])

    if not all_down and not status["ingestion_stale"]:
        for s in status["sites"]:
            link = f"{sys_link}/sites/{s['slug']}"
            if s["no_data"]:
                add("site_no_data", "major", link, site=s["code"], since=s["last_data_minute"])
                continue
            for comp in s["components"]:
                if comp["status"] == "field_missing":
                    add(
                        "component_field_missing",
                        "minor",
                        link,
                        site=s["code"],
                        component=comp["type"],
                        since=comp["last_valid_minute"],
                    )

    if get_settings().backup_expected:
        last_ok = status["backup"]["last_ok"]
        overdue_h = status["thresholds"]["backup_overdue_h"]
        if last_ok is None or now - last_ok > timedelta(hours=overdue_h):
            add("backup_overdue", "minor", "/internal/health", last_ok=last_ok)

    out.sort(key=lambda p: SEVERITY_ORDER[p["severity"]])
    return out
