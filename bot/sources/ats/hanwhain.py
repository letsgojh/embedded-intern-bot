"""한화인(한화그룹 채용) 포털 API. hwadm 호스트 robots.txt는 403 → RFC 9309상 제한 없음."""
from __future__ import annotations

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

API = "https://hwadm.hanwhain.com/new-backend/portal/api/rcRecruit/search-rcrt"
DETAIL = "https://www.hanwhain.com/portal/apply/recruit/detail?rtSeq={seq}"


def _items(data) -> list[dict]:
    if not isinstance(data, dict) or not data.get("success"):
        raise SourceError(f"hanwhain: unexpected response {str(data)[:120]}")
    body = data.get("data")
    if isinstance(body, dict):
        for v in body.values():
            if isinstance(v, list):
                return v
    if isinstance(body, list):
        return body
    raise SourceError("hanwhain: list not found in response")


@register("hanwhain")
class HanwhainSource(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        now = now_kst()
        out: list[Posting] = []
        body = {"langCd": "KO", "searchText": "", "sdSeqList": self.opt("sd_seq"), "rtNrcrtYn": "", "rtCarrYn": "",
                "rtIntnYn": "", "rtPermanentWorkYn": "", "rtTempWorkYn": "", "djSeqList": None, "rjSeqList": None,
                "page": 0, "size": 100}
        for x in _items(await http.post_json(API, json=body)):
            deadline, rolling = parse_deadline(x.get("rtAcptEndDttm"), now)
            posted, _ = parse_deadline(x.get("rtAcptStrtDttm"), now)
            tags = " ".join(str(t.get("tagNm", t)) if isinstance(t, dict) else str(t) for t in x.get("tagList") or [])
            out.append(Posting(
                source=self.name, company=self.cfg.company, title=x.get("rtNm") or "",
                url=DETAIL.format(seq=x["rtSeq"]), deadline=deadline, rolling=rolling, posted_at=posted,
                category=" ".join(v for v in (x.get("sdNm") or "", tags) if v),
            ))
        return out
