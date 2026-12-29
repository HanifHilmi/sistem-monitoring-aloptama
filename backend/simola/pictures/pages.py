"""The pages SIMOLA takes pictures of: what may be read from each, and the time it shows (D:PIC-S1, S5, S8).

Only what is listed here is ever asked for, always by reading (GET). A sign-in page, a setting or any other address is
refused, whatever the page's own script asks.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

FRESH = timedelta(minutes=5)  # a page whose own time is further from ours is not up to date (S5)


@dataclass
class Seen:
    """What the page was given while it was drawn."""

    files: dict[str, bytes] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Page:
    start: str
    files: tuple[re.Pattern[str], ...]
    sockets: tuple[str, ...]
    width: int
    height: int
    ready: str  # the page's text once its values are in, as a JavaScript expression pattern
    clock: Callable[[Seen], datetime | None]

    def may_read(self, path: str) -> bool:
        return ".." not in path and any(p.fullmatch(path) for p in self.files)

    def may_listen(self, path: str) -> bool:
        return path in self.sockets


def _utc(text: str, fmt: str) -> datetime | None:
    try:
        return datetime.strptime(text, fmt).replace(tzinfo=UTC)
    except ValueError:
        return None


def live_clock(seen: Seen) -> datetime | None:
    """The AWOS's live page: the date and time of the values it was given."""
    body = seen.files.get("/awiAwosNet.php", b"").decode("latin-1")
    day = re.search(r'<date value="([^"]*)"', body)
    time = re.search(r'<time value="([^"]*)"', body)
    return _utc(f"{day[1]} {time[1]}", "%d/%m/%Y %H:%M:%S") if day and time else None


def text_clock(seen: Seen) -> datetime | None:
    """The AWOS's plain-text page."""
    body = seen.files.get("/text.php", b"").decode("latin-1")
    found = re.search(r"Update Time \(UTC\):</td><td>([^<]*)<", body)
    return _utc(found[1].strip(), "%d/%m/%Y %H:%M:%S") if found else None


def tv_clock(seen: Seen) -> datetime | None:
    """AWS Digi's TV display. Its server sends its clock every second, and with each value until when it is valid. Once
    the logger has stopped the clock runs on, so the time is the clock's, but never later than the values are valid."""
    clock: datetime | None = None
    valid: datetime | None = None
    for message in seen.messages:
        try:
            items = json.loads(message)
        except ValueError:
            continue
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            try:
                if item.get("from") == "time":
                    clock = datetime.fromisoformat(str(item["value"])).astimezone(UTC)
                elif item.get("from") == "logger":
                    until = datetime.fromtimestamp(float(item["valid_until"]) / 1000, UTC)
                    valid = max(valid, until) if valid else until
            except (KeyError, TypeError, ValueError, OverflowError, OSError):
                continue
    return min(clock, valid) if clock and valid else None


def _exact(*paths: str) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(re.escape(p)) for p in paths)


LIVE = Page(
    start="/",
    files=_exact("/", "/awiAwosNet.js", "/awiAwosNet.css", "/logo.gif", "/awiAwosNet.php"),
    sockets=(),
    width=1280,
    height=900,
    ready=r"\d\d/\d\d/\d{4} - \d\d:\d\d",
    clock=live_clock,
)
# Tambelan's live page leaves out temperature, dew point and QNH: without a cloud sensor its script skips the values that
# follow. The plain-text page has them all (S1).
TEXT = Page(
    start="/text.php",
    files=_exact("/text.php"),
    sockets=(),
    width=760,
    height=360,
    ready=r"\d\d/\d\d/\d{4} \d\d:\d\d:\d\d",
    clock=text_clock,
)
TV = Page(
    start="/display/tv1",
    files=(
        *_exact("/display/tv1", "/favicon.ico"),
        re.compile(r"/(_nuxt|images)/[\w./-]+\.(js|css|woff2?|svg|png|jpe?g|gif|ico)"),
    ),
    sockets=("/ws/public",),
    width=1920,
    height=1080,
    # any of its values: before they come in, and for a sensor without one, the page shows "--"
    ready=r"(°C|%|mb)\s+-?\d",
    clock=tv_clock,
)

PAGES: dict[str, Page] = {"AWOS_CAT3": LIVE, "AWOS_CAT1": TEXT, "AWS": TV}


def fresh(shown: datetime, now: datetime) -> bool:
    return abs(now - shown) <= FRESH
