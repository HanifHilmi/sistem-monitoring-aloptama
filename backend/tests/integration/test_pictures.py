"""Pictures of the systems' own web pages against a real database (PRD v2.29, FR-PIC): one newest picture per system, one
saved a day, what the page is told, and who may see it. The pages and the drawing are stood in for."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from simola.core.config import Settings
from simola.pictures import taker, view
from simola.pictures.pages import Page, Seen
from simola.registry import System, load_systems
from tests.integration.browser import Browser, _add_user

pytestmark = pytest.mark.integration

FIVE = timedelta(minutes=5)
MONTH = (date(2027, 1, 1), date(2027, 1, 31))


def at(day: int, hour: int, minute: int = 0, second: int = 5) -> datetime:
    return datetime(2027, 1, day, hour, minute, second, tzinfo=UTC)


def jpeg(name: str) -> bytes:
    return b"\xff\xd8\xff" + name.encode()


class Station:
    """The pages of a system as the test sets them: each CDP's own time, or None for no answer."""

    def __init__(self) -> None:
        self.now = at(5, 0, 0)
        self.shows: dict[str, datetime | None] = {}
        self.broken = False
        self.asked: list[str] = []

    async def draw(self, drawer: Path, page: Page, source: taker.Source) -> tuple[bytes, Seen]:
        cdp = {"http://one.test": "CDP1", "http://two.test": "CDP2"}[source.base]
        self.asked.append(cdp)
        if self.broken:
            raise taker.DrawError("closed")
        shown = self.shows.get(cdp)
        if shown is None:
            raise taker.PageError("TimeoutError")
        body = f'<date value="{shown:%d/%m/%Y}"/><time value="{shown:%H:%M:%S}"/>'
        return jpeg(f"{cdp} {self.now:%d %H:%M}"), Seen({"/awiAwosNet.php": body.encode()})


@pytest_asyncio.fixture
async def widn(engine: AsyncEngine) -> AsyncIterator[System]:
    async with engine.connect() as conn:
        system = next(s for s in await load_systems(conn) if s.code == "WIDN-CAT3")
    yield system
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM picture_latest"))
        await conn.execute(text("DELETE FROM picture_daily"))


@pytest.fixture
def station(monkeypatch: pytest.MonkeyPatch) -> Station:
    station = Station()
    monkeypatch.setattr(taker, "draw", station.draw)
    return station


def _taker(engine: AsyncEngine, system: System, station: Station) -> taker.PictureTaker:
    settings = Settings(
        database_url="postgresql+asyncpg://unused",
        cdp_addresses={"CDP1": "one.test", "CDP2": "two.test"},
        pictures_socket=Path("/nowhere"),
    )
    return taker.PictureTaker(engine, settings, lambda: [system], clock=lambda: station.now)


async def _view(engine: AsyncEngine, system: System, now: datetime) -> dict[str, Any]:
    async with engine.connect() as conn:
        return await view.view(conn, system, *MONTH, now, FIVE)


async def _images(engine: AsyncEngine, system: System, day: date) -> tuple[bytes | None, bytes | None]:
    async with engine.connect() as conn:
        return await view.latest_image(conn, system), await view.day_image(conn, system, day)


async def test_one_newest_picture_and_one_saved_a_day(
    engine: AsyncEngine, widn: System, station: Station
) -> None:
    pictures = _taker(engine, widn, station)
    # midnight: the page still shows 23:59, so the picture is the newest one but not the day's
    station.now = at(5, 0, 0)
    station.shows = {"CDP1": at(5, 0, 0) - timedelta(minutes=1)}
    await pictures.cycle()
    v = await _view(engine, widn, at(5, 0, 0, 30))
    assert v["days"] == [] and v["latest"]["state"] == "ok"
    station.now = at(5, 0, 0, 40)
    await pictures.cycle()  # not again within the minute
    assert station.asked == ["CDP1"]
    # a minute later the page shows the new day
    station.now, station.shows = at(5, 0, 1, 10), {"CDP1": at(5, 0, 0, 0)}
    await pictures.cycle()
    v = await _view(engine, widn, at(5, 0, 2))
    assert v["days"] == [{"day": date(2027, 1, 5), "taken_at": at(5, 0, 1, 10), "cdp": "CDP1"}]
    station.now = at(5, 0, 3)
    await pictures.cycle()  # the day has its picture: every five minutes from here
    assert len(station.asked) == 2
    station.now, station.shows = at(5, 0, 5), {"CDP1": at(5, 0, 4, 0)}
    await pictures.cycle()
    newest, saved = await _images(engine, widn, date(2027, 1, 5))
    assert (newest, saved) == (jpeg("CDP1 05 00:05"), jpeg("CDP1 05 00:01"))
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM picture_latest")) == 1
    # a restarted worker goes on where the last one was
    again = _taker(engine, widn, station)
    station.now = at(5, 0, 7)
    await again.cycle()
    assert len(station.asked) == 3


async def test_no_answer_keeps_the_last_picture_and_saves_none(
    engine: AsyncEngine, widn: System, station: Station
) -> None:
    pictures = _taker(engine, widn, station)
    station.now, station.shows = at(6, 23, 55), {}
    await pictures.cycle()
    v = await _view(engine, widn, station.now)
    assert (v["latest"]["state"], v["latest"]["taken_at"], v["latest"]["cdp"]) == ("no_answer", None, None)
    assert station.asked == ["CDP1", "CDP2"]
    # CDP1 stays silent: CDP2's page is taken, and said so
    station.now, station.shows = at(7, 0, 0), {"CDP2": at(7, 0, 0, 0)}
    await pictures.cycle()
    v = await _view(engine, widn, station.now)
    assert (v["latest"]["state"], v["latest"]["cdp"], v["days"][0]["cdp"]) == ("ok", "CDP2", "CDP2")
    # neither answers: the last picture stays, with its own time
    station.now, station.shows = at(7, 0, 5), {}
    await pictures.cycle()
    v = await _view(engine, widn, station.now)
    assert (v["latest"]["state"], v["latest"]["taken_at"]) == ("no_answer", at(7, 0, 0))
    assert v["latest"]["tried_at"] == at(7, 0, 5)
    # the next day nobody answers until after one o'clock: the day has no picture
    station.now = at(8, 0, 0)
    for minute in range(0, 60, 7):
        station.now = at(8, 0, minute)
        await pictures.cycle()
    station.now, station.shows = at(8, 1, 0), {"CDP1": at(8, 1, 0, 0)}
    await pictures.cycle()
    v = await _view(engine, widn, station.now)
    assert v["latest"]["state"] == "ok" and [d["day"] for d in v["days"]] == [date(2027, 1, 7)]


async def test_a_page_whose_clock_stands_still_is_marked_and_not_saved(
    engine: AsyncEngine, widn: System, station: Station
) -> None:
    pictures = _taker(engine, widn, station)
    station.now, station.shows = at(9, 0, 10), {"CDP1": at(9, 0, 0, 0)}
    await pictures.cycle()
    v = await _view(engine, widn, station.now)
    assert (v["latest"]["state"], v["latest"]["shown_at"], v["days"]) == ("old", at(9, 0, 0, 0), [])
    station.now, station.shows["CDP2"] = at(9, 0, 12), at(9, 0, 11, 0)  # the other CDP is up to date
    await pictures.cycle()
    v = await _view(engine, widn, station.now)
    assert (v["latest"]["state"], v["latest"]["cdp"], len(v["days"])) == ("ok", "CDP2", 1)


async def test_when_drawing_itself_fails_the_system_is_not_blamed(
    engine: AsyncEngine, widn: System, station: Station
) -> None:
    pictures = _taker(engine, widn, station)
    station.now, station.shows = at(10, 5, 0), {"CDP1": at(10, 5, 0, 0)}
    await pictures.cycle()
    station.now, station.broken = at(10, 5, 5), True
    await pictures.cycle()
    v = await _view(engine, widn, at(10, 5, 6))
    assert (v["latest"]["state"], v["latest"]["taken_at"]) == ("ok", at(10, 5, 0))
    assert (await _view(engine, widn, at(10, 5, 13)))["latest"]["state"] == "late"


async def test_a_system_without_an_address_here_is_left_alone(
    engine: AsyncEngine, widn: System, station: Station
) -> None:
    fetched = replace(widn, source="fetch")  # its web page's address isn't in the settings
    await _taker(engine, fetched, station).cycle()
    assert station.asked == [] and (await _view(engine, widn, station.now))["latest"] is None


async def test_a_sensor_marked_as_broken_is_named(engine: AsyncEngine, widn: System) -> None:
    async with engine.begin() as conn:
        flag = await conn.scalar(
            text("""INSERT INTO flag (system_id, start_at, reason, note, created_by)
                    VALUES (:s, '2026-04-09T01:43Z', 'sensor_fault', 'broken', 'test') RETURNING id"""),
            {"s": widn.id},
        )
        atrh = next(c for s in widn.sites if s.slug == "04" for c in s.components if c.type_code == "ATRH")
        await conn.execute(text("INSERT INTO flag_component VALUES (:f, :c)"), {"f": flag, "c": atrh.id})
    try:
        broken = (await _view(engine, widn, at(5, 6)))["broken"]
        # other tests may leave a running mark of their own
        assert {"component": "ATRH", "site": "04", "since": datetime(2026, 4, 9, 1, 43, tzinfo=UTC)} in broken
    finally:
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM flag_component WHERE flag_id = :f"), {"f": flag})
            await conn.execute(text("DELETE FROM flag WHERE id = :f"), {"f": flag})


async def test_only_signed_in_people_see_them(engine: AsyncEngine, widn: System, station: Station) -> None:
    station.now, station.shows = at(5, 0, 1), {"CDP1": at(5, 0, 0, 0)}
    await _taker(engine, widn, station).cycle()
    base = "/api/v1/systems/WIDN-CAT3/pictures"
    paths = (f"{base}?from=2027-01-01&to=2027-01-31", f"{base}/latest.jpg", f"{base}/days/2027-01-05.jpg")
    async with Browser() as visitor:
        for path in paths:
            res = await visitor.get(path)
            assert res.status_code == 401 and b"\xff\xd8\xff" not in res.content
    await _add_user(engine, "pictures-viewer", "viewer")
    async with Browser() as viewer:
        await viewer.login("pictures-viewer")
        listed = await viewer.get(paths[0])
        assert listed.json()["days"][0]["day"] == "2027-01-05" and "one.test" not in listed.text
        for path in paths[1:]:
            res = await viewer.get(path)
            assert res.content == jpeg("CDP1 05 00:01")
            assert res.headers["content-type"] == "image/jpeg"
            assert res.headers["cache-control"] == "no-store"
        assert (await viewer.get(f"{base}/days/2027-01-06.jpg")).json()["code"] == "picture_not_found"
        assert (await viewer.get(f"{base}?from=2027-02-01&to=2027-01-31")).status_code == 422
