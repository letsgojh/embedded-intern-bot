"""원티드 OpenAPI (https://openapi.wanted.jobs) 채용공고 목록.

주의: 공개 문서가 JavaScript로만 렌더링돼 키 없이 응답 형식을 확인하지 못했다.
키 발급 후 첫 실행에서 형식이 다르면 SourceError로 #봇-로그에 보고된다.
"""
from __future__ import annotations

import os

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

API = "https://openapi.wanted.jobs/v1/jobs"
LIMIT = 100
MAX_PAGES = 3


@register("wanted")
class WantedSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        headers = {"wanted-client-id": os.environ["WANTED_CLIENT_ID"],
                   "wanted-client-secret": os.environ["WANTED_CLIENT_SECRET"]}
        now = now_kst()
        out: list[Posting] = []
        for page in range(MAX_PAGES):
            params = {"limit": LIMIT, "offset": page * LIMIT, "sort": "job.latest_order",
                      **(self.opt("params") or {})}
            data = await http.get_json(API, params=params, headers=headers)
            items = data.get("data") if isinstance(data, dict) else None
            if not isinstance(items, list):
                raise SourceError(f"wanted: unexpected response {str(data)[:120]}")
            for j in items:
                if j.get("status") not in (None, "active"):
                    continue
                tags = j.get("category_tags") or {}
                category = " ".join(
                    [(tags.get("parent_tag") or {}).get("text") or ""] + [t.get("text", "") for t in tags.get("child_tags") or []]
                ).strip()
                deadline, rolling = parse_deadline(j.get("due_time"), now)
                addr = j.get("address") or {}
                out.append(Posting(
                    source=self.name, company=(j.get("company") or {}).get("name"),
                    title=j.get("name") or j.get("position") or "", url=f"https://www.wanted.co.kr/wd/{j['id']}",
                    deadline=deadline, rolling=rolling or j.get("due_time") is None,
                    location=addr.get("full_location") or addr.get("location"), category=category,
                ))
            if not (data.get("links") or {}).get("next"):
                break
        return out
