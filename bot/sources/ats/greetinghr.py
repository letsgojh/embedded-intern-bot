"""greetinghr 채용 페이지: 서버가 렌더링한 `__NEXT_DATA__` JSON에서 공고 목록을 읽는다.

robots.txt: `Allow: /` (지원서 작성 경로만 Disallow).
"""
from __future__ import annotations

import json

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

CAREER_LABEL = {"NEW": "신입", "NEWCOMER": "신입", "EXPERIENCED": "경력", "NOT_MATTER": "경력무관", "INTERN": "인턴"}


def parse_openings(html: str, base_url: str, company: str | None, source: str) -> list[Posting]:
    node = HTMLParser(html).css_first("script#__NEXT_DATA__")
    if node is None:
        raise SourceError(f"greetinghr {base_url}: __NEXT_DATA__ not found")
    try:
        data = json.loads(node.text())
        queries = data["props"]["pageProps"]["dehydratedState"]["queries"]
    except (ValueError, KeyError, TypeError) as e:
        raise SourceError(f"greetinghr {base_url}: unexpected page data ({e})") from None
    openings = next((q["state"]["data"] for q in queries if q.get("queryKey") == ["openings"]), None)
    if not isinstance(openings, list):
        raise SourceError(f"greetinghr {base_url}: openings query missing")

    now = now_kst()
    out: list[Posting] = []
    for o in openings:
        positions = (o.get("openingJobPosition") or {}).get("openingJobPositions") or []
        labels: list[str] = []
        place = None
        for pos in positions:
            career = (pos.get("jobPositionCareer") or {}).get("careerType")
            labels.append(CAREER_LABEL.get(career or "", ""))
            for key, field in (("workspaceField", "field"), ("workspaceOccupation", "occupation"), ("workspaceJob", "job")):
                labels.append(((pos.get(key) or {}).get(field)) or "")
            place = place or (pos.get("workspacePlace") or {}).get("location")
        division = (o.get("workspaceDivision") or {}).get("division") or ""
        deadline, rolling = parse_deadline(o.get("dueDate"), now)
        posted, _ = parse_deadline(o.get("openDate"), now)
        out.append(Posting(
            source=source, company=company, title=o.get("title") or "",
            url=f"{base_url}/ko/o/{o['openingId']}",
            deadline=deadline, rolling=rolling, posted_at=posted,
            location=place, category=" ".join(dict.fromkeys(x for x in [division, *labels] if x)),
        ))
    return out


@register("greetinghr")
class GreetingSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        base = self.opt("base_url").rstrip("/")
        path = self.opt("list_path", "/ko/apply")
        r = await http.get(f"{base}{path}")
        return parse_openings(r.text, base, self.cfg.company, self.name)
