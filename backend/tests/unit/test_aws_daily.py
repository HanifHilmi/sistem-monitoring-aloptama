"""AWS Digi's daily values from its minutes (FR-DSH-014, D:DIGI-D8, D:DIGI-D11, D:DIGI-D12, D:DIGI-P9), on the
server's real files. Day D is the rows from D 00:01 to D+1 00:00.

The expected figures were worked out separately from the raw files (not with this code), as in
docs/design/aws-digi-daily-totals.md:
- 20 September 2024: the server restarted at 14:21 without a gap, and lost the day's sunshine and radiation;
- 2 March 2025: three gaps, after which the server's totals came back (the old rule counted 21.2 hours of sunshine);
- 10 July 2025: an ordinary dry day with the pan in use, 4.4 mm of evaporation (the server's close row says 0.0);
- 1 November 2026: the thermohygrometer's fault, 01:07–02:07 UTC (61 minutes, down to −39.9 °C, humidity 0 %);
- 4 December 2026: 52.6 mm of rain before the restart of 20:35, and the pan full;
- 10 December 2026: an ordinary day, with the pan nearly empty.
"""

from __future__ import annotations

import gzip
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise

from simola.ingestion.digi import COLUMNS, parse
from simola.kpi import daily
from tests.conftest import FIXTURES


def rows_of(day: date) -> list[dict[str, object]]:
    """The day's rows as the database gives them: D 00:01 .. D+1 00:00."""
    nxt = day + timedelta(days=1)
    this = parse(gzip.decompress((FIXTURES / f"aws-{day}.csv.gz").read_bytes()), day, complete=True)
    head = parse(gzip.decompress((FIXTURES / f"aws-{nxt}.head.csv.gz").read_bytes()), nxt, complete=True)
    start = datetime(day.year, day.month, day.day, tzinfo=UTC)
    merged = {m: v for m, v in this.rows.items() if m > start}
    merged.update({m: v for m, v in head.rows.items() if m == start + timedelta(days=1)})
    return [{"time": m, **dict(zip(COLUMNS, merged[m], strict=True))} for m in sorted(merged)]


def first_of(day: date) -> dict[str, object]:
    """The row of the day's own 00:00, where the pan's level starts."""
    this = parse(gzip.decompress((FIXTURES / f"aws-{day}.csv.gz").read_bytes()), day, complete=True)
    m = datetime(day.year, day.month, day.day, tzinfo=UTC)
    return {"time": m, **dict(zip(COLUMNS, this.rows[m], strict=True))}


def values_of(day: date) -> dict[str, object]:
    return daily.day_values(day, rows_of(day), {}, first=first_of(day))


T0 = datetime(2026, 1, 1, tzinfo=UTC)


def made(totals: Sequence[float | None], **field: Sequence[float | None]) -> list[dict[str, object]]:
    """Rows from 00:01 on, one a minute; None in ``totals`` and no other value leaves the row out."""
    rows = []
    for i, total in enumerate(totals):
        if total is None:
            continue
        r: dict[str, object] = {"time": T0 + timedelta(minutes=i + 1), **dict.fromkeys(daily.COLUMNS)}
        r[daily.RAIN_TOTAL] = total
        r.update({k: v[i] for k, v in field.items()})
        rows.append(r)
    return rows


def span(day: str, a: str, b: str) -> tuple[datetime, datetime]:
    d = datetime.fromisoformat(f"{day}T00:00:00+00:00")
    h1, m1 = map(int, a.split(":"))
    h2, m2 = map(int, b.split(":"))
    return d + timedelta(hours=h1, minutes=m1), d + timedelta(hours=h2, minutes=m2)


def test_an_ordinary_day_agrees_with_the_server_s_close_row() -> None:
    """Acceptance 1: 10 December 2026 against the server's own in the 00:00 row of 11 December."""
    got = values_of(date(2026, 12, 10))
    assert got["closed"] and got["stops"] == [] and got["restarts"] == [] and got["left_out"] == {}
    assert got["server"] == {
        "rain": 0.8,
        "evaporation": 0.8,
        "sunshine": 7.9,
        "radiation": 1112.06,
        "tmax": 31.4,
        "tmin": 24.5,
    }
    assert got["values"] == {**got["server"], "radiation": 1109.63, "evaporation": None}
    assert got["not_available"] == {"evaporation": {"reason": "pan_low"}}


def test_the_close_row_holds_the_day_s_last_minute() -> None:
    """Without the next day's 00:00 row, the day's last minute is missing from its values (radiation here)."""
    rows = rows_of(date(2026, 12, 10))
    early = daily.day_values(date(2026, 12, 10), rows[:-1], {})
    whole = daily.day_values(date(2026, 12, 10), rows, {})
    assert whole["closed"] and not early["closed"]
    assert early["values"]["radiation"] < whole["values"]["radiation"]


def test_a_restart_doesn_t_lose_the_rain_before_it() -> None:
    """Acceptance 2 (E23): on 4 December 2026 the server stopped at 20:15 and its daily values started again at zero.
    At 06:16 its total had stepped back from 52.6 to 52.2 mm: rain that fell stays."""
    got = values_of(date(2026, 12, 4))
    assert got["values"]["rain"] == 52.6 and got["server"]["rain"] == 0.0
    assert got["stops"] == [{"from": "20:16", "to": "20:35", "minutes": 19}] and got["restarts"] == ["20:35"]
    assert got["values"]["tmax"] == 30.5 and got["server"]["tmax"] == 25.6
    assert got["not_available"]["evaporation"] == {"reason": "pan_full"}


def test_a_restart_without_a_gap_loses_nothing() -> None:
    """Acceptance 4 [D:DIGI-D12]: 20 September 2024, every minute there, the server's totals near zero at the close."""
    got = values_of(date(2024, 9, 20))
    assert got["stops"] == [] and got["restarts"] == ["14:21"]
    assert (got["server"]["sunshine"], got["server"]["radiation"], got["server"]["tmax"]) == (0.0, 8.28, 27.7)
    assert got["values"] == {
        "rain": 8.6,
        "evaporation": 6.35,
        "sunshine": 9.83,
        "radiation": 1943.77,
        "tmax": 32.9,
        "tmin": 24.3,
    }


def test_totals_that_come_back_after_a_gap_aren_t_counted_twice() -> None:
    """Acceptance 5 [D:DIGI-D12]: 2 March 2025, three gaps."""
    got = values_of(date(2025, 3, 2))
    assert [x["from"] for x in got["stops"]] == ["04:43", "04:50", "06:39"]
    assert (got["values"]["sunshine"], got["values"]["radiation"]) == (9.13, 1766.93)
    assert (got["values"]["rain"], got["values"]["evaporation"]) == (0.0, 4.92)


def test_the_evaporation_is_the_fall_of_the_pan_s_level() -> None:
    """Acceptance 6 [D:DIGI-D12]: 10 July 2025, 28.5 mm at 00:00 a day earlier isn't this day's start: 26.3 is."""
    got = values_of(date(2025, 7, 10))
    assert got["server"]["evaporation"] == 0.0  # the server has moved to the new day's level in its 00:00 row
    assert got["values"]["evaporation"] == 4.4 and got["not_available"] == {}


def rain(totals: Sequence[float | None]) -> float:
    return round(daily.rain_so_far(made(totals), T0)[-1], 2)


def test_rain_rises_falls_and_jumps() -> None:
    assert rain([0.0, 0.2, 0.2, 1.4]) == 1.4
    assert rain([1.0, 3.0, 0.0, 0.0, 0.4]) == 3.4  # a restart
    assert rain([1.0, 3.0, 0.2, 0.4]) == 3.4  # a restart in the rain: 0.2 fell since
    assert rain([3.0, 5.8, 5.4, 5.6]) == 6.0  # a step back takes nothing away
    assert rain([0.0, 0.0, 237.2, 237.2]) == 0.0  # no rain gauge fills that fast
    assert rain([237.2, 237.2, 0.0, 1.0]) == 1.0  # yesterday's total still there at 00:01
    assert rain([4.0, 8.0, 0.0, 0.2, 8.4, 8.6]) == 8.6  # the total came back, 0.2 in it


def test_rain_over_a_gap() -> None:
    gap: list[float | None] = [None] * 10
    assert rain([4.0, *gap, 24.0]) == 24.0  # the total went on: 20 mm in 11 minutes is possible
    assert rain([4.0, *gap, 1.0, 1.4]) == 5.4  # a restart during the gap
    # started again, then came back with what fell in the gap
    assert rain([4.0, 8.0, *gap, 0.0, 0.0, 30.0]) == 30.0


def level(*steps: tuple[int, float]) -> list[float]:
    """Levels held from each minute on: (minute of the day, level)."""
    out: list[float] = []
    for i in range(1, 1441):
        out.append(next(v for m, v in reversed(steps) if i >= m))
    return out


def pan(
    levels: Sequence[float | None],
    rain_mm: Sequence[float] | None = None,
    start: float | None = 50.0,
    **kw: bool,
) -> tuple[float | None, object]:
    rows = made(rain_mm or [0.0] * len(levels), **{daily.PAN_LEVEL: levels})
    first = {"time": T0, **dict.fromkeys(daily.COLUMNS), daily.PAN_LEVEL: start}
    got = daily.day_values(T0.date(), rows, {}, first=first, **kw)
    return got["values"]["evaporation"], got["not_available"].get("evaporation")


def test_the_pan_filled_drained_or_rained_into() -> None:
    assert pan(level((1, 49.0), (600, 47.0), (1200, 46.0))) == (4.0, None)
    assert pan(level((1, 49.0), (600, 47.0), (1200, 80.0), (1300, 79.0))) == (4.0, None)  # filled at 20:00
    assert pan(level((1, 49.0), (600, 47.0), (1200, 20.0), (1300, 19.0))) == (4.0, None)  # drained
    wet = [0.0] * 599 + [10.0] * 841
    assert pan(level((1, 49.0), (600, 59.0), (1200, 57.0)), wet) == (
        3.0,
        None,
    )  # 10 mm of rain is in the level
    assert pan(level((1, 50.5))) == (0.0, None)  # never below zero


def test_the_evaporation_is_not_available_without_a_usable_pan() -> None:
    assert pan(level((1, 49.0), (700, 9.9))) == (None, {"reason": "pan_low"})
    assert pan(level((1, 49.0), (700, 105.0))) == (None, {"reason": "pan_full"})
    assert pan(level((1, 49.0)), start=None) == (None, {"reason": "no_reading"})
    assert pan(level((1, 49.0))[:-1]) == (None, {"reason": "no_reading"})  # no level at the next 00:00
    assert pan(level((1, 49.0))[:700], over=False) == (1.0, None)  # today, so far


def test_yesterday_s_level_isn_t_needed_for_the_other_values() -> None:
    got = daily.day_values(date(2025, 7, 10), rows_of(date(2025, 7, 10)), {})
    assert got["values"]["sunshine"] == 9.77 and got["values"]["evaporation"] is None
    assert got["not_available"] == {"evaporation": {"reason": "no_reading"}}


def test_minutes_confirmed_as_bad_are_left_out_of_the_temperatures() -> None:
    """Acceptance 3 [D:DIGI-D11]: 1 November 2026 with the fault's minutes confirmed as bad."""
    rows = rows_of(date(2026, 11, 1))
    plain = daily.day_values(date(2026, 11, 1), rows, {})
    assert plain["values"]["tmin"] == -39.9 and plain["left_out"] == {}
    bad = {"ATRH": [span("2026-11-01", "01:07", "02:08")]}
    got = daily.day_values(date(2026, 11, 1), rows, bad)
    assert got["values"]["tmin"] == 24.1 and got["values"]["tmax"] == 31.7
    assert got["left_out"] == {"temperature": 61}
    # the totals come from other sensors: unchanged
    totals = ("rain", "evaporation", "sunshine", "radiation")
    assert {k: got["values"][k] for k in totals} == {k: plain["values"][k] for k in totals}


def test_a_bad_minute_takes_every_10_minute_extreme_whose_window_holds_it() -> None:
    day = date(2026, 12, 10)
    t0 = datetime(2026, 12, 10, tzinfo=UTC)
    rows = []
    for i in range(1, 1441):
        r: dict[str, object] = {"time": t0 + timedelta(minutes=i), **dict.fromkeys(daily.COLUMNS)}
        r.update(temperature_avg_60=25.0, temperature_max_600=26.0, temperature_min_600=24.0)
        rows.append(r)
    # one hot minute at 12:00, seen by the extremes of 12:00 .. 12:09
    for r in rows:
        if t0 + timedelta(hours=12) <= r["time"] < t0 + timedelta(hours=12, minutes=10):  # type: ignore[operator]
            r["temperature_max_600"] = 40.0
    assert daily.day_values(day, rows, {})["values"]["tmax"] == 40.0
    one = {"ATRH": [(t0 + timedelta(hours=12), t0 + timedelta(hours=12, minutes=1))]}
    got = daily.day_values(day, rows, one)
    assert got["values"]["tmax"] == 26.0 and got["left_out"] == {"temperature": 1}
    # the first minutes of the day use the 1-minute mean: a bad 00:05 takes only itself there
    rows[4]["temperature_avg_60"] = -30.0
    early = {"ATRH": [(t0 + timedelta(minutes=5), t0 + timedelta(minutes=6))]}
    assert daily.day_values(day, rows, {})["values"]["tmin"] == -30.0
    assert daily.day_values(day, rows, early)["values"]["tmin"] == 24.0


def test_a_running_total_with_a_bad_minute_is_not_available() -> None:
    """[D:DIGI-P9]: the rain's running total and the pan's level can't lose a minute, so the day's value is not
    available, with the count. The evaporation needs the rain."""
    day = date(2025, 7, 10)
    rows, first = rows_of(day), first_of(day)
    got = daily.day_values(day, rows, {"RAIN": [span("2025-07-10", "06:00", "06:30")]}, first=first)
    why = {"reason": "bad_minutes", "minutes": 30}
    assert got["values"]["rain"] is None and got["values"]["evaporation"] is None
    assert got["not_available"] == {"rain": why, "evaporation": why}
    assert got["values"]["radiation"] == 1849.48 and got["left_out"] == {}
    pan_bad = daily.day_values(day, rows, {"EVLEVEL": [span("2025-07-10", "00:00", "00:02")]}, first=first)
    assert pan_bad["values"]["rain"] == 0.0
    assert pan_bad["not_available"] == {"evaporation": {"reason": "bad_minutes", "minutes": 2}}


def test_bad_solar_minutes_are_left_out_of_sunshine_and_radiation() -> None:
    """Acceptance 7 [D:DIGI-D14]: they come from the 1-minute means, so only the bad minutes go."""
    day = date(2025, 7, 10)
    rows = rows_of(day)
    half_hour = [r for r in rows if "05:00" <= r["time"].strftime("%H:%M") < "05:30"]  # type: ignore[attr-defined]
    lost = sum(r["solar_radiation_avg_60"] for r in half_hour) * 60 / 10_000  # type: ignore[misc]
    sunny = sum(1 for r in half_hour if r["solar_radiation_avg_60"] >= 120)  # type: ignore[operator]
    got = daily.day_values(day, rows, {"SOLR": [span("2025-07-10", "05:00", "05:30")]})
    assert got["left_out"] == {"solar": 30} and "sunshine" not in got["not_available"]
    assert abs(got["values"]["radiation"] - (1849.48 - lost)) < 0.02 and lost > 50
    assert abs(got["values"]["sunshine"] - (9.77 - sunny / 60)) < 0.02 and sunny == 30


def test_a_day_without_rows() -> None:
    got = daily.day_values(date(2024, 8, 1), [], {})
    assert got["values"] == dict.fromkeys(daily.KEYS) and not got["closed"]
    assert got["stops"] == [] and got["restarts"] == [] and got["not_available"] == {}


def test_days_as_runs() -> None:
    d = [date(2026, 12, n) for n in (4, 1, 2, 2, 31)]
    assert daily.runs(d) == [
        (date(2026, 12, 1), date(2026, 12, 2)),
        (date(2026, 12, 4), date(2026, 12, 4)),
        (date(2026, 12, 31), date(2026, 12, 31)),
    ]
    assert daily.runs([]) == []


def test_long_stretches_are_worked_out_in_pieces() -> None:
    # The whole history at once took the worker past its memory (production, 2026-12-15).
    first = date(2024, 8, 8)
    days = [first + timedelta(days=n) for n in range(859)]
    got = daily.runs(days)
    assert len(got) == 28 and got[0] == (first, date(2024, 9, 7)) and got[-1][1] == days[-1]
    assert all((b - a).days + 1 <= daily.AT_ONCE for a, b in got)
    assert all(b + timedelta(days=1) == c for (_, b), (c, _) in pairwise(got))  # every day once, none twice
    assert daily.runs(days[:31]) == [(days[0], days[30])]
    assert daily.runs(days[:32]) == [(days[0], days[30]), (days[31], days[31])]
    assert daily.runs(days[:5], longest=2) == [(days[0], days[1]), (days[2], days[3]), (days[4], days[4])]
