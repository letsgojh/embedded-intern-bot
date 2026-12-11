"""Oracle Recruiting Cloud 후보자 사이트 REST (`recruitingCEJobRequisitions`). robots.txt 없음(404)."""
from __future__ import annotations

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

LIMIT = 25
MAX_PAGES = 10


@register("oracle_hcm")
class OracleHcmSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        host = self.opt("host").rstrip("/")
        site, loc = self.opt("site_number"), self.opt("location_id")
        job_url: str = self.opt("job_url") or f"{host}/hcmUI/CandidateExperience/en/sites/{site}/job/{{id}}"
        now = now_kst()
        out: list[Posting] = []
        offset = 0
        for _ in range(MAX_PAGES):
            finder = (f"findReqs;siteNumber={site},facetsList=LOCATIONS,limit={LIMIT},offset={offset},"
                      f"locationId={loc},sortBy=POSTING_DATES_DESC")
            url = (f"{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
                   f"?onlyData=true&expand=requisitionList.secondaryLocations&finder={finder}")
            data = await http.get_json(url)
            try:
                block = data["items"][0]
                reqs, total = block["requisitionList"], int(block.get("TotalJobsCount") or 0)
            except (KeyError, IndexError, TypeError):
                raise SourceError(f"oracle_hcm {site}: unexpected response {str(data)[:120]}") from None
            for r in reqs:
                deadline, rolling = parse_deadline(r.get("PostingEndDate"), now)
                posted, _ = parse_deadline(r.get("PostedDate"), now)
                out.append(Posting(
                    source=self.name, company=self.cfg.company, title=r.get("Title") or "",
                    url=job_url.format(id=r["Id"]), deadline=deadline, rolling=rolling, posted_at=posted,
                    location=r.get("PrimaryLocation"), category=r.get("JobFamily") or "",
                    raw_snippet=r.get("ShortDescriptionStr") or "",
                ))
            offset += LIMIT
            if not reqs or offset >= total:
                break
        return out
