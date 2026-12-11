"""AUMOVIO 채용 사이트(TYPO3 conjobs) 목록 API. robots.txt 비어 있음(전체 허용).

api.smartrecruiters.com 은 robots.txt가 전체 차단이라 이 사이트의 JSON을 쓴다.
"""
from __future__ import annotations

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

API = "https://jobs.aumovio.com/en/jobs/api/result-list/pagetype-jobs/"
MAX_PAGES = 15


@register("aumovio")
class AumovioSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        country = self.opt("country", "Korea, Republic of")
        now = now_kst()
        out: list[Posting] = []
        page, pages = 1, 1
        while page <= min(pages, MAX_PAGES):
            form = {"tx_conjobs_api[itemsPerPage]": "100", "tx_conjobs_api[currentPage]": str(page)}
            data = await http.post_json(API, data=form)
            try:
                result = data["result"]
                items, pages = result["list"], int(result["pagination"]["pagesCount"])
            except (KeyError, TypeError):
                raise SourceError(f"aumovio: unexpected response {str(data)[:120]}") from None
            for j in items:
                if j.get("countryLabel") != country:
                    continue
                posted, _ = parse_deadline(j.get("publicationDate"), now)
                out.append(Posting(
                    source=self.name, company=self.cfg.company, title=j.get("title") or "",
                    url=(j.get("absoluteUrl") or "").split("?")[0], posted_at=posted,
                    location=j.get("cityLabel"), category=j.get("fieldOfWorkLabel") or "",
                ))
            page += 1
        return out
