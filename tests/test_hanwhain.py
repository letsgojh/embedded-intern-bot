import json
from datetime import datetime
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST
from bot.sources.ats.hanwhain import API, HanwhainSource

FX = Path("tests/fixtures/hanwhain")


def make():
    return HanwhainSource(SourceConfig(name="hanwhain:systems", kind="hanwhain", company="한화시스템",
                                       sd_seq=[215, 328]), Settings())


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get("https://hwadm.hanwhain.com/robots.txt").respond(403)
        yield m


async def test_parse(mock):
    route = mock.post(API).respond(200, json=json.loads((FX / "systems.json").read_text()))
    async with Http(min_interval=0) as http:
        out = await make().fetch(http)
    assert json.loads(route.calls[0].request.content)["sdSeqList"] == [215, 328]
    assert len(out) == 5
    p = out[0]
    assert p.title == "한화시스템 유무인복합체계 개발 분야 경력사원 채용"
    assert p.url == "https://www.hanwhain.com/portal/apply/recruit/detail?rtSeq=20225"
    assert p.deadline == datetime(2026, 12, 13, 23, 59, tzinfo=KST)
    assert p.category == "한화시스템/방산"


async def test_failure_flag_raises(mock):
    mock.post(API).respond(200, json={"success": False, "code": "E", "message": "x", "data": None})
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await make().fetch(http)
