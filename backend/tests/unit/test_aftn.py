"""The AFTN log reader and the sent / waiting / not sent / unknown rules (R3.12: FR-ING-015, FR-RPT-005)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

from simola import aftn
from simola.registry import Cdp, System

DAY = date(2026, 11, 28)
LOG = (
    "(0x1)MCA001\r\r\nGG WIDNZTZA\r\r\n280028 WIDNYMYX\r\r\n(0x2)SAID32 WIDNYMYX 280030 \r\r\n"
    "METAR WIDN 280030Z VRB02KT 9999 SCT018 28/26 Q1014 NOSIG=\r\r\n(0xb)(0x3)\r\n"
    "(0x1)MCA002\r\r\nGG WIDNZTZA WIDDYOYX\r\r\n280459 WIDNYMYX\r\r\n(0x2)FTID32 WIDNYMYX 280459 \r\r\n"
    "FTID32 WIDN 280500 \r\nTAF WIDN 280500Z 2806/2906 VRB07KT 9999 SCT017\r\n"
    "PROB40 TEMPO 2809/2811 5000 TSRA BKN015CB=\r\r\n(0xb)(0x3)\r\n"
    "(0x1)MCA003\r\r\nGG WIDNZTZA\r\r\n280529 WIDNYMYX\r\r\n(0x2)SAID32 WIDNYMYX 280530 \r\r\n"
    "METAR WIDN 280530Z 2800"  # still being written
)
SYSTEM = System(1, "WIDN-CAT3", "AWOS_CAT3", "", "", "", "WIDN", datetime(2025, 12, 24, tzinfo=UTC),
                (Cdp(1, "CDP1", 1), Cdp(2, "CDP2", 2)), ())  # fmt: skip
T = datetime(2026, 11, 28, 0, 28, 40, tzinfo=UTC)
METAR = "METAR WIDN 280030Z VRB02KT 9999 SCT018 28/26 Q1014 NOSIG="


def test_a_log_is_read_as_logged_and_a_message_being_written_is_left_for_later() -> None:
    p = aftn.parse_text(LOG, DAY)
    assert (p.blocks, p.warnings, [m.seq for m in p.messages]) == (2, 0, [1, 2])
    m = p.messages[0]
    assert (m.channel, m.priority, m.addressees, m.originator) == ("MCA001", "GG", ("WIDNZTZA",), "WIDNYMYX")
    assert (m.filing, m.filed_at, m.heading) == ("280028", T.replace(second=0), "SAID32 WIDNYMYX 280030")
    assert m.text == METAR
    taf = p.messages[1]
    assert taf.addressees == ("WIDNZTZA", "WIDDYOYX") and taf.text.startswith("FTID32 WIDN 280500\nTAF")


def test_a_message_that_never_ended_is_kept_with_a_warning() -> None:
    p = aftn.parse_text(
        LOG.replace("(0xb)(0x3)\r\n(0x1)MCA002", "(0x1)MCA002", 1) + "\r\n(0xb)(0x3)\r\n", DAY
    )
    assert (
        p.blocks == 3
        and p.warnings == 1
        and [m.channel for m in p.messages] == ["MCA001", "MCA002", "MCA003"]
    )


def test_filing_times_land_on_the_nearest_day() -> None:
    assert aftn.filed_on("302359", date(2026, 12, 1)) == datetime(2026, 11, 30, 23, 59, tzinfo=UTC)
    assert aftn.filed_on("010001", date(2026, 11, 30)) == datetime(2026, 12, 1, 0, 1, tzinfo=UTC)
    assert aftn.filed_on("152460", DAY) is None and aftn.filed_on("2800", DAY) is None


def test_the_match_key_ignores_spaces_notes_and_the_taf_heading() -> None:
    taf = aftn.parse_text(LOG, DAY).messages[1].text
    assert aftn.match_key(taf) == aftn.match_key(
        "TAF WIDN 280500Z 2806/2906 VRB07KT 9999 SCT017\nPROB40  TEMPO 2809/2811 5000 TSRA BKN015CB="
    )
    assert aftn.match_key("METAR WIDN 280030Z 9999 NOSIG (04)") == aftn.match_key(
        "METAR WIDN 280030Z 9999 NOSIG="
    )


def _window(now: datetime, messages: list[aftn.Sent], read: dict[tuple[int, date], datetime]) -> aftn.Window:
    return aftn.Window(SYSTEM, messages, read, now)


def _sent(i: int, cdp: int, at: datetime, text: str = METAR) -> aftn.Sent:
    return aftn.Sent(i, cdp, f"MCA{i:03}", at, aftn.match_key(text))


BY_CDP1 = (1,)  # the report as CDP1, the default CDP, logged it


def test_sent_waiting_not_sent_and_unknown() -> None:
    later = T + timedelta(hours=1)
    both = {(1, DAY): later, (2, DAY): later}
    w = _window(later, [_sent(1, 1, T.replace(second=0)), _sent(2, 2, T + timedelta(minutes=1))], both)
    s = w.status(T, METAR, (1, 2))
    assert (s.state, s.cdp, s.channel, s.copies) == ("sent", "CDP1", "MCA001", 2)
    assert _window(T + timedelta(minutes=9), [], both).status(T, METAR, BY_CDP1).state == "waiting"
    assert _window(later, [], both).status(T, METAR, BY_CDP1).state == "not_sent"
    # E17: CDP1's folder was last read before the report's ten minutes were up
    assert _window(later, [], {**both, (1, DAY): T}).status(T, METAR, BY_CDP1).state == "unknown"
    # ...unless CDP2 shows it sent; and CDP2's folder alone does not matter
    assert _window(later, [_sent(2, 2, T)], {(2, DAY): later}).status(T, METAR, BY_CDP1).state == "sent"
    assert _window(later, [], {(1, DAY): later}).status(T, METAR, BY_CDP1).state == "not_sent"
    # outside the window: 40 minutes later is another report's message
    msgs = [_sent(1, 1, T + timedelta(minutes=40))]
    assert _window(later, msgs, both).status(T, METAR, BY_CDP1).state == "not_sent"


def test_a_message_under_another_kinds_heading_is_marked() -> None:
    """D10: a routine METAR under the SPECI heading SPID32 is an observer's mistake; it still counts as sent."""
    p = aftn.parse_text(LOG, DAY)
    assert [aftn.message_kind(m.text) for m in p.messages] == ["METAR", "TAF"]
    assert not any(aftn.wrong_heading(m.heading, m.text) for m in p.messages)
    speci = "SPECI WIDN 280041Z 27015G28KT 3000 TSRA BKN012CB="
    assert aftn.wrong_heading("SPID32 WIDNYMYX 280030", METAR)
    assert aftn.wrong_heading("SAID32 WIDNYMYX 280041", speci)
    assert not aftn.wrong_heading("SPID32 WIDNYMYX 280041", speci)
    assert not aftn.wrong_heading("SAID32 WIDNYMYX 280030", "MET REPORT WIDN 280030Z 09003KT VIS 10KM=")
    assert not aftn.wrong_heading("SPID32 WIDNYMYX 280041", "SPECIAL WIDN 280041Z 27015G28KT VIS 3000M=")
    assert aftn.wrong_heading("ZZZZZZZZ", METAR)  # the commissioning days' test heading
    assert not aftn.wrong_heading("ZZZZZZZZ", "AAXX 24001 96xxx=")  # a test SYNOP isn't judged
    later = T + timedelta(hours=1)
    read = {(1, DAY): later}
    wrong = aftn.Sent(1, 1, "MCA001", T, aftn.match_key(METAR), "SPID32 WIDNYMYX 280030", True)
    s = _window(later, [wrong], read).status(T, METAR, BY_CDP1)
    assert (s.state, s.view()["wrong_heading"]) == ("sent", "SPID32")
    assert _window(later, [_sent(1, 1, T)], read).status(T, METAR, BY_CDP1).view()["wrong_heading"] is None


def test_a_report_only_cdp2_logged_is_not_checked() -> None:
    """D9: AFTN goes out from the default CDP only; CDP2's own reports are not counted."""
    later = T + timedelta(hours=1)
    s = _window(later, [], {(1, DAY): later}).status(T, METAR, (2,))
    assert (s.state, s.cdp) == ("not_checked", "CDP1")
    assert aftn.sender(SYSTEM).code == "CDP1"
    assert aftn.counts(["sent", "not_checked"]) == {
        "sent": 1,
        "waiting": 0,
        "not_sent": 0,
        "unknown": 0,
        "not_checked": 1,
    }


def test_a_report_just_before_midnight_needs_the_next_days_log() -> None:
    late = datetime(2026, 11, 28, 23, 59, 30, tzinfo=UTC)
    nxt = DAY + timedelta(days=1)
    now = late + timedelta(hours=1)
    read = {(c, d): now for c in (1, 2) for d in (DAY, nxt)}
    msgs = [_sent(1, 1, late + timedelta(seconds=30))]
    assert _window(now, msgs, read).status(late, METAR, BY_CDP1).state == "sent"
    assert _window(now, [], read).status(late, METAR, BY_CDP1).state == "not_sent"
    first_day_only = {k: v for k, v in read.items() if k[1] == DAY}
    assert _window(now, [], first_day_only).status(late, METAR, BY_CDP1).state == "unknown"


def test_sending_stopped_and_the_longest_run() -> None:
    now = T + timedelta(hours=3)
    read = {(1, DAY): now, (2, DAY): now}
    times = [T + timedelta(minutes=30 * i) for i in range(6)]
    texts = [f"METAR WIDN {i}=" for i in range(6)]
    logged_by = [BY_CDP1, BY_CDP1, (2,), BY_CDP1, BY_CDP1, (2,)]  # CDP2's own reports in between
    w = _window(now, [aftn.Sent(1, 1, "MCA001", times[0], aftn.match_key(texts[0]))], read)
    decided = [
        (SimpleNamespace(logged_at=t), w.status(t, x, c))
        for t, x, c in zip(times, texts, logged_by, strict=True)
    ]
    states = [s.state for _, s in decided]
    assert states == ["sent", "not_sent", "not_checked", "not_sent", "not_sent", "not_checked"]
    assert aftn.stopped_since(decided, w) == times[1]
    # something filed after the run began (e.g. sent by hand): not "stopped"
    by_hand = _window(now, [*w.messages, _sent(9, 1, times[3] + timedelta(minutes=1), "METAR COR=")], read)
    assert aftn.stopped_since(decided, by_hand) is None
    # one report in a row is not enough
    assert aftn.stopped_since(decided[:3], w) is None
    pairs = [(t, s.state) for (_, s), t in zip(decided, times, strict=True)]
    assert aftn.longest_run(pairs) == {"from": times[1], "to": times[4], "reports": 3}
    assert aftn.longest_run([(times[0], "sent")]) is None
