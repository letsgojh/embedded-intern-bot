"""Workday 공개 채용 사이트 JSON (`/wday/cxs/{tenant}/{site}/jobs`, POST)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

LIMIT = 20
MAX_PAGES = 15


def parse_posted_on(text: str | None, now: datetime) -> datetime | None:
    if not text:
        return None
    t = text.lower()
    if "today" in t:
        return now
    if "yesterday" in t:
        return now - timedelta(days=1)
    m = re.search(r"(\d+)\+?\s*days?\s*ago", t)
    return now - timedelta(days=int(m.group(1))) if m else None


@register("workday")
class WorkdaySource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        host = self.opt("host").rstrip("/")
        tenant, site = self.opt("tenant"), self.opt("site")
        api = f"{host}/wday/cxs/{tenant}/{site}/jobs"
        now = now_kst()
        out: list[Posting] = []
        total = None
        offset = 0
        for _ in range(MAX_PAGES):
            body = {"appliedFacets": self.opt("facets") or {}, "limit": LIMIT, "offset": offset,
                    "searchText": self.opt("search_text", "")}
            data = await http.post_json(api, json=body, headers={"Accept": "application/json"})
            if not isinstance(data, dict) or "jobPostings" not in data:
                raise SourceError(f"workday {tenant}: unexpected response {str(data)[:120]}")
            if total is None:
                total = int(data.get("total") or 0)
            for j in data["jobPostings"]:
                out.append(Posting(
                    source=self.name, company=self.cfg.company, title=j.get("title") or "",
                    url=f"{host}/{site}{j['externalPath']}",
                    posted_at=parse_posted_on(j.get("postedOn"), now), location=j.get("locationsText"),
                ))
            offset += LIMIT
            if not data["jobPostings"] or offset >= total:
                break
        return out
