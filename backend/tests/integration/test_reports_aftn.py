"""The AFTN check against a real database, with CDP1's AFTN logs of 1 and 2 November 2026 (R3.12).

Runs after test_reports.py, which stores both CDPs' report logs of 1 November. CDP2 has no AFTN log on those days, as
on most days: AFTN goes out from CDP1, the default CDP, only [D:AFTN-D9]. On 1 November CDP2 logged six reports of
its own (at 00:29 and 21:28–23:28), which are not checked; every report CDP1 logged was sent.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola import aftn, netfigures, network, reports
from simola.core.config import get_settings
from simola.ingestion.cat3 import Cat3Ingestor
from simola.registry import System, load_system, load_systems
from simola.worker import jobs
from tests.conftest import fixture_text
from tests.integration.browser import Browser, _add_user

pytestmark = pytest.mark.integration

SYS = "/api/v1/systems/WIDN-CAT3"
DAY = date(2026, 11, 1)
NEXT = date(2026, 11, 2)
NOW = datetime(2026, 11, 2, 3, 0, tzinfo=UTC)
LATER = date(2026, 11, 3)  # a day of made-up reports and a CDP2 message, for the Problems panel


async def _system(engine: AsyncEngine) -> System:
    async with engine.connect() as conn:
        system = await load_system(conn, "WIDN-CAT3")
    assert system is not None
    return system


def _count(name: str, day: date) -> int:
    return len(aftn.parse_text(fixture_text(name), day).messages)


async def test_every_message_is_stored_once_and_rereading_adds_nothing(engine: AsyncEngine) -> None:
    system = await _system(engine)
    ingestor = Cat3Ingestor(engine, system, get_settings())
    await ingestor.reports.reprocess_day(DAY, now=NOW)  # stored already by test_reports.py: adds nothing
    n = _count("cdp1_AFTN.20261101.log", DAY)
    assert n == 116
    first = await ingestor.aftn.reprocess_day(DAY, now=NOW)
    assert first["cdps"] == {
        "CDP1": {"file": True, "messages": n, "new": n, "warnings": 0},
        "CDP2": {"file": False, "messages": 0, "new": 0, "warnings": 0},  # no AFTN log that day (E16)
    }
    again = await ingestor.aftn.reprocess_day(DAY, now=NOW)
    assert again["cdps"]["CDP1"]["new"] == 0
    await ingestor.aftn.reprocess_day(NEXT, now=NOW)
    async with engine.connect() as conn:
        # FR-ING-015 acceptance 1: every message of the day's file exactly once
        stored = (
            await conn.execute(
                text("SELECT seq, channel FROM aftn_message WHERE cdp_id = 1 AND file_day = :d ORDER BY seq"),
                {"d": DAY},
            )
        ).all()
        files = (  # only these two days: an earlier reprocess job with every source also read 3 November
            await conn.execute(
                text(
                    "SELECT cdp_id, day, found, messages FROM aftn_file"
                    " WHERE day IN (:d, :n) ORDER BY day, cdp_id"
                ),
                {"d": DAY, "n": NEXT},
            )
        ).all()
    assert [r.seq for r in stored] == list(range(1, n + 1))
    assert stored[0].channel == "MCA001" and stored[-1].channel == f"MCA{n:03}"
    assert [tuple(r) for r in files] == [
        (1, DAY, True, n),
        (2, DAY, False, 0),
        (1, NEXT, True, _count("cdp1_AFTN.20261102.log", NEXT)),
        (2, NEXT, False, 0),
    ]


async def test_the_live_reader_records_each_look(engine: AsyncEngine) -> None:
    system = await _system(engine)
    reader = Cat3Ingestor(engine, system, get_settings()).aftn
    assert await reader.cycle(datetime(2026, 11, 2, 1, 0, tzinfo=UTC)) == {"CDP1": 0, "CDP2": 0}
    async with engine.connect() as conn:
        status = (
            await conn.execute(
                text("SELECT source, available FROM ingest_status WHERE source LIKE :k"), {"k": "%:aftn"}
            )
        ).all()
    assert sorted(status) == [("WIDN-CAT3:CDP1:aftn", True), ("WIDN-CAT3:CDP2:aftn", True)]


async def test_signed_in_users_see_whether_each_report_was_sent(engine: AsyncEngine) -> None:
    await _add_user(engine, "aftn-viewer", "viewer")
    async with Browser() as visitor:
        assert (await visitor.get(f"{SYS}/reports?day=2026-11-01&type=metar")).status_code == 401  # (D:RPT)
        assert (await visitor.get(f"{SYS}/aftn?day=2026-11-01")).status_code == 401
    async with Browser() as viewer:
        assert (await viewer.login("aftn-viewer")).status_code == 200
        page = (await viewer.get(f"{SYS}/reports?day=2026-11-01&type=metar")).json()
        none = {"waiting": 0, "not_sent": 0, "unknown": 0}
        assert page["aftn"] == {
            "metar": {"sent": 55, **none, "not_checked": 5},
            "metreport": {"sent": 57, **none, "not_checked": 1},
            "taf": {"sent": 3, **none, "not_checked": 0},
        }
        states = {r["logged_at"][11:19]: r["aftn"] for r in page["reports"]}
        assert states["21:28:45"]["state"] == "not_checked"  # CDP2's own METAR [D:AFTN-D9]
        assert states["21:27:57"]["state"] == "sent" and states["21:27:57"]["channel"].startswith("MCA")
        assert states["21:27:57"]["cdp"] == "CDP1" and states["21:27:57"]["filed_at"].startswith(
            "2026-11-01T21:28"
        )
        assert states["21:27:57"]["wrong_heading"] is None
        taf = (await viewer.get(f"{SYS}/reports?day=2026-11-01&type=taf")).json()
        assert {r["aftn"]["state"] for r in taf["reports"]} == {"sent"}  # the bulletin heading is ignored
        latest = (await viewer.get(f"{SYS}/reports/latest")).json()
        assert latest["metreport"][0]["aftn"]["state"] == "sent"
        found = (await viewer.get(f"{SYS}/reports/search?from=2026-11-01&to=2026-11-01&type=metar")).json()
        assert all("aftn" in r for r in found["reports"])

        day = (await viewer.get(f"{SYS}/aftn?day=2026-11-01")).json()
        assert day["sender"] == "CDP1"
        assert [(f["cdp"], f["found"], f["messages"]) for f in day["files"]] == [
            ("CDP1", True, 116),
            ("CDP2", False, 0),
        ]
        # FR-RPT-006: only the first message, the 00:00 METAR logged on 31 October, matches no stored report
        unmatched = [m for m in day["messages"] if m["report"] is None]
        assert [(m["channel"], m["text"][:19]) for m in unmatched] == [("MCA001", "METAR WIDN 010000Z ")]
        assert day["messages"][1]["report"]["type"] in ("metar", "metreport")
        assert all(m["addressees"] == ["WIDNZTZA"] and m["originator"] == "WIDNYMYX" for m in day["messages"])
        # every heading fits its kind of report [D:AFTN-D10]
        assert not any(m["wrong_heading"] for m in day["messages"])


async def test_a_reprocess_can_read_the_aftn_logs_only(engine: AsyncEngine) -> None:
    await _add_user(engine, "aftn-admin", "admin")
    system = await _system(engine)
    ingestor = Cat3Ingestor(engine, system, get_settings())
    async with engine.begin() as conn:  # only one reprocess may be queued: clear what earlier tests left
        await conn.execute(text("UPDATE job SET status = 'cancelled' WHERE status IN ('queued', 'running')"))
    async with Browser() as admin:
        assert (await admin.login("aftn-admin")).status_code == 200
        r = await admin.send(
            "POST",
            "/api/v1/admin/jobs",
            {"type": "reprocess", "from": "2026-11-01", "to": "2026-11-01", "sources": ["aftn"]},
        )
        assert r.status_code == 201, r.text
        job = r.json()
        async with engine.begin() as conn:
            await conn.execute(text("UPDATE job SET status = 'running' WHERE id = :id"), {"id": job["id"]})

        async def ingestor_for(_code: str) -> Cat3Ingestor:
            return ingestor

        await jobs.execute(
            engine, {"id": job["id"], "type": "reprocess", "params": job["params"]}, ingestor_for
        )
        done = (await admin.get(f"/api/v1/admin/jobs/{job['id']}")).json()
        assert done["status"] == "done", done
        assert done["message"] == "reprocessed 1 day(s) of AFTN files; 0 new AFTN message(s)"
        assert "aftn:CDP1=116 aftn:CDP2=no-file" in done["log"]


CDP2_LOG = (
    "(0x1)AWI070\r\r\nGG WIDNZTZA\r\r\n030800 XXXXYYYY\r\r\n(0x2)SAID32 WIDNYMYX 030800 \r\r\n"
    "METAR WIDN 030800Z 06005KT 9999 FEW020 31/24 Q1012 NOSIG=\r\r\n(0xb)(0x3)\r\n"
)


async def _network(engine: AsyncEngine, now: datetime) -> dict[str, Any]:
    async with engine.connect() as conn:
        return await network.view(conn, await load_systems(conn), "24h", now)


async def test_the_network_page_follows_the_messages(engine: AsyncEngine) -> None:
    """FR-NET-004: the 24 hours to 2 November 03:00. The last message in the logs went out at 01:28."""
    a = (await _network(engine, NOW + timedelta(seconds=19)))["aftn"]
    assert (a["system"], a["sender"], a["state"], a["since"]) == ("WIDN-CAT3", "CDP1", "sending", None)
    assert (a["sent"], a["not_sent"], a["unknown"]) == (102, 0, 0)  # CDP2's own six reports aren't counted
    assert len(a["slots"]) == 48 and sum(s["sent"] for s in a["slots"]) == 102
    assert a["last"] == datetime(2026, 11, 2, 1, 28, tzinfo=UTC)
    assert a["next"] == datetime(2026, 11, 2, 3, 30, tzinfo=UTC)
    # reports go out every half hour: after two hours of nothing there is nothing to judge it by
    late = (await _network(engine, NOW + timedelta(minutes=30)))["aftn"]
    assert (late["state"], late["next"]) == ("unknown", None)


async def test_another_application_reads_whether_aftn_sends(engine: AsyncEngine) -> None:
    """FR-INT-006: as the network page says it, with the counts of the 24 hours and no message in the answer."""
    system = await _system(engine)
    async with engine.connect() as conn:
        now = await aftn.link_status(conn, system, NOW)
        silent = await aftn.link_status(conn, system, NOW + timedelta(minutes=30))
    checked = now.pop("checked_at")
    assert checked is not None and checked.tzinfo is not None
    assert now == {
        "generated_at": NOW,
        "system": "WIDN-CAT3",
        "sender": "CDP1",
        "state": "sending",
        "since": None,
        "last_sent_at": datetime(2026, 11, 2, 1, 28, tzinfo=UTC),
        # CDP2's own five reports since 03:00 aren't checked: AFTN goes out from CDP1 only
        "last_24h": {"sent": 102, "waiting": 0, "not_sent": 0, "unknown": 0, "not_checked": 5},
    }
    assert (silent["state"], silent["since"]) == ("unknown", None)


async def test_the_problems_panel_and_the_month(engine: AsyncEngine) -> None:
    """D4 and D9 on a made-up 3 November: CDP2 sent a METAR at 08:00 (a fault), then CDP1 issued two METARs at 10:00
    and 10:30 and its AFTN log stayed empty."""
    system = await _system(engine)
    cdp1, cdp2 = system.cdps
    made_up = [
        reports.ReportRow(
            "metar", "METAR", datetime(2026, 11, 3, h, m, 40, tzinfo=UTC), f"METAR WIDN 03{h:02}{m:02}Z="
        )
        for h, m in ((9, 58), (10, 28))
    ]
    async with engine.begin() as conn:
        await reports.store(conn, system, cdp1, made_up)
        await aftn.store(conn, system, cdp2, LATER, aftn.parse_text(CDP2_LOG, LATER), NOW)
        await aftn.mark_read(conn, system, cdp1, LATER, found=False, messages=0, now=NOW + timedelta(days=2))
    now = datetime(2026, 11, 3, 11, 0, tzinfo=UTC)
    async with engine.connect() as conn:
        items = {p["code"]: p for p in await aftn.problems(conn, system, now)}
        month = await aftn.month_summary(
            conn, system, datetime(2026, 11, 1, tzinfo=UTC), datetime(2026, 12, 1, tzinfo=UTC), now
        )
        issued = await aftn.period_counts(
            conn, system, datetime(2026, 11, 1, tzinfo=UTC), datetime(2026, 11, 4, tzinfo=UTC), now
        )
        # E17: with CDP1's folder never read for 4 November, a report from then is "unknown"
        w = await aftn.window(conn, system, now, now + timedelta(days=1), now + timedelta(days=2))
    assert items["aftn_stopped"]["severity"] == "critical"
    assert items["aftn_stopped"]["params"]["since"] == made_up[0].logged_at
    assert items["aftn_not_sent"]["params"] == {"n": 2}
    assert items["aftn_not_sent"]["link"].endswith("day=2026-11-03&type=metar&aftn=not_sent")
    assert items["aftn_other_cdp"]["params"] == {"n": 1, "cdp": "CDP2", "sender": "CDP1"}
    page = await _network(engine, now)  # the network page says the same (FR-NET-004)
    assert (page["aftn"]["state"], page["aftn"]["since"]) == ("stopped", made_up[0].logged_at)
    assert (page["aftn"]["sent"], page["aftn"]["not_sent"], page["aftn"]["next"]) == (0, 2, None)
    assert [(e["from"], e["to"], e["reports"]) for e in page["events"] if e["kind"] == "aftn"] == [
        (made_up[0].logged_at, None, 2)
    ]
    async with engine.connect() as conn:  # and so does what an application reads of AFTN (FR-INT-006)
        status = await aftn.link_status(conn, system, now)
    assert (status["state"], status["since"]) == ("stopped", made_up[0].logged_at)
    assert (status["last_24h"]["sent"], status["last_24h"]["not_sent"]) == (0, 2)
    async with engine.connect() as conn:  # and so does what LOGTEK reads (FR-INT-005)
        systems = await load_systems(conn)
        days = await netfigures.figures_between(
            conn, systems, now - timedelta(days=1), now + timedelta(hours=1), now
        )
        second = await netfigures.figures_between(  # only the second of the two reports is in it
            conn, systems, made_up[1].logged_at - timedelta(minutes=5), now, now
        )
    stop = {"from": made_up[0].logged_at, "to": None, "reports": 2}
    assert days["aftn"]["stops"] == [stop] and days["aftn"]["not_sent"] == 2
    assert second["aftn"]["stops"] == [stop]
    assert (second["aftn"]["issued"], second["aftn"]["not_sent"]) == (1, 1)
    assert month["total"] == 117 and month["sent"] == 115 and month["not_sent"] == 2
    assert issued == {  # FR-INT-004: the same counts for a shift
        "issued": 117,
        "sent": 115,
        "waiting": 0,
        "not_sent": 2,
        "unknown": 0,
        "not_checked": 6,
    }
    assert month["not_checked"] == 6 and month["other_cdps"] == {"CDP2": 1}
    assert month["longest"] == {"from": made_up[0].logged_at, "to": made_up[1].logged_at, "reports": 2}
    assert (
        w.status(datetime(2026, 11, 4, 9, 0, tzinfo=UTC), "METAR WIDN 040900Z=", [cdp1.id]).state == "unknown"
    )
