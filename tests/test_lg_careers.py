import json
from datetime import datetime
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST
from bot.sources.ats.lg_careers import API, LgCareersSource

FX = Path("tests/fixtures/lg_careers")


def make():
    return LgCareersSource(SourceConfig(name="lg:magna", kind="lg_careers", company="LG마그나",
                                        company_codes=["MAGNA"]), Settings())


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get("https://api.careers.lg.com/robots.txt").respond(401)
        yield m


async def test_parse(mock):
    route = mock.post(API).respond(200, json=json.loads((FX / "magna.json").read_text()))
    async with Http(min_interval=0) as http:
        out = await make().fetch(http)
    assert json.loads(route.calls[0].request.content)["companyCodeList"] == ["MAGNA"]
    assert len(out) == 5
    p = out[0]
    assert p.title == "LG마그나 채용비연계형 인턴사원 모집 (R&D_모터 전자기설계)"
    assert p.url == "https://careers.lg.com/apply/detail?id=1002498"
    assert p.deadline == datetime(2026, 12, 20, 18, 0, tzinfo=KST)
    assert "인턴" in p.category and p.location == "인천광역시"


async def test_bad_response(mock):
    mock.post(API).respond(200, json={"status": "FAIL", "data": None})
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await make().fetch(http)
