"""출처 간 중복 제거: URL id + 회사·제목 유사도(rapidfuzz ≥ 90).

유사도 비교는 **서로 다른 출처**끼리만 한다. 같은 출처 안에서는 id(URL)가 다르면 다른 공고다
(예: 같은 회사의 11월/12월 월간 채용, 같은 라운드의 SW/HW 직무).
숫자(연도·월·기수)가 다르면 유사도가 높아도 다른 공고로 본다.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from rapidfuzz import fuzz

from bot.models import Posting

THRESHOLD = 90
_NON_WORD = re.compile(r"[^\w]+")
_DIGITS = re.compile(r"\d+")


def _norm(company: str | None, title: str) -> str:
    text = f"{company or ''} {title}".lower()
    words = _NON_WORD.sub(" ", text).split()
    out: list[str] = []
    for w in words:  # 회사명이 제목에도 있으면 한 번만
        if w not in out:
            out.append(w)
    return " ".join(out)


def _similar(a: str, b: str) -> bool:
    if set(_DIGITS.findall(a)) != set(_DIGITS.findall(b)):
        return False
    return fuzz.token_sort_ratio(a, b) >= THRESHOLD


def _source_key(source: str | None) -> str:
    # "saramin (Powered by 취업 사람인)" → "saramin"
    return (source or "").split(" (")[0]


def dedupe(postings: list[Posting], seen: Mapping[str, Mapping[str, Any]]) -> list[Posting]:
    keys: list[tuple[str, str]] = [
        (_source_key(v.get("source")), _norm(v.get("company"), v.get("title", ""))) for v in seen.values()
    ]
    ids: set[str] = set(seen)
    out: list[Posting] = []
    for p in postings:
        if p.id in ids:
            continue
        src, key = _source_key(p.source), _norm(p.company, p.title)
        if any(s != src and _similar(key, k) for s, k in keys):
            continue
        ids.add(p.id)
        keys.append((src, key))
        out.append(p)
    return out
