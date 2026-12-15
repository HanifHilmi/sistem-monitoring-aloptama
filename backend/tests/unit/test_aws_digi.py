"""AWS Digi (Post-MVP B, docs/design/aws-digi.md): the client's three calls, the history file's reading rules, the
kept copies and partial downloads, against a fake server (FR-ING-018 acceptance 1, 3, 4 and 5; FR-ING-002, E20, E21).

Fixtures are the AWS Digi server's real files: 1 November 2026 (the thermohygrometer's −39.9 °C fault), 4 December
2026 (the server stopped at 20:15 and its file was cut: 289 NUL bytes before the 20:35 row) and 10 December 2026
(every minute), each with the header and first rows of the next day.
"""

from __future__ import annotations

import base64
import email.message
import gzip
import io
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr

from simola import contact
from simola.core.config import Settings
from simola.ingestion import digi
from simola.ingestion.digi import COLUMNS, DigiIngestor, NotHistory, parse
from simola.ingestion.digi_client import DigiClient, DigiError, NotAllowed, SignInRefused, allowed
from simola.kpi import status
from simola.registry import Cdp, Component, Site, System
from tests.conftest import FIXTURES

MIGRATION = Path(__file__).resolve().parents[2] / "simola" / "migrations" / "sql" / "0016_aws_digi.sql"
USER, PASSWORD = "station-account", "Very-Secret-Pa55"


def raw(name: str) -> bytes:
    return gzip.decompress((FIXTURES / f"aws-{name}.gz").read_bytes())


def at(day: str, hhmm: str) -> datetime:
    h, m = hhmm.split(":")
    return datetime.fromisoformat(f"{day}T00:00:00+00:00") + timedelta(hours=int(h), minutes=int(m))


def aws() -> System:
    types = ("LOGGER", "ATRH", "BARO", "ANEM", "RAIN", "SOLR", "EVLEVEL", "EVTEMP", "EVWIND")
    comps = tuple(
        Component(i, 1, t, t == "LOGGER", t, t, i, (), (), None, None) for i, t in enumerate(types, 1)
    )
    return System(
        3,
        "DIGI-AWS",
        "AWS",
        "sla_ola",
        "AWS Digi",
        "AWS Digi",
        None,
        datetime(2024, 8, 1, tzinfo=UTC),
        (Cdp(7, "SERVER", 1),),
        (Site(5, "DIGI", "DIGI", "digi", "AWS Digi", "AWS Digi", 1, comps),),
        source="fetch",
        aftn=False,
    )


def jwt(exp: float) -> str:
    def part(d: dict[str, Any]) -> str:
        return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")

    return f"{part({'alg': 'HS256'})}.{part({'exp': exp, 'sub': 'x'})}.c2lnbmF0dXJl"


# ------------------------------------------------------------------------------------------ a fake server
class FakeResponse:
    def __init__(self, status: int, headers: email.message.Message, body: bytes) -> None:
        self.status, self.headers, self._body = status, headers, body

    def read(self, n: int = -1) -> bytes:
        return self._body if n < 0 else self._body[:n]

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *_: object) -> None:
        return None


class FakeServer:
    """The three calls of the AWS Digi web app, with HTTP Range on the history files. Records every request."""

    def __init__(self, files: dict[date, bytes] | None = None, *, token_life_s: float = 3600) -> None:
        self.files = files or {}
        self.calls: list[tuple[str, str, dict[str, str], Any]] = []
        self.token_life_s = token_life_s
        self.tokens: set[str] = set()
        self.refresh_tokens: set[str] = set()
        self.history_answer: tuple[int, bytes] | None = None  # force an answer (an error page, say)
        self.no_file_status = 204  # what the real server answers for a day without a file
        self.password = PASSWORD
        self.n = 0

    def _new_tokens(self) -> dict[str, str]:
        self.n += 1
        access = jwt(time.time() + self.token_life_s) + f"-{self.n}"
        refresh = f"refresh-token-{self.n}-secret"
        self.tokens.add(access)
        self.refresh_tokens.add(refresh)
        return {"accessToken": access, "refreshToken": refresh}

    def open(self, req: urllib.request.Request, timeout: float = 0) -> FakeResponse:
        path = urllib.parse.urlparse(req.full_url).path
        headers = {k.lower(): v for k, v in req.header_items()}
        body = json.loads(bytes(req.data)) if isinstance(req.data, bytes) else None
        self.calls.append((req.get_method(), path, headers, body))
        h = email.message.Message()

        def answer(status: int, content: bytes) -> FakeResponse:
            if status >= 400:
                raise urllib.error.HTTPError(req.full_url, status, "error", h, io.BytesIO(content))
            return FakeResponse(status, h, content)

        if path == "/api/login":
            ok = body == {"username": USER, "password": self.password}
            return (
                answer(200, json.dumps({"data": self._new_tokens()}).encode()) if ok else answer(401, b"{}")
            )
        if path == "/api/refresh_token":
            if body and body.get("refreshToken") in self.refresh_tokens:
                return answer(200, json.dumps({"data": self._new_tokens()}).encode())
            return answer(401, b"{}")
        m = re.fullmatch(r"/api/historical/(\d{4}-\d{2}-\d{2})\.csv", path)
        assert m, path
        token = headers.get("authorization", "").removeprefix("Bearer ")
        if token not in self.tokens:
            return answer(401, b'{"message":"unauthorized"}')
        if self.history_answer is not None:
            return answer(*self.history_answer)
        day = date.fromisoformat(m.group(1))
        if day not in self.files:
            return answer(self.no_file_status, b"")
        data = self.files[day]
        rng = headers.get("range")
        if rng:
            start = int(rng.removeprefix("bytes=").rstrip("-"))
            if start >= len(data):
                h["Content-Range"] = f"bytes */{len(data)}"
                return answer(416, b"")
            h["Content-Range"] = f"bytes {start}-{len(data) - 1}/{len(data)}"
            return answer(206, data[start:])
        return answer(200, data)

    def client(self, password: str = PASSWORD) -> DigiClient:
        return DigiClient(
            "http://192.0.2.10:3127",
            USER,
            SecretStr(password),
            30.0,
            opener=self,  # type: ignore[arg-type]
        )


def settings(tmp_path: Path) -> Settings:
    return Settings(database_url="postgresql+asyncpg://u:p@localhost:1/x", fetch_root=str(tmp_path))


def ingestor(tmp_path: Path, server: FakeServer) -> DigiIngestor:
    return DigiIngestor(None, aws(), settings(tmp_path), client=server.client())  # type: ignore[arg-type]


# ------------------------------------------------------------------------------------------ the registry
def test_the_columns_are_the_files_and_the_migration_s() -> None:
    sql = MIGRATION.read_text()
    table = sql[sql.index("CREATE TABLE aws_minute") :]
    table = table[: table.index("PRIMARY KEY")]
    columns = re.findall(r"^\s+([a-z0-9_]+)\s+double precision", table, re.M)
    assert tuple(columns) == COLUMNS and len(COLUMNS) == 61
    fields = re.findall(r"^\s+\('([a-z0-9_]+)',\s+(?:'[^']*'|NULL),", sql, re.M)
    assert sorted(fields) == sorted(COLUMNS)
    header = raw("2026-12-10.csv").split(b"\n", 1)[0].decode().strip().split(",")
    assert header[0] == "ts" and sorted(header[1:]) == sorted(COLUMNS)


# ------------------------------------------------------------------------------------------ the client
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/info"),
        ("GET", "/api/profile"),
        ("DELETE", "/api/logout"),
        ("POST", "/api/restart"),
        ("PUT", "/api/system-setting"),
        ("POST", "/api/user_management"),
        ("GET", "/api/logger_logs"),
        ("GET", "/api/login"),
        ("POST", "/api/historical/2026-12-10.csv"),
        ("GET", "/api/historical/2026-12-10.csv?x=1"),
        ("GET", "/api/historical/../system-setting"),
        ("GET", "/api/historical/2026-12-1.csv"),
        ("GET", "/api/historical/2026-12-10.csv/../../restart"),
        ("POST", "/api/refresh_token/../restart"),
    ],
)
def test_any_other_call_is_refused_before_it_is_sent(method: str, path: str) -> None:
    """FR-ING-018 acceptance 1: only sign-in, refresh and one day's file."""
    server = FakeServer()
    with pytest.raises(NotAllowed):
        server.client().send(method, path)
    assert server.calls == [] and not allowed(method, path)


def test_the_three_calls_are_allowed() -> None:
    assert allowed("POST", "/api/login") and allowed("POST", "/api/refresh_token")
    assert allowed("GET", "/api/historical/2024-08-01.csv")


def test_a_refused_sign_in_and_the_secrets(caplog: pytest.LogCaptureFixture) -> None:
    """E24, and FR-ING-018 acceptance 5: the password and the tokens appear in no log or message."""
    caplog.set_level(logging.DEBUG)
    server = FakeServer({date(2026, 12, 10): raw("2026-12-10.csv")})
    good = server.client()
    assert good.history(date(2026, 12, 10)).status == 200
    with pytest.raises(SignInRefused) as refused:
        server.client("wrong-password").history(date(2026, 12, 10))
    said = caplog.text + str(refused.value) + repr(good)
    for secret in (PASSWORD, "wrong-password", *server.tokens, *server.refresh_tokens):
        assert secret not in said
    assert "192.0.2.10" not in said


def test_an_unreachable_server_says_server_not_its_address() -> None:
    class Down:
        def open(self, req: urllib.request.Request, timeout: float = 0) -> None:
            raise urllib.error.URLError(f"cannot reach {req.host}")

    client = DigiClient("http://192.0.2.10:3127", USER, SecretStr(PASSWORD), 30, opener=Down())  # type: ignore[arg-type]
    with pytest.raises(DigiError) as err:
        client.history(date(2026, 12, 10))
    assert "192.0.2.10" not in str(err.value) and "<server>" in str(err.value)


def test_tokens_are_refreshed_before_they_expire_and_signed_in_again_when_that_fails() -> None:
    server = FakeServer({date(2026, 12, 10): b"ts,x\n"}, token_life_s=60)  # expires within REFRESH_BEFORE_S
    client = server.client()
    client.history(date(2026, 12, 10))
    client.history(date(2026, 12, 10))
    kinds = [path for _, path, _, _ in server.calls]
    assert kinds[:2] == ["/api/login", "/api/historical/2026-12-10.csv"]
    assert kinds[2] == "/api/refresh_token"
    assert server.calls[2][3] == {"refreshToken": "refresh-token-1-secret"}
    server.refresh_tokens.clear()  # the refresh token stops working: sign in again
    client.history(date(2026, 12, 10))
    assert [path for _, path, _, _ in server.calls][-3:] == [
        "/api/refresh_token",
        "/api/login",
        "/api/historical/2026-12-10.csv",
    ]


def test_a_token_the_server_no_longer_accepts_is_replaced_once() -> None:
    server = FakeServer({date(2026, 12, 10): b"ts,x\n"})
    client = server.client()
    client.history(date(2026, 12, 10))
    server.tokens.clear()  # the server restarted and forgot its tokens
    assert client.history(date(2026, 12, 10)).status == 200
    assert [p for _, p, _, _ in server.calls][-3:] == [
        "/api/historical/2026-12-10.csv",
        "/api/refresh_token",
        "/api/historical/2026-12-10.csv",
    ]


# ------------------------------------------------------------------------------------------ reading a file
def test_a_full_day_reads_every_minute() -> None:
    p = parse(raw("2026-12-10.csv"), date(2026, 12, 10), complete=True)
    assert len(p.rows) == 1440 and p.warnings == 0 and p.duplicates == 0
    assert min(p.rows) == at("2026-12-10", "00:00") and max(p.rows) == at("2026-12-10", "23:59")
    first = dict(zip(COLUMNS, p.rows[at("2026-12-10", "00:00")], strict=True))
    assert first["health_temperature"] is None and first["battery_voltage_avg_60"] is None
    assert first["temperature_avg_60"] is not None and not digi.all_missing(p.rows[at("2026-12-10", "00:00")])


def test_a_cut_file_its_nul_bytes_and_the_row_after_them() -> None:
    """E21: 4 December 2026, the server stopped at 20:15 and its file was cut."""
    p = parse(raw("2026-12-04.csv"), date(2026, 12, 4), complete=True)
    assert p.nul_bytes == 289 and p.warnings == 1
    assert len(p.rows) == 1421
    assert at("2026-12-04", "20:15") in p.rows and at("2026-12-04", "20:35") in p.rows
    assert not any(at("2026-12-04", "20:16") + timedelta(minutes=i) in p.rows for i in range(19))


def test_the_day_the_server_added_columns_under_the_old_header() -> None:
    """15 April 2026: from 00:33 UTC the rows have six more cells at their end than the day's header names."""
    data = raw("2026-04-15.head.csv")
    lines = data.decode().splitlines()
    assert {len(x.split(",")) for x in lines[:34]} == {56} and {len(x.split(",")) for x in lines[34:]} == {62}
    p = parse(data, date(2026, 4, 15), complete=True)
    assert p.unreadable == 0 and p.unknown_columns == () and len(p.rows) == 59
    late = dict(zip(COLUMNS, p.rows[at("2026-04-15", "00:34")], strict=True))
    cells = dict(zip(lines[0].split(","), lines[35].split(","), strict=False))
    assert all(late[c] == digi.number(cells[c]) for c in cells if c != "ts")
    # any other number of cells stays unreadable
    odd = parse(("\n".join([*lines[:2], lines[2] + ",1"]) + "\n").encode(), date(2026, 4, 15), complete=True)
    assert odd.unreadable == 1 and len(odd.rows) == 1


def test_the_added_columns_are_read_by_name() -> None:
    header = raw("2026-12-10.csv").split(b"\n", 1)[0].decode().strip().split(",")
    assert tuple(header[56:]) == digi.ADDED_COLUMNS
    t0 = int(datetime(2026, 4, 15, tzinfo=UTC).timestamp())
    cells = [str(t0), *["1"] * 55, "11", "12", "13", "14", "15", "16"]
    p = parse(f"{','.join(header[:56])}\n{','.join(cells)}\n".encode(), date(2026, 4, 15), complete=True)
    got = dict(zip(COLUMNS, p.rows[at("2026-04-15", "00:00")], strict=True))
    assert [got[c] for c in digi.ADDED_COLUMNS] == [11, 12, 13, 14, 15, 16] and got["temperature_avg_60"] == 1


def test_reading_rules() -> None:
    """P2: by name, unknown columns logged, absent ones missing, non-numbers missing, other days and duplicates."""
    day = date(2026, 12, 10)
    t0 = int(datetime(2026, 12, 10, tzinfo=UTC).timestamp())
    content = (
        "ts,temperature_avg_60,new_thing,humidity_avg_60\n"
        f"{t0},28.1,1,80\n"
        f"{t0 + 60},abc,1,\n"
        f"{t0 + 60},28.3,1,81\n"  # the same minute again: the last row counts
        f"{t0 - 60},27.0,1,79\n"  # the day before
        f"{t0 + 120},nan,1\n"  # a cell short: unreadable
        f"{t0 + 180},inf,,"
    ).encode()
    p = parse(content, day, complete=False)
    assert p.unknown_columns == ("new_thing",) and "pressure_avg_60" in p.absent_columns
    assert p.other_day == 1 and p.duplicates == 1 and p.unreadable == 1 and p.unfinished
    i, j = COLUMNS.index("temperature_avg_60"), COLUMNS.index("humidity_avg_60")
    assert p.rows[at("2026-12-10", "00:01")][i] == 28.3 and p.rows[at("2026-12-10", "00:01")][j] == 81
    assert at("2026-12-10", "00:03") not in p.rows  # today's unfinished last line waits
    done = parse(content, day, complete=True)
    assert digi.all_missing(done.rows[at("2026-12-10", "00:03")])  # inf counts as missing
    assert p.rows[at("2026-12-10", "00:00")][COLUMNS.index("pressure_avg_60")] is None


@pytest.mark.parametrize(
    "answer",
    [b"<!DOCTYPE html><html><body>Login</body></html>", b'{"message":"error"}', b"", b"time,x\n1,2\n"],
)
def test_an_answer_that_is_not_a_history_file(answer: bytes) -> None:
    with pytest.raises(NotHistory):
        parse(answer, date(2026, 12, 10), complete=True)


# ------------------------------------------------------------------------------------------ fetching
async def test_a_day_fetched_minute_by_minute_equals_the_whole_day(tmp_path: Path) -> None:
    """FR-ING-018 acceptance 3: downloaded in parts with HTTP Range, and downloaded whole, the same minutes."""
    whole = raw("2026-12-10.csv")
    day = date(2026, 12, 10)
    lines = whole.splitlines(keepends=True)
    server = FakeServer({day: b""})
    ing = ingestor(tmp_path / "parts", server)
    now = datetime(2026, 12, 10, 23, 59, tzinfo=UTC)
    outcomes = []
    # the server's file grows a few rows at a time, sometimes cut in the middle of a row
    cut = 0
    for k in range(0, len(lines), 97):
        cut = len(b"".join(lines[: k + 1])) - (5 if k % 2 else 0)
        server.files[day] = whole[:cut]
        outcomes.append(await ing.fetch_day(day, now))
    server.files[day] = whole
    outcomes.append(await ing.fetch_day(day, now))
    assert outcomes[0] == "new" and set(outcomes[1:]) <= {"appended", "same"} and "appended" in outcomes
    ranged = [c for c in server.calls if c[1].endswith(".csv") and "range" in c[2]]
    assert len(ranged) == len(outcomes) - 1
    parts_copy = ing.path(day).read_bytes()
    assert parts_copy == whole
    other = ingestor(tmp_path / "whole", FakeServer({day: whole}))
    assert await other.fetch_day(day, now, whole=True) == "new"
    assert (
        parse(parts_copy, day, complete=True).rows
        == parse(other.path(day).read_bytes(), day, complete=True).rows
    )


async def test_nothing_new_and_a_file_that_got_shorter(tmp_path: Path) -> None:
    day = date(2026, 12, 10)
    whole = raw("2026-12-10.csv")
    server = FakeServer({day: whole})
    ing = ingestor(tmp_path, server)
    now = datetime(2026, 12, 11, 1, tzinfo=UTC)
    assert await ing.fetch_day(day, now) == "new"
    assert (
        await ing.fetch_day(day, now) == "same"
    )  # 416 with the same length: nothing new, nothing downloaded
    assert server.calls[-1][2]["range"] == f"bytes={len(whole)}-"
    server.files[day] = whole[:200_000]  # the server's file is shorter now: whole file, both kept (P4)
    assert await ing.fetch_day(day, now) == "shorter"
    kept = [p.name for p in ing.folder.iterdir() if p.name.endswith(".kept")]
    assert len(kept) == 1 and ing.path(day).read_bytes() == whole[:200_000]


async def test_an_answer_that_is_not_a_history_file_keeps_nothing(tmp_path: Path) -> None:
    """FR-ING-018 acceptance 4: a sign-in or error page instead of the file stores nothing."""
    server = FakeServer({date(2026, 12, 10): raw("2026-12-10.csv")})
    server.history_answer = (200, b"<!DOCTYPE html><html>sign in</html>")
    ing = ingestor(tmp_path, server)
    with pytest.raises(NotHistory):
        await ing.fetch_day(date(2026, 12, 10), datetime(2026, 12, 10, 12, tzinfo=UTC))
    assert not ing.path(date(2026, 12, 10)).exists()
    server.history_answer = (500, b"<html>error</html>")
    with pytest.raises(DigiError):
        await ing.fetch_day(date(2026, 12, 10), datetime(2026, 12, 10, 12, tzinfo=UTC))
    assert not ing.path(date(2026, 12, 10)).exists()


@pytest.mark.parametrize("status_code", [204, 404])
async def test_a_day_without_a_file(tmp_path: Path, status_code: int) -> None:
    server = FakeServer()
    server.no_file_status = status_code
    ing = ingestor(tmp_path, server)
    assert await ing.fetch_day(date(2024, 8, 1), datetime(2026, 12, 12, tzinfo=UTC), whole=True) == "no-file"
    assert not ing.path(date(2024, 8, 1)).exists()


async def test_the_history_job_passes_over_days_without_a_file(tmp_path: Path) -> None:
    """D:DIGI-D9: any number of days without a file in a row is listed, not taken for a server that fails."""
    first, last = date(2024, 8, 1), date(2024, 8, 8)
    server = FakeServer({first: b"ts,temperature_avg_60\n1722470400,27.1\n", last: raw("2026-12-10.csv")})
    ing = ingestor(tmp_path, server)
    ing.settings = ing.settings.model_copy(update={"digi_history_pause_s": 0.0})

    async def progress(_p: float, _line: str) -> None:
        return None

    found = await ing.history(first, last, progress, datetime(2026, 12, 14, 8, 17, tzinfo=UTC))
    assert found["counts"] == {"new": 2, "no-file": 6} and found["failed"] == []
    assert found["coverage_moved_to"] is None  # the first day has its file
    assert "no file on the server: 2024-08-02..2024-08-07" in digi.history_message(found)


async def test_the_history_job_still_stops_when_the_server_fails(tmp_path: Path) -> None:
    server = FakeServer()
    server.history_answer = (500, b"error")
    ing = ingestor(tmp_path, server)
    ing.settings = ing.settings.model_copy(update={"digi_history_pause_s": 0.0})

    async def progress(_p: float, _line: str) -> None:
        return None

    with pytest.raises(DigiError, match="three days in a row failed"):
        await ing.history(date(2024, 8, 1), date(2024, 8, 8), progress, datetime(2026, 12, 14, tzinfo=UTC))
    assert sum(1 for c in server.calls if c[0] == "GET") == 3


def test_day_ranges_for_the_job_message() -> None:
    days = [date(2024, 8, d) for d in (1, 2, 3, 5)] + [date(2024, 9, 1)]
    assert digi.day_ranges(days) == "2024-08-01..2024-08-03, 2024-08-05, 2024-09-01"


# ------------------------------------------------------------------------------------------ Problems
def test_a_refused_sign_in_has_its_own_problems_item() -> None:
    """E24 [D:DIGI-P7]: no contact, said as "sign-in refused"; otherwise "no connection with the server"."""
    system = aws()
    now = datetime(2026, 12, 12, 12, tzinfo=UTC)
    since = now - timedelta(hours=2)

    def problems(reason: str | None) -> list[tuple[str, str, str]]:
        st = {
            "cdps": [{"code": "SERVER", "contact": {"state": "lost", "since": since, "reason": reason}}],
            "ingestion": [],
            "sites": [],
            "ingestion_stale": True,
            "backup": {"last_ok": None},
            "thresholds": {},
        }
        return [
            (p["code"], p["severity"], p["params"]["system"])
            for p in status.problems_from_status(system, st, now)
        ]

    assert problems(contact.SIGN_IN_REFUSED) == [("sign_in_refused", "major", "AWS Digi")]
    assert problems(None) == [("server_no_connection", "major", "AWS Digi")]
