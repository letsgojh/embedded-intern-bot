"""디스코드 웹후크 알림: embed 10개씩 묶음, 429 Retry-After 준수."""
from __future__ import annotations

import asyncio
from datetime import datetime

from bot.deadline import d_day
from bot.http import Http, SourceError
from bot.models import KST, Posting
from bot.notify import TYPE_LABEL

COLORS = {
    "intern": 0x3498DB,
    "activity": 0x2ECC71,
    "newgrad": 0x9B59B6,
    "other": 0x95A5A6,
    "reminder": 0xE74C3C,
    "log": 0x607D8B,
    "warn": 0xF1C40F,
}
MAX_EMBEDS = 10
MAX_ATTEMPTS = 5


async def _sleep(seconds: float) -> None:  # 테스트에서 교체
    await asyncio.sleep(seconds)


class NotifyError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class PartialSendError(NotifyError):
    """묶음 전송 중 실패. sent = 그 전까지 처리(전송 또는 영구 거부)된 개수."""

    def __init__(self, sent: int, message: str):
        super().__init__(message)
        self.sent = sent


def _cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def deadline_text(p: Posting, now: datetime) -> str:
    if p.deadline is None:
        return "상시" if p.rolling else "미정"
    dl = p.deadline.astimezone(KST)
    n = d_day(dl, now)
    tag = "D-Day" if n == 0 else (f"D-{n}" if n > 0 else "마감")
    return f"{dl:%Y-%m-%d} ({tag})"


def build_embed(p: Posting, now: datetime, prefix: str = "", color: int | None = None) -> dict:
    embed = {
        "title": _cut(f"{prefix}{p.title}", 256),
        "color": COLORS[p.type] if color is None else color,
        "fields": [
            {"name": "회사", "value": _cut(p.company or "-", 1024), "inline": True},
            {"name": "유형", "value": TYPE_LABEL[p.type], "inline": True},
            {"name": "마감", "value": deadline_text(p, now), "inline": True},
            {"name": "출처", "value": _cut(p.source, 1024), "inline": True},
        ],
        "footer": {"text": f"수집 {now.astimezone(KST):%Y-%m-%d %H:%M} KST"},
    }
    if p.url.startswith(("http://", "https://")):  # 디스코드는 http(s)가 아닌 url을 400으로 거부
        embed["url"] = p.url
    return embed


class DiscordNotifier:
    def __init__(self, webhooks: dict[str, str | None], http: Http):
        self.webhooks = webhooks
        self.http = http
        self.warnings: list[str] = []

    async def _post(self, channel: str, payload: dict) -> bool:
        url = self.webhooks.get(channel)
        if not url:
            msg = f"DISCORD_WEBHOOK_{channel.upper()} 미설정: {channel} 채널 전송 건너뜀"
            if msg not in self.warnings:
                self.warnings.append(msg)
            return False
        for _ in range(MAX_ATTEMPTS):
            r = await self.http.post(url, json=payload, check_robots=False, retry=False, raise_for_status=False)
            if r.status_code == 429:
                wait = r.headers.get("Retry-After")
                try:
                    delay = float(wait) if wait else float(r.json().get("retry_after", 1))
                except (ValueError, TypeError):
                    delay = 1.0
                await _sleep(min(delay, 60.0) + 0.05)
                continue
            if r.status_code >= 400:
                raise NotifyError(f"discord {channel} webhook → HTTP {r.status_code}", r.status_code)
            return True
        raise NotifyError(f"discord {channel} webhook: rate limited {MAX_ATTEMPTS} times")

    async def _send_embeds(self, channel: str, embeds: list[dict], content: str | None = None) -> int:
        """처리한(전송했거나 디스코드가 영구 거부한) embed 개수를 반환. 중간 실패 시 PartialSendError."""
        handled = 0
        for i in range(0, len(embeds), MAX_EMBEDS):
            chunk = embeds[i : i + MAX_EMBEDS]
            try:
                if not await self._post(channel, self._payload(chunk, content if i == 0 else None)):
                    return handled  # 웹후크 미설정
                handled += len(chunk)
                continue
            except NotifyError as e:
                if e.status != 400:
                    raise PartialSendError(handled, str(e)) from None
            except SourceError as e:
                raise PartialSendError(handled, str(e)) from None
            # 400: 문제 있는 embed만 건너뛰도록 한 건씩 다시 보낸다
            for emb in chunk:
                try:
                    await self._post(channel, self._payload([emb], None))
                except NotifyError as e:
                    if e.status != 400:
                        raise PartialSendError(handled, str(e)) from None
                    self.warnings.append(f"{channel}: 디스코드가 거부한 항목 건너뜀: {emb.get('title', '')[:80]}")
                except SourceError as e:
                    raise PartialSendError(handled, str(e)) from None
                handled += 1
        return handled

    @staticmethod
    def _payload(embeds: list[dict], content: str | None) -> dict:
        payload: dict = {"embeds": embeds, "allowed_mentions": {"parse": []}}
        if content:
            payload["content"] = _cut(content, 2000)
        return payload

    async def send_postings(self, channel: str, postings: list[Posting], now: datetime) -> int:
        return await self._send_embeds(channel, [build_embed(p, now) for p in postings])

    async def send_reminders(self, items: list[tuple[Posting, str]], now: datetime) -> int:
        embeds = [build_embed(p, now, prefix=f"[{stage}] ", color=COLORS["reminder"]) for p, stage in items]
        return await self._send_embeds("deadline", embeds)

    async def send_log(self, text: str, embeds: list[dict] | None = None) -> None:
        if embeds:
            # 메시지당 embed 총 6000자 제한이 있어 요약 embed는 한 메시지에 하나씩
            for i, e in enumerate(embeds):
                await self._send_embeds("log", [e], content=text if i == 0 else None)
        else:
            await self._post("log", {"content": _cut(text, 2000), "allowed_mentions": {"parse": []}})
