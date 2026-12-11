"""알림 채널 (디스코드 / 콘솔)."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol

from bot.models import Posting

CHANNELS = ("intern", "activity", "deadline", "log")
TYPE_LABEL = {"intern": "인턴", "activity": "대외활동", "newgrad": "신입", "other": "기타"}


class Notifier(Protocol):
    warnings: list[str]

    async def send_postings(self, channel: str, postings: list[Posting], now: datetime) -> int: ...

    async def send_reminders(self, items: list[tuple[Posting, str]], now: datetime) -> int: ...

    async def send_log(self, text: str, embeds: list[dict] | None = None) -> None: ...
