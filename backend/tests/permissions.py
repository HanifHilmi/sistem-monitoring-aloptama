"""PRD §5.4 as a table: the least role each API route needs (FR-AUTH-005).

tests/unit/test_permissions.py fails when a route is missing here, so a new route cannot ship unclassified;
tests/integration/test_accounts.py calls every route as public, Viewer and Admin and checks the answers.
"""

from __future__ import annotations

from typing import Literal

# "key": another application with its own key (FR-INT-001); no session opens it, not even an Admin's
Need = Literal["public", "viewer", "admin", "key"]

MATRIX: dict[tuple[str, str], Need] = {
    ("GET", "/health"): "public",
    ("GET", "/ready"): "public",
    ("GET", "/api/v1/settings/display"): "public",
    ("GET", "/api/v1/registry"): "public",  # every system without figures, for the menus
    ("GET", "/api/v1/systems"): "public",
    ("GET", "/api/v1/systems/{code}"): "public",
    ("GET", "/api/v1/systems/{code}/kpis"): "public",
    ("GET", "/api/v1/systems/{code}/status"): "public",
    ("GET", "/api/v1/systems/{code}/problems"): "public",
    ("GET", "/api/v1/systems/{code}/history"): "public",
    ("GET", "/api/v1/systems/{code}/calendar"): "public",
    ("GET", "/api/v1/systems/{code}/sites/{slug}/components/{component}/series"): "public",
    ("GET", "/api/v1/systems/{code}/matrix"): "public",
    ("GET", "/api/v1/systems/{code}/outages"): "public",
    ("GET", "/api/v1/systems/{code}/daily"): "public",  # AWS daily values (FR-DSH-014)
    ("GET", "/api/v1/systems/{code}/minutes"): "public",
    ("GET", "/api/v1/systems/{code}/flags"): "public",  # note and author only for signed-in users
    ("GET", "/api/v1/systems/{code}/detections"): "public",  # suspect and rejected only for signed-in users
    ("GET", "/api/v1/systems/{code}/assets"): "public",  # numbers and calibrations only for signed-in users
    ("GET", "/api/v1/systems/{code}/trace"): "viewer",
    (
        "GET",
        "/api/v1/systems/{code}/data-quality",
    ): "public",  # the suspect count only for signed-in users (D7)
    ("GET", "/api/v1/definitions"): "public",
    # METAR, MET REPORT and TAF (FR-RPT, D:RPT)
    ("GET", "/api/v1/systems/{code}/reports/latest"): "viewer",
    ("GET", "/api/v1/systems/{code}/reports"): "viewer",
    ("GET", "/api/v1/systems/{code}/reports/search"): "viewer",
    ("GET", "/api/v1/systems/{code}/aftn"): "viewer",  # a day's AFTN messages (FR-RPT-006)
    ("GET", "/api/v1/systems/{code}/aftn/status"): "viewer",  # whether AFTN sends (FR-INT-006)
    ("GET", "/api/v1/network"): "viewer",  # the station's network lines and AFTN (FR-NET-004)
    ("GET", "/api/v1/network/problems"): "viewer",
    ("GET", "/api/v1/network/awos"): "viewer",  # the devices inside the AWOS's own networks (FR-NET-006)
    (
        "POST",
        "/api/v1/systems/{code}/awos-network",
    ): "key",  # a computer in there hands its results in (FR-NET-005)
    # Pictures of the systems' own web pages: an AWOS's shows the METAR (FR-PIC-003, D:RPT)
    ("GET", "/api/v1/systems/{code}/pictures"): "viewer",
    ("GET", "/api/v1/systems/{code}/pictures/latest.jpg"): "viewer",
    ("GET", "/api/v1/systems/{code}/pictures/days/{day}.jpg"): "viewer",
    # AWOS alarms are for signed-in users only; the public does not even see the count (OPEN-13).
    ("GET", "/api/v1/systems/{code}/alarms/active"): "viewer",
    ("GET", "/api/v1/systems/{code}/alarms"): "viewer",
    # CSV exports are for Viewers and Admins, and audited (FR-EXP-003).
    ("GET", "/api/v1/systems/{code}/exports/daily.csv"): "viewer",
    ("GET", "/api/v1/systems/{code}/exports/minutes.csv"): "viewer",
    ("GET", "/api/v1/systems/{code}/exports/alarms.csv"): "viewer",
    ("GET", "/api/v1/systems/{code}/exports/quality.csv"): "viewer",
    ("POST", "/api/v1/systems/{code}/exports/monthly-report"): "viewer",  # the monthly PDF (FR-EXP-001)
    ("GET", "/api/v1/auth/me"): "public",  # null when nobody is signed in
    ("POST", "/api/v1/auth/login"): "public",
    ("POST", "/api/v1/auth/logout"): "public",
    ("POST", "/api/v1/auth/password"): "viewer",
    ("GET", "/api/v1/internal/health"): "viewer",
    ("GET", "/api/v1/internal/systems/{code}/drift"): "viewer",  # daily offsets between sites (FR-DQ-009)
    ("GET", "/api/v1/admin/users"): "admin",
    ("POST", "/api/v1/admin/users"): "admin",
    ("PATCH", "/api/v1/admin/users/{user_id}"): "admin",
    ("POST", "/api/v1/admin/users/{user_id}/reset-password"): "admin",
    ("GET", "/api/v1/admin/audit"): "admin",
    # Keys of other applications (FR-INT-001), and what they read inside the server (FR-INT-002 to FR-INT-005)
    ("GET", "/api/v1/admin/keys"): "admin",
    ("POST", "/api/v1/admin/keys"): "admin",
    ("POST", "/api/v1/admin/keys/{key_id}/revoke"): "admin",
    ("GET", "/api/integration/v1/laik"): "key",
    ("GET", "/api/integration/v1/events"): "key",
    ("GET", "/api/integration/v1/figures"): "key",
    ("GET", "/api/integration/v1/network"): "key",
    ("GET", "/api/v1/admin/jobs"): "admin",
    ("POST", "/api/v1/admin/jobs"): "admin",
    ("GET", "/api/v1/admin/jobs/{job_id}"): "admin",
    ("POST", "/api/v1/admin/jobs/{job_id}/cancel"): "admin",
    ("GET", "/api/v1/admin/settings"): "admin",
    ("PUT", "/api/v1/admin/settings/{key}"): "admin",
    ("GET", "/api/v1/admin/mandatory-fields"): "admin",
    ("GET", "/api/v1/admin/mandatory-fields/{component_type}/preview"): "admin",
    ("PUT", "/api/v1/admin/mandatory-fields/{component_type}"): "admin",
    ("GET", "/api/v1/admin/components"): "admin",
    ("PATCH", "/api/v1/admin/components/{component_id}"): "admin",
    ("GET", "/api/v1/admin/flags"): "admin",
    ("GET", "/api/v1/admin/flags/preview"): "admin",
    ("POST", "/api/v1/admin/flags"): "admin",
    ("PATCH", "/api/v1/admin/flags/{flag_id}"): "admin",
    ("DELETE", "/api/v1/admin/flags/{flag_id}"): "admin",
    ("GET", "/api/v1/admin/rules"): "admin",
    ("GET", "/api/v1/admin/rules/history"): "admin",
    ("GET", "/api/v1/admin/rules/dry-run"): "admin",
    ("GET", "/api/v1/admin/rules/{rule_id}/versions"): "admin",
    ("POST", "/api/v1/admin/rules"): "admin",
    ("PUT", "/api/v1/admin/rules/{rule_id}"): "admin",
    ("DELETE", "/api/v1/admin/rules/{rule_id}"): "admin",
    # A station's agreed rules, counted and turned on together (FR-DQ-010)
    ("GET", "/api/v1/admin/rules/agreed"): "admin",
    ("POST", "/api/v1/admin/rules/agreed/count"): "admin",
    ("POST", "/api/v1/admin/rules/agreed/turn-on"): "admin",
    ("GET", "/api/v1/admin/detections"): "admin",
    ("POST", "/api/v1/admin/detections/decide"): "admin",
    ("GET", "/api/v1/admin/station"): "admin",
    ("PUT", "/api/v1/admin/station"): "admin",
    ("PUT", "/api/v1/admin/sites/{slug}"): "admin",
    ("PUT", "/api/v1/admin/components/{component_id}/meta"): "admin",
    ("GET", "/api/v1/admin/components/{component_id}/calibrations"): "admin",
    ("POST", "/api/v1/admin/calibrations"): "admin",
    ("POST", "/api/v1/admin/calibrations/batch"): "admin",
    ("POST", "/api/v1/admin/calibrations/results"): "admin",
    ("PATCH", "/api/v1/admin/calibrations/{cal_id}"): "admin",
    ("DELETE", "/api/v1/admin/calibrations/{cal_id}"): "admin",
    # R3.7: a sensor's parts (part and serial numbers, replacements)
    ("GET", "/api/v1/admin/components/{component_id}/parts"): "admin",
    ("POST", "/api/v1/admin/components/{component_id}/parts"): "admin",
    ("PATCH", "/api/v1/admin/parts/{part_id}"): "admin",
    ("POST", "/api/v1/admin/parts/{part_id}/remove"): "admin",
    ("POST", "/api/v1/admin/parts/{part_id}/replace"): "admin",
    # The station's supporting equipment (FR-REG-008); its parts go through the routes above
    ("GET", "/api/v1/systems/{code}/equipment"): "viewer",
    ("GET", "/api/v1/systems/{code}/equipment/{item}"): "viewer",
    ("POST", "/api/v1/admin/equipment"): "admin",
    ("PUT", "/api/v1/admin/equipment/{item}"): "admin",
    ("DELETE", "/api/v1/admin/equipment/{item}"): "admin",
    ("POST", "/api/v1/admin/equipment/{item}/parts"): "admin",
    ("DELETE", "/api/v1/admin/parts/{part_id}"): "admin",  # supporting equipment's only
    # The drawing of the topology (FR-REG-010): the public's answer has names, areas and lines only
    ("GET", "/api/v1/systems/{code}/topology"): "public",
    ("PUT", "/api/v1/admin/topology"): "admin",
    # One sensor's own page: its parts and calibrations with their history
    ("GET", "/api/v1/systems/{code}/sites/{slug}/components/{component_type}"): "viewer",
    ("GET", "/api/v1/admin/alarm-names"): "admin",
    ("PUT", "/api/v1/admin/alarm-names/{name}"): "admin",
}

# Sample values for path parameters. The matrix test sends {} as every write's body, which is invalid or
# changes nothing, so no Admin call in it alters data.
PATH_VALUES = {
    "code": "WIDN-CAT3",
    "day": "2026-10-04",
    "slug": "04",
    "component": "ATRH",
    "job_id": "1",
    "key": "grace_minutes",
    "component_type": "ATRH",
    "component_id": "2",
    "flag_id": "999999",  # no such flag: the Admin call answers 404 and removes nothing
    "rule_id": "999999",  # no such rule: nothing changes
    "cal_id": "999999",  # no such calibration: nothing is removed
    "key_id": "999999",  # no such key: nothing is turned off
    "part_id": "999999",  # no such part: nothing is changed (POST to a component's parts without a name is refused)
    "item": "NO-SUCH-THING",  # no such equipment: nothing is changed
    "name": "NoSuchAlarm",  # no such alarm name: nothing is re-mapped
}
