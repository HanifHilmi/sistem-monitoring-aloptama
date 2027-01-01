"""Whether the AWOS handed each report to AFTN (R3.12: FR-ING-015, FR-RPT-005, FR-RPT-006, design docs/design/aftn.md).

What the files hold (``reports/AFTN.<YYYYMMDD>.log`` on each CDP, one file per UTC day, no header). Every message
is logged with its control characters written out as text, lines ending in CR CR LF:

    (0x1)MCA001                         start, channel ID (MCA + number, usually restarting each day)
    GG WIDNZTZA                         priority and addressees (more addressees may follow on more lines)
    280028 WIDNYMYX                     filing time DDHHMM (UTC, to the minute) and originator
    (0x2)SAID32 WIDNYMYX 280030         heading: SAID32 METAR and MET REPORT, SPID32 SPECI and SPECIAL, FTID32 TAF
    METAR WIDN 280030Z ... NOSIG=       the text, one or more lines; a TAF repeats its bulletin heading first
    (0xb)(0x3)                          end

A message is stored exactly as logged. Whether a report was sent is worked out when it is shown, from the messages
filed around it, so a reprocess or a late file changes the answer without editing anything (FR-RPT-005):

- **sent**: either CDP filed a message with the same text from ``BEFORE`` before to ``AFTER`` after the report was
  issued. Spaces, the AWOS's notes after the report and a TAF's bulletin heading are ignored (``match_key``).
- **waiting**: no such message yet, and the report is less than ``WAIT`` old.
- **not sent**: no such message ``WAIT`` after issue, and the default CDP's log for that time was read (a day with
  no log at all counts as read, E16).
- **unknown**: no such message, and the default CDP's log for that time was not read (E17).
- **not checked**: only another CDP logged the report. AFTN goes out from the default CDP only (CDP1, the one with
  the lowest preference) [D:AFTN-D9]: another CDP's own reports are not counted, and a message it files is a fault.

A message under the heading of another kind of report is marked as a **wrong heading** (``wrong_heading``), e.g. a
routine METAR under the SPECI heading SPID32: an observer's mistake when sending [D:AFTN-D10]. It still counts as
sent.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import text as sql
from sqlalchemy.ext.asyncio import AsyncConnection

from simola.core.timeutil import day_start
from simola.registry import Cdp, System

State = Literal["sent", "waiting", "not_sent", "unknown", "not_checked"]
Link = Literal["sending", "stopped", "unknown"]
STATES: tuple[State, ...] = ("sent", "waiting", "not_sent", "unknown", "not_checked")
CHECKED: tuple[State, ...] = ("sent", "waiting", "not_sent", "unknown")
WAIT = timedelta(minutes=10)  # D2: "not sent" after this; the longest delay seen is 2 minutes
BEFORE = timedelta(minutes=5)  # D3: a message may carry a filing time a little before the report was logged
AFTER = timedelta(minutes=30)
STOPPED_AFTER = 2  # D4: this many issued reports in a row not sent, and nothing sent since, is critical
SILENT = timedelta(
    hours=2
)  # reports go out every half hour: after this without any there is nothing to go by
STOPPED_LOOKBACK = timedelta(days=7)  # how far back the start of such a run is looked for
MAX_TEXT = 4000
_LOCK_KEY = 7_316_652_300  # + CDP id: one writer of a CDP's AFTN messages at a time
_SEP = "\x1f"

_START, _STX = "(0x1)", "(0x2)"
_FILING = re.compile(r"^(\d{2})(\d{2})(\d{2})$")
# A TAF's bulletin heading repeated as the first line of the text, e.g. "FTID32 WIDN 280500".
_HEADING_LINE = re.compile(r"^[A-Z]{4}\d{2} [A-Z]{4} \d{6}(?: [A-Z]{3})?[ \t]*\n")
_NOTE_AT_END = re.compile(r"\s*\([^()]*\)\s*$")
# The first word(s) of a message's text, after a TAF's bulletin heading line.
_KIND = re.compile(r"^(MET REPORT|METAR|SPECIAL|SPECI|TAF)\b")
# The bulletin heading each kind of report goes under, by its first two letters (the WMO data type): METAR and MET
# REPORT under SA (SAID32 here), SPECI and SPECIAL under SP (SPID32), TAF under FT or FC (FTID32) [D:AFTN-D10].
# Another kind (a test SYNOP) is not judged.
HEADINGS: dict[str, tuple[str, ...]] = {
    "METAR": ("SA",),
    "MET REPORT": ("SA",),
    "SPECI": ("SP",),
    "SPECIAL": ("SP",),
    "TAF": ("FT", "FC"),
}


def sender(system: System) -> Cdp:
    """The CDP that sends over AFTN: the default CDP [D:AFTN-D9]."""
    return min(system.cdps, key=lambda c: (c.preference, c.id))


def file_name_for(day: date) -> str:
    return f"AFTN.{day.strftime('%Y%m%d')}.log"


def match_key(text: str) -> str:
    """The text compared between a report and a message: no bulletin heading line, nothing from the "=" on, no
    notes in brackets at the end (a report line without its "=" still carries them), spaces collapsed."""
    t = text.strip().replace("\r", "")
    t = _HEADING_LINE.sub("", t, count=1)
    t = t.split("=", 1)[0]
    while (shorter := _NOTE_AT_END.sub("", t)) != t:
        t = shorter
    return " ".join(t.split())


def message_kind(text: str) -> str | None:
    """METAR, SPECI, MET REPORT, SPECIAL or TAF, from the start of a message's text; None for anything else."""
    t = _HEADING_LINE.sub("", text.strip().replace("\r", ""), count=1).lstrip()
    m = _KIND.match(t)
    return m.group(1) if m else None


def wrong_heading(heading: str, text: str) -> bool:
    """The message went out under the heading of another kind of report [D:AFTN-D10]."""
    kind = message_kind(text)
    return kind is not None and not heading.strip().startswith(HEADINGS[kind])


# ------------------------------------------------------------------------------------------ parsing
@dataclass(frozen=True)
class Message:
    seq: int
    channel: str
    priority: str
    addressees: tuple[str, ...]
    filing: str
    filed_at: datetime | None
    originator: str
    heading: str
    text: str
    digest: str


@dataclass
class AftnParse:
    messages: list[Message] = field(default_factory=list)
    blocks: int = 0  # messages started and ended in the file, stored or not
    warnings: int = 0  # lines outside a message, messages that could not be read, or that never ended


def filed_on(filing: str, day: date) -> datetime | None:
    """DDHHMM on the calendar: the day of the month nearest the file's day (a file can hold a message filed just
    before midnight of the day before, or across a month's end)."""
    m = _FILING.match(filing)
    if m is None:
        return None
    dd, hh, mi = (int(x) for x in m.groups())
    if hh > 23 or mi > 59:
        return None
    for shift in (0, -1, 1):
        d = day + timedelta(days=shift)
        if d.day == dd:
            return datetime(d.year, d.month, d.day, hh, mi, tzinfo=UTC)
    return None


def _message(seq: int, lines: list[str], day: date) -> Message | None:
    channel = lines[0][len(_START) :].strip()
    rest = lines[1:]
    stx = next((i for i, x in enumerate(rest) if x.startswith(_STX)), None)
    if stx is None or stx < 1:
        return None
    head = [x.split() for x in rest[:stx]]
    filing_line, addr_lines = head[-1], head[:-1]
    if not filing_line:
        return None
    filing = filing_line[0]
    originator = " ".join(filing_line[1:])
    priority = addr_lines[0][0] if addr_lines and addr_lines[0] else ""
    addressees = tuple(
        w for i, words in enumerate(addr_lines) for j, w in enumerate(words) if not (i == 0 and j == 0)
    )
    heading = rest[stx][len(_STX) :].strip()
    text = "\n".join(x.rstrip() for x in rest[stx + 1 :] if x.strip())
    if not text or len(text) > MAX_TEXT or not heading:
        return None
    digest = hashlib.md5("\n".join(lines).encode("utf-8"), usedforsecurity=False).hexdigest()
    return Message(
        seq, channel, priority, addressees, filing, filed_on(filing, day), originator, heading, text, digest
    )


def parse_text(content: str, day: date) -> AftnParse:
    """One day's AFTN log. A message still being written at the end of the file is left for the next read; one
    that never ended but was followed by another is kept as logged, with a warning."""
    out = AftnParse()
    blocks: list[list[str]] = []
    current: list[str] | None = None
    for raw in content.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith(_START):
            if current is not None:
                out.warnings += 1
                blocks.append(current)
            current = [line]
        elif current is None:
            out.warnings += 1
        elif line.startswith("(0xb)") or line.endswith("(0x3)"):
            blocks.append(current)
            current = None
        else:
            current.append(line)
    out.blocks = len(blocks)
    for seq, lines in enumerate(blocks, start=1):
        msg = _message(seq, lines, day)
        if msg is None:
            out.warnings += 1
            continue
        if msg.filed_at is None:
            out.warnings += 1
        out.messages.append(msg)
    return out


# ------------------------------------------------------------------------------------------ writing
async def store(
    conn: AsyncConnection, system: System, cdp: Cdp, day: date, parsed: AftnParse, now: datetime
) -> int:
    """Stores one CDP's log of one day as the file has it, and records that the day was read. Messages already
    stored are kept. Returns how many were new."""
    await conn.execute(sql("SELECT pg_advisory_xact_lock(:k)"), {"k": _LOCK_KEY + cdp.id})
    new = 0
    msgs = parsed.messages
    if msgs:
        rows = (
            await conn.execute(
                sql("""
                INSERT INTO aftn_message (system_id, cdp_id, file_day, seq, channel, priority, addressees, filing,
                                          filed_at, originator, heading, text, digest)
                SELECT CAST(:s AS smallint), CAST(:c AS smallint), CAST(:d AS date), m.seq, m.channel, m.priority,
                       CASE WHEN m.addr = '' THEN '{}'::text[] ELSE string_to_array(m.addr, chr(31)) END,
                       m.filing, m.filed_at, m.originator, m.heading, m.text, m.digest
                FROM unnest(CAST(:seq AS integer[]), CAST(:ch AS text[]), CAST(:pr AS text[]), CAST(:ad AS text[]),
                            CAST(:fi AS text[]), CAST(:fa AS timestamptz[]), CAST(:og AS text[]),
                            CAST(:hd AS text[]), CAST(:tx AS text[]), CAST(:dg AS text[]))
                     AS m(seq, channel, priority, addr, filing, filed_at, originator, heading, text, digest)
                ON CONFLICT (cdp_id, file_day, seq) DO UPDATE SET
                    channel = EXCLUDED.channel, priority = EXCLUDED.priority, addressees = EXCLUDED.addressees,
                    filing = EXCLUDED.filing, filed_at = EXCLUDED.filed_at, originator = EXCLUDED.originator,
                    heading = EXCLUDED.heading, text = EXCLUDED.text, digest = EXCLUDED.digest, ingested_at = now()
                WHERE aftn_message.digest <> EXCLUDED.digest
                RETURNING (xmax = 0) AS inserted
            """),
                {
                    "s": system.id,
                    "c": cdp.id,
                    "d": day,
                    "seq": [m.seq for m in msgs],
                    "ch": [m.channel for m in msgs],
                    "pr": [m.priority for m in msgs],
                    "ad": [_SEP.join(m.addressees) for m in msgs],
                    "fi": [m.filing for m in msgs],
                    "fa": [m.filed_at for m in msgs],
                    "og": [m.originator for m in msgs],
                    "hd": [m.heading for m in msgs],
                    "tx": [m.text for m in msgs],
                    "dg": [m.digest for m in msgs],
                },
            )
        ).all()
        new = sum(1 for r in rows if r.inserted)
    # The file holds fewer messages than stored only if it was written again: keep what it has now.
    await conn.execute(
        sql("DELETE FROM aftn_message WHERE cdp_id = :c AND file_day = :d AND seq > :n"),
        {"c": cdp.id, "d": day, "n": parsed.blocks},
    )
    await mark_read(conn, system, cdp, day, found=True, messages=len(msgs), now=now)
    return new


async def mark_read(
    conn: AsyncConnection, system: System, cdp: Cdp, day: date, *, found: bool, messages: int, now: datetime
) -> None:
    """Records that a CDP's folder was read for a day. A log once found stays found: a log that later goes missing
    (cleaned up on the CDP) does not make its day "no log"."""
    await conn.execute(
        sql("""
        INSERT INTO aftn_file (system_id, cdp_id, day, found, messages, checked_at)
        VALUES (:s, :c, :d, :f, :n, :t)
        ON CONFLICT (cdp_id, day) DO UPDATE SET
            found = aftn_file.found OR EXCLUDED.found,
            messages = CASE WHEN EXCLUDED.found THEN EXCLUDED.messages ELSE aftn_file.messages END,
            checked_at = GREATEST(aftn_file.checked_at, EXCLUDED.checked_at)
    """),
        {"s": system.id, "c": cdp.id, "d": day, "f": found, "n": messages, "t": now},
    )


async def touch(conn: AsyncConnection, cdp: Cdp, day: date, now: datetime) -> None:
    """The file is as it was when last stored: only the time it was last read moves on."""
    await conn.execute(
        sql("UPDATE aftn_file SET checked_at = GREATEST(checked_at, :t) WHERE cdp_id = :c AND day = :d"),
        {"c": cdp.id, "d": day, "t": now},
    )


# ------------------------------------------------------------------------------------------ status
@dataclass(frozen=True)
class Sent:
    id: int
    cdp_id: int
    channel: str
    filed_at: datetime
    key: str
    heading: str = ""
    wrong_heading: bool = False


@dataclass(frozen=True)
class Status:
    state: State
    filed_at: datetime | None = None
    cdp: str | None = None
    channel: str | None = None
    copies: int = 0
    message_ids: tuple[int, ...] = ()
    wrong_heading: str | None = None  # the heading it was sent under, when that's another kind's

    def view(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "filed_at": self.filed_at,
            "cdp": self.cdp,
            "channel": self.channel,
            "copies": self.copies,
            "wrong_heading": self.wrong_heading,
        }


class Window:
    """The messages filed around a stretch of reports, and which CDPs' logs were read when."""

    def __init__(
        self,
        system: System,
        messages: Sequence[Sent],
        files: dict[tuple[int, date], datetime],
        now: datetime,
    ) -> None:
        self.system = system
        self.messages = sorted(messages, key=lambda m: (m.filed_at, m.id))
        self.files = files  # (cdp id, day) -> when its folder was last read
        self.now = now
        self.codes = {c.id: c.code for c in system.cdps}
        self.preference = {c.id: c.preference for c in system.cdps}
        self.sender = sender(system)
        self.by_key: dict[str, list[Sent]] = {}
        for m in self.messages:
            self.by_key.setdefault(m.key, []).append(m)

    def read_through(self, at: datetime) -> bool:
        """The default CDP's log was read after ``at`` + WAIT (or after its day ended), for the days that span
        covers. Another CDP's log does not matter: a dead share there leaves the statuses as they are (E17)."""
        until = at + WAIT
        for d in sorted({at.date(), until.date()}):
            checked = self.files.get((self.sender.id, d))
            if checked is None or checked < min(until, day_start(d) + timedelta(days=1)):
                return False
        return True

    def status(self, logged_at: datetime, text: str, cdp_ids: Collection[int]) -> Status:
        """A report issued at ``logged_at`` with ``text``, logged by the CDPs ``cdp_ids``."""
        if self.sender.id not in cdp_ids:
            return Status("not_checked", cdp=self.sender.code)
        key = match_key(text)
        found = [m for m in self.by_key.get(key, ()) if logged_at - BEFORE <= m.filed_at <= logged_at + AFTER]
        if found:
            first = min(found, key=lambda m: (m.filed_at, self.preference.get(m.cdp_id, 99), m.id))
            return Status(
                "sent",
                first.filed_at,
                self.codes.get(first.cdp_id, str(first.cdp_id)),
                first.channel,
                len(found),
                tuple(m.id for m in found),
                first.heading.split(" ", 1)[0] if first.wrong_heading else None,
            )
        if self.now < logged_at + WAIT:
            return Status("waiting")
        return Status("not_sent" if self.read_through(logged_at) else "unknown")


async def window(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, now: datetime
) -> Window:
    """What deciding the reports issued from ``start`` to ``end`` (both included) needs."""
    rows = await conn.execute(
        sql("""
        SELECT id, cdp_id, channel, filed_at, heading, text FROM aftn_message
        WHERE system_id = :s AND filed_at >= :a AND filed_at <= :b
    """),
        {"s": system.id, "a": start - BEFORE, "b": end + AFTER},
    )
    messages = [
        Sent(
            r.id,
            r.cdp_id,
            r.channel,
            r.filed_at,
            match_key(r.text),
            r.heading,
            wrong_heading(r.heading, r.text),
        )
        for r in rows
    ]
    files = {
        (r.cdp_id, r.day): r.checked_at
        for r in await conn.execute(
            sql("""
            SELECT cdp_id, day, checked_at FROM aftn_file WHERE system_id = :s AND day >= :a AND day <= :b
        """),
            {"s": system.id, "a": start.date(), "b": (end + WAIT).date()},
        )
    }
    return Window(system, messages, files, now)


def counts(states: Iterable[State]) -> dict[str, int]:
    c = Counter(states)
    return {s: int(c.get(s, 0)) for s in STATES}


async def annotate(
    conn: AsyncConnection, system: System, entries: Sequence[dict[str, Any]], now: datetime
) -> None:
    """Adds each report's AFTN status, as ``aftn``, to report views (``reports.view``)."""
    if not entries:
        return
    times = [e["logged_at"] for e in entries]
    w = await window(conn, system, min(times), max(times), now)
    for e in entries:
        e["aftn"] = w.status(e["logged_at"], e["text"], ids(system, e["cdps"])).view()


def ids(system: System, codes: Iterable[str]) -> set[int]:
    """CDP codes, as report views carry them, as ids."""
    by_code = {c.code: c.id for c in system.cdps}
    return {by_code[c] for c in codes if c in by_code}


async def _issued(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, *, include_end: bool = False
) -> list[Any]:
    return list(
        await conn.execute(
            sql(f"""
            SELECT id, type, kind, logged_at, text, cdp_ids FROM report_entry
            WHERE system_id = :s AND logged_at >= :a AND logged_at {"<=" if include_end else "<"} :b
            ORDER BY logged_at, id
        """),
            {"s": system.id, "a": start, "b": end},
        )
    )


async def day_counts(
    conn: AsyncConnection, system: System, d: date, now: datetime
) -> tuple[Window, dict[str, dict[str, int]]]:
    """FR-RPT-005: how many of a UTC day's reports of each type were sent, waiting, not sent or unknown, and the
    window that decided them (for the day's report rows)."""
    start = day_start(d)
    end = start + timedelta(days=1)
    rows = await _issued(conn, system, start, end)
    w = await window(conn, system, start, end, now)
    by_type: dict[str, list[State]] = {t: [] for t in ("metar", "metreport", "taf")}
    for r in rows:
        by_type.setdefault(r.type, []).append(w.status(r.logged_at, r.text, r.cdp_ids).state)
    return w, {t: counts(s) for t, s in by_type.items()}


# ------------------------------------------------------------------------------------------ Problems panel
async def decided(
    conn: AsyncConnection, system: System, start: datetime, now: datetime
) -> tuple[list[tuple[Any, Status]], Window]:
    """The reports issued since ``start``, each with its status, and the messages that decided them."""
    rows = await _issued(conn, system, start, now, include_end=True)
    w = await window(conn, system, start, now, now)
    return [(r, w.status(r.logged_at, r.text, r.cdp_ids)) for r in rows], w


async def problems(conn: AsyncConnection, system: System, now: datetime) -> list[dict[str, Any]]:
    """FR-DSH-010 [D:AFTN-D4] [D:AFTN-D9], for signed-in users: reports not sent in the last 24 hours (major), AFTN
    not sending at all (critical): the last two or more issued reports not sent, and nothing sent since; and messages
    sent from a CDP other than the default CDP in the last 24 hours (major)."""
    start = now - timedelta(days=1)
    settled, w = await decided(conn, system, start, now)
    out: list[dict[str, Any]] = []
    since = await stopped(conn, system, now, settled, w)
    if since is not None:
        out.append(
            {
                "code": "aftn_stopped",
                "severity": "critical",
                "link": f"/systems/{system.code}/reports?tab=aftn&day={now.date().isoformat()}",
                "params": {"since": since},
            }
        )
    unsent = [r for r, s in settled if s.state == "not_sent"]
    if unsent:
        newest = unsent[-1]
        out.append(
            {
                "code": "aftn_not_sent",
                "severity": "major",
                "link": f"/systems/{system.code}/reports?tab=archive&day={newest.logged_at.date().isoformat()}"
                f"&type={newest.type}&aftn=not_sent",
                "params": {"n": len(unsent)},
            }
        )
    for cdp in system.cdps:
        if cdp.id == w.sender.id:
            continue
        theirs = [m for m in w.messages if m.cdp_id == cdp.id and start <= m.filed_at <= now]
        if theirs:
            out.append(
                {
                    "code": "aftn_other_cdp",
                    "severity": "major",
                    "link": f"/systems/{system.code}/reports?tab=aftn&day={theirs[-1].filed_at.date().isoformat()}",
                    "params": {"n": len(theirs), "cdp": cdp.code, "sender": w.sender.code},
                }
            )
    return out


def _trailing_run(decided: Sequence[tuple[Any, Status]]) -> list[tuple[Any, Status]]:
    settled = [x for x in decided if x[1].state in ("sent", "not_sent", "unknown")]
    i = len(settled)
    while i > 0 and settled[i - 1][1].state == "not_sent":
        i -= 1
    return settled[i:]


def stopped_since(decided: Sequence[tuple[Any, Status]], w: Window) -> datetime | None:
    """When the newest settled reports, ``STOPPED_AFTER`` or more, were all not sent and nothing went out after the
    first of them: that report's time. Reports still waiting or not checked are left out; one sent or unknown
    ends the run."""
    run = _trailing_run(decided)
    if len(run) < STOPPED_AFTER:
        return None
    since: datetime = run[0][0].logged_at
    earlier = {i for r, s in decided if r.logged_at < since for i in s.message_ids}
    floor = since.replace(second=0, microsecond=0)
    if any(m.filed_at >= floor and m.id not in earlier for m in w.messages):
        return None  # something went out after the run began, e.g. a report sent by hand
    return since


def _run_fills(decided: Sequence[tuple[Any, Status]]) -> bool:
    run = _trailing_run(decided)
    first = next((x for x in decided if x[1].state in ("sent", "not_sent", "unknown")), None)
    return len(run) >= STOPPED_AFTER and run[0] is first


async def stopped(
    conn: AsyncConnection, system: System, now: datetime, reports: list[tuple[Any, Status]], w: Window
) -> datetime | None:
    """``stopped_since`` for the reports of a day or more, looking further back when they were all not sent."""
    if _run_fills(reports):
        reports, w = await decided(conn, system, now - STOPPED_LOOKBACK, now)
    return stopped_since(reports, w)


async def link(
    conn: AsyncConnection, system: System, now: datetime, reports: list[tuple[Any, Status]], w: Window
) -> tuple[Link, datetime | None, datetime | None]:
    """Whether AFTN sends, since when it stopped, and when the last message went out (FR-NET-004, FR-INT-006). With no
    message for ``SILENT`` and no run of reports not sent, e.g. while CDP1's log can't be read, it is unknown."""
    last = (
        await conn.execute(
            sql(
                "SELECT max(filed_at) FROM aftn_message WHERE system_id = :s AND cdp_id = :c AND filed_at <= :n"
            ),
            {"s": system.id, "c": w.sender.id, "n": now + BEFORE},
        )
    ).scalar_one()
    since = await stopped(conn, system, now, reports, w)
    if since is not None:
        return "stopped", since, last
    return "unknown" if last is None or now - last > SILENT else "sending", None, last


async def link_status(conn: AsyncConnection, system: System, now: datetime) -> dict[str, Any]:
    """FR-INT-006: the AFTN connection as it is now and the reports of the last 24 hours, without any message."""
    reports, w = await decided(conn, system, now - timedelta(days=1), now)
    state, since, last = await link(conn, system, now, reports, w)
    return {
        "generated_at": now,
        "system": system.code,
        "sender": w.sender.code,
        "state": state,
        "since": since,
        "last_sent_at": last,
        "checked_at": max((at for (cdp, _), at in w.files.items() if cdp == w.sender.id), default=None),
        "last_24h": counts(s.state for _, s in reports),
    }


def longest_run(states: Sequence[tuple[datetime, State]]) -> dict[str, Any] | None:
    """The longest run of reports in a row not sent: the first and last report's times and how many. Reports not
    checked are left out."""
    states = [x for x in states if x[1] != "not_checked"]
    first, length = 0, 0
    begun: int | None = None
    for i, (_, state) in enumerate(states):
        if state != "not_sent":
            begun = None
            continue
        begun = i if begun is None else begun
        if i - begun + 1 > length:
            first, length = begun, i - begun + 1
    if not length:
        return None
    return {"from": states[first][0], "to": states[first + length - 1][0], "reports": length}


# ------------------------------------------------------------------------------------------ the monthly PDF
async def month_summary(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, now: datetime
) -> dict[str, Any]:
    """FR-EXP-001 item 9 [D:AFTN-D7] [D:AFTN-D9]: how many of the month's checked reports were sent, the longest
    run of reports in a row not sent, and the messages another CDP sent. The counts are the archive's day summaries
    added up."""
    rows = await _issued(conn, system, start, end)
    w = await window(conn, system, start, end, now)
    states = [(r.logged_at, w.status(r.logged_at, r.text, r.cdp_ids).state) for r in rows]
    c = counts(s for _, s in states)
    others = Counter(
        w.codes.get(m.cdp_id, str(m.cdp_id))
        for m in w.messages
        if m.cdp_id != w.sender.id and start <= m.filed_at < end
    )
    return {
        "total": sum(c[s] for s in CHECKED),
        **c,
        "longest": longest_run(states),
        "sender": w.sender.code,
        "other_cdps": dict(sorted(others.items())),
    }


async def states_between(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, now: datetime
) -> list[tuple[datetime, State]]:
    """When each report was issued in [start, end), and what became of it."""
    rows = await _issued(conn, system, start, end)
    w = await window(conn, system, start, end, now)
    return [(r.logged_at, w.status(r.logged_at, r.text, r.cdp_ids).state) for r in rows]


def issued_counts(states: Iterable[State]) -> dict[str, int]:
    c = counts(states)
    return {"issued": sum(c[s] for s in CHECKED), **c}


async def period_counts(
    conn: AsyncConnection, system: System, start: datetime, end: datetime, now: datetime
) -> dict[str, int]:
    """FR-INT-004: how many reports were issued in [start, end), and what became of them. As in ``month_summary``, a
    report only another CDP logged isn't checked, so ``issued`` leaves it out and ``not_checked`` counts it."""
    return issued_counts(state for _, state in await states_between(conn, system, start, end, now))


# ------------------------------------------------------------------------------------------ a day's messages
async def day_messages(conn: AsyncConnection, system: System, d: date) -> dict[str, Any]:
    """FR-RPT-006: a UTC day's AFTN messages as each CDP logged them, with the report each one matches."""
    files = {
        r.cdp_id: r
        for r in await conn.execute(
            sql(
                "SELECT cdp_id, found, messages, checked_at FROM aftn_file WHERE system_id = :s AND day = :d"
            ),
            {"s": system.id, "d": d},
        )
    }
    rows = list(
        await conn.execute(
            sql("""
            SELECT id, cdp_id, seq, channel, priority, addressees, filing, filed_at, originator, heading, text
            FROM aftn_message WHERE system_id = :s AND file_day = :d
        """),
            {"s": system.id, "d": d},
        )
    )
    start = day_start(d)
    reports = await _issued(conn, system, start - AFTER, start + timedelta(days=1) + BEFORE, include_end=True)
    by_key: dict[str, list[Any]] = {}
    for r in reports:
        by_key.setdefault(match_key(r.text), []).append(r)
    codes = {c.id: c.code for c in system.cdps}
    preference = {c.id: c.preference for c in system.cdps}

    def report_for(m: Any) -> dict[str, Any] | None:
        if m.filed_at is None:
            return None
        near = [
            r
            for r in by_key.get(match_key(m.text), ())
            if m.filed_at - AFTER <= r.logged_at <= m.filed_at + BEFORE
        ]
        if not near:
            return None
        r = min(near, key=lambda r: abs((r.logged_at - m.filed_at).total_seconds()))
        return {"id": r.id, "type": r.type, "kind": r.kind, "logged_at": r.logged_at}

    far = datetime.max.replace(tzinfo=UTC)
    rows.sort(key=lambda m: (m.filed_at or far, preference.get(m.cdp_id, 99), m.seq))
    return {
        "day": d.isoformat(),
        "sender": sender(system).code,
        "files": [
            {
                "cdp": c.code,
                "found": bool(files[c.id].found) if c.id in files else False,
                "messages": sum(1 for m in rows if m.cdp_id == c.id),
                "checked_at": files[c.id].checked_at if c.id in files else None,
            }
            for c in system.cdps
        ],
        "messages": [
            {
                "id": m.id,
                "cdp": codes.get(m.cdp_id, str(m.cdp_id)),
                "channel": m.channel,
                "priority": m.priority,
                "addressees": list(m.addressees),
                "filing": m.filing,
                "filed_at": m.filed_at,
                "originator": m.originator,
                "heading": m.heading,
                "wrong_heading": wrong_heading(m.heading, m.text),
                "text": m.text,
                "report": report_for(m),
            }
            for m in rows
        ],
    }
