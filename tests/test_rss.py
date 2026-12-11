from datetime import datetime, timezone
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, RobotsDisallowed
from bot.sources.rss import GoogleNewsSource, RssSource

FX = Path("tests/fixtures/rss")


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        yield m


async def test_google_news_builds_query_and_parses(mock):
    mock.get("https://news.google.com/robots.txt").respond(200, text="User-agent: *\nAllow: /\n")
    route = mock.get(url__startswith="https://news.google.com/rss/search").respond(
        200, text=(FX / "google_news.xml").read_text(), headers={"content-type": "application/rss+xml"})
    src = GoogleNewsSource(SourceConfig(name="gn", kind="google_news"), Settings(search_keywords=["임베디드 인턴"]))
    async with Http(min_interval=0) as http:
        out = await src.fetch(http)
    q = route.calls[0].request.url.params
    assert q["q"] == '"임베디드 인턴" when:7d' and q["hl"] == "ko" and q["ceid"] == "KR:ko"
    assert len(out) == 2
    assert out[0].title == "OO전자, 임베디드 SW 체험형 인턴 모집"  # 언론사 꼬리표 제거
    assert out[0].company is None and "전자신문" in out[0].raw_snippet
    assert out[0].posted_at == datetime(2026, 12, 10, 1, 0, tzinfo=timezone.utc)


async def test_google_news_respects_robots(mock):
    mock.get("https://news.google.com/robots.txt").respond(200, text="User-agent: *\nDisallow: /\nAllow: /$\n")
    src = GoogleNewsSource(SourceConfig(name="gn", kind="google_news"), Settings(search_keywords=["x"]))
    async with Http(min_interval=0) as http:
        with pytest.raises(RobotsDisallowed):
            await src.fetch(http)


async def test_generic_rss_feed_urls(mock):
    mock.get("https://feeds.example.com/robots.txt").respond(404)
    mock.get("https://feeds.example.com/a.xml").respond(200, text=(FX / "google_news.xml").read_text())
    src = RssSource(SourceConfig(name="alerts", kind="rss", feeds=["https://feeds.example.com/a.xml"]), Settings())
    async with Http(min_interval=0) as http:
        out = await src.fetch(http)
    assert len(out) == 2
