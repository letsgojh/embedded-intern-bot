"""고용24 공채속보 OpenAPI (callOpenApiSvcInfo210L21). 인턴(empWantedCareerCd=40)만 조회. XML 응답."""
from __future__ import annotations

import os
import xml.etree.ElementTree as ET

from bot.deadline import parse_deadline
from bot.http import Http, SourceError
from bot.models import Posting, now_kst
from bot.sources.base import Source, register

API = "https://www.work24.go.kr/cm/openApi/call/wk/callOpenApiSvcInfo210L21.do"
DETAIL = "https://www.work24.go.kr/wk/a/b/1500/retriveDtlEmpSrchList.do?empSeqno={seq}"
DISPLAY = 100
MAX_PAGES = 5


def _ymd(v: str | None) -> str | None:
    v = (v or "").strip()
    return f"{v[:4]}-{v[4:6]}-{v[6:8]}" if len(v) == 8 and v.isdigit() else (v or None)


@register("work24")
class Work24Source(Source):
    async def fetch(self, http: Http) -> list[Posting]:
        key = os.environ["WORK24_API_KEY"]
        now = now_kst()
        out: list[Posting] = []
        for page in range(1, MAX_PAGES + 1):
            params = {"authKey": key, "callTp": "L", "returnType": "XML", "startPage": page, "display": DISPLAY,
                      "empWantedCareerCd": self.opt("career_cd", "40")}
            text = (await http.get(API, params=params)).text
            try:
                root = ET.fromstring(text.strip())
            except ET.ParseError:
                raise SourceError("work24: response is not XML") from None
            if root.tag != "dhsOpenEmpInfoList":
                err = root.findtext("error") or root.findtext(".//message") or root.tag
                raise SourceError(f"work24: API error: {err[:100]}")
            items = root.findall("dhsOpenEmpInfo")
            for it in items:
                seq = it.findtext("empSeqno")
                deadline, rolling = parse_deadline(_ymd(it.findtext("empWantedEndt")), now)
                posted, _ = parse_deadline(_ymd(it.findtext("empWantedStdt")), now)
                out.append(Posting(
                    source=self.name, company=it.findtext("empBusiNm"), title=it.findtext("empWantedTitle") or "",
                    url=(it.findtext("empWantedHomepgDetail") or "").strip() or DETAIL.format(seq=seq),
                    deadline=deadline, rolling=rolling, posted_at=posted,
                    category=" ".join(v for v in ("인턴", it.findtext("empWantedTypeNm"), it.findtext("coClcdNm")) if v),
                ))
            total = int(root.findtext("total") or 0)
            if not items or page * DISPLAY >= total:
                break
        return out
