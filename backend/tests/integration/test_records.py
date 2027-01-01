"""Records, parts and calibration against a real database (R2.5, R3.7, FR-REG-004/005, FR-AUD-003, UAT U5).

U5: recording a calibration gives the right status on every page that shows it, to signed-in users only (D:LAIK); an overdue one is a Problems item;
serial and part numbers are hidden from the public; the figure trace lists a flag on the component. R3.7: a
sensor's parts are added, corrected, replaced and removed with their history and audit entries. The tests put
every record back as they found it.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola import records
from simola.cli import _cmd_import_records
from simola.records import laik_count
from simola.records_import import ImportDoc, ImportRefused, run_import
from simola.registry import load_system
from tests.integration.browser import Browser, _add_user

pytestmark = pytest.mark.integration

SYS = "/api/v1/systems/WIDN-CAT3"
EMPTY_META = {"sensor_type": None, "installed_on": None, "notes": None}


async def _drop_parts(engine: AsyncEngine, component_ids: list[int]) -> None:
    """Parts are never deleted by the API (they are history); the tests clear their own."""
    async with engine.begin() as conn:
        await conn.execute(
            text("""
            UPDATE calibration_record SET part_id = NULL
            WHERE part_id IN (SELECT id FROM component_part WHERE component_id = ANY(:c))
        """),
            {"c": component_ids},
        )
        await conn.execute(
            text("UPDATE component_part SET replaces = NULL WHERE component_id = ANY(:c)"),
            {"c": component_ids},
        )
        await conn.execute(
            text("DELETE FROM component_part WHERE component_id = ANY(:c)"), {"c": component_ids}
        )


def _today() -> date:
    return datetime.now(UTC).date()


@pytest.fixture(scope="module")
async def recorder(engine: AsyncEngine) -> AsyncIterator[str]:
    await _add_user(engine, "rec-admin", "admin")
    await _add_user(engine, "rec-viewer", "viewer")
    yield "rec-admin"
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE job SET status = 'cancelled' WHERE status IN ('queued', 'running')"))


async def _ids(admin: Browser) -> dict[str, dict[str, Any]]:
    rows = (await admin.get("/api/v1/admin/components")).json()
    return {f"{c['site']}:{c['type']}": c for c in rows}


async def _audit(admin: Browser, action: str, actor: str | None = None) -> list[dict[str, Any]]:
    """The audit log keeps the entries of every test before this one; ``actor`` leaves only one user's."""
    events = (await admin.get(f"/api/v1/admin/audit?action={action}")).json()["events"]
    return [e for e in events if actor in (None, e["actor"])]


async def _asset(b: Browser, key: str) -> dict[str, Any]:
    site, type_ = key.split(":")
    assets = (await b.get(f"{SYS}/assets")).json()
    return next(c for c in assets["components"] if c["site"] == site and c["type"] == type_)


async def _overdue(b: Browser) -> list[dict[str, Any]]:
    problems = (await b.get(f"{SYS}/problems")).json()["problems"]
    return [p for p in problems if p["code"] in ("calibration_overdue", "calibrations_overdue")]


async def test_u5_calibration_status_problems_and_hidden_serials(engine: AsyncEngine, recorder: str) -> None:
    today = _today()
    async with Browser() as admin, Browser() as viewer, Browser() as visitor:
        assert (await admin.login(recorder)).status_code == 200
        assert (await viewer.login("rec-viewer")).status_code == 200
        rows = await _ids(admin)
        atrh = rows["04:ATRH"]
        assert atrh["calibration"] == {
            "status": "unknown",
            "last": None,
            "next_due": None,
            "days_left": None,
            "validated_on": None,
            "pending": False,
            "result": None,
            "state": "none",
            "laik": False,
            "in_service": True,
            "id": None,
        }
        assert atrh["meta"] == EMPTY_META and atrh["parts"] == []

        # The sensor's own record: the sensor as a whole.
        meta = {**EMPTY_META, "sensor_type": " Thermohygrometer w/ MARS ", "installed_on": "2024-03-01"}
        saved = await admin.send("PUT", f"/api/v1/admin/components/{atrh['id']}/meta", meta)
        assert saved.status_code == 200, saved.text
        assert saved.json() == {**meta, "sensor_type": "Thermohygrometer w/ MARS"}
        [event] = await _audit(admin, "component_meta_changed")
        assert event["entity_id"] == "04:ATRH" and event["after"]["sensor_type"] == "Thermohygrometer w/ MARS"
        assert event["before"]["sensor_type"] is None

        # Its parts (R3.7): everyone sees the model, only signed-in users the numbers and notes.
        probe = await admin.send(
            "POST",
            f"/api/v1/admin/components/{atrh['id']}/parts",
            {
                "role": " Thermohygrometer ",
                "manufacturer": "Vaisala",
                "model": "HMP155",
                "serial_number": "SN-0001",
                "part_number": "PN-77",
                "installed_on": "2024-03-01",
                "notes": "Spare kept in the store",
            },
        )
        assert probe.status_code == 201, probe.text
        assert probe.json()["role"] == "Thermohygrometer" and probe.json()["created_by"] == recorder
        [pub] = (await _asset(visitor, "04:ATRH"))["parts"]
        assert pub["model"] == "HMP155" and pub["role"] == "Thermohygrometer"
        assert not {"serial_number", "part_number", "notes", "created_by", "removed_reason"} & pub.keys()
        [full] = (await _asset(viewer, "04:ATRH"))["parts"]
        assert full["serial_number"] == "SN-0001" and full["part_number"] == "PN-77"
        assert (await _ids(admin))["04:ATRH"]["parts"][0]["id"] == probe.json()["id"]

        # An old calibration with a 12-month interval: overdue, and a minor Problems item for signed-in users.
        old_day = today - timedelta(days=400)
        draft = {
            "component_id": atrh["id"],
            "date": old_day.isoformat(),
            "performed_by": "Calibration lab",
            "certificate": "CAL/1",
            "next_due": None,
            "interval_months": 12,
            "notes": None,
            "part_id": probe.json()["id"],  # R3.7: the certificate names the probe
        }
        old = await admin.send("POST", "/api/v1/admin/calibrations", draft)
        assert old.status_code == 201, old.text
        assert old.json()["created_by"] == recorder and old.json()["interval_months"] == 12
        assert old.json()["part"] == {
            "id": probe.json()["id"],
            "role": "Thermohygrometer",
            "serial_number": "SN-0001",
        }
        due = date.fromisoformat(old.json()["next_due"])
        assert (due.year - old_day.year) * 12 + due.month - old_day.month == 12 and due < today
        status = (await _ids(admin))["04:ATRH"]["calibration"]
        assert status == {
            "status": "overdue",
            "last": old_day.isoformat(),
            "next_due": due.isoformat(),
            "days_left": (due - today).days,
            "validated_on": None,
            "pending": True,  # no validation date: the certificate is pending
            "result": None,
            "state": "overdue",
            "laik": False,
            "in_service": True,
            "id": old.json()["id"],
        }
        assert (await _asset(viewer, "04:ATRH"))["calibration"]["status"] == "overdue"
        # The public only learns whether a component is calibrated, without a date or the setting (D:LAIK).
        assert await _overdue(visitor) == []
        public = (await visitor.get(f"{SYS}/assets")).json()
        assert public.keys() == {"station", "sites", "components"}
        assert all(c.keys() == {"site", "type", "meta", "parts", "calibrated"} for c in public["components"])
        assert (await _asset(visitor, "04:ATRH"))["calibrated"] is False  # overdue
        assert (await _asset(visitor, "04:BARO"))["calibrated"] is None  # no record
        assert await _overdue(viewer) == [
            {
                "code": "calibration_overdue",
                "severity": "minor",
                "link": "/systems/WIDN-CAT3/sites/04",
                "params": {
                    "site": await _site_code(visitor, "04"),
                    "component": "ATRH",
                    "due": due.isoformat(),
                },
            }
        ]

        # A new calibration today, due in 20 days: due soon within the 30-day window, and the Problems item goes.
        new = await admin.send(
            "POST",
            "/api/v1/admin/calibrations",
            {
                **draft,
                "date": today.isoformat(),
                "next_due": (today + timedelta(days=20)).isoformat(),
                "interval_months": None,
            },
        )
        assert new.status_code == 201, new.text
        assert (await _ids(admin))["04:ATRH"]["calibration"]["status"] == "due_soon"
        assert (await _asset(viewer, "04:ATRH"))["calibration"]["days_left"] == 20
        assert (await _asset(visitor, "04:ATRH"))["calibrated"] is True
        assert await _overdue(viewer) == []

        # A shorter window makes it OK; the setting takes whole days from 1 to 180 only.
        for bad in (0, 181, 1.5, "10"):
            r = await admin.send("PUT", "/api/v1/admin/settings/calibration_due_soon_days", {"value": bad})
            assert r.status_code == 422, bad
        r = await admin.send("PUT", "/api/v1/admin/settings/calibration_due_soon_days", {"value": 10})
        assert r.status_code == 200 and r.json()["calibration_due_soon_days"] == 10
        assert (await _ids(admin))["04:ATRH"]["calibration"]["status"] == "ok"
        assert (await viewer.get(f"{SYS}/assets")).json()["due_soon_days"] == 10
        r = await admin.send("PUT", "/api/v1/admin/settings/calibration_due_soon_days", {"value": 30})
        assert r.status_code == 200

        # Correcting the new record moves the status; the audit keeps what it was.
        fixed = await admin.send(
            "PATCH",
            f"/api/v1/admin/calibrations/{new.json()['id']}",
            {
                **draft,
                "date": today.isoformat(),
                "next_due": (today + timedelta(days=5)).isoformat(),
                "interval_months": None,
            },
        )
        assert fixed.status_code == 200, fixed.text
        assert fixed.json()["updated_by"] == recorder
        assert (await _ids(admin))["04:ATRH"]["calibration"]["days_left"] == 5
        [changed] = await _audit(admin, "calibration_changed")
        assert changed["entity_id"] == str(new.json()["id"])
        assert changed["after"] == {"next_due": (today + timedelta(days=5)).isoformat()}

        # Validating its certificate clears "pending" everywhere; the validation cannot come before the calibration.
        corrected = {
            **draft,
            "date": today.isoformat(),
            "next_due": (today + timedelta(days=5)).isoformat(),
            "interval_months": None,
        }
        assert (await _ids(admin))["04:ATRH"]["calibration"]["pending"] is True
        r = await admin.send(
            "PATCH",
            f"/api/v1/admin/calibrations/{new.json()['id']}",
            {**corrected, "validated_on": (today - timedelta(days=1)).isoformat()},
        )
        assert (r.status_code, r.json()["code"]) == (422, "validated_before_date")
        r = await admin.send(
            "PATCH",
            f"/api/v1/admin/calibrations/{new.json()['id']}",
            {**corrected, "validated_on": today.isoformat()},
        )
        assert r.status_code == 200 and r.json()["validated_on"] == today.isoformat()
        assert (await _ids(admin))["04:ATRH"]["calibration"]["pending"] is False
        assert (await _asset(viewer, "04:ATRH"))["calibration"]["validated_on"] == today.isoformat()

        history = (await admin.get(f"/api/v1/admin/components/{atrh['id']}/calibrations")).json()
        assert [h["id"] for h in history] == [new.json()["id"], old.json()["id"]]  # newest first

        # Removing the new record falls back to the old one (overdue again). The row is kept.
        gone = await admin.send("DELETE", f"/api/v1/admin/calibrations/{new.json()['id']}")
        assert gone.status_code == 200 and gone.json() == {"removed": new.json()["id"]}
        assert (
            await admin.send("DELETE", f"/api/v1/admin/calibrations/{new.json()['id']}")
        ).status_code == 404
        assert (await _ids(admin))["04:ATRH"]["calibration"]["status"] == "overdue"
        assert [
            h["id"] for h in (await admin.get(f"/api/v1/admin/components/{atrh['id']}/calibrations")).json()
        ] == [old.json()["id"]]
        async with engine.connect() as conn:
            kept = (
                await conn.execute(
                    text("SELECT removed_by, removed_at IS NOT NULL FROM calibration_record WHERE id = :id"),
                    {"id": new.json()["id"]},
                )
            ).one()
        assert tuple(kept) == (recorder, True)
        assert len(await _audit(admin, "calibration_added", recorder)) == 2
        assert len(await _audit(admin, "calibration_removed", recorder)) == 1

        # Refusals, with the codes the screens show.
        refusals = [
            ({**draft, "date": (today + timedelta(days=1)).isoformat()}, 422, "date_in_future"),
            ({**draft, "performed_by": "  "}, 422, "performed_by_required"),
            ({**draft, "interval_months": 121}, 422, "invalid_interval"),
            (
                {**draft, "interval_months": None, "next_due": old_day.isoformat()},
                422,
                "next_due_before_date",
            ),
            ({**draft, "interval_months": None}, 422, "next_due_required"),
            ({**draft, "result": "laik"}, 422, "validated_on_required"),
            ({**draft, "component_id": 999999}, 404, "component_not_found"),
            ({**draft, "component_id": rows["04:BARO"]["id"]}, 422, "part_not_installed"),  # not its part
            ({**draft, "part_id": 999999}, 422, "part_not_installed"),
        ]
        for body, code, problem in refusals:
            r = await admin.send("POST", "/api/v1/admin/calibrations", body)
            assert (r.status_code, r.json().get("code")) == (code, problem), body
        r = await admin.send(
            "PATCH",
            f"/api/v1/admin/calibrations/{old.json()['id']}",
            {**draft, "component_id": rows["04:BARO"]["id"]},
        )
        assert (r.status_code, r.json()["code"]) == (422, "component_mismatch")
        r = await admin.send(
            "PUT",
            f"/api/v1/admin/components/{atrh['id']}/meta",
            {**meta, "installed_on": (today + timedelta(days=1)).isoformat()},
        )
        assert (r.status_code, r.json()["code"]) == (422, "date_in_future")
        assert len(await _audit(admin, "calibration_added", recorder)) == 2  # nothing refused was written

        # Put everything back.
        assert (
            await admin.send("DELETE", f"/api/v1/admin/calibrations/{old.json()['id']}")
        ).status_code == 200
        assert (
            await admin.send("PUT", f"/api/v1/admin/components/{atrh['id']}/meta", EMPTY_META)
        ).status_code == 200
        await _drop_parts(engine, [atrh["id"]])
        assert (await _ids(admin))["04:ATRH"]["calibration"]["status"] == "unknown"


async def test_results_and_several_components_at_once(engine: AsyncEngine, recorder: str) -> None:
    """D:LAIK: one calibration of a whole site, its DCP included; then what the certificates say. All or nothing,
    and sending a form twice changes nothing."""
    today = _today()
    done, validated = today - timedelta(days=20), today - timedelta(days=5)

    async def count(admin: Browser) -> dict[str, int]:
        rows = (await admin.get("/api/v1/admin/components")).json()
        return laik_count(r["calibration"] for r in rows)

    async with Browser() as admin, Browser() as viewer:
        assert (await admin.login(recorder)).status_code == 200
        assert (await viewer.login("rec-viewer")).status_code == 200
        ids = {k: c["id"] for k, c in (await _ids(admin)).items() if k.startswith("04:")}
        assert "04:DCP" in ids and len(ids) == 7
        assert (await count(admin))["laik"] == 0
        # the audit log keeps the entries of the tests before this one
        events = {a: len(await _audit(admin, f"calibration_{a}")) for a in ("added", "changed")}
        body = {
            "component_ids": list(ids.values()),
            "date": done.isoformat(),
            "performed_by": "BMKG",
            "interval_months": 12,
        }

        # One unknown component, or one listed twice: nothing is recorded.
        for bad, status, code in (
            ([*ids.values(), 999999], 404, "component_not_found"),
            ([*ids.values(), ids["04:DCP"]], 422, "listed_twice"),
            ([], 422, "validation_error"),
        ):
            r = await admin.send("POST", "/api/v1/admin/calibrations/batch", {**body, "component_ids": bad})
            assert r.status_code == status, r.text
            if bad:
                assert r.json()["code"] == code
        assert (await count(admin))["n_none"] == 21
        refused = await viewer.send("POST", "/api/v1/admin/calibrations/batch", body)
        assert refused.status_code == 403

        saved = await admin.send("POST", "/api/v1/admin/calibrations/batch", body)
        assert saved.status_code == 201, saved.text
        cal = {r["component_id"]: r["id"] for r in saved.json()}
        assert cal.keys() == set(ids.values())
        assert {k: v for k, v in (await count(admin)).items() if v} == {
            "laik": 7,
            "total": 21,
            "n_process": 7,
            "n_none": 14,
        }
        twice = await admin.send("POST", "/api/v1/admin/calibrations/batch", body)
        assert (twice.status_code, twice.json()["code"]) == (409, "already_recorded")
        assert len(await _audit(admin, "calibration_added")) == events["added"] + 7

        # The certificates: six say laik, the Ceilometer's says tidak laik.
        lines = [{"id": cal[i], "result": "tidak_laik" if k == "04:CEL" else "laik"} for k, i in ids.items()]
        results = {"validated_on": validated.isoformat(), "certificate": "K-26/118", "results": lines}
        early = {**results, "validated_on": (done - timedelta(days=1)).isoformat()}
        r = await admin.send("POST", "/api/v1/admin/calibrations/results", early)
        assert (r.status_code, r.json()["code"]) == (422, "validated_before_date")
        assert (await count(admin))["n_process"] == 7  # nothing was saved
        r = await admin.send("POST", "/api/v1/admin/calibrations/results", results)
        assert r.status_code == 200, r.text
        assert {x["certificate"] for x in r.json()} == {"K-26/118"}
        assert {k: v for k, v in (await count(admin)).items() if v} == {
            "laik": 6,
            "total": 21,
            "n_laik": 6,
            "n_tidak_laik": 1,
            "n_none": 14,
        }
        assert (await _asset(viewer, "04:CEL"))["calibrated"] is False
        cel = (await _asset(viewer, "04:CEL"))["calibration"]
        assert (cel["result"], cel["state"], cel["laik"]) == ("tidak_laik", "tidak_laik", False)
        r = await admin.send("POST", "/api/v1/admin/calibrations/results", results)
        assert (r.status_code, r.json()["code"]) == (409, "already_validated")
        changed = await _audit(admin, "calibration_changed")
        assert len(changed) == events["changed"] + 7
        assert {c["after"]["result"] for c in changed[:7]} == {"laik", "tidak_laik"}  # newest first

        # The day before the certificates were validated, all seven counted.
        async with engine.connect() as conn:
            system = await load_system(conn, "WIDN-CAT3")
            assert system is not None
            earlier = await records.calibration_on(conn, system, validated - timedelta(days=1))
            assert earlier["laik"]["laik"] == earlier["laik"]["n_process"] == 7

        for cal_id in cal.values():
            r = await admin.send("DELETE", f"/api/v1/admin/calibrations/{cal_id}")
            assert r.status_code == 200
        assert (await count(admin))["n_none"] == 21


async def _site_code(b: Browser, slug: str) -> str:
    """A site's code, as the Problems panel names it (the registry's code, not the slug)."""
    sites = (await b.get(SYS)).json()["sites"]
    return str(next(s["code"] for s in sites if s["slug"] == slug))


async def test_station_and_site_records(engine: AsyncEngine, recorder: str) -> None:
    async with Browser() as admin, Browser() as visitor:
        assert (await admin.login(recorder)).status_code == 200
        before = (await admin.get("/api/v1/admin/station")).json()
        station = {
            "icao": before["icao"],  # sent by the screen; not editable here
            "wmo_number": "12345",
            "airport_name": "Test airport",
            "lat": -1.5,
            "lon": 100.25,
            "elevation_m": 8.0,
            "procurement_year": 2019,
            "notes": None,
        }
        r = await admin.send("PUT", "/api/v1/admin/station", station)
        assert r.status_code == 200, r.text
        assert r.json()["wmo_number"] == "12345" and r.json()["icao"] == before["icao"]
        public = (await visitor.get(f"{SYS}/assets")).json()
        assert public["station"]["airport_name"] == "Test airport" and public["station"]["lat"] == -1.5
        [event] = await _audit(admin, "station_changed")
        assert event["entity_id"] == "WIDN-CAT3" and event["after"]["wmo_number"] == "12345"

        site = {
            "lat": -1.51,
            "lon": 100.26,
            "elevation_m": 7.5,
            "threshold_elevation_m": 7.0,
            "description": "Touchdown",
        }
        r = await admin.send("PUT", "/api/v1/admin/sites/04", site)
        assert r.status_code == 200 and r.json() == site
        assert (
            next(s for s in (await visitor.get(f"{SYS}/assets")).json()["sites"] if s["slug"] == "04")["meta"]
            == site
        )
        assert [e["entity_id"] for e in await _audit(admin, "site_changed")] == ["04"]

        for body, problem in (
            ({**station, "lat": 91}, "invalid_lat"),
            ({**station, "lon": -181}, "invalid_lon"),
            ({**station, "procurement_year": _today().year + 1}, "year_in_future"),
            ({**station, "wmo_number": "1234"}, "invalid_wmo"),
        ):
            r = await admin.send("PUT", "/api/v1/admin/station", body)
            assert (r.status_code, r.json()["code"]) == (422, problem)
        assert (
            await admin.send("PUT", "/api/v1/admin/station", {})
        ).status_code == 422  # a PUT sends everything
        assert (await admin.send("PUT", "/api/v1/admin/sites/nope", site)).status_code == 404
        assert len(await _audit(admin, "station_changed")) == 1  # refusals write nothing

        # Put everything back.
        blank_site = dict.fromkeys(site)
        assert (await admin.send("PUT", "/api/v1/admin/sites/04", blank_site)).status_code == 200
        r = await admin.send("PUT", "/api/v1/admin/station", {k: before.get(k) for k in station})
        assert r.status_code == 200


async def test_the_trace_lists_a_flag_on_the_component(engine: AsyncEngine, recorder: str) -> None:
    """FR-AUD-003: a flag on runway 04's ATRH (and its recompute) shows in that component's trace, not another's."""
    start = datetime(2026, 11, 3, 1, 0, tzinfo=UTC)
    period = {"from": "2026-11-03T00:00:00Z", "to": "2026-11-04T00:00:00Z"}
    async with Browser() as admin, Browser() as viewer, Browser() as visitor:
        assert (await admin.login(recorder)).status_code == 200
        assert (await viewer.login("rec-viewer")).status_code == 200
        atrh = (await _ids(admin))["04:ATRH"]["id"]
        created = await admin.send(
            "POST",
            "/api/v1/admin/flags",
            {
                "component_ids": [atrh],
                "start": start.isoformat(),
                "end": (start + timedelta(hours=1)).isoformat(),
                "reason": "maintenance",
                "note": "Trace test: sensor swapped.",
            },
        )
        assert created.status_code == 201, created.text
        flag, job = created.json()["flag"], created.json()["job"]
        assert (await admin.send("DELETE", f"/api/v1/admin/flags/{flag['id']}")).status_code == 200

        params = {**period, "scope": "component:04:ATRH"}
        assert (await visitor.get(f"{SYS}/trace", params=params)).status_code == 401
        trace = await viewer.get(f"{SYS}/trace", params=params)
        assert trace.status_code == 200, trace.text
        mine = [e for e in trace.json() if e["entity_type"] == "flag" and e["entity_id"] == str(flag["id"])]
        assert [e["action"] for e in mine] == ["flag_removed", "flag_created"]  # newest first
        assert mine[0]["actor"] == recorder and mine[0]["detail"]["reason"] == "maintenance"
        assert any(e["action"] == "job_started" and e["detail"]["job"] == job["id"] for e in trace.json())
        times = [e["time"] for e in trace.json()]
        assert times == sorted(times, reverse=True)

        other = (await viewer.get(f"{SYS}/trace", params={**period, "scope": "component:22:ATRH"})).json()
        assert not any(e["entity_type"] == "flag" and e["entity_id"] == str(flag["id"]) for e in other)
        later = (
            await viewer.get(
                f"{SYS}/trace",
                params={
                    "from": "2026-11-04T00:00:00Z",
                    "to": "2026-11-05T00:00:00Z",
                    "scope": "component:04:ATRH",
                },
            )
        ).json()
        assert not any(
            e["entity_type"] == "flag" and e["entity_id"] == str(flag["id"]) for e in later
        )  # the flag was on another day
        assert (
            await viewer.get(f"{SYS}/trace", params={**period, "scope": "component:04:NOPE"})
        ).status_code == 404


IMPORT = {
    "components": [
        {
            "site": "04",
            "type": "ATRH",
            "installed_on": "2025-12-23",
            "parts": [
                {"role": "Thermohygrometer", "model": "5190-F", "serial_number": "T-1"},
                {"role": "MARS", "serial_number": "M-1"},
            ],
        },
        # the older form: model and serial number on the sensor go to its main part
        {
            "site": "04",
            "type": "DCP",
            "installed_on": "2025-12-23",
            "model": "1192-240",
            "serial_number": "D-1",
        },
    ],
    "calibrations": [
        {
            "site": "04",
            "type": "ATRH",
            "date": "2025-12-27",
            "performed_by": "BMKG",
            "interval_months": 12,
            "validated_on": "2025-12-31",
            "notes": "Calibration work 27-28 Dec 2025.",
            "part": "thermohygrometer",
        },
        {"site": "04", "type": "BARO", "date": "2025-12-27", "performed_by": "BMKG", "interval_months": 12},
    ],
}


def _args(path: Path, *, dry_run: bool) -> argparse.Namespace:
    return argparse.Namespace(file=str(path), actor="records-import", system="WIDN-CAT3", dry_run=dry_run)


async def test_the_import_is_checked_audited_and_repeatable(
    engine: AsyncEngine, recorder: str, tmp_path: Path
) -> None:
    """R2.5.1: `simola import-records` writes like the Admin screens, adds nothing the second time, and writes
    nothing when any entry is refused."""
    today = _today()
    path = tmp_path / "records.json"
    path.write_text(json.dumps(IMPORT))
    async with Browser() as admin:
        assert (await admin.login(recorder)).status_code == 200

        assert await _cmd_import_records(_args(path, dry_run=True)) == 0
        rows = await _ids(admin)
        assert rows["04:ATRH"]["meta"]["installed_on"] is None  # a dry run writes nothing
        assert rows["04:BARO"]["calibration"]["status"] == "unknown"

        assert await _cmd_import_records(_args(path, dry_run=False)) == 0
        rows = await _ids(admin)
        assert (
            rows["04:ATRH"]["meta"]["installed_on"] == rows["04:DCP"]["meta"]["installed_on"] == "2025-12-23"
        )
        by_day = {"status": None, "days_left": None, "state": None, "laik": None}  # overdue from 2026-12-28
        assert rows["04:ATRH"]["calibration"] | by_day == {
            "status": None,
            "last": "2025-12-27",
            "next_due": "2026-12-27",
            "days_left": None,
            "validated_on": "2025-12-31",
            "pending": False,
            "result": None,
            "state": None,
            "laik": None,
            "in_service": True,
            "id": rows["04:ATRH"]["calibration"]["id"],
        }
        assert rows["04:BARO"]["calibration"]["pending"] is True  # no validation date given
        added = [e for e in await _audit(admin, "calibration_added") if e["actor"] == "records-import"]
        assert len(added) == 2 and {e["after"]["component"] for e in added} == {"04:ATRH", "04:BARO"}
        changed = [e for e in await _audit(admin, "component_meta_changed") if e["actor"] == "records-import"]
        assert sorted(e["entity_id"] for e in changed) == ["04:ATRH", "04:DCP"]
        parts = {k: {p["role"]: p["serial_number"] for p in rows[k]["parts"]} for k in ("04:ATRH", "04:DCP")}
        assert parts == {
            "04:ATRH": {"Thermohygrometer": "T-1", "MARS": "M-1"},
            "04:DCP": {"Data logger": "D-1"},
        }
        history = (await admin.get(f"/api/v1/admin/components/{rows['04:ATRH']['id']}/calibrations")).json()
        assert history[0]["part"]["role"] == "Thermohygrometer"
        assert len([e for e in await _audit(admin, "part_added") if e["actor"] == "records-import"]) == 3

        # The same file again changes nothing.
        async with engine.begin() as conn:
            system = await load_system(conn, "WIDN-CAT3")
            assert system is not None
            again = await run_import(
                conn, system, ImportDoc.model_validate(IMPORT), actor="records-import", today=today
            )
        assert again == {
            "components_changed": 0,
            "components_unchanged": 2,
            "parts_added": 0,
            "parts_changed": 0,
            "parts_unchanged": 3,
            "calibrations_added": 0,
            "calibrations_skipped": 2,
        }

        # One refused entry stops the whole import: nothing is written, every problem is listed.
        good = {
            "site": "04",
            "type": "RVR",
            "date": "2025-12-27",
            "performed_by": "BMKG",
            "interval_months": 12,
        }
        bad = {
            "components": [
                {"site": "04", "type": "BARO", "installed_on": (today + timedelta(days=1)).isoformat()}
            ],
            "calibrations": [
                good,
                {**good, "type": "DCP", "result": "laik"},
                {**good, "type": "NOPE"},
                {**good, "type": "CEL", "validated_on": "2025-12-20"},
            ],
        }
        with pytest.raises(ImportRefused) as refused:
            async with engine.begin() as conn:
                assert system is not None
                await run_import(
                    conn, system, ImportDoc.model_validate(bad), actor="records-import", today=today
                )
        assert refused.value.problems == [
            "components 04:BARO: date_in_future",
            "calibrations 04:DCP 2025-12-27: validated_on_required",
            "calibrations 04:NOPE 2025-12-27: unknown component",
            "calibrations 04:CEL 2025-12-27: validated_before_date",
        ]
        assert (await _ids(admin))["04:RVR"]["calibration"]["status"] == "unknown"

        # Put everything back.
        for key in ("04:ATRH", "04:BARO"):
            for cal in (await admin.get(f"/api/v1/admin/components/{rows[key]['id']}/calibrations")).json():
                assert (
                    await admin.send("DELETE", f"/api/v1/admin/calibrations/{cal['id']}")
                ).status_code == 200
        for key in ("04:ATRH", "04:DCP"):
            r = await admin.send("PUT", f"/api/v1/admin/components/{rows[key]['id']}/meta", EMPTY_META)
            assert r.status_code == 200
        await _drop_parts(engine, [rows["04:ATRH"]["id"], rows["04:DCP"]["id"]])


async def test_a_replaced_part_stays_in_the_history(engine: AsyncEngine, recorder: str) -> None:
    """R3.7: replacing a part closes the old one and adds the new one, linked, in one audit entry; a correction is
    not a replacement; every refusal has the screens' code."""
    today = _today()
    async with Browser() as admin, Browser() as visitor:
        assert (await admin.login(recorder)).status_code == 200
        rvr = (await _ids(admin))["22:RVR"]
        base = f"/api/v1/admin/components/{rvr['id']}/parts"
        receiver = {
            "role": "Receiver 1",
            "model": "8365-C",
            "serial_number": "R-OLD",
            "installed_on": "2025-12-24",
        }
        old = await admin.send("POST", base, receiver)
        assert old.status_code == 201, old.text
        assert old.json()["removed_on"] is None and old.json()["replaces"] is None

        # A correction (a mistyped number) is an edit, audited with before and after.
        fixed = await admin.send(
            "PATCH", f"/api/v1/admin/parts/{old.json()['id']}", {**receiver, "serial_number": "R-0LD"}
        )
        assert fixed.status_code == 200 and fixed.json()["serial_number"] == "R-0LD"
        [edit] = [
            e for e in await _audit(admin, "part_changed") if e["after"].get("serial_number") == "R-0LD"
        ]
        assert edit["entity_id"] == "22:RVR" and edit["before"]["serial_number"] == "R-OLD"

        # The swap of 14 October 2026: the old receiver is closed, the new one linked to it.
        swap = date(2026, 10, 14) if today >= date(2026, 10, 14) else today
        r = await admin.send(
            "POST",
            f"/api/v1/admin/parts/{old.json()['id']}/replace",
            {
                "removed_on": swap.isoformat(),
                "notes": "Window cracked",
                "part": {**receiver, "serial_number": "R-NEW", "installed_on": swap.isoformat()},
            },
        )
        assert r.status_code == 200, r.text
        removed, added = r.json()["removed"], r.json()["added"]
        assert removed["removed_on"] == swap.isoformat() and removed["removed_reason"] == "Window cracked"
        assert removed["replaced_by"] == added["id"] and added["replaces"] == removed["id"]
        assert [p["serial_number"] for p in (await admin.get(base)).json()] == ["R-NEW"]
        everything = (await admin.get(f"{base}?removed=1")).json()
        assert [(p["serial_number"], p["removed_on"]) for p in everything] == [
            ("R-0LD", swap.isoformat()),
            ("R-NEW", None),
        ]
        [event] = [e for e in await _audit(admin, "part_replaced") if e["entity_id"] == "22:RVR"]
        assert event["before"]["serial_number"] == "R-0LD" and event["after"]["serial_number"] == "R-NEW"
        assert event["before"]["removed_on"] == swap.isoformat()
        assert [p["role"] for p in (await _asset(visitor, "22:RVR"))["parts"]] == ["Receiver 1"]

        # Refusals, with the codes the screens show; nothing refused is written.
        new_id = added["id"]
        refusals = [
            ("POST", base, {"role": "  "}, 422, "role_required"),
            (
                "POST",
                base,
                {"role": "Logger", "installed_on": (today + timedelta(days=1)).isoformat()},
                422,
                "date_in_future",
            ),
            (
                "POST",
                f"/api/v1/admin/parts/{new_id}/remove",
                {"removed_on": "2025-01-01"},
                422,
                "removed_before_installed",
            ),
            (
                "POST",
                f"/api/v1/admin/parts/{new_id}/remove",
                {"removed_on": (today + timedelta(days=1)).isoformat()},
                422,
                "date_in_future",
            ),
            (
                "POST",
                f"/api/v1/admin/parts/{removed['id']}/remove",
                {"removed_on": today.isoformat()},
                422,
                "part_already_removed",
            ),
            (
                "POST",
                f"/api/v1/admin/parts/{new_id}/replace",
                {
                    "removed_on": today.isoformat(),
                    "part": {
                        "role": "Receiver 1",
                        "installed_on": swap.isoformat() if swap < today else "2000-01-01",
                    },
                },
                422,
                "installed_before_removed",
            ),
            ("PATCH", "/api/v1/admin/parts/999999", receiver, 404, "part_not_found"),
        ]
        for method, path, body, status, code in refusals:
            r = await admin.send(method, path, body)
            assert (r.status_code, r.json().get("code")) == (status, code), (path, body)
        assert len((await admin.get(f"{base}?removed=1")).json()) == 2

        # Removing without a replacement keeps it as history.
        gone = await admin.send(
            "POST",
            f"/api/v1/admin/parts/{new_id}/remove",
            {"removed_on": today.isoformat(), "notes": "Sent for repair"},
        )
        assert gone.status_code == 200 and gone.json()["removed_reason"] == "Sent for repair"
        assert (await admin.get(base)).json() == [] and len(
            (await admin.get(f"{base}?removed=1")).json()
        ) == 2
        assert [e for e in await _audit(admin, "part_removed") if e["entity_id"] == "22:RVR"]
        assert (await _asset(visitor, "22:RVR"))["parts"] == []

        await _drop_parts(engine, [rvr["id"]])


async def test_a_calibration_stays_with_the_sensor_it_was_done_on(engine: AsyncEngine, recorder: str) -> None:
    """FR-REG-005 [D:SWAP]: once the sensor is replaced its calibration no longer counts, on every page and for
    other applications; the earlier days keep it; the new sensor counts with its own, from the day it went in."""
    today = _today()
    done, swap = today - timedelta(days=30), today - timedelta(days=10)
    sensor = {"role": "Barometer", "serial_number": "B-OLD", "installed_on": "2025-12-24"}
    async with Browser() as admin, Browser() as viewer, Browser() as visitor:
        assert (await admin.login(recorder)).status_code == 200
        assert (await viewer.login("rec-viewer")).status_code == 200
        baro = (await _ids(admin))["22:BARO"]["id"]
        added = []

        async def calibrate(when: date, part_id: int | None = None) -> None:
            r = await admin.send(
                "POST",
                "/api/v1/admin/calibrations",
                {
                    "component_id": baro,
                    "date": when.isoformat(),
                    "performed_by": "BMKG",
                    "interval_months": 12,
                    "part_id": part_id,
                },
            )
            assert r.status_code == 201, r.text
            added.append(r.json()["id"])

        async def seen() -> tuple[str, bool, bool | None]:
            cal = (await _asset(viewer, "22:BARO"))["calibration"]
            return cal["state"], cal["laik"], (await _asset(visitor, "22:BARO"))["calibrated"]

        async def on(day: date) -> dict[str, Any]:
            async with engine.connect() as conn:
                system = await load_system(conn, "WIDN-CAT3")
                assert system is not None
                answer = await records.laik_on(conn, system, day)
                return next(c for c in answer["components"] if (c["site"], c["type"]) == ("22", "BARO"))

        parts = f"/api/v1/admin/components/{baro}/parts"
        old = (await admin.send("POST", parts, sensor)).json()["id"]
        shield = (await admin.send("POST", parts, {"role": "Quadplate", "installed_on": "2025-12-24"})).json()
        await calibrate(done)
        assert await seen() == ("process", True, True)

        # An accessory replaced: nothing changes.
        body = {
            "removed_on": swap.isoformat(),
            "part": {"role": "Quadplate", "installed_on": swap.isoformat()},
        }
        r = await admin.send("POST", f"/api/v1/admin/parts/{shield['id']}/replace", body)
        assert r.status_code == 200, r.text
        assert await seen() == ("process", True, True)

        # The sensor itself.
        new = {**sensor, "serial_number": "B-NEW", "installed_on": swap.isoformat()}
        body = {"removed_on": swap.isoformat(), "part": new}
        r = await admin.send("POST", f"/api/v1/admin/parts/{old}/replace", body)
        assert r.status_code == 200, r.text
        new_id = r.json()["added"]["id"]
        assert await seen() == ("replaced", False, False)  # the public: not calibrated, without a reason
        before, after = await on(swap - timedelta(days=1)), await on(swap)
        assert (before["laik_operasi"], before["calibrated_on"]) == (True, done)
        assert (
            after["laik_operasi"],
            after["calibrated_on"],
            after["valid_until"],
            after["certificate"],
        ) == (
            False,
            None,
            None,
            None,
        )
        history = (await admin.get(f"/api/v1/admin/components/{baro}/calibrations")).json()
        assert [h["sensor_removed_on"] for h in history] == [swap.isoformat()]
        assert not [p for p in await _overdue(viewer) if p["params"]["component"] == "BARO"]

        # Calibrated before it was sent, earlier than the old one: it counts once its part is named, from the swap.
        await calibrate(done - timedelta(days=20))
        assert await seen() == ("replaced", False, False)
        await calibrate(done - timedelta(days=15), new_id)
        assert await seen() == ("process", True, True)
        assert (await on(swap))["calibrated_on"] == done - timedelta(days=15)
        assert (await on(swap - timedelta(days=1)))["calibrated_on"] == done

        for cal_id in added:
            assert (await admin.send("DELETE", f"/api/v1/admin/calibrations/{cal_id}")).status_code == 200
        await _drop_parts(engine, [baro])
