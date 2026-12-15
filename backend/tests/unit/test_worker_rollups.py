"""The worker finalises yesterday for every system (FR-ING-006): once just after midnight, again after the re-scan
window. Until 2026-12-15 the mark was kept per day, so only the first system's yesterday was finalised and WIDB's and
AWS Digi's finished days were never stored."""

from datetime import UTC, date, datetime

from simola.worker.main import finalisations_due

WIDN, WIDB, DIGI = 1, 2, 3
TODAY = date(2026, 12, 15)


def at(hour: int, minute: int) -> datetime:
    return datetime(2026, 12, 15, hour, minute, tzinfo=UTC)


def test_nothing_before_ten_past_midnight() -> None:
    assert finalisations_due([WIDN, WIDB, DIGI], at(0, 9), 2, set()) == []


def test_every_system_is_finalised_after_midnight() -> None:
    due = finalisations_due([WIDN, WIDB, DIGI], at(0, 10), 2, set())
    assert due == [(WIDN, TODAY, 0), (WIDB, TODAY, 0), (DIGI, TODAY, 0)]


def test_one_system_done_does_not_stop_the_others() -> None:
    # the worker asks system by system and keeps what it marked: WIDN first, then WIDB and AWS Digi
    done: set[tuple[int, date, int]] = set()
    for s in (WIDN, WIDB, DIGI):
        due = finalisations_due([s], at(0, 11), 2, done)
        assert due == [(s, TODAY, 0)]
        done.update(due)
    assert finalisations_due([WIDN, WIDB, DIGI], at(0, 12), 2, done) == []


def test_again_after_the_rescan_window_and_after_a_restart() -> None:
    done = {(s, TODAY, 0) for s in (WIDN, WIDB, DIGI)}
    assert finalisations_due([WIDN, WIDB, DIGI], at(2, 10), 2, done) == [
        (WIDN, TODAY, 2),
        (WIDB, TODAY, 2),
        (DIGI, TODAY, 2),
    ]
    # a worker started at 05:01 knows nothing yet: both marks of every system are due
    assert len(finalisations_due([WIDN, WIDB, DIGI], at(5, 1), 2, set())) == 6


def test_a_rescan_window_of_zero_marks_once() -> None:
    assert finalisations_due([WIDB], at(0, 10), 0, set()) == [(WIDB, TODAY, 0)]
