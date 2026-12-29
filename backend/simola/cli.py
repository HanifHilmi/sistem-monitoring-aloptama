"""Operator command line (NFR-OPS-001). Until the Admin UI exists (R2), jobs are started here.

simola migrate
simola load-history [--system WIDN-CAT3]              # enqueue reprocess from coverage start to today
simola load-history --system WIDB-CAT1 [--from 2025-05-01]   # a fetched system: fetch its files first, then read
simola reprocess --from 2026-10-01 --to 2026-10-31 [--sources minutes,alarms,reports,aftn] [--inline]
simola recompute --from 2026-01-01 --to 2026-10-31
simola jobs | simola cancel <id>
simola import-legacy-probes --csv v2_probes.csv       # one-off at cutover (FR-ING-014)
simola create-admin --username <name> [--display-name "<Full name>"]   # first Admin (FR-AUTH-001)
simola create-admin --username <name> --reset          # new password for an Admin who is locked out
simola propose-rules [--refresh]                       # proposed validity rules from the history, all off
simola import-records <file.json|-> --actor <name> [--dry-run]   # sensor records and calibrations, audited
simola import-equipment <file.json|-> --actor <name> [--dry-run] # supporting equipment, audited
simola import-topology <file.json|-> --actor <name> [--replace] [--dry-run]   # a system's drawing, audited
simola import-rules <file.json|-> --actor <name> [--dry-run]     # agreed validity rules, all off, audited
simola dev-reset                                       # development only
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import text

from simola.core.config import get_settings
from simola.core.db import make_engine
from simola.core.logging import setup_logging
from simola.core.timeutil import floor_minute
from simola.ingestion.cat3 import Cat3Ingestor
from simola.migrations.runner import ensure_app_role, migrate
from simola.registry import load_system
from simola.worker import jobs

DEFAULT_SYSTEM = "WIDN-CAT3"


async def _cmd_migrate(_a: argparse.Namespace) -> int:
    settings = get_settings()
    applied = await migrate(settings.asyncpg_dsn)
    role = None
    if settings.app_db_user and settings.app_db_password:
        await ensure_app_role(settings.asyncpg_dsn, settings.app_db_user, settings.app_db_password)
        role = settings.app_db_user
    print(json.dumps({"applied": applied, "app_role": role}))
    return 0


async def _with_system(code: str) -> tuple[Any, Any]:
    settings = get_settings()
    engine = make_engine(settings.database_url, pool_size=2, application_name="simola-cli")
    async with engine.connect() as conn:
        system = await load_system(conn, code)
    if system is None:
        await engine.dispose()
        raise SystemExit(f"unknown system {code!r}")
    return engine, system


async def _cmd_enqueue(job_type: str, params: dict[str, Any]) -> int:
    engine, _system = await _with_system(params["system"])
    try:
        job_id = await jobs.enqueue(engine, job_type, params)
        print(json.dumps({"job_id": job_id, "type": job_type, "params": params}))
    finally:
        await engine.dispose()
    return 0


async def _cmd_reprocess(a: argparse.Namespace) -> int:
    params: dict[str, Any] = {"system": a.system, "from": a.from_, "to": a.to}
    if a.sources:
        chosen = [x.strip() for x in a.sources.split(",") if x.strip()]
        unknown = sorted(set(chosen) - set(jobs.SOURCES))
        if unknown or not chosen:
            raise SystemExit(f"--sources takes {','.join(jobs.SOURCES)}; got {a.sources!r}")
        params["sources"] = [x for x in jobs.SOURCES if x in chosen]
    if not a.inline:
        return await _cmd_enqueue("reprocess", params)
    engine, system = await _with_system(a.system)
    try:
        ing = Cat3Ingestor(engine, system, get_settings())
        job_id = await jobs.enqueue(engine, "reprocess", params, created_by="cli-inline")
        job = await jobs.claim(engine)
        assert job is not None and job["id"] == job_id, "another job was queued first; run without --inline"

        async def _ing(_code: str) -> Cat3Ingestor:
            return ing

        await jobs.execute(engine, job, _ing)
        await _print_job(engine, job_id)
    finally:
        await engine.dispose()
    return 0


async def _print_job(engine: Any, job_id: int) -> None:
    async with engine.connect() as conn:
        row = (
            (
                await conn.execute(
                    text("SELECT id, type, status, message FROM job WHERE id = :i"), {"i": job_id}
                )
            )
            .mappings()
            .one()
        )
    print(json.dumps(dict(row), default=str))


async def _cmd_load_history(a: argparse.Namespace) -> int:
    engine, system = await _with_system(a.system)
    await engine.dispose()
    params = {
        "system": a.system,
        "from": a.from_ or system.coverage_start.date().isoformat(),
        "to": datetime.now(UTC).date().isoformat(),
    }
    # A fetched system (WIDB) has no share to read: its files come from the AWOS web page first (FR-ING-016).
    return await _cmd_enqueue("fetch" if system.fetched else "reprocess", params)


async def _cmd_recompute(a: argparse.Namespace) -> int:
    return await _cmd_enqueue("recompute", {"system": a.system, "from": a.from_, "to": a.to})


async def _cmd_jobs(_a: argparse.Namespace) -> int:
    engine = make_engine(get_settings().database_url, pool_size=1)
    try:
        async with engine.connect() as conn:
            rows = (
                (
                    await conn.execute(
                        text(
                            "SELECT id, type, status, round(progress::numeric, 3) AS progress, message, created_at, "
                            "finished_at FROM job ORDER BY id DESC LIMIT 20"
                        )
                    )
                )
                .mappings()
                .all()
            )
        for r in rows:
            print(json.dumps(dict(r), default=str))
    finally:
        await engine.dispose()
    return 0


async def _cmd_cancel(a: argparse.Namespace) -> int:
    engine = make_engine(get_settings().database_url, pool_size=1)
    try:
        async with engine.begin() as conn:
            n = (
                await conn.execute(
                    text(
                        "UPDATE job SET status = 'cancelled', finished_at = now() "
                        "WHERE id = :i AND status IN ('queued', 'running')"
                    ),
                    {"i": a.job_id},
                )
            ).rowcount
        print(json.dumps({"cancelled": bool(n)}))
    finally:
        await engine.dispose()
    return 0


async def _cmd_import_legacy(a: argparse.Namespace) -> int:
    """Import v2 live probe samples as legacy reachability (FR-ING-014).

    CSV columns: time (ISO-8601 UTC), cdp (CDP1/CDP2), reachable (t/f), rtt_ms. Export it read-only from v2
    with the runbook query, which excludes v2's minute-aligned backfill rows. SIMOLA's own probes win.
    """
    engine, system = await _with_system(a.system)
    agg: dict[tuple[int, datetime], list[Any]] = defaultdict(lambda: [0, 0, None])
    skipped = 0

    def _read_rows() -> list[dict[str, str]]:
        with open(a.csv, newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    for row in await asyncio.to_thread(_read_rows):
        t = datetime.fromisoformat(row["time"].replace("Z", "+00:00"))
        if t.tzinfo is None:
            raise SystemExit("CSV times must carry a UTC offset")
        if t == floor_minute(t):
            skipped += 1  # minute-aligned rows are v2 backfill (file presence), not probes
            continue
        cdp = system.cdp_by_code(row["cdp"])
        if cdp is None:
            skipped += 1
            continue
        cell = agg[(cdp.id, floor_minute(t))]
        cell[0] += 1
        ok = row["reachable"].strip().lower() in ("t", "true", "1")
        cell[1] += int(ok)
        if ok and row.get("rtt_ms"):
            rtt = float(row["rtt_ms"])
            cell[2] = rtt if cell[2] is None else min(cell[2], rtt)
    params = [{"time": k[1], "cdp_id": k[0], "a": v[0], "o": v[1], "r": v[2]} for k, v in agg.items()]
    days = sorted({k[1].date() for k in agg})
    try:
        async with engine.begin() as conn:
            if params:
                await conn.execute(
                    text("""
                    INSERT INTO cdp_minute_fact (time, cdp_id, probes_attempted, probes_ok, rtt_min_ms, probe_method)
                    VALUES (:time, :cdp_id, :a, :o, :r, 'legacy-v2')
                    ON CONFLICT (cdp_id, time) DO UPDATE
                       SET probes_attempted = EXCLUDED.probes_attempted, probes_ok = EXCLUDED.probes_ok,
                           rtt_min_ms = EXCLUDED.rtt_min_ms, probe_method = 'legacy-v2'
                     WHERE cdp_minute_fact.probes_attempted = 0 OR cdp_minute_fact.probe_method = 'legacy-v2'
                """),
                    params,
                )
            if days:
                await conn.execute(
                    text(
                        "INSERT INTO rollup_dirty (system_id, day) SELECT :s, d FROM unnest(CAST(:days AS date[])) d "
                        "ON CONFLICT (system_id, day) DO UPDATE SET marked_at = now()"
                    ),
                    {"s": system.id, "days": days},
                )
    finally:
        await engine.dispose()
    print(json.dumps({"minutes": len(params), "skipped_rows": skipped, "days": len(days)}))
    return 0


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\n")
    import getpass

    first = getpass.getpass("New password (12+ characters): ")
    if getpass.getpass("Again: ") != first:
        raise SystemExit("the two passwords differ")
    return first


async def _cmd_create_admin(a: argparse.Namespace) -> int:
    """First Admin (no self-registration, FR-AUTH-001), or a new password for an Admin who is locked out.

    Run in the worker container: docker exec -it <worker> simola create-admin --username <name>
    """
    from simola.auth import audit, passwords, sessions

    username = a.username.strip().lower()
    password = _read_password(a.password_stdin)
    problem = passwords.policy_problem(password, username)
    if problem:
        print(
            json.dumps({"error": problem, "rule": "12+ characters, not the username, not a common password"})
        )
        return 2
    password_hash = passwords.hash_password(password)
    engine = make_engine(get_settings().database_url, pool_size=1, application_name="simola-cli")
    try:
        async with engine.begin() as conn:
            row = (
                await conn.execute(
                    text("SELECT id, role FROM app_user WHERE username = :u FOR UPDATE"), {"u": username}
                )
            ).first()
            if a.reset:
                if row is None or row.role != "admin":
                    print(json.dumps({"error": "not_an_admin", "username": username}))
                    return 1
                await conn.execute(
                    text("""
                    UPDATE app_user SET password_hash = :h, must_change_password = false, active = true,
                           locked_until = NULL, failures_reset_at = now(), password_changed_at = now()
                    WHERE id = :id
                """),
                    {"h": password_hash, "id": row.id},
                )
                await sessions.end_all(conn, row.id)
                await audit.record(
                    conn,
                    "password_reset",
                    actor="cli",
                    entity_type="user",
                    entity_id=username,
                    after={"by": "server command"},
                )
                print(json.dumps({"reset": username}))
                return 0
            admins = await conn.scalar(text("SELECT count(*) FROM app_user WHERE role = 'admin' AND active"))
            if admins:
                print(json.dumps({"error": "admin_exists", "hint": "use the Users page, or --reset"}))
                return 1
            if row is not None:
                print(json.dumps({"error": "username_taken", "username": username}))
                return 1
            display_name = (a.display_name or username).strip()
            await conn.execute(
                text("""
                INSERT INTO app_user (username, display_name, role, password_hash, must_change_password, created_by)
                VALUES (:u, :n, 'admin', :h, false, 'cli')
            """),
                {"u": username, "n": display_name, "h": password_hash},
            )
            await audit.record(
                conn,
                "user_created",
                actor="cli",
                entity_type="user",
                entity_id=username,
                after={"username": username, "display_name": display_name, "role": "admin", "active": True},
            )
        print(json.dumps({"created_admin": username}))
        return 0
    finally:
        await engine.dispose()


async def _cmd_propose_rules(a: argparse.Namespace) -> int:
    """Proposed validity rules from each field's history (OPEN-08). They stay off until an Admin approves them."""
    from simola.dq.history import propose_rules

    engine, system = await _with_system(a.system)
    try:
        async with engine.begin() as conn:
            made = await propose_rules(conn, system, refresh=a.refresh)
        print(json.dumps({"proposed": made}, default=str))
        return 0
    finally:
        await engine.dispose()


async def _import_doc[T: BaseModel](a: argparse.Namespace, model: type[T]) -> T | None:
    """The JSON file of an import command (``-``: standard input), or None with the reason on standard error."""
    if not 1 <= len(a.actor.strip()) <= 60:
        print("refusing: --actor must be 1 to 60 characters", file=sys.stderr)
        return None
    if a.file == "-":
        raw = sys.stdin.read()
    else:
        raw = await asyncio.to_thread(Path(a.file).read_text, encoding="utf-8")
    try:
        return model.model_validate_json(raw)
    except ValidationError as exc:
        print(f"refusing: the file is not valid ({exc.error_count()} problem(s))", file=sys.stderr)
        for err in exc.errors():
            print(f"  {'.'.join(str(x) for x in err['loc'])}: {err['msg']}", file=sys.stderr)
        return None


def _refused(problems: list[str]) -> int:
    print("refusing: nothing was written", file=sys.stderr)
    for problem in problems:
        print(f"  {problem}", file=sys.stderr)
    return 2


async def _cmd_import_rules(a: argparse.Namespace) -> int:
    """Agreed validity rules from a JSON file (see simola/dq/rules_import.py), audited under --actor. It never turns
    a rule on and leaves the ones that are on alone. With --dry-run it only says what it would do."""
    from simola.dq.rules_import import RulesDoc, RulesRefused, counts, report, run_import

    doc = await _import_doc(a, RulesDoc)
    if doc is None:
        return 2
    actor = a.actor.strip()
    engine, system = await _with_system(doc.system)
    try:
        try:
            async with engine.begin() as conn:
                steps = await run_import(conn, system, doc, actor=actor, dry_run=a.dry_run)
        except RulesRefused as exc:
            return _refused(exc.problems)
        for line in report(system, steps):
            print(line)
        print(json.dumps({"system": system.code, **counts(steps), "dry_run": a.dry_run, "actor": actor}))
        return 0
    finally:
        await engine.dispose()


async def _cmd_import_records(a: argparse.Namespace) -> int:
    """Sensor records and calibrations from a JSON file (see simola/records_import.py), audited under --actor.
    With --dry-run everything is checked and counted, then rolled back."""
    from simola.records_import import ImportDoc, ImportRefused, run_import

    doc = await _import_doc(a, ImportDoc)
    if doc is None:
        return 2
    actor = a.actor.strip()
    engine, system = await _with_system(a.system)
    try:
        async with engine.connect() as conn:
            trans = await conn.begin()
            try:
                result = await run_import(conn, system, doc, actor=actor, today=datetime.now(UTC).date())
            except ImportRefused as exc:
                await trans.rollback()
                return _refused(exc.problems)
            if a.dry_run:
                await trans.rollback()
            else:
                await trans.commit()
        print(json.dumps({**result, "dry_run": a.dry_run, "actor": actor}))
        return 0
    finally:
        await engine.dispose()


async def _cmd_import_equipment(a: argparse.Namespace) -> int:
    """Supporting equipment from a private JSON file (see simola/equipment_import.py), audited under --actor. With
    --dry-run everything is checked and counted, then rolled back."""
    from simola.equipment_import import EquipmentDoc, run_import
    from simola.records_import import ImportRefused
    from simola.registry import load_systems

    doc = await _import_doc(a, EquipmentDoc)
    if doc is None:
        return 2
    actor = a.actor.strip()
    engine = make_engine(get_settings().database_url, pool_size=1, application_name="simola-cli")
    try:
        async with engine.connect() as conn:
            trans = await conn.begin()
            try:
                result = await run_import(
                    conn, await load_systems(conn), doc, actor=actor, today=datetime.now(UTC).date()
                )
            except ImportRefused as exc:
                await trans.rollback()
                return _refused(exc.problems)
            if a.dry_run:
                await trans.rollback()
            else:
                await trans.commit()
        print(json.dumps({**result, "dry_run": a.dry_run, "actor": actor}))
        return 0
    finally:
        await engine.dispose()


async def _cmd_import_topology(a: argparse.Namespace) -> int:
    """The drawing of a system's topology from a private JSON file (see simola/topology_import.py), audited under
    --actor. With --dry-run everything is checked, then rolled back."""
    from simola.records_import import ImportRefused
    from simola.registry import load_systems
    from simola.topology_import import TopologyDoc, run_import

    doc = await _import_doc(a, TopologyDoc)
    if doc is None:
        return 2
    actor = a.actor.strip()
    engine = make_engine(get_settings().database_url, pool_size=1, application_name="simola-cli")
    try:
        async with engine.connect() as conn:
            trans = await conn.begin()
            try:
                result = await run_import(conn, await load_systems(conn), doc, actor=actor, replace=a.replace)
            except ImportRefused as exc:
                await trans.rollback()
                return _refused(exc.problems)
            if a.dry_run:
                await trans.rollback()
            else:
                await trans.commit()
        print(json.dumps({"system": doc.system, **result, "dry_run": a.dry_run, "actor": actor}))
        return 0
    finally:
        await engine.dispose()


async def _cmd_dev_reset(_a: argparse.Namespace) -> int:
    settings = get_settings()
    if settings.environment != "development":
        print("refusing: dev-reset only runs with SIMOLA_ENVIRONMENT=development", file=sys.stderr)
        return 2
    engine = make_engine(settings.database_url, pool_size=1)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA public CASCADE"))
            await conn.execute(text("CREATE SCHEMA public"))
    finally:
        await engine.dispose()
    return await _cmd_migrate(_a)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="simola", description="SIMOLA operator commands")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate", help="apply database migrations")
    for name in ("reprocess", "recompute"):
        sp = sub.add_parser(name, help=f"enqueue a {name} job for a UTC date range")
        sp.add_argument("--system", default=DEFAULT_SYSTEM)
        sp.add_argument(
            "--from", dest="from_", required=True, type=lambda s: date.fromisoformat(s).isoformat()
        )
        sp.add_argument("--to", required=True, type=lambda s: date.fromisoformat(s).isoformat())
        if name == "reprocess":
            sp.add_argument("--inline", action="store_true", help="run in this process instead of the worker")
            sp.add_argument(
                "--sources",
                help="files to read again, comma-separated: minutes,alarms,reports,aftn (default: all)",
            )
    lh = sub.add_parser(
        "load-history",
        help="enqueue reprocess (a fetched system: fetch, then read) from coverage start to today",
    )
    lh.add_argument("--system", default=DEFAULT_SYSTEM)
    lh.add_argument(
        "--from",
        dest="from_",
        type=lambda s: date.fromisoformat(s).isoformat(),
        help="start later than coverage",
    )
    sub.add_parser("jobs", help="list recent jobs")
    c = sub.add_parser("cancel", help="cancel a queued or running job")
    c.add_argument("job_id", type=int)
    il = sub.add_parser("import-legacy-probes", help="import v2 probe samples (CSV) as legacy reachability")
    il.add_argument("--system", default=DEFAULT_SYSTEM)
    il.add_argument("--csv", required=True)
    ca = sub.add_parser("create-admin", help="create the first Admin, or reset a locked-out Admin's password")
    ca.add_argument("--username", required=True)
    ca.add_argument("--display-name")
    ca.add_argument("--reset", action="store_true", help="new password for an existing Admin")
    ca.add_argument("--password-stdin", action="store_true", help="read the password from standard input")
    pr = sub.add_parser("propose-rules", help="proposed validity rules from the history, all off (OPEN-08)")
    pr.add_argument("--system", default=DEFAULT_SYSTEM)
    pr.add_argument("--refresh", action="store_true", help="work the field statistics out again")
    ir = sub.add_parser("import-records", help="sensor records and calibrations from a JSON file, audited")
    ir.add_argument("file", help="the JSON file, or - for standard input")
    ir.add_argument("--actor", required=True, help="the name the audit log shows for these changes")
    ir.add_argument("--system", default=DEFAULT_SYSTEM)
    ir.add_argument("--dry-run", action="store_true", help="check and count, then roll back")
    ie = sub.add_parser("import-equipment", help="supporting equipment from a private JSON file, audited")
    ie.add_argument("file", help="the JSON file, or - for standard input; each entry names its system")
    ie.add_argument("--actor", required=True, help="the name the audit log shows for these changes")
    ie.add_argument("--dry-run", action="store_true", help="check and count, then roll back")
    it = sub.add_parser(
        "import-topology", help="the drawing of a system's topology from a private JSON file, audited"
    )
    it.add_argument("file", help="the JSON file, or - for standard input; it names its own system")
    it.add_argument("--actor", required=True, help="the name the audit log shows for the save")
    it.add_argument("--replace", action="store_true", help="put it in the place of the saved drawing")
    it.add_argument("--dry-run", action="store_true", help="check, then roll back")
    iu = sub.add_parser("import-rules", help="agreed validity rules from a JSON file, all off, audited")
    iu.add_argument("file", help="the JSON file, or - for standard input; it names its own system")
    iu.add_argument("--actor", required=True, help="the name the audit log shows for these changes")
    iu.add_argument("--dry-run", action="store_true", help="only say what would change")
    sub.add_parser("dev-reset", help="drop and recreate the schema (development only)")
    return p


COMMANDS = {
    "migrate": _cmd_migrate,
    "reprocess": _cmd_reprocess,
    "recompute": _cmd_recompute,
    "load-history": _cmd_load_history,
    "jobs": _cmd_jobs,
    "cancel": _cmd_cancel,
    "import-legacy-probes": _cmd_import_legacy,
    "create-admin": _cmd_create_admin,
    "propose-rules": _cmd_propose_rules,
    "import-records": _cmd_import_records,
    "import-equipment": _cmd_import_equipment,
    "import-topology": _cmd_import_topology,
    "import-rules": _cmd_import_rules,
    "dev-reset": _cmd_dev_reset,
}


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(get_settings().log_level)
    return asyncio.run(COMMANDS[args.cmd](args))


if __name__ == "__main__":
    raise SystemExit(main())
