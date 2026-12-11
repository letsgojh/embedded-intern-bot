"""RSS 출처: Google News 검색 RSS, Google 알리미 RSS 등 임의 피드.

Google News(/rss/search)와 Google 알리미(/alerts/feeds/)는 현재 robots.txt가 차단하므로
기본 비활성이며, 켜더라도 Http의 robots 검사에서 RobotsDisallowed로 실패한다.
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

import feedparser

from bot.http import Http, SourceError
from bot.models import Posting
from bot.sources.base import Source, register

_TAG = re.compile(r"<[^>]+>")


def _clean(text: str) -> str:
    return html.unescape(_TAG.sub("", text or "")).strip()


def _unwrap(link: str) -> str:
    """Google 알리미 링크(google.com/url?url=...)를 실제 URL로 바꾼다."""
    parts = urlsplit(link)
    if parts.netloc.endswith("google.com") and parts.path == "/url":
        target = parse_qs(parts.query).get("url") or parse_qs(parts.query).get("q")
        if target:
            return target[0]
    return link


def parse_feed(text: str, source: str, strip_publisher: bool = False) -> list[Posting]:
    feed = feedparser.parse(text)
    if feed.bozo and not feed.entries:
        raise SourceError(f"{source}: not a valid RSS/Atom feed")
    out: list[Posting] = []
    for e in feed.entries:
        title = _clean(e.get("title", ""))
        publisher = _clean((e.get("source") or {}).get("title", "")) if e.get("source") else ""
        if strip_publisher and publisher and title.endswith(f" - {publisher}"):
            title = title[: -len(publisher) - 3]
        posted = None
        if e.get("published_parsed"):
            posted = datetime(*e.published_parsed[:6], tzinfo=timezone.utc)
        snippet = " ".join(v for v in (publisher, _clean(e.get("summary", ""))) if v)
        if title and e.get("link"):
            out.append(Posting(source=source, title=title, url=_unwrap(e["link"]), posted_at=posted, raw_snippet=snippet))
    return out


@register("rss")
class RssSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        out: list[Posting] = []
        for url in self.opt("feeds") or []:
            out += parse_feed((await http.get(url)).text, self.name)
        return out


@register("google_news")
class GoogleNewsSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        window = self.opt("when", "7d")
        out: list[Posting] = []
        for kw in self.opt("queries") or self.settings.search_keywords:
            params = {"q": f'"{kw}" when:{window}', "hl": "ko", "gl": "KR", "ceid": "KR:ko"}
            r = await http.get("https://news.google.com/rss/search", params=params)
            out += parse_feed(r.text, self.name, strip_publisher=True)
        return out
