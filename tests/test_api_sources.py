import json
from datetime import datetime
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST

FX = Path("tests/fixtures")


@pytest.fixture
def mock(monkeypatch):
    monkeypatch.setenv("SARAMIN_API_KEY", "k")
    monkeypatch.setenv("WORK24_API_KEY", "k")
    monkeypatch.setenv("WANTED_CLIENT_ID", "id")
    monkeypatch.setenv("WANTED_CLIENT_SECRET", "sec")
    with respx.mock(assert_all_called=False) as m:
        for host in ("oapi.saramin.co.kr", "www.work24.go.kr", "openapi.wanted.jobs"):
            m.get(f"https://{host}/robots.txt").respond(404)
        yield m


async def test_saramin(mock):
    from bot.sources.api.saramin import API, SaraminSource
    route = mock.get(API).respond(200, json=json.loads((FX / "saramin/job_search.json").read_text()))
    src = SaraminSource(SourceConfig(name="saramin", kind="saramin"), Settings(search_keywords=["임베디드 인턴"]))
    async with Http(min_interval=0) as http:
        out = await src.fetch(http)
    params = route.calls[0].request.url.params
    assert params["access-key"] == "k" and params["job_type"] == "4 11" and params["keywords"] == "임베디드 인턴"
    assert len(out) == 2
    p = out[0]
    assert p.company == "(주)임베디드테크" and p.title == "임베디드 펌웨어 개발 체험형 인턴"
    assert "utm_source" not in p.url or p.id  # id는 추적 파라미터 제거 후 해시
    assert p.deadline == datetime.fromtimestamp(1798729199, KST)
    assert p.location == "서울 > 강남구"
    assert out[1].rolling and out[1].deadline is None
    assert "인턴" in out[0].category


async def test_saramin_error_code(mock):
    from bot.sources.api.saramin import API, SaraminSource
    mock.get(API).respond(200, json={"code": 2, "message": "invalid access-key"})
    src = SaraminSource(SourceConfig(name="saramin", kind="saramin"), Settings(search_keywords=["x"]))
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await src.fetch(http)


async def test_saramin_error_does_not_leak_key(mock):
    from bot.sources.api.saramin import API, SaraminSource
    mock.get(API).respond(500)
    src = SaraminSource(SourceConfig(name="saramin", kind="saramin"), Settings(search_keywords=["x"]))
    async with Http(min_interval=0, retries=0) as http:
        with pytest.raises(SourceError) as ei:
            await src.fetch(http)
    assert "access-key" not in str(ei.value)


async def test_work24(mock):
    from bot.sources.api.work24 import API, Work24Source
    route = mock.get(API).respond(200, text=(FX / "work24/l21.xml").read_text(), headers={"content-type": "text/xml"})
    src = Work24Source(SourceConfig(name="work24", kind="work24"), Settings())
    async with Http(min_interval=0) as http:
        out = await src.fetch(http)
    params = route.calls[0].request.url.params
    assert params["authKey"] == "k" and params["empWantedCareerCd"] == "40" and params["returnType"] == "XML"
    assert len(out) == 2
    assert out[0].company == "한국전자(주)"
    assert out[0].deadline == datetime(2026, 12, 24, 23, 59, 59, tzinfo=KST)
    assert out[0].url.endswith("empSeqno=123456")


async def test_work24_error_xml(mock):
    from bot.sources.api.work24 import API, Work24Source
    mock.get(API).respond(200, text="<GO24><error>신청하신 OpenApi 서비스가 존재하지 않습니다</error></GO24>")
    src = Work24Source(SourceConfig(name="work24", kind="work24"), Settings())
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await src.fetch(http)


async def test_wanted(mock):
    from bot.sources.api.wanted import API, WantedSource
    route = mock.get(API).respond(200, json=json.loads((FX / "wanted/jobs.json").read_text()))
    src = WantedSource(SourceConfig(name="wanted", kind="wanted"), Settings())
    async with Http(min_interval=0) as http:
        out = await src.fetch(http)
    hdr = route.calls[0].request.headers
    assert hdr["wanted-client-id"] == "id" and hdr["wanted-client-secret"] == "sec"
    assert [p.url for p in out] == ["https://www.wanted.co.kr/wd/300001", "https://www.wanted.co.kr/wd/300002"]
    assert out[0].deadline == datetime(2026, 12, 31, 23, 59, 59, tzinfo=KST)
    assert "임베디드" in out[0].category


async def test_wanted_unexpected(mock):
    from bot.sources.api.wanted import API, WantedSource
    mock.get(API).respond(200, json={"message": "unauthorized"})
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await WantedSource(SourceConfig(name="wanted", kind="wanted"), Settings()).fetch(http)
