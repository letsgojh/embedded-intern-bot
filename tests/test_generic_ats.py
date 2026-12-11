"""Greenhouse / Lever / SmartRecruiters 공용 어댑터 (외국계 회사용)."""
import json
from pathlib import Path

import pytest
import respx

from bot.config import Settings, SourceConfig
from bot.http import Http, RobotsDisallowed, SourceError
from bot.sources.ats.greenhouse import GreenhouseSource
from bot.sources.ats.lever import LeverSource
from bot.sources.ats.smartrecruiters import SmartRecruitersSource

FX = Path("tests/fixtures")


@pytest.fixture
def mock():
    with respx.mock(assert_all_called=False) as m:
        m.get("https://boards-api.greenhouse.io/robots.txt").respond(200, text="User-agent: *\nDisallow: /embed/\n")
        m.get("https://api.lever.co/robots.txt").respond(200, text="User-agent: *\nAllow: /\n")
        m.get("https://api.smartrecruiters.com/robots.txt").respond(
            200, text="User-agent: LinkedInBot\nAllow: /v1/companies/\nUser-agent: *\nDisallow: /\n")
        yield m


async def test_greenhouse(mock):
    mock.get("https://boards-api.greenhouse.io/v1/boards/anthropic/jobs").respond(
        200, json=json.loads((FX / "greenhouse/board.json").read_text()))
    src = GreenhouseSource(SourceConfig(name="gh", kind="greenhouse", company="X", board="anthropic"), Settings())
    async with Http(min_interval=0) as http:
        out = await src.fetch(http)
    assert len(out) == 5
    assert out[0].url == "https://job-boards.greenhouse.io/anthropic/jobs/5456619008"
    assert out[0].title == "3P Revenue Accounting & Reporting"


async def test_greenhouse_location_filter(mock):
    mock.get("https://boards-api.greenhouse.io/v1/boards/anthropic/jobs").respond(
        200, json=json.loads((FX / "greenhouse/board.json").read_text()))
    src = GreenhouseSource(SourceConfig(name="gh", kind="greenhouse", board="anthropic", location_regex="Korea|Seoul"), Settings())
    async with Http(min_interval=0) as http:
        out = await src.fetch(http)
    assert [p.location for p in out] == ["Seoul, South Korea"]


async def test_greenhouse_bad_json(mock):
    mock.get("https://boards-api.greenhouse.io/v1/boards/x/jobs").respond(200, json={"status": 404})
    src = GreenhouseSource(SourceConfig(name="gh", kind="greenhouse", board="x"), Settings())
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await src.fetch(http)


async def test_lever(mock):
    mock.get("https://api.lever.co/v0/postings/palantir").respond(
        200, json=json.loads((FX / "lever/postings.json").read_text()))
    src = LeverSource(SourceConfig(name="lv", kind="lever", company="P", site="palantir", location_regex="Korea|Seoul"), Settings())
    async with Http(min_interval=0) as http:
        out = await src.fetch(http)
    assert len(out) == 1 and out[0].url.startswith("https://jobs.lever.co/palantir/")
    assert out[0].posted_at is not None


async def test_smartrecruiters_blocked_by_robots(mock):
    src = SmartRecruitersSource(SourceConfig(name="sr", kind="smartrecruiters", company_id="AUMOVIO"), Settings())
    async with Http(min_interval=0) as http:
        with pytest.raises(RobotsDisallowed):
            await src.fetch(http)


def test_smartrecruiters_parse():
    from bot.sources.ats.smartrecruiters import parse_postings
    out = parse_postings(json.loads((FX / "smartrecruiters/postings.json").read_text()), "AUMOVIO", "AUMOVIO Korea", "sr")
    assert out[0].title == "Embedded Software Intern"
    assert out[0].url == "https://jobs.smartrecruiters.com/AUMOVIO/744000100000001"
    assert out[0].location == "Seongnam-si, kr"
