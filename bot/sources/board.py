"""범용 게시판 어댑터: 목록 URL + CSS selector (config/boards.yaml).

필드:
  list_url  목록 페이지 URL
  item      한 게시글(행)을 고르는 selector
  link      행 안의 링크 <a> selector (기본 "a"). 링크 텍스트가 제목이 된다.
  title     (선택) 제목 selector. 없으면 링크 텍스트
  date      (선택) 게시일 selector
  deadline  (선택) 마감일 selector (예: "D-5", "~12/20"). 없으면 제목의 마감 표시를 해석
  category  (선택) 분류 selector (예: 취업/인턴)
  label     게시판 이름 (알림 본문용)
"""
from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import urljoin

from selectolax.lexbor import LexborHTMLParser

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

_DEADLINE_MARK = re.compile(r"~|마감|까지|D\s*-\s*\d", re.I)


def title_deadline(title: str, now: datetime) -> tuple[datetime | None, bool]:
    """제목에 마감 표시(~, 마감, 까지, D-n)가 있을 때만 마감일로 해석한다."""
    if not _DEADLINE_MARK.search(title):
        return None, False
    return parse_deadline(title, now)


@register("board")
class BoardSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        url = self.opt("list_url")
        tree = LexborHTMLParser((await http.get(url)).text)
        items = tree.css(self.opt("item"))
        if not items:
            raise SourceError(f"board {self.name}: no items matched '{self.opt('item')}' (layout changed?)")
        now = now_kst()
        label = self.opt("label") or self.name
        out: list[Posting] = []
        for it in items:
            link = it if it.tag == "a" else it.css_first(self.opt("link", "a"))
            if link is None or not link.attributes.get("href"):
                continue
            title_node = it.css_first(self.opt("title")) if self.opt("title") else link
            title = (title_node.text(strip=True) if title_node else "") or link.text(strip=True)
            if not title:
                continue
            posted = None
            if self.opt("date"):
                node = it.css_first(self.opt("date"))
                posted, _ = parse_deadline(node.text(strip=True) if node else None, now)
            cat_node = it.css_first(self.opt("category")) if self.opt("category") else None
            if self.opt("deadline"):
                dnode = it.css_first(self.opt("deadline"))
                deadline, rolling = parse_deadline(dnode.text(strip=True) if dnode else None, now)
            else:
                deadline, rolling = title_deadline(title, now)
            out.append(Posting(
                source=self.name, company=self.cfg.company, title=title,
                url=urljoin(url, link.attributes["href"]), deadline=deadline, rolling=rolling, posted_at=posted,
                category=cat_node.text(strip=True) if cat_node else "", raw_snippet=label,
            ))
        return out
