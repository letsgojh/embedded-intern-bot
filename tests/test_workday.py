import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST
from bot.sources.ats.workday import WorkdaySource, parse_posted_on

FX = Path("tests/fixtures/workday")
HOST = "https://nxp.myworkdayjobs.com"
API = f"{HOST}/wday/cxs/nxp/careers/jobs"


def make():
    cfg = SourceConfig(name="workday:nxp", kind="workday", company="NXP", host=HOST, tenant="nxp", site="careers",
                       facets={"Location_Country": ["7a5a2aadf9d34086a2bfbfd408bc28da"]})
    return WorkdaySource(cfg, Settings())


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get(f"{HOST}/robots.txt").respond(200, text="User-agent: *\nAllow: /careers/\nDisallow: /refreshFacet/\n")
        yield m


async def test_parse_nxp(mock):
    route = mock.post(API).respond(200, json=json.loads((FX / "nxp.json").read_text()))
    async with Http(min_interval=0) as http:
        out = await make().fetch(http)
    assert len(out) == 6
    body = json.loads(route.calls[0].request.content)
    assert body["appliedFacets"] == {"Location_Country": ["7a5a2aadf9d34086a2bfbfd408bc28da"]}
    p = out[0]
    assert p.title == "Application Engineer"
    assert p.url == f"{HOST}/careers/job/Seoul-Jung-gu/Application-Engineer_R-10066500-1"
    assert p.location == "Seoul (Jung-gu)"


def test_parse_posted_on():
    now = datetime(2026, 12, 12, 9, 0, tzinfo=KST)
    assert parse_posted_on("Posted Today", now).date() == now.date()
    assert parse_posted_on("Posted Yesterday", now).date() == (now - timedelta(days=1)).date()
    assert parse_posted_on("Posted 9 Days Ago", now).date() == (now - timedelta(days=9)).date()
    assert parse_posted_on("Posted 30+ Days Ago", now).date() == (now - timedelta(days=30)).date()
    assert parse_posted_on(None, now) is None


async def test_missing_postings_raises(mock):
    mock.post(API).respond(200, json={"errorCode": "x"})
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await make().fetch(http)
