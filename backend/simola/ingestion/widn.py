"""Parser for the AWOS WIDN daily 1-minute file ``oneminute/091OneMinute.<YYYYMMDD>.dat`` (FR-ING-002).

Format (verified against production files, 2025-12 .. 2026-11):
- 4 header lines, then one fixed-width record per minute for all three stations.
- Timestamp columns: date [4:12], hour [13:15], minute [16:18], in UTC.
- Field positions below started from v2's slices (``parsers.py::_SLICES``). v2 cut present weather to 6
  characters and the lightning text to 32; both are wider in the files (checked 2026-11-05) and are read in full.

Token rules:
- A run of ``/`` (one per character of the field)  -> missing (sensor offline).            [verified]
- ``M``, ``MM``, ``N/A``, ``---``                    -> missing (never observed; defensive). [PRD P]
- empty / whitespace                                 -> present and healthy: numeric 0, text "".
- unparseable numeric                                -> missing, counted as a parse warning.
- Gust rule: if WS or WD is missing, WGS/WGD are missing; otherwise a missing gust becomes 0.

Units:
- TEMP, DEWP, QNH and RA are written in tenths. The heading calls RA ``mm``, and v2 read it so: 10 times too high.
- RA is the rain since the last full hour: it starts again at minute 01, so minute 00 holds the whole hour's.

Time rules:
- A minute written twice keeps its later line.
- A wrong AWOS clock (E25): when the time jumps back more than 5 minutes onto a minute already read, the lines are left
  out until the time passes the point it jumped back from, or jumps ahead more than 5 minutes onto a minute not read
  yet. Seen at WIDN on 2026-02-16 (one line) and 2026-06-29 (26 lines), and at WIDB on 2025-09-23 (one line).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

HEADER_LINES = 4
LINE_PAD = 400
CLOCK_JUMP = timedelta(minutes=5)  # a longer jump back onto minutes already read is a wrong clock (E25)

_SLASH_RUN = re.compile(r"/+")
_MISSING_TOKENS = frozenset({"M", "MM", "N/A", "---"})

Value = float | str | None


@dataclass(frozen=True)
class FieldSlice:
    code: str
    start: int
    end: int
    scale: float | None  # None -> text field

    @property
    def is_text(self) -> bool:
        return self.scale is None


def _num(code: str, start: int, end: int, scale: float = 1.0) -> FieldSlice:
    return FieldSlice(code, start, end, scale)


def _txt(code: str, start: int, end: int) -> FieldSlice:
    return FieldSlice(code, start, end, None)


# Station code (as used in the file header) -> field slices.
STATION_SLICES: dict[str, tuple[FieldSlice, ...]] = {
    "04": (
        _num("WS", 19, 24),
        _num("WD", 24, 29),
        _num("WGS", 29, 34),
        _num("WGD", 34, 39),
        _num("TEMP", 79, 84, 0.1),
        _num("DEWP", 84, 89, 0.1),
        _num("RH", 89, 93),
        _num("QNH", 124, 130, 0.1),
        _num("DA", 142, 148),
        _num("ALS", 160, 166),
        _txt("D/N", 166, 168),
        _num("VIS", 170, 176),
        _num("RVR", 176, 182),
        _num("RLS", 182, 184),
        _num("LR1", 218, 222),
        _txt("SKY", 228, 258),
        _num("RA", 288, 294, 0.1),
        _txt("PW", 306, 316),  # 10 wide: "VCTS DZ" (6 cut it to "VCTS D")
    ),
    "M": (
        _num("WS", 39, 44),
        _num("WD", 44, 49),
        _num("WGS", 49, 54),
        _num("WGD", 54, 59),
        _num("TEMP", 94, 99, 0.1),
        _num("DEWP", 99, 104, 0.1),
        _num("RH", 104, 108),
        _num("QNH", 130, 136, 0.1),
        _num("DA", 148, 154),
        _num("RA", 294, 300, 0.1),
        _num("SOL", 326, 331),
        _txt("LTX", 332, LINE_PAD),  # free text to the end of the line (32 cut it)
    ),
    "22": (
        _num("WS", 59, 64),
        _num("WD", 64, 69),
        _num("WGS", 69, 74),
        _num("WGD", 74, 79),
        _num("TEMP", 109, 114, 0.1),
        _num("DEWP", 114, 119, 0.1),
        _num("RH", 119, 123),
        _num("QNH", 136, 142, 0.1),
        _num("DA", 154, 160),
        _num("VIS", 194, 200),
        _num("RVR", 200, 206),
        _num("RLS", 206, 208),
        _num("LR1", 223, 227),
        _txt("SKY", 258, 288),
        _num("RA", 300, 306, 0.1),
        _txt("PW", 316, 326),  # 10 wide, up to SOL at 326
    ),
}


# WIDB, AWOS CAT.I Tambelan (Post-MVP A): the same vendor format with one station, "21", and 11 fields. Positions
# from the header and checked on its files (1 Sep - 10 Dec 2026); scales as WIDN's [D:WIDB-T1].
CAT1_SLICES: dict[str, tuple[FieldSlice, ...]] = {
    "21": (
        _num("WS", 19, 24),
        _num("WD", 24, 29),
        _num("WGS", 29, 34),
        _num("WGD", 34, 39),
        _num("TEMP", 39, 44, 0.1),
        _num("DEWP", 44, 49, 0.1),
        _num("RH", 49, 53),
        _num("QNH", 53, 60, 0.1),
        _num("DA", 60, 66),
        _num("RA", 66, 72, 0.1),
        _num("SOL", 72, 78),
    ),
}

# Field positions by system type.
LAYOUTS: dict[str, dict[str, tuple[FieldSlice, ...]]] = {
    "AWOS_CAT3": STATION_SLICES,
    "AWOS_CAT1": CAT1_SLICES,
}


@dataclass
class StationRecord:
    values: dict[str, Value]
    all_missing: bool


@dataclass
class MinuteRecord:
    time: datetime
    stations: dict[str, StationRecord]


@dataclass
class ParseResult:
    records: list[MinuteRecord] = field(default_factory=list)
    warnings: int = 0
    skipped_lines: int = 0
    duplicate_minutes: int = 0
    wrong_clock_lines: int = 0


def is_missing_token(token: str) -> bool:
    return bool(token) and (_SLASH_RUN.fullmatch(token) is not None or token in _MISSING_TOKENS)


def parse_value(raw: str, fs: FieldSlice) -> tuple[Value, bool]:
    """Return (value, warning). ``raw`` is the unstripped slice."""
    token = raw.strip()
    if fs.is_text:
        if is_missing_token(token):
            return None, False
        return token, False
    if not token:
        return 0.0, False
    if is_missing_token(token):
        return None, False
    try:
        value = float(token.replace(",", "."))
    except ValueError:
        return None, True
    if fs.scale is not None and fs.scale != 1.0:
        value = round(value * fs.scale, 6)
    return value, False


def _apply_gust_rule(values: dict[str, Value]) -> None:
    if "WS" not in values:
        return
    wind_ok = values.get("WS") is not None and values.get("WD") is not None
    for gust in ("WGS", "WGD"):
        if gust not in values:
            continue
        if not wind_ok:
            values[gust] = None
        elif values[gust] is None:
            values[gust] = 0.0


def parse_timestamp(padded: str) -> datetime | None:
    date_s, hour_s, min_s = padded[4:12].strip(), padded[13:15].strip(), padded[16:18].strip()
    if not (date_s and hour_s and min_s):
        return None
    try:
        return datetime.strptime(f"{date_s} {hour_s} {min_s}", "%Y%m%d %H %M").replace(tzinfo=UTC)
    except ValueError:
        return None


def parse_text(content: str, stations: dict[str, tuple[FieldSlice, ...]] = STATION_SLICES) -> ParseResult:
    """Parse a whole file, in the order it was written.

    If a minute appears twice, the later line wins (it is the newer write), unless the AWOS clock was wrong (E25):
    after a jump back of more than ``CLOCK_JUMP`` onto a minute already read, no line is used until the time passes
    the point it jumped back from. Such a line belongs to a later minute, which stays missing: lines are never moved.
    A jump back onto a minute not read yet is a late line, or a clock that ran ahead being set right, and is used.

    The clock can also go wrong while it is being set right: on 2025-09-23 WIDB's ran seven hours ahead to 20:08, wrote
    one line dated 01:08, then went on at 13:09. So a jump ahead of more than ``CLOCK_JUMP`` onto a minute not read yet
    ends the wrong clock too. A shorter one doesn't: it is a line missing among the wrong ones.
    """
    result = ParseResult()
    by_time: dict[datetime, MinuteRecord] = {}
    previous: datetime | None = None
    wrong_until: datetime | None = None  # while the clock is wrong: the time it jumped back from
    for line in content.splitlines()[HEADER_LINES:]:
        if not line.strip():
            continue
        padded = line.ljust(LINE_PAD)
        ts = parse_timestamp(padded)
        if ts is None:
            result.skipped_lines += 1
            continue
        if previous is not None:
            if wrong_until is None:
                if previous - ts > CLOCK_JUMP and ts in by_time:
                    wrong_until = previous
            elif ts > wrong_until or (ts - previous > CLOCK_JUMP and ts not in by_time):
                wrong_until = None
        previous = ts
        if wrong_until is not None:
            result.wrong_clock_lines += 1
            continue
        record = MinuteRecord(time=ts, stations={})
        for station, slices in stations.items():
            values: dict[str, Value] = {}
            for fs in slices:
                value, warn = parse_value(padded[fs.start : fs.end], fs)
                values[fs.code] = value
                result.warnings += int(warn)
            _apply_gust_rule(values)
            record.stations[station] = StationRecord(values, all(v is None for v in values.values()))
        if ts in by_time:
            result.duplicate_minutes += 1
        by_time[ts] = record
    result.records = sorted(by_time.values(), key=lambda r: r.time)
    return result


def file_name_for(day: datetime | str) -> str:
    stamp = day if isinstance(day, str) else day.strftime("%Y%m%d")
    return f"091OneMinute.{stamp}.dat"
