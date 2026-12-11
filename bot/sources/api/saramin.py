"""사람인 오픈API job-search (https://oapi.saramin.co.kr). 1일 500회 제한, 인턴(job_type 4, 11).

출처 표기 의무: 알림 출처에 "Powered by 취업 사람인"을 표시한다.
"""
from __future__ import annotations

import html
import os
from datetime import datetime

from bot.http import Http, SourceError
from bot.models import KST, Posting
from bot.sources.base import Source, register

API = "https://oapi.saramin.co.kr/job-search"


def _ts(v) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(v), KST) if v not in (None, "", "0") else None
    except (TypeError, ValueError):
        return None


@register("saramin")
class SaraminSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        key = os.environ["SARAMIN_API_KEY"]
        keywords = self.opt("keywords") or self.settings.search_keywords
        out: list[Posting] = []
        for kw in keywords:
            params = {"access-key": key, "keywords": kw, "job_type": self.opt("job_type", "4 11"),
                      "sort": "pd", "count": 110, "fields": "posting-date,expiration-date,keyword-code"}
            data = await http.get_json(API, params=params, headers={"Accept": "application/json"})
            jobs = (data or {}).get("jobs") if isinstance(data, dict) else None
            if not isinstance(jobs, dict):
                code = data.get("code") if isinstance(data, dict) else None
                raise SourceError(f"saramin: API error code={code} {str(data.get('message', ''))[:80] if isinstance(data, dict) else ''}")
            for j in jobs.get("job") or []:
                pos = j.get("position") or {}
                close = (j.get("close-type") or {}).get("code")
                category = " ".join(v for v in (
                    (pos.get("job-type") or {}).get("name"), (pos.get("job-code") or {}).get("name"),
                    (pos.get("experience-level") or {}).get("name"), j.get("keyword")) if v)
                out.append(Posting(
                    source=f"{self.name} (Powered by 취업 사람인)",
                    company=html.unescape(((j.get("company") or {}).get("detail") or {}).get("name") or "") or None,
                    title=html.unescape(pos.get("title") or ""), url=j["url"],
                    deadline=_ts(j.get("expiration-timestamp")), rolling=close in ("3", "4"),
                    posted_at=_ts(j.get("posting-timestamp")),
                    location=html.unescape((pos.get("location") or {}).get("name") or "") or None, category=category,
                ))
        return out
