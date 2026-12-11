from datetime import datetime
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST
from bot.sources.ats.greetinghr import GreetingSource

FX = Path("tests/fixtures/greetinghr")
BASE = "https://hr-suprema.career.greetinghr.com"


def make():
    cfg = SourceConfig(name="greetinghr:suprema", kind="greetinghr", company="슈프리마", base_url=BASE)
    return GreetingSource(cfg, Settings())


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get(f"{BASE}/robots.txt").respond(404)
        yield m


async def test_parse_suprema(mock):
    mock.get(f"{BASE}/ko/apply").respond(200, html=(FX / "suprema.html").read_text())
    async with Http(min_interval=0) as http:
        out = await make().fetch(http)
    assert len(out) == 21
    bsp = next(p for p in out if "BSP" in p.title)
    assert bsp.title == "[슈프리마_플랫폼개발] Embedded Linux BSP 개발"
    assert bsp.url == f"{BASE}/ko/o/239107"
    assert bsp.deadline == datetime(2026, 12, 31, 23, 59, 59, tzinfo=KST)
    assert bsp.company == "슈프리마"
    assert "경력" in bsp.category
    first = out[0]
    assert first.deadline is None and first.location == "슈프리마 그룹"


async def test_no_next_data_raises(mock):
    mock.get(f"{BASE}/ko/apply").respond(200, html="<html>blocked</html>")
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await make().fetch(http)


async def test_autoever_fixture_count():
    from bot.sources.ats.greetinghr import parse_openings
    out = parse_openings((FX / "autoever.html").read_text(), "https://career.hyundai-autoever.com", "현대오토에버", "x")
    assert len(out) == 56
