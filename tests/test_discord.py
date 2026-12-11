import json
from datetime import datetime

import httpx
import pytest
import respx

from bot.http import Http
from bot.models import KST, Posting
from bot.notify.discord import COLORS, DiscordNotifier, build_embed

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=KST)
HOOK = "https://discord.com/api/webhooks/123/SECRET-TOKEN"


@pytest.fixture(autouse=True)
def fast(monkeypatch):
    async def fake_sleep(s):
        pass

    monkeypatch.setattr("bot.http._sleep", fake_sleep)
    monkeypatch.setattr("bot.notify.discord._sleep", fake_sleep)


def P(i=0, **kw):
    base = dict(source="ats:recruiter:mobis", company="현대모비스", title=f"임베디드 인턴 {i}",
                url=f"https://ex.com/{i}", type="intern",
                deadline=datetime(2026, 12, 18, 23, 59, 59, tzinfo=KST))
    base.update(kw)
    return Posting(**base)


def test_build_embed_fields():
    e = build_embed(P(), NOW)
    assert e["title"] == "임베디드 인턴 0" and e["url"] == "https://ex.com/0"
    assert e["color"] == COLORS["intern"]
    fields = {f["name"]: f["value"] for f in e["fields"]}
    assert fields["회사"] == "현대모비스"
    assert fields["유형"] == "인턴"
    assert fields["마감"] == "2026-12-18 (D-7)"
    assert fields["출처"] == "ats:recruiter:mobis"
    assert "수집" in e["footer"]["text"]


def test_build_embed_rolling_and_unknown():
    assert {f["name"]: f["value"] for f in build_embed(P(deadline=None, rolling=True), NOW)["fields"]}["마감"] == "상시"
    assert {f["name"]: f["value"] for f in build_embed(P(deadline=None), NOW)["fields"]}["마감"] == "미정"


def test_build_embed_truncates():
    e = build_embed(P(title="가" * 400, company="나" * 2000), NOW)
    assert len(e["title"]) <= 256
    assert all(len(f["value"]) <= 1024 for f in e["fields"])


@respx.mock
async def test_batches_of_ten():
    route = respx.post(HOOK).respond(204)
    async with Http(min_interval=0) as http:
        n = DiscordNotifier({"intern": HOOK}, http)
        await n.send_postings("intern", [P(i) for i in range(23)], NOW)
    sizes = [len(json.loads(c.request.content)["embeds"]) for c in route.calls]
    assert sizes == [10, 10, 3]


@respx.mock
async def test_retry_after_429():
    route = respx.post(HOOK).mock(side_effect=[
        httpx.Response(429, json={"retry_after": 0.01}, headers={"Retry-After": "0.01"}),
        httpx.Response(204),
    ])
    async with Http(min_interval=0) as http:
        await DiscordNotifier({"intern": HOOK}, http).send_postings("intern", [P()], NOW)
    assert route.call_count == 2


@respx.mock
async def test_missing_webhook_skips_channel():
    log_hook = "https://discord.com/api/webhooks/9/LOG"
    log_route = respx.post(log_hook).respond(204)
    async with Http(min_interval=0) as http:
        n = DiscordNotifier({"intern": None, "log": log_hook}, http)
        sent = await n.send_postings("intern", [P()], NOW)
    assert sent == 0
    assert n.warnings and "intern" in n.warnings[0]


@respx.mock
async def test_error_does_not_leak_webhook():
    respx.post(HOOK).respond(401, json={"message": "Invalid Webhook Token"})
    async with Http(min_interval=0) as http:
        n = DiscordNotifier({"intern": HOOK}, http)
        with pytest.raises(Exception) as ei:
            await n.send_postings("intern", [P()], NOW)
    assert "SECRET-TOKEN" not in str(ei.value) and "123" not in str(ei.value)


@respx.mock
async def test_reminder_embed():
    route = respx.post(HOOK).respond(204)
    async with Http(min_interval=0) as http:
        await DiscordNotifier({"deadline": HOOK}, http).send_reminders([(P(), "D-3")], NOW)
    body = json.loads(route.calls[0].request.content)
    assert body["embeds"][0]["color"] == COLORS["reminder"]
    assert body["embeds"][0]["title"].startswith("[D-3]")


@respx.mock
async def test_partial_failure_reports_delivered_count():
    # I1: 두 번째 묶음이 5xx로 실패해도 첫 묶음 10건은 전송된 것으로 보고
    from bot.notify.discord import PartialSendError
    respx.post(HOOK).mock(side_effect=[httpx.Response(204)] + [httpx.Response(503)] * 5)
    async with Http(min_interval=0) as http:
        n = DiscordNotifier({"intern": HOOK}, http)
        with pytest.raises(PartialSendError) as ei:
            await n.send_postings("intern", [P(i) for i in range(15)], NOW)
    assert ei.value.sent == 10


@respx.mock
async def test_bad_embed_does_not_block_channel():
    # I1: 400이면 한 건씩 재시도하고, 거부된 건만 건너뛴다(처리된 것으로 집계)
    def handler(request):
        body = json.loads(request.content)
        if any("BAD" in e["title"] for e in body["embeds"]):
            return httpx.Response(400, json={"message": "Invalid Form Body"})
        return httpx.Response(204)
    route = respx.post(HOOK).mock(side_effect=handler)
    items = [P(0), P(1, title="BAD 임베디드 인턴"), P(2)]
    async with Http(min_interval=0) as http:
        n = DiscordNotifier({"intern": HOOK}, http)
        handled = await n.send_postings("intern", items, NOW)
    assert handled == 3
    delivered = [e["title"] for c in route.calls if c.response.status_code == 204
                 for e in json.loads(c.request.content)["embeds"]]
    assert delivered == ["임베디드 인턴 0", "임베디드 인턴 2"]
    assert any("BAD" in w for w in n.warnings)


def test_non_http_url_omitted_from_embed():
    e = build_embed(P(url="javascript:void(0)"), NOW)
    assert "url" not in e
