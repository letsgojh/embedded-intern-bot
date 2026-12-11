"""키워드 기반 필터·분류 (config/keywords.yaml)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from bot.models import Posting, PostingType

_PLAIN_ASCII = re.compile(r"[A-Za-z0-9 ]+")
_TYPE_ORDER: tuple[PostingType, ...] = ("intern", "activity", "newgrad")


def _compile(pattern: str) -> re.Pattern[str]:
    pattern = str(pattern)
    if _PLAIN_ASCII.fullmatch(pattern):
        pattern = rf"(?<![A-Za-z0-9]){re.escape(pattern)}(?![A-Za-z0-9])"
    else:
        # 영문 단어로 시작/끝나는 정규식에도 영문 단어 경계를 적용
        if re.match(r"[A-Za-z]", pattern):
            pattern = r"(?<![A-Za-z0-9])(?:" + pattern + ")"
        if re.search(r"[A-Za-z?)]$", pattern) and not pattern.startswith("^"):
            pattern = pattern + r"(?![A-Za-z0-9])"
    return re.compile(pattern, re.IGNORECASE)


@dataclass(frozen=True)
class Verdict:
    passed: bool
    type: PostingType
    reason: str = ""


@dataclass
class Keywords:
    topic: list[re.Pattern[str]]
    types: dict[str, list[re.Pattern[str]]]
    exclude: list[re.Pattern[str]]

    @classmethod
    def load(cls, path: Path) -> "Keywords":
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        return cls(
            topic=[_compile(p) for p in data.get("topic") or []],
            types={t: [_compile(p) for p in (data.get("types") or {}).get(t) or []] for t in _TYPE_ORDER},
            exclude=[_compile(p) for p in data.get("exclude") or []],
        )

    def classify(self, p: Posting) -> PostingType:
        text = f"{p.title} {p.category}"
        for t in _TYPE_ORDER:
            if any(r.search(text) for r in self.types[t]):
                return t
        return "other"

    def evaluate(self, p: Posting, topic_filter: bool = True) -> Verdict:
        ptype = self.classify(p)
        for r in self.exclude:
            if r.search(p.title):
                return Verdict(False, ptype, f"exclude:{r.pattern}")
        if topic_filter:
            text = f"{p.title} {p.raw_snippet} {p.category}"
            if not any(r.search(text) for r in self.topic):
                return Verdict(False, ptype, "topic:none")
        elif ptype == "other":
            return Verdict(False, ptype, "topic_filter off and no type keyword")
        return Verdict(True, ptype)
