import json
from datetime import datetime
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST
from bot.sources.ats.eightfold import EightfoldSource

FX = Path("tests/fixtures/eightfold")
BASE = "https://careers.qualcomm.com"


def make(base=BASE, domain="qualcomm.com"):
    cfg = SourceConfig(name="eightfold:x", kind="eightfold", company="퀄컴코리아", base_url=base, domain=domain, location="Korea")
    return EightfoldSource(cfg, Settings())


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get(f"{BASE}/robots.txt").respond(200, text="User-agent: *\nDisallow: /\nAllow: /api/pcsx\n")
        yield m


async def test_paginates_and_parses(mock):
    route = mock.get(f"{BASE}/api/pcsx/search").mock(side_effect=[
        respx.MockResponse(200, json=json.loads((FX / "qualcomm_p0.json").read_text())),
        respx.MockResponse(200, json=json.loads((FX / "qualcomm_p1.json").read_text())),
    ])
    async with Http(min_interval=0) as http:
        out = await make().fetch(http)
    assert len(out) == 19 and route.call_count == 2
    assert route.calls[1].request.url.params["start"] == "10"
    p = next(x for x in out if "Welcome New Grade" in x.title)
    assert p.url == f"{BASE}/careers/job/446718363393"
    assert p.location == "Gyeonggi-do,KR"
    assert p.posted_at == datetime.fromtimestamp(1794182400, KST)
    assert p.deadline is None


async def test_unexpected_json_raises(mock):
    mock.get(f"{BASE}/api/pcsx/search").respond(200, json={"error": "Not authorized"})
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await make().fetch(http)
