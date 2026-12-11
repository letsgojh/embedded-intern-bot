"""recruiter.co.kr (마이다스 인 jobflex) 공개 채용 API.

POST https://api-recruiter.recruiter.co.kr/position/v1/jobflex, 헤더 `prefix: <sub>.recruiter.co.kr`.
api-recruiter 호스트 robots.txt: `Allow: /position/`.
"""
from __future__ import annotations

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

API = "https://api-recruiter.recruiter.co.kr/position/v1/jobflex"
CAREER_LABEL = {"NEW": "신입", "CAREER": "경력", "NEW_CAREER": "신입/경력", "INTERN": "인턴", "ANY": "경력무관"}


@register("recruiter")
class RecruiterSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        sub: str = self.opt("subdomain")
        prefixes: dict[str, str] = self.opt("title_prefixes") or {}
        now = now_kst()
        out: list[Posting] = []
        page, pages = 1, 1
        while page <= pages:
            body = {
                "pageableRq": {"page": page, "size": 100},
                "filter": {
                    "keyword": "", "tagSnList": [], "jobGroupSnList": [], "careerTypeList": [], "regionSnList": [],
                    "submissionStatusList": ["IN_SUBMISSION"], "openStatusList": ["OPEN"], "resumeLanguageTypeList": [],
                },
            }
            data = await http.post_json(API, json=body, headers={"prefix": sub})
            if not isinstance(data, dict) or "list" not in data:
                raise SourceError(f"recruiter {sub}: unexpected response {str(data)[:120]}")
            pages = int((data.get("pagination") or {}).get("totalPages") or 1)
            for item in data["list"]:
                title = item.get("title") or ""
                company = self.cfg.company
                if prefixes:
                    match = next((c for pre, c in prefixes.items() if title.startswith(pre)), None)
                    if match is None:
                        continue
                    company = match
                deadline, rolling = parse_deadline(item.get("endDateTime"), now)
                posted, _ = parse_deadline(item.get("startDateTime"), now)
                tags = " ".join(t.get("tagName", "") for t in item.get("tagList") or [])
                category = " ".join(
                    x for x in (CAREER_LABEL.get(item.get("careerType", ""), ""), item.get("classificationCode") or "", tags) if x
                )
                out.append(Posting(
                    source=self.name, company=company, title=title,
                    url=f"https://{sub}/career/jobs/{item['positionSn']}",
                    deadline=deadline, rolling=rolling, posted_at=posted, category=category,
                ))
            page += 1
        return out
