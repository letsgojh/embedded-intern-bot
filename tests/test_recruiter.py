import json
from datetime import datetime
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST
from bot.sources.ats.recruiter import API, RecruiterSource

FX = Path("tests/fixtures/recruiter")


def make(sub, **kw):
    cfg = SourceConfig(name=f"recruiter:{sub}", kind="recruiter", company="현대모비스", subdomain=f"{sub}.recruiter.co.kr", **kw)
    return RecruiterSource(cfg, Settings())


@pytest.fixture(autouse=True)
def robots():
    with respx.mock(assert_all_called=False) as m:
        m.get("https://api-recruiter.recruiter.co.kr/robots.txt").respond(404)
        yield m


async def test_parse_mobis(robots):
    robots.post(API).respond(200, json=json.loads((FX / "mobis.json").read_text()))
    async with Http(min_interval=0) as http:
        out = await make("mobis").fetch(http)
    assert len(out) == 11
    p = out[0]
    assert p.company == "현대모비스"
    assert p.title.startswith("[경영지원담당] 26년 12월 관리직 경력채용")
    assert p.url == "https://mobis.recruiter.co.kr/career/jobs/136816"
    assert p.deadline == datetime(2026, 12, 21, 13, 0, 59, tzinfo=KST)
    assert p.posted_at == datetime(2026, 12, 7, 18, 0, tzinfo=KST)
    assert "경력" in p.category
    assert robots.calls[-1].request.headers["prefix"] == "mobis.recruiter.co.kr"


async def test_title_prefix_filter_and_company_mapping(robots):
    robots.post(API).respond(200, json=json.loads((FX / "hlcompany.json").read_text()))
    src = make("hlcompany", title_prefixes={"[HL만도]": "HL만도", "[HL Klemove]": "HL클레무브"})
    async with Http(min_interval=0) as http:
        out = await src.fetch(http)
    assert out and all(p.company in {"HL만도", "HL클레무브"} for p in out)
    assert len(out) == 7  # HL만도 4 + HL Klemove 3


async def test_error_body_raises(robots):
    robots.post(API).respond(400, json={"code": "NotFoundPostedDesignException"})
    async with Http(min_interval=0, retries=0) as http:
        with pytest.raises(SourceError):
            await make("satreci").fetch(http)


async def test_html_response_raises(robots):
    robots.post(API).respond(200, html="<html>maintenance</html>")
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await make("mobis").fetch(http)
