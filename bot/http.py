"""httpx 기반 비동기 HTTP: 호스트별 요청 간격, 재시도, robots.txt 준수."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from collections import defaultdict
from typing import Any
from urllib.parse import urlsplit

import httpx
from protego import Protego

log = logging.getLogger(__name__)

REPO_URL = os.environ.get("BOT_REPO_URL", "https://github.com/letsgojh/embedded-intern-bot")
USER_AGENT = f"EmbeddedInternBot/1.0 (+{REPO_URL})"
ROBOTS_AGENT = "EmbeddedInternBot"
RETRY_STATUS = {429, 500, 502, 503, 504}


async def _sleep(seconds: float) -> None:  # 테스트에서 교체
    await asyncio.sleep(seconds)


def _now() -> float:  # 테스트에서 교체
    return time.monotonic()


def redact(url: str) -> str:
    """로그·예외용 URL. 웹후크/키 등 비밀값이 들어갈 수 있는 부분을 가린다."""
    if "/webhooks/" in url:
        return "<discord-webhook>"
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"


class SourceError(Exception):
    """출처 수집 실패 (HTTP 오류, 예상과 다른 응답 등)."""


class RobotsDisallowed(SourceError):
    """robots.txt가 해당 경로를 허용하지 않음."""


class Http:
    def __init__(self, min_interval: float = 1.0, timeout: float = 20.0, retries: int = 3):
        self.min_interval = min_interval
        self.retries = retries
        self._client = httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8"},
            timeout=timeout,
            follow_redirects=True,
        )
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._last: dict[str, float] = {}
        self._robots: dict[str, Protego | None] = {}
        self._robots_lock: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def __aenter__(self) -> "Http":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self._client.aclose()

    # --- robots.txt ---
    async def _robots_for(self, origin: str) -> Protego | None:
        """None이면 호스트 전체 차단(5xx/연결 실패)."""
        async with self._robots_lock[origin]:
            if origin in self._robots:
                return self._robots[origin]
            try:
                r = await self._send("GET", f"{origin}/robots.txt", retry=False)
                if r.status_code >= 500:
                    parsed = None
                elif r.status_code >= 400:
                    parsed = Protego.parse("")  # RFC 9309: 4xx → 제한 없음
                else:
                    parsed = Protego.parse(r.text)
            except httpx.HTTPError as e:
                log.warning("robots.txt fetch failed for %s: %s", origin, type(e).__name__)
                parsed = None
            self._robots[origin] = parsed
            return parsed

    async def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        rp = await self._robots_for(f"{parts.scheme}://{parts.netloc}")
        return rp is not None and rp.can_fetch(url, ROBOTS_AGENT)

    # --- 요청 ---
    async def _send(self, method: str, url: str, retry: bool = True, **kw: Any) -> httpx.Response:
        host = urlsplit(url).netloc
        attempts = (self.retries + 1) if retry else 1
        last_exc: Exception | None = None
        for attempt in range(attempts):
            async with self._locks[host]:
                last = self._last.get(host)
                if last is not None and self.min_interval > 0:
                    wait = last + self.min_interval - _now()
                    if wait > 0:
                        await _sleep(wait)
                try:
                    r = await self._client.request(method, url, **kw)
                    last_exc = None
                except httpx.TransportError as e:
                    r = None
                    last_exc = e
                finally:
                    self._last[host] = _now()
            if r is not None and r.status_code not in RETRY_STATUS:
                return r
            if attempt == attempts - 1:
                break
            delay = 2.0 ** attempt
            if r is not None and r.headers.get("Retry-After", "").replace(".", "", 1).isdigit():
                delay = min(float(r.headers["Retry-After"]), 60.0)
            await _sleep(delay)
        if r is not None:
            return r
        raise SourceError(f"{method} {redact(url)}: {type(last_exc).__name__}") from None

    async def request(
        self, method: str, url: str, *, check_robots: bool = True, retry: bool = True,
        raise_for_status: bool = True, **kw: Any,
    ) -> httpx.Response:
        if check_robots and not await self.allowed(url):
            raise RobotsDisallowed(f"robots.txt disallows {redact(url)}")
        r = await self._send(method, url, retry=retry, **kw)
        if raise_for_status and r.status_code >= 400:
            raise SourceError(f"{method} {redact(url)} → HTTP {r.status_code}")
        return r

    async def get(self, url: str, **kw: Any) -> httpx.Response:
        return await self.request("GET", url, **kw)

    async def post(self, url: str, **kw: Any) -> httpx.Response:
        return await self.request("POST", url, **kw)

    @staticmethod
    def _json(r: httpx.Response) -> Any:
        ctype = r.headers.get("content-type", "")
        body = r.text.lstrip()
        if "json" not in ctype and not re.match(r"[\[{]", body):
            raise SourceError(f"expected JSON from {redact(str(r.url))}, got {ctype or 'unknown'}")
        try:
            return json.loads(body)
        except ValueError as e:
            raise SourceError(f"invalid JSON from {redact(str(r.url))}: {e}") from None

    async def get_json(self, url: str, **kw: Any) -> Any:
        return self._json(await self.get(url, **kw))

    async def post_json(self, url: str, **kw: Any) -> Any:
        return self._json(await self.post(url, **kw))
