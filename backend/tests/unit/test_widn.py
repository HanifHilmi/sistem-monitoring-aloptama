"""Parser tests against real CDP files (FR-ING-002, PRD §15.1)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from simola.core.config import Settings
from simola.ingestion import widn
from simola.ingestion.cat3 import Cat3Ingestor
from simola.registry import Cdp, System
from tests.conftest import fixture_text, missing_minutes


def _parse(name: str) -> widn.ParseResult:
    return widn.parse_text(fixture_text(name))


def test_cdp1_2026_11_03_gaps_match_source() -> None:
    res = _parse("cdp1_091OneMinute.20261103.dat")
    minutes = {r.time for r in res.records}
    assert missing_minutes(minutes, "2026-11-03") == [
        "00:30",
        "10:38",
        "10:39",
        "10:40",
        "10:41",
        "10:42",
        "10:50",
        "10:51",
        "10:52",
        "13:11",
    ]


def test_cdp2_2026_11_03_gaps_match_source() -> None:
    res = _parse("cdp2_091OneMinute.20261103.dat")
    minutes = {r.time for r in res.records}
    assert missing_minutes(minutes, "2026-11-03") == [
        "00:30",
        "10:49",
        "10:50",
        "10:51",
        "10:52",
        "10:53",
        "10:54",
    ]


def test_golden_minute_matches_v2_production_values() -> None:
    """2026-10-29 12:00 from CDP2's file equals the row v2 stored for that minute (all fields, 3 sites)."""
    res = _parse("cdp2_091OneMinute.20261029.dat")
    rec = next(r for r in res.records if r.time == datetime(2026, 10, 29, 12, 0, tzinfo=UTC))
    s04, s22, smid = (rec.stations[k].values for k in ("04", "22", "M"))
    assert s04 == {
        "WS": 0.0,
        "WD": 360.0,
        "WGS": 0.0,
        "WGD": 0.0,
        "TEMP": 25.3,
        "DEWP": 25.1,
        "RH": 98.0,
        "QNH": 1013.1,
        "DA": 1700.0,
        "ALS": 5.0,
        "D/N": "N",
        "VIS": 10412.0,
        "RVR": 8149.0,
        "RLS": 1.0,
        "LR1": 168.0,
        "SKY": "BKN170 BKN310 BKN330",
        "RA": 0.0,
        "PW": "",
    }
    assert {
        k: s22[k]
        for k in ("WS", "WD", "TEMP", "DEWP", "RH", "QNH", "DA", "VIS", "RVR", "LR1", "SKY", "RA", "PW")
    } == {
        "WS": 1.0,
        "WD": 92.0,
        "TEMP": 25.3,
        "DEWP": 25.0,
        "RH": 98.0,
        "QNH": 1013.0,
        "DA": 1700.0,
        "VIS": 7832.0,
        "RVR": 5725.0,
        "LR1": 162.0,
        "SKY": "BKN160 BKN310 BKN330",
        "RA": 0.0,
        "PW": "",
    }
    assert smid == {
        "WS": 1.0,
        "WD": 132.0,
        "WGS": 0.0,
        "WGD": 0.0,
        "TEMP": 25.6,
        "DEWP": 25.1,
        "RH": 97.0,
        "QNH": 1013.1,
        "DA": 1700.0,
        "RA": 0.0,
        "SOL": 0.0,
        "LTX": "",
    }


def test_rain_is_in_tenths_and_starts_again_after_the_full_hour() -> None:
    """RA is the rain since the last full hour, in tenths of a mm: 51, 24 and 17 in the file at 06:00 (PRD v2.13)."""
    res = _parse("cdp1_091OneMinute.20260216.dat")
    rain = {
        r.time: tuple(r.stations[s].values["RA"] for s in ("04", "M", "22"))
        for r in res.records
        if r.time.hour in (5, 6)
    }
    at = datetime(2026, 2, 16, 6, 0, tzinfo=UTC)
    assert rain[at] == (5.1, 2.4, 1.7)
    assert rain[at + timedelta(minutes=1)] == (0.1, 0.1, 0.0)


@pytest.mark.parametrize("layout", sorted(widn.LAYOUTS))
def test_every_station_reads_the_same_fields_in_tenths(layout: str) -> None:
    for station, slices in widn.LAYOUTS[layout].items():
        tenths = {fs.code for fs in slices if fs.scale == 0.1}
        assert tenths == {"TEMP", "DEWP", "QNH", "RA"}, station


def test_commissioning_day_starts_with_all_missing_records() -> None:
    res = _parse("cdp1_091OneMinute.20251224.dat")
    first = res.records[0]
    assert first.time == datetime(2025, 12, 24, 3, 40, tzinfo=UTC)
    assert all(st.all_missing for st in first.stations.values())


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  ///", None),
        ("/", None),
        ("   M ", None),
        ("N/A", None),
        ("---", None),
        ("     ", 0.0),
        ("  12", 12.0),
        ("1,5", 1.5),
    ],
)
def test_numeric_tokens(raw: str, expected: float | None) -> None:
    value, warn = widn.parse_value(raw, widn.FieldSlice("X", 0, len(raw), 1.0))
    assert value == expected
    assert warn is False


def test_unparseable_numeric_is_missing_with_warning() -> None:
    assert widn.parse_value(" 1x2 ", widn.FieldSlice("X", 0, 5, 1.0)) == (None, True)


def test_scale_applied() -> None:
    assert widn.parse_value(" 253", widn.FieldSlice("TEMP", 0, 4, 0.1)) == (25.3, False)


@pytest.mark.parametrize(
    ("raw", "expected"), [("BKN170", "BKN170"), ("   ", ""), ("//////", None), ("M", None)]
)
def test_text_tokens(raw: str, expected: str | None) -> None:
    assert widn.parse_value(raw, widn.FieldSlice("SKY", 0, len(raw), None)) == (expected, False)


def test_gust_rule() -> None:
    v: dict[str, widn.Value] = {"WS": 3.0, "WD": 120.0, "WGS": None, "WGD": None}
    widn._apply_gust_rule(v)
    assert v["WGS"] == 0.0 and v["WGD"] == 0.0
    v = {"WS": None, "WD": 120.0, "WGS": 5.0, "WGD": 100.0}
    widn._apply_gust_rule(v)
    assert v["WGS"] is None and v["WGD"] is None


def test_duplicate_minute_later_line_wins() -> None:
    header = "h1\nh2\nh3\nh4\n"
    line = "091 20261101 10 00" + " " * 60 + "{t}" + "\n"
    content = header + line.format(t=" 250") + line.format(t=" 260")
    res = widn.parse_text(content)
    assert res.duplicate_minutes == 1
    assert len(res.records) == 1


# ------------------------------------------------------------------------ a wrong AWOS clock (E25)
def _at(day: str, hhmm: str) -> datetime:
    return datetime.strptime(f"{day} {hhmm}", "%Y-%m-%d %H:%M").replace(tzinfo=UTC)


def _span(first: str, last: str) -> list[str]:
    """Every minute from first to last, as HH:MM."""
    a, b = _at("2026-06-29", first), _at("2026-06-29", last)
    return [f"{a + timedelta(minutes=i):%H:%M}" for i in range(int((b - a).total_seconds()) // 60 + 1)]


def _file(*times: str) -> str:
    """A file with these minutes in this order; each line's temperature is its place in the file, from 1."""
    lines = [
        f"091 20260629 {t[:2]} {t[3:]}".ljust(79) + f"{i * 10:5d}".ljust(300) for i, t in enumerate(times, 1)
    ]
    return "\n".join(["h1", "h2", "h3", "h4", *lines]) + "\n"


def _kept(content: str) -> dict[str, float]:
    """Minute -> the place in the file of the line that was kept."""
    return {
        f"{r.time:%H:%M}": r.stations["04"].values["TEMP"]  # type: ignore[misc]
        for r in widn.parse_text(content).records
    }


def test_29_june_keeps_the_real_readings_when_the_clock_goes_back_an_hour() -> None:
    """The file runs 14:00, then 13:01-13:26 a second time, then 14:27. The second ones are really 14:01-14:26."""
    res = _parse("cdp1_091OneMinute.20260629.dat")
    assert (res.wrong_clock_lines, res.duplicate_minutes, len(res.records)) == (26, 0, 1414)
    assert missing_minutes({r.time for r in res.records}, "2026-06-29") == _span("14:01", "14:26")
    wind = {r.time: (r.stations["04"].values["WS"], r.stations["04"].values["WD"]) for r in res.records}
    assert wind[_at("2026-06-29", "13:01")] == (2.0, 146.0)  # not the later line's (1, 127)
    assert wind[_at("2026-06-29", "14:27")] == (2.0, 132.0)


def test_29_june_as_the_live_reader_sees_it() -> None:
    """The file is read again every minute as it grows: no reading already stored may change."""
    lines = fixture_text("cdp1_091OneMinute.20260629.dat").splitlines()
    back = next(i for i, x in enumerate(lines) if x[13:18] == "14 00") + 1  # the second 13:01
    before = widn.parse_text("\n".join(lines[:back])).records
    assert f"{before[-1].time:%H:%M}" == "14:00"
    for n in range(1, 27):
        res = widn.parse_text("\n".join(lines[: back + n]))
        assert res.records == before and res.wrong_clock_lines == n
    after = widn.parse_text("\n".join(lines[: back + 27])).records
    assert after[:-1] == before and f"{after[-1].time:%H:%M}" == "14:27"


def test_16_february_leaves_out_one_line_and_keeps_the_small_repeats() -> None:
    """After 03:31 one line is dated 03:07, then the clock is set ahead to 03:37. The clock was also set back a
    minute or two twice that day (03:08 -> 03:07 and 04:10 -> 04:09): there the later lines count, as always."""
    res = _parse("cdp1_091OneMinute.20260216.dat")
    assert (res.wrong_clock_lines, res.duplicate_minutes) == (1, 4)
    wind = {f"{r.time:%H:%M}": r.stations["04"].values["WD"] for r in res.records}
    assert wind["03:07"] == 17.0  # the second of three lines: not the first (26), nor the stray one (38)
    assert (wind["03:08"], wind["04:09"], wind["04:10"]) == (28.0, 9.0, 6.0)
    missing = missing_minutes({r.time for r in res.records}, "2026-02-16")
    assert len(missing) == 8 and missing[-5:] == _span("03:32", "03:36")


def test_plain_repeats_keep_the_later_line() -> None:
    assert _kept(_file("10:00", "10:01", "10:01", "10:02")) == {"10:00": 1, "10:01": 3, "10:02": 4}
    # set back one minute, and five (the most that still counts as a small correction)
    assert _kept(_file("10:00", "10:01", "10:00", "10:01", "10:02")) == {"10:00": 3, "10:01": 4, "10:02": 5}
    content = _file(*_span("10:00", "10:05"), *_span("10:00", "10:06"))
    assert _kept(content) == {t: i for i, t in enumerate(_span("10:00", "10:06"), 7)}
    assert widn.parse_text(content).wrong_clock_lines == 0


def test_six_minutes_back_is_a_wrong_clock() -> None:
    content = _file(*_span("10:00", "10:06"), "10:00", "10:01", "10:09")
    assert _kept(content) == {**{t: i for i, t in enumerate(_span("10:00", "10:06"), 1)}, "10:09": 10}
    assert widn.parse_text(content).wrong_clock_lines == 2


def test_a_clock_left_wrong_counts_again_once_past_the_minute_it_left() -> None:
    """Nobody puts the clock right: the readings already there stay, and later minutes are read as dated."""
    kept = _kept(_file(*_span("13:00", "14:00"), *_span("13:01", "14:03")))
    assert [kept[t] for t in _span("13:00", "14:00")] == list(range(1, 62))
    assert (kept["14:01"], kept["14:03"], len(kept)) == (122, 124, 64)


def test_a_wrong_clock_does_not_fill_an_earlier_gap() -> None:
    """13:03 was never written. A line dated 13:03 by the wrong clock is a reading of another time."""
    content = _file("13:01", "13:02", *_span("13:04", "14:00"), *_span("13:01", "13:05"), "14:06")
    assert "13:03" not in _kept(content)
    assert widn.parse_text(content).wrong_clock_lines == 5


def test_a_late_line_for_a_missing_minute_is_read() -> None:
    """FR-ING-006: a minute that was missing and arrives late is taken, however late."""
    kept = _kept(_file("10:00", "10:01", *_span("10:03", "11:00"), "10:02", "11:01"))
    assert kept["10:02"] == 61 and len(kept) == 62


def test_a_clock_that_ran_ahead_and_is_set_right() -> None:
    """14:00, then ten minutes dated an hour ahead, then right again: the later, right lines count."""
    kept = _kept(_file("14:00", *_span("15:01", "15:10"), *_span("14:11", "15:12")))
    assert (kept["14:11"], kept["15:01"], kept["15:10"], kept["15:12"]) == (12, 62, 71, 73)


# WIDB's file of 2025-09-23, minute by minute: right to 09:03, seven hours ahead to 20:08, one stray line, right again
TAMBELAN_AHEAD = [
    *_span("00:00", "08:41"),
    *_span("08:43", "09:03"),
    *_span("16:02", "18:46"),
    *_span("18:49", "20:08"),
]
TAMBELAN_RIGHT = [*_span("13:09", "13:14"), *_span("13:18", "23:59")]


def test_23_september_at_tambelan_leaves_out_only_the_stray_line() -> None:
    """Between the clock running ahead and being right again, one line is dated 01:08. It alone is left out: the right
    lines count from 13:09, and take back 16:02-20:08 from the lines written seven hours ahead."""
    content = _file(*TAMBELAN_AHEAD, "01:08", *TAMBELAN_RIGHT)
    res = widn.parse_text(content)
    assert (res.wrong_clock_lines, res.duplicate_minutes, len(res.records)) == (1, 245, 1191)
    kept, stray = _kept(content), len(TAMBELAN_AHEAD) + 1
    assert kept["01:08"] == 69
    assert {t: kept[t] for t in TAMBELAN_RIGHT} == {t: i for i, t in enumerate(TAMBELAN_RIGHT, stray + 1)}
    missing = missing_minutes({r.time for r in res.records}, "2026-06-29")
    assert missing == ["08:42", *_span("09:04", "13:08"), *_span("13:15", "13:17")]


def test_23_september_as_the_live_reader_sees_it() -> None:
    """The stray line changes nothing, and the first right line is read in the cycle it arrives."""
    before = _kept(_file(*TAMBELAN_AHEAD))
    assert _kept(_file(*TAMBELAN_AHEAD, "01:08")) == before
    assert _kept(_file(*TAMBELAN_AHEAD, "01:08", "13:09")) == {**before, "13:09": len(TAMBELAN_AHEAD) + 2}


def test_a_line_missing_among_the_wrong_ones_does_not_end_the_wrong_clock() -> None:
    """13:10 was never read. The wrong clock reaches it after a gap of its own: up to 5 minutes, it is still wrong."""
    good = [*_span("13:00", "13:09"), *_span("13:11", "14:00")]
    for last in ("13:08", "13:05"):  # 13:09 missing, then 13:06-13:09 missing
        wrong = [*_span("13:01", last), *_span("13:10", "13:26")]
        content = _file(*good, *wrong, "14:27")
        assert _kept(content) == {
            **{t: i for i, t in enumerate(good, 1)},
            "14:27": len(good) + len(wrong) + 1,
        }
        assert widn.parse_text(content).wrong_clock_lines == len(wrong)


def test_a_long_jump_ahead_onto_a_minute_already_read_is_still_the_wrong_clock() -> None:
    good, wrong = _span("13:00", "14:00"), [*_span("13:01", "13:05"), *_span("13:20", "13:26")]
    content = _file(*good, *wrong, "14:27")
    assert _kept(content) == {**{t: i for i, t in enumerate(good, 1)}, "14:27": 74}
    assert widn.parse_text(content).wrong_clock_lines == 12


def test_a_half_written_last_line_does_not_replace_an_earlier_minute() -> None:
    """Cut after "13 5", the 13:57 line reads as 13:05. The next cycle reads it whole."""
    whole = _file(*_span("13:00", "13:57"))
    cut = whole[: whole.rindex("091 20260629 13 57") + len("091 20260629 13 5")]
    assert _kept(cut) == {t: i for i, t in enumerate(_span("13:00", "13:56"), 1)}


async def test_the_reader_reports_lines_left_out_once(tmp_path: Path) -> None:
    """The live cycle reads the whole file every minute, so Health counts each line left out only once."""
    folder = tmp_path / "oneminute"
    folder.mkdir()
    cdp = Cdp(1, "CDP1", 1)
    start = datetime(2025, 12, 24, tzinfo=UTC)
    system = System(1, "WIDN-CAT3", "AWOS_CAT3", "sla_ola", "WIDN", "WIDN", "WIDN", start, (cdp,), ())
    ing = Cat3Ingestor(None, system, Settings(cdp_paths={"CDP1": str(tmp_path)}))  # type: ignore[arg-type]
    good = _span("13:00", "14:00")

    async def told(*times: str) -> int:
        (folder / "091OneMinute.20260629.dat").write_text(_file(*times))
        parsed = await ing.parse_day(cdp, date(2026, 6, 29), not_after=None)
        assert parsed is not None and parsed.warnings == 0
        return ing._new_wrong_clock(parsed)

    assert await told(*good) == 0
    assert await told(*good, "13:01") == 1
    assert await told(*good, "13:01", "13:02", "13:03") == 2
    assert await told(*good, "13:01", "13:02", "13:03", "14:04") == 0


def test_present_weather_and_lightning_are_read_in_full() -> None:
    """Present weather is 10 characters wide and the lightning text runs to the end of the line.

    v2's slices cut them to 6 and 32 characters ("VCTS DZ" -> "VCTS D"); checked against CDP files 2026-11-05.
    """
    lines = fixture_text("cdp1_091OneMinute.20261103.dat").splitlines()
    head, line = lines[: widn.HEADER_LINES], lines[widn.HEADER_LINES + 600].ljust(332)
    line = (
        line[:306]
        + "VCTS DZ".ljust(10)
        + "-TSRA".ljust(10)
        + line[326:332]
        + "TS in Vicinity - LTG DSNT S AND NW"
    )
    rec = widn.parse_text("\n".join([*head, line])).records[0]
    assert rec.stations["04"].values["PW"] == "VCTS DZ"
    assert rec.stations["22"].values["PW"] == "-TSRA"
    assert rec.stations["M"].values["LTX"] == "TS in Vicinity - LTG DSNT S AND NW"
