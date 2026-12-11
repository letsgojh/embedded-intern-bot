import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.sources.ats.aumovio import API, AumovioSource

FX = Path("tests/fixtures/aumovio")


def make():
    return AumovioSource(SourceConfig(name="aumovio", kind="aumovio", company="AUMOVIO Korea",
                                      country="Korea, Republic of"), Settings())


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get("https://jobs.aumovio.com/robots.txt").respond(200, text="")
        yield m


async def test_paginates_and_filters_country(mock):
    route = mock.post(API).mock(side_effect=[
        respx.MockResponse(200, json=json.loads((FX / "page1.json").read_text())),
        respx.MockResponse(200, json=json.loads((FX / "page2.json").read_text())),
    ])
    async with Http(min_interval=0) as http:
        out = await make().fetch(http)
    assert route.call_count == 2
    form = parse_qs(route.calls[1].request.content.decode())
    assert form["tx_conjobs_api[currentPage]"] == ["2"]
    assert len(out) == 7 + 3
    p = next(x for x in out if x.title.startswith("System Engineer - CVC"))
    assert p.location == "Seongnam-si"
    assert "?" not in p.url and p.url.startswith("https://jobs.aumovio.com/en/detail-page/job-detail/")
    assert p.posted_at is not None


async def test_unexpected_raises(mock):
    mock.post(API).respond(200, json={"oops": 1})
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await make().fetch(http)
