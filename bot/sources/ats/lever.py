"""Lever Postings API (api.lever.co/v0/postings/{site}?mode=json). robots: Allow /."""
from __future__ import annotations

from datetime import datetime

from bot.http import Http, SourceError
from bot.models import KST, Posting
from bot.sources.ats._common import filter_location
from bot.sources.base import Source, register


@register("lever")
class LeverSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        site = self.opt("site")
        data = await http.get_json(f"https://api.lever.co/v0/postings/{site}", params={"mode": "json"})
        if not isinstance(data, list):
            raise SourceError(f"lever {site}: unexpected response {str(data)[:120]}")
        out = []
        for j in data:
            cats = j.get("categories") or {}
            ts = j.get("createdAt")
            out.append(Posting(
                source=self.name, company=self.cfg.company, title=j.get("text") or "", url=j["hostedUrl"],
                posted_at=datetime.fromtimestamp(ts / 1000, KST) if ts else None,
                location=cats.get("location"), category=" ".join(v for v in (cats.get("team"), cats.get("commitment")) if v),
            ))
        return filter_location(out, self.opt("location_regex"))
