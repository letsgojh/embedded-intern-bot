import httpx
import pytest
import respx

from bot.http import Http, RobotsDisallowed, SourceError


@pytest.fixture
def fast(monkeypatch):
    sleeps = []

    async def fake_sleep(s):
        sleeps.append(s)

    monkeypatch.setattr("bot.http._sleep", fake_sleep)
    return sleeps


@respx.mock
async def test_robots_disallow_raises(fast):
    respx.get("https://a.com/robots.txt").respond(200, text="User-agent: *\nDisallow: /api\n")
    async with Http(min_interval=0) as http:
        with pytest.raises(RobotsDisallowed):
            await http.get("https://a.com/api/jobs")


@respx.mock
async def test_robots_404_allows(fast):
    respx.get("https://a.com/robots.txt").respond(404)
    route = respx.get("https://a.com/api/jobs").respond(200, json={"ok": 1})
    async with Http(min_interval=0) as http:
        assert await http.get_json("https://a.com/api/jobs") == {"ok": 1}
    assert route.called


@respx.mock
async def test_robots_5xx_blocks_host(fast):
    respx.get("https://a.com/robots.txt").respond(503)
    async with Http(min_interval=0) as http:
        with pytest.raises(RobotsDisallowed):
            await http.get("https://a.com/jobs")


@respx.mock
async def test_longest_match_wins(fast):
    respx.get("https://a.com/robots.txt").respond(200, text="User-agent: *\nAllow: /\nDisallow: /api/\n")
    async with Http(min_interval=0) as http:
        with pytest.raises(RobotsDisallowed):
            await http.get("https://a.com/api/x")


@respx.mock
async def test_per_host_interval(monkeypatch):
    clock = {"t": 100.0}
    waits = []

    async def fake_sleep(s):
        waits.append(s)
        clock["t"] += s

    monkeypatch.setattr("bot.http._sleep", fake_sleep)
    monkeypatch.setattr("bot.http._now", lambda: clock["t"])
    respx.get("https://a.com/robots.txt").respond(404)
    respx.get("https://a.com/x").respond(200)
    async with Http(min_interval=1.0) as http:
        await http.get("https://a.com/x")
        await http.get("https://a.com/x")
    # robots + 2 requests on same host → at least 2 waits of ~1s
    assert sum(1 for w in waits if w >= 0.99) >= 2


@respx.mock
async def test_retry_on_503(fast):
    respx.get("https://a.com/robots.txt").respond(404)
    route = respx.get("https://a.com/x").mock(
        side_effect=[httpx.Response(503), httpx.Response(503), httpx.Response(200, text="ok")]
    )
    async with Http(min_interval=0) as http:
        r = await http.get("https://a.com/x")
    assert r.text == "ok" and route.call_count == 3


@respx.mock
async def test_gives_up_after_retries(fast):
    respx.get("https://a.com/robots.txt").respond(404)
    respx.get("https://a.com/x").respond(500)
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await http.get("https://a.com/x")


@respx.mock
async def test_html_for_json_raises(fast):
    respx.get("https://a.com/robots.txt").respond(404)
    respx.get("https://a.com/api").respond(200, html="<html>blocked</html>")
    async with Http(min_interval=0) as http:
        with pytest.raises(SourceError):
            await http.get_json("https://a.com/api")


@respx.mock
async def test_user_agent_sent(fast):
    respx.get("https://a.com/robots.txt").respond(404)
    route = respx.get("https://a.com/x").respond(200)
    async with Http(min_interval=0) as http:
        await http.get("https://a.com/x")
    assert route.calls[0].request.headers["user-agent"].startswith("EmbeddedInternBot/1.0 (+https://github.com/")


@respx.mock
async def test_skip_robots_for_webhooks(fast):
    route = respx.post("https://discord.com/api/webhooks/1/abc").respond(204)
    async with Http(min_interval=0) as http:
        await http.post("https://discord.com/api/webhooks/1/abc", json={}, check_robots=False, retry=False)
    assert route.called


@respx.mock
async def test_robots_network_error_blocks_and_is_cached(fast):
    robots = respx.get("https://a.com/robots.txt").mock(side_effect=httpx.ConnectError("down"))
    async with Http(min_interval=0) as http:
        for _ in range(2):
            with pytest.raises(RobotsDisallowed):
                await http.get("https://a.com/x")
    assert robots.call_count == 1
