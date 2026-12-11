from datetime import datetime
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST
from bot.sources.board import BoardSource

FX = Path("tests/fixtures/board")

ECE = dict(name="board:snu-ece", kind="board", list_url="https://ece.snu.ac.kr/community/job-openings",
           item="table tbody tr", link="td.title a", date="td.hidden-xs-down",
           category="td.hidden-sm-down:not(.FS12)", label="서울대 전기정보공학부")
CSE = dict(name="board:snu-cse", kind="board", list_url="https://cse.snu.ac.kr/ko/community/notice",
           item='li:has(a[href^="/ko/community/notice/"])', link='a[href^="/ko/community/notice/"]', date="div",
           label="서울대 컴퓨터공학부")


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get("https://ece.snu.ac.kr/robots.txt").respond(200, text="User-agent: *\nAllow: /\n")
        m.get("https://cse.snu.ac.kr/robots.txt").respond(200, text="User-agent: *\nDisallow: /admin/\n")
        yield m


async def test_ece(mock):
    mock.get(ECE["list_url"]).respond(200, html=(FX / "snu_ece.html").read_text())
    async with Http(min_interval=0) as http:
        out = await BoardSource(SourceConfig(**ECE), Settings()).fetch(http)
    assert len(out) == 10
    p = next(x for x in out if "WFP" in x.title)
    assert p.url == "https://ece.snu.ac.kr/community/job-openings?md=v&bbsidx=58307"
    assert p.title.startswith("2027년 상반기 유엔세계식량계획(WFP)")
    assert "[인턴]" not in p.title
    assert p.category == "인턴"
    assert p.posted_at.date() == datetime(2026, 12, 11).date()
    assert p.source == "board:snu-ece" and "서울대 전기정보공학부" in p.raw_snippet


async def test_cse(mock):
    mock.get(CSE["list_url"]).respond(200, html=(FX / "snu_cse.html").read_text())
    async with Http(min_interval=0) as http:
        out = await BoardSource(SourceConfig(**CSE), Settings()).fetch(http)
    assert len(out) == 20
    assert out[0].title == "2027학년도 1학기 등록, 복학, 재입학 및 휴학 일정 안내"
    assert out[0].url.startswith("https://cse.snu.ac.kr/ko/community/notice/")
    assert out[0].posted_at.date() == datetime(2026, 12, 11).date()
    assert out[0].deadline is None


def test_deadline_from_title_only_with_marker():
    from bot.sources.board import title_deadline
    now = datetime(2026, 12, 11, tzinfo=KST)
    assert title_deadline("임베디드 인턴 모집 (~12/20)", now) == (datetime(2026, 12, 20, 23, 59, 59, tzinfo=KST), False)
    assert title_deadline("2027년 삼성드림클래스 대학생멘토 선발 공고", now) == (None, False)


async def test_no_items_raises(mock):
    mock.get(CSE["list_url"]).respond(200, html="<html>maintenance</html>")
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await BoardSource(SourceConfig(**CSE), Settings()).fetch(http)


WEVITY = dict(name="wevity", kind="board", list_url="https://www.wevity.com/?c=active&s=1&gub=&cidx=&gbn=list",
              item="ul.ext-list > li", link="div.hide-tit a", deadline="div.hide-dday", category="div.hide-cat",
              label="위비티 대외활동")


async def test_wevity_with_deadline_selector(mock):
    mock.get("https://www.wevity.com/robots.txt").respond(200, text="User-agent: *\nAllow:/\n")
    mock.get(url__startswith="https://www.wevity.com/?c=active").respond(200, html=(Path("tests/fixtures/wevity/active.html")).read_text())
    async with Http(min_interval=0) as http:
        out = await BoardSource(SourceConfig(**WEVITY), Settings()).fetch(http)
    p = out[0]
    assert p.title == "2027 부산 서구 SNS 서포터즈 모집"
    assert p.url == "https://www.wevity.com/?c=active&s=1&gbn=view&gp=1&ix=112852"
    assert len(out) == 12
    assert p.category == "대외활동/서포터즈"
    assert p.deadline is not None and p.deadline.tzinfo is not None
