"""The AWS Digi server's web app, as SIMOLA calls it (FR-ING-018, docs/design/aws-digi.md §4).

Only three calls are allowed, and the client refuses any other path or method before anything is sent
[D:DIGI-D4]:

- ``POST /api/login`` with ``{"username", "password"}``: the answer's ``data.accessToken`` and ``data.refreshToken``;
- ``POST /api/refresh_token`` with ``{"refreshToken"}``: new tokens (the app's own auth settings, read from its
  public scripts on 2026-12-12);
- ``GET /api/historical/<YYYY-MM-DD>.csv`` with ``Authorization: Bearer <access token>``, from a byte offset when
  SIMOLA already holds the start of the file (HTTP Range, D:DIGI-D5).

SIMOLA never changes anything on the server or the logger. The account can (there is no read-only one, RK-14), so
the allow-list is the guard, and a test proves it. The password and the tokens stay in memory: they are never logged,
never put in an exception's message, and never stored. The server's address isn't logged either: error messages say
``<server>`` instead.

The client is synchronous (urllib); the ingestor runs it on a thread, one request at a time, with a time limit.
"""

from __future__ import annotations

import base64
import json
import logging
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from email.message import Message
from typing import Any

from pydantic import SecretStr

logger = logging.getLogger(__name__)

LOGIN = "/api/login"
REFRESH = "/api/refresh_token"
_HISTORY_RE = re.compile(r"/api/historical/\d{4}-\d{2}-\d{2}\.csv")
ALLOWED: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("POST", re.compile(re.escape(LOGIN))),
    ("POST", re.compile(re.escape(REFRESH))),
    ("GET", _HISTORY_RE),
)
MAX_BYTES = 8_000_000  # a full day is about 420 KB
REFRESH_BEFORE_S = 120  # refresh an access token this long before it expires


class NotAllowed(Exception):
    """A call outside the three allowed ones: refused before it is sent."""


class DigiError(Exception):
    """The server didn't answer, or answered with something other than what was asked for."""


class SignInRefused(DigiError):
    """The server answers, but refuses SIMOLA's sign-in (the password was changed, say): E24 [D:DIGI-P7]."""


@dataclass(frozen=True)
class Answer:
    status: int
    headers: Message
    body: bytes


def history_path(day: date) -> str:
    return f"/api/historical/{day.isoformat()}.csv"


def allowed(method: str, path: str) -> bool:
    return any(method == m and pattern.fullmatch(path) for m, pattern in ALLOWED)


def _expiry(token: str) -> float | None:
    """The ``exp`` claim of a JWT access token, read without checking it (it is only used to refresh in time)."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    try:
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
    except (ValueError, json.JSONDecodeError):
        return None
    exp = payload.get("exp") if isinstance(payload, dict) else None
    return float(exp) if isinstance(exp, int | float) else None


def _tokens(body: bytes) -> tuple[str, str | None]:
    try:
        data = json.loads(body).get("data") or {}
    except (ValueError, AttributeError) as exc:
        raise DigiError("sign-in answer is not the expected JSON") from exc
    access = data.get("accessToken") if isinstance(data, dict) else None
    refresh = data.get("refreshToken") if isinstance(data, dict) else None
    if not isinstance(access, str) or not access:
        raise DigiError("sign-in answer has no access token")
    return access, refresh if isinstance(refresh, str) and refresh else None


class DigiClient:
    """One AWS Digi server. Not thread-safe: the ingestor makes one call at a time."""

    def __init__(
        self,
        base_url: str,
        username: str,
        password: SecretStr,
        timeout_s: float,
        opener: urllib.request.OpenerDirector | None = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._host = urllib.parse.urlparse(self._base).netloc
        self._username = username
        self._password = password
        self._timeout = timeout_s
        # No proxy, whatever the environment says: the server is reached over the station LAN (FR-ING-018).
        self._opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._access: str | None = None
        self._refresh: str | None = None
        self._expires: float | None = None
        self._lock = threading.Lock()  # requests to the server never overlap, even after a timed-out call

    def __repr__(self) -> str:  # never shows the address, the account or the tokens
        return "DigiClient(<server>)"

    # ------------------------------------------------------------------ HTTP
    def _clean(self, message: str) -> str:
        return (
            message.replace(self._base, "<server>").replace(self._host, "<server>") if self._host else message
        )

    def send(
        self,
        method: str,
        path: str,
        *,
        body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Answer:
        """Send one allowed call. Anything outside ALLOWED raises NotAllowed before a request is even built."""
        if not allowed(method, path):
            raise NotAllowed(f"{method} {path[:80]} is not one of the three allowed calls")
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(  # noqa: S310 - http to the configured server only
            self._base + path,
            data=data,
            method=method,
            headers={
                "User-Agent": "SIMOLA",
                "Accept": "application/json, text/csv, */*",
                **({"Content-Type": "application/json"} if data is not None else {}),
                **(headers or {}),
            },
        )
        try:
            with self._lock, self._opener.open(req, timeout=self._timeout) as resp:
                content: bytes = resp.read(MAX_BYTES + 1)
                status, hdrs = int(resp.status), resp.headers
        except urllib.error.HTTPError as exc:  # 4xx/5xx still carry an answer
            content = exc.read(64_000) if exc.fp is not None else b""
            status, hdrs = int(exc.code), exc.headers
        except (urllib.error.URLError, OSError, ValueError) as exc:
            reason = getattr(exc, "reason", exc)
            raise DigiError(self._clean(f"{type(exc).__name__}: {reason}")) from None
        if len(content) > MAX_BYTES:
            raise DigiError("answer too large")
        return Answer(status, hdrs, content)

    # ------------------------------------------------------------------ tokens
    def sign_in(self) -> None:
        ans = self.send(
            "POST",
            LOGIN,
            body={"username": self._username, "password": self._password.get_secret_value()},
        )
        if ans.status in (400, 401, 403, 422):
            self._forget()
            raise SignInRefused(f"sign-in refused (HTTP {ans.status})")
        if ans.status != 200:
            raise DigiError(f"sign-in: HTTP {ans.status}")
        self._set(*_tokens(ans.body))
        logger.info("signed in to the AWS Digi server")

    def _refresh_tokens(self) -> bool:
        """New tokens from the refresh token; False when that doesn't work (then SIMOLA signs in again)."""
        if not self._refresh:
            return False
        ans = self.send("POST", REFRESH, body={"refreshToken": self._refresh})
        if ans.status != 200:
            return False
        try:
            access, refresh = _tokens(ans.body)
        except DigiError:
            return False
        self._set(access, refresh or self._refresh)
        return True

    def _set(self, access: str, refresh: str | None) -> None:
        self._access, self._refresh, self._expires = access, refresh, _expiry(access)

    def _forget(self) -> None:
        self._access = self._refresh = None
        self._expires = None

    def _token(self) -> str:
        """A usable access token: refreshed shortly before it expires, signed in again when that fails."""
        if self._access and self._expires is not None and self._expires - time.time() < REFRESH_BEFORE_S:
            if not self._refresh_tokens():
                self._forget()
        if not self._access:
            self.sign_in()
        assert self._access is not None
        return self._access

    # ------------------------------------------------------------------ the one data call
    def history(self, day: date, start: int = 0) -> Answer:
        """One day's history file, from byte ``start`` on (HTTP Range) when it isn't 0. A 401 means the token is no
        longer accepted: refresh it (or sign in again) once and ask again."""
        path = history_path(day)
        for attempt in (1, 2):
            headers = {"Authorization": f"Bearer {self._token()}"}
            if start > 0:
                headers["Range"] = f"bytes={start}-"
            ans = self.send("GET", path, headers=headers)
            if ans.status != 401 or attempt == 2:
                return ans
            if not self._refresh_tokens():
                self._forget()
        raise AssertionError("unreachable")
