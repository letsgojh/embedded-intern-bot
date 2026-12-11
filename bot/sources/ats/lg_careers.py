"""LG Careers(LG그룹 채용) 목록 API. api 호스트 robots.txt는 401 → RFC 9309상 제한 없음."""
from __future__ import annotations

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

API = "https://api.careers.lg.com/rmk/job/retrieveJobNoticesList"
DETAIL = "https://careers.lg.com/apply/detail?id={id}"


@register("lg_careers")
class LgCareersSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        body = {"lnbSearch": "", "hashTagText": "", "recDate": "CREATION_DATE", "order": "DESC", "careerList": [],
                "companyCodeList": self.opt("company_codes"), "desireLocList": [], "jobGroupList": []}
        data = await http.post_json(API, json=body)
        try:
            items = data["data"]["jobNoticeList"]
        except (KeyError, TypeError):
            raise SourceError(f"lg_careers: unexpected response {str(data)[:120]}") from None
        now = now_kst()
        out: list[Posting] = []
        for x in items:
            if x.get("noticeStatus") not in (None, "POSTING"):
                continue
            deadline, rolling = parse_deadline(x.get("recEndDateTime"), now)
            category = " ".join(v for v in (x.get("careerTypeName"), x.get("recruitTypeName"),
                                            x.get("jobGroupName"), x.get("jobGroupName2"), x.get("hashtagText")) if v)
            out.append(Posting(
                source=self.name, company=self.cfg.company, title=x.get("jobNoticeName") or "",
                url=DETAIL.format(id=x["jobNoticeId"]), deadline=deadline, rolling=rolling,
                location=x.get("workLocationName"), category=category,
            ))
        return out
