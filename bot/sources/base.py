"""출처 어댑터 인터페이스와 레지스트리."""
from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from bot.config import Settings, SourceConfig
from bot.models import Posting

if TYPE_CHECKING:
    from bot.http import Http

REGISTRY: dict[str, type["Source"]] = {}


def register(kind: str):
    def deco(cls: type["Source"]) -> type["Source"]:
        cls.kind = kind
        REGISTRY[kind] = cls
        return cls

    return deco


class Source:
    kind: ClassVar[str] = ""

    def __init__(self, cfg: SourceConfig, settings: Settings):
        self.cfg = cfg
        self.settings = settings

    @property
    def name(self) -> str:
        return self.cfg.name

    @property
    def topic_filter(self) -> bool:
        return self.cfg.topic_filter

    def opt(self, key: str, default=None):
        return self.cfg.extra.get(key, default)

    async def fetch(self, http: "Http") -> list[Posting]:  # pragma: no cover - 인터페이스
        raise NotImplementedError
