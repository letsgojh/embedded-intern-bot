"""Greenhouse Job Board API (boards-api.greenhouse.io/v1/boards/{board}/jobs). robots: /embed/만 차단."""
from __future__ import annotations

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.ats._common import filter_location
from bot.sources.base import Source, register


@register("greenhouse")
class GreenhouseSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        board = self.opt("board")
        data = await http.get_json(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs")
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise SourceError(f"greenhouse {board}: unexpected response {str(data)[:120]}")
        now = now_kst()
        out = []
        for j in data["jobs"]:
            posted, _ = parse_deadline(j.get("first_published") or j.get("updated_at"), now)
            out.append(Posting(
                source=self.name, company=self.cfg.company or j.get("company_name"), title=j.get("title") or "",
                url=j["absolute_url"], posted_at=posted, location=(j.get("location") or {}).get("name"),
            ))
        return filter_location(out, self.opt("location_regex"))
