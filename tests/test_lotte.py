from datetime import datetime
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST
from bot.sources.ats.lotte import LIST_URL, LotteSource

FX = Path("tests/fixtures/lotte")


def make(names=("캐논코리아",)):
    return LotteSource(SourceConfig(name="lotte:canon", kind="lotte", company="캐논코리아",
                                    company_names=list(names)), Settings())


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get("https://recruit.lotte.co.kr/robots.txt").respond(302, headers={"Location": "https://recruit.lotte.co.kr/error.html"})
        m.get("https://recruit.lotte.co.kr/error.html").respond(200, html="<html>error</html>")
        yield m


async def test_filters_company(mock):
    mock.get(LIST_URL).respond(200, html=(FX / "list.html").read_text())
    async with Http(min_interval=0) as http:
        out = await make().fetch(http)
    assert [p.title for p in out] == ["2026년 12월 캐논코리아 신입사원 채용 인턴전형(채용연계형)",
                                      "2026년 12월 캐논코리아 경력사원(계약직) 채용"]
    p = out[0]
    assert p.url == "https://recruit.lotte.co.kr/apply/announcement/detail/22012966"
    assert p.deadline == datetime(2026, 12, 15, 23, 59, 59, tzinfo=KST)
    assert p.company == "캐논코리아" and p.category == "인턴"


async def test_no_cards_raises(mock):
    mock.get(LIST_URL).respond(200, html="<html><body>challenge</body></html>")
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await make().fetch(http)
