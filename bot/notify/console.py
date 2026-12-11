"""--dry-run 용 콘솔 출력."""
from __future__ import annotations

from datetime import datetime

from bot.models import Posting
from bot.notify import TYPE_LABEL
from bot.notify.discord import deadline_text


class ConsoleNotifier:
    def __init__(self, printer=print):
        self.print = printer
        self.warnings: list[str] = []

    async def send_postings(self, channel: str, postings: list[Posting], now: datetime) -> int:
        for p in postings:
            self.print(
                f"[#{channel}] [{TYPE_LABEL[p.type]}] {p.company or '-'} | {p.title} | "
                f"마감 {deadline_text(p, now)} | {p.source}\n    {p.url}"
            )
        return len(postings)

    async def send_reminders(self, items: list[tuple[Posting, str]], now: datetime) -> int:
        for p, stage in items:
            self.print(f"[#deadline] [{stage}] {p.company or '-'} | {p.title} | {p.url}")
        return len(items)

    async def send_log(self, text: str, embeds: list[dict] | None = None) -> None:
        self.print(f"[#log] {text}")
        for e in embeds or []:
            self.print(f"    {e.get('title', '')}: {e.get('description', '')}")
