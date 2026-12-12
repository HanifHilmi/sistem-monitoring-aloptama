"""AWS Digi's daily values from its minutes (FR-DSH-014, D:DIGI-D8, D:DIGI-D11, D:DIGI-P9), on the server's real
files. Day D is the rows from D 00:01 to D+1 00:00: the server's daily values close in the next day's 00:00 row.

The expected figures were worked out separately from the raw files (not with this code): the server's own values in
the close row on 10 December 2026; 52.2 mm of rain before the restart of 4 December; on 1 November the
thermohygrometer's fault, 01:07–02:07 UTC (61 minutes, samples down to −39.9 °C, humidity 0 %).
"""

from __future__ import annotations

import gzip
from datetime import UTC, date, datetime, timedelta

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


def span(day: str, a: str, b: str) -> tuple[datetime, datetime]:
    d = datetime.fromisoformat(f"{day}T00:00:00+00:00")
    h1, m1 = map(int, a.split(":"))
    h2, m2 = map(int, b.split(":"))
    return d + timedelta(hours=h1, minutes=m1), d + timedelta(hours=h2, minutes=m2)


def test_a_day_without_a_stop_equals_the_server_s_close_row() -> None:
    """Acceptance 1: 10 December 2026, every value as the server's own in the 00:00 row of 11 December."""
    got = daily.day_values(date(2026, 12, 10), rows_of(date(2026, 12, 10)), {})
    assert got["closed"] and got["stops"] == [] and got["left_out"] == 0
    assert got["values"] == got["server"]
    assert got["values"] == {
        "rain": 0.8,
        "evaporation": 0.8,
        "sunshine": 7.9,
        "radiation": 1112.06,
        "tmax": 31.4,
        "tmin": 24.5,
    }


def test_the_close_row_holds_the_day_s_last_minute() -> None:
    """Without the next day's 00:00 row, the day's last minute is missing from its values (radiation here)."""
    rows = rows_of(date(2026, 12, 10))
    early = daily.day_values(date(2026, 12, 10), rows[:-1], {})
    assert not early["closed"] and early["values"]["radiation"] == 1111.61


def test_a_restart_doesn_t_lose_the_rain_before_it() -> None:
    """Acceptance 2 (E23): on 4 December 2026 the server stopped at 20:15 and its daily values started again at zero."""
    got = daily.day_values(date(2026, 12, 4), rows_of(date(2026, 12, 4)), {})
    assert got["values"]["rain"] == 52.2 and got["server"]["rain"] == 0.0
    assert got["stops"] == [{"from": "20:16", "to": "20:35", "minutes": 19}]
    assert got["values"]["tmax"] == 30.5 and got["server"]["tmax"] == 25.6


def test_minutes_confirmed_as_bad_are_left_out_of_the_temperatures() -> None:
    """Acceptance 3 [D:DIGI-D11]: 1 November 2026 with the fault's minutes confirmed as bad."""
    rows = rows_of(date(2026, 11, 1))
    plain = daily.day_values(date(2026, 11, 1), rows, {})
    assert plain["values"]["tmin"] == -39.9 and plain["left_out"] == 0
    bad = {"ATRH": [span("2026-11-01", "01:07", "02:08")]}
    got = daily.day_values(date(2026, 11, 1), rows, bad)
    assert got["values"]["tmin"] == 24.1 and got["values"]["tmax"] == 31.7
    assert got["left_out"] == 61
    # the totals come from other sensors: unchanged
    assert {k: got["values"][k] for k in daily.TOTALS} == {k: plain["values"][k] for k in daily.TOTALS}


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
    assert got["values"]["tmax"] == 26.0 and got["left_out"] == 1
    # the first minutes of the day use the 1-minute mean: a bad 00:05 takes only itself there
    rows[4]["temperature_avg_60"] = -30.0
    early = {"ATRH": [(t0 + timedelta(minutes=5), t0 + timedelta(minutes=6))]}
    assert daily.day_values(day, rows, {})["values"]["tmin"] == -30.0
    assert daily.day_values(day, rows, early)["values"]["tmin"] == 24.0


def test_a_running_total_with_a_bad_minute_is_not_available() -> None:
    """[D:DIGI-P9]: a running total can't lose a minute, so the day's value is not available, with the count."""
    rows = rows_of(date(2026, 12, 10))
    got = daily.day_values(date(2026, 12, 10), rows, {"RAIN": [span("2026-12-10", "06:00", "06:30")]})
    assert got["values"]["rain"] is None and got["not_available"] == {"rain": {"minutes": 30}}
    assert got["values"]["radiation"] == 1112.06 and got["left_out"] == 0
    sol = daily.day_values(date(2026, 12, 10), rows, {"SOLR": [span("2026-12-10", "06:00", "06:01")]})
    assert sol["values"]["sunshine"] is None and sol["values"]["radiation"] is None
    assert sol["not_available"] == {"sunshine": {"minutes": 1}, "radiation": {"minutes": 1}}


def test_a_day_without_rows() -> None:
    got = daily.day_values(date(2024, 8, 1), [], {})
    assert got["values"] == dict.fromkeys(daily.KEYS) and not got["closed"] and got["stops"] == []
