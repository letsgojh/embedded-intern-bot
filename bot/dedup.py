"""출처 간 중복 제거: URL id + 회사·제목 유사도(rapidfuzz ≥ 90)."""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from rapidfuzz import fuzz

from bot.models import Posting

THRESHOLD = 90
_NON_WORD = re.compile(r"[^\w]+")


def _norm(company: str | None, title: str) -> str:
    text = f"{company or ''} {title}".lower()
    words = _NON_WORD.sub(" ", text).split()
    # 같은 단어가 반복되면(회사명이 제목에도 있는 경우) 한 번만 남김
    out: list[str] = []
    for w in words:
        if w not in out:
            out.append(w)
    return " ".join(out)


def _similar(a: str, b: str) -> bool:
    return fuzz.token_sort_ratio(a, b) >= THRESHOLD


def dedupe(postings: list[Posting], seen: Mapping[str, Mapping[str, Any]]) -> list[Posting]:
    keys = [_norm(v.get("company"), v.get("title", "")) for v in seen.values()]
    ids: set[str] = set(seen)
    out: list[Posting] = []
    for p in postings:
        if p.id in ids:
            continue
        key = _norm(p.company, p.title)
        if any(_similar(key, k) for k in keys):
            continue
        ids.add(p.id)
        keys.append(key)
        out.append(p)
    return out
