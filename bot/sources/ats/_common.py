from __future__ import annotations

import re

from bot.models import Posting


def filter_location(postings: list[Posting], pattern: str | None) -> list[Posting]:
    if not pattern:
        return postings
    rx = re.compile(pattern, re.I)
    return [p for p in postings if p.location and rx.search(p.location)]
