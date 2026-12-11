import json
from datetime import datetime
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, SourceError
from bot.models import KST
from bot.sources.ats.oracle_hcm import OracleHcmSource

FX = Path("tests/fixtures/oracle_hcm")
HOST = "https://edbz.fa.us2.oraclecloud.com"


def make():
    cfg = SourceConfig(name="oracle:ti", kind="oracle_hcm", company="TI", host=HOST, site_number="CX",
                       location_id="300000000361535", job_url="https://careers.ti.com/en/sites/CX/job/{id}")
    return OracleHcmSource(cfg, Settings())


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get(f"{HOST}/robots.txt").respond(404)
        yield m


async def test_parse_ti(mock):
    route = mock.get(url__startswith=f"{HOST}/hcmRestApi/").respond(200, json=json.loads((FX / "ti.json").read_text()))
    async with Http(min_interval=0) as http:
        out = await make().fetch(http)
    assert len(out) == 7
    assert "siteNumber=CX" in str(route.calls[0].request.url)
    assert "locationId=300000000361535" in str(route.calls[0].request.url)
    p = out[0]
    assert p.title == "Field Quality Engineer"
    assert p.url == "https://careers.ti.com/en/sites/CX/job/25020378"
    assert p.posted_at == datetime(2026, 12, 11, 23, 59, 59, tzinfo=KST)
    assert p.location == "Korea, Republic of"


async def test_bad_payload_raises(mock):
    mock.get(url__startswith=f"{HOST}/hcmRestApi/").respond(200, json={"items": []})
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await make().fetch(http)
