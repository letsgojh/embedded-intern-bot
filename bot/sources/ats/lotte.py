"""롯데그룹 채용(recruit.lotte.co.kr) 공고 목록 HTML. 계열사명으로 거른다(예: 캐논코리아).

robots.txt는 오류 페이지로 리다이렉트(실제 규칙 없음).
"""
from __future__ import annotations

from selectolax.lexbor import LexborHTMLParser

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

BASE = "https://recruit.lotte.co.kr"
LIST_URL = f"{BASE}/apply/announcement"


@register("lotte")
class LotteSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        names = set(self.opt("company_names") or [])
        tree = LexborHTMLParser((await http.get(LIST_URL)).text)
        cards = tree.css("div.job-card-group")
        if not cards:
            raise SourceError("lotte: no job cards found (page layout changed or blocked)")
        now = now_kst()
        out: list[Posting] = []
        for card in cards:
            cmp_node, link = card.css_first(".cmp-name"), card.css_first(".card-tit a")
            if cmp_node is None or link is None:
                continue
            company = cmp_node.text(strip=True)
            if names and company not in names:
                continue
            date_node, badge = card.css_first("p.date"), card.css_first(".ico-bage-anncmtype")
            deadline, rolling = parse_deadline(date_node.text(strip=True) if date_node else None, now)
            out.append(Posting(
                source=self.name, company=company, title=link.text(strip=True),
                url=BASE + link.attributes.get("href", ""), deadline=deadline, rolling=rolling,
                category=badge.text(strip=True) if badge else "",
            ))
        return out
