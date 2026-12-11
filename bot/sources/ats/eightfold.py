"""Eightfold 채용 사이트 공개 검색 API (`/api/pcsx/search`). robots.txt: `Allow: /api/pcsx`."""
from __future__ import annotations

from datetime import datetime

from bot.http import Http, SourceError
from bot.models import KST, Posting
from bot.sources.base import Source, register

PAGE = 10
MAX_PAGES = 20


@register("eightfold")
class EightfoldSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        base = self.opt("base_url").rstrip("/")
        out: list[Posting] = []
        start = 0
        for _ in range(MAX_PAGES):
            params = {"domain": self.opt("domain"), "query": self.opt("query", ""),
                      "location": self.opt("location", "Korea"), "start": start, "sort_by": "timestamp"}
            data = await http.get_json(f"{base}/api/pcsx/search", params=params)
            try:
                block = data["data"]
                positions, count = block["positions"], int(block["count"])
            except (KeyError, TypeError):
                raise SourceError(f"eightfold {base}: unexpected response {str(data)[:120]}") from None
            for pos in positions:
                locs = pos.get("standardizedLocations") or pos.get("locations") or []
                ts = pos.get("postedTs") or pos.get("creationTs")
                out.append(Posting(
                    source=self.name, company=self.cfg.company, title=pos.get("name") or "",
                    url=f"{base}{pos['positionUrl']}",
                    posted_at=datetime.fromtimestamp(ts, KST) if ts else None,
                    location=", ".join(locs) or None, category=pos.get("department") or "",
                ))
            start += PAGE
            if not positions or start >= count:
                break
        return out
