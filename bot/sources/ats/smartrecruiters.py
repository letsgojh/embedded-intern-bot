"""SmartRecruiters Posting API. 현재 api.smartrecruiters.com robots.txt가 일반 봇에 `Disallow: /` 이므로
실행하면 RobotsDisallowed 로 실패한다(설정에서 비활성). robots 정책이 바뀌면 바로 쓸 수 있도록 남겨 둔다."""
from __future__ import annotations

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.ats._common import filter_location
from bot.sources.base import Source, register


def parse_postings(data, company_id: str, company: str | None, source: str) -> list[Posting]:
    if not isinstance(data, dict) or not isinstance(data.get("content"), list):
        raise SourceError(f"smartrecruiters {company_id}: unexpected response {str(data)[:120]}")
    now = now_kst()
    out = []
    for j in data["content"]:
        loc = j.get("location") or {}
        posted, _ = parse_deadline(j.get("releasedDate"), now)
        out.append(Posting(
            source=source, company=company, title=j.get("name") or "",
            url=f"https://jobs.smartrecruiters.com/{company_id}/{j['id']}", posted_at=posted,
            location=", ".join(v for v in (loc.get("city"), loc.get("country")) if v) or None,
            category=((j.get("function") or {}).get("label")) or "",
        ))
    return out


@register("smartrecruiters")
class SmartRecruitersSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        cid = self.opt("company_id")
        params = {"limit": 100}
        if self.opt("country"):
            params["country"] = self.opt("country")
        data = await http.get_json(f"https://api.smartrecruiters.com/v1/companies/{cid}/postings", params=params)
        return filter_location(parse_postings(data, cid, self.cfg.company, self.name), self.opt("location_regex"))
