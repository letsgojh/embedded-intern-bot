"""어댑터 모듈을 모두 import해 레지스트리에 등록하고, 설정에서 활성 출처를 만든다."""
from __future__ import annotations

import importlib
import os
import pkgutil

from bot.config import Settings
from bot.sources.base import REGISTRY, Source, register  # noqa: F401


def _import_all() -> None:
    import bot.sources as pkg

    for mod in pkgutil.walk_packages(pkg.__path__, prefix="bot.sources."):
        importlib.import_module(mod.name)


def build_sources(settings: Settings) -> tuple[list[Source], list[tuple[str, str]]]:
    """(활성 출처, [(비활성 출처 이름, 사유)])"""
    _import_all()
    active: list[Source] = []
    disabled: list[tuple[str, str]] = []
    for cfg in settings.sources:
        if not cfg.enabled:
            disabled.append((cfg.name, cfg.disabled_reason or "disabled in config"))
            continue
        missing = [k for k in cfg.requires_env if not os.environ.get(k)]
        if missing:
            disabled.append((cfg.name, f"Secret 미설정: {', '.join(missing)}"))
            continue
        cls = REGISTRY.get(cfg.kind)
        if cls is None:
            disabled.append((cfg.name, f"unknown kind: {cfg.kind}"))
            continue
        active.append(cls(cfg, settings))
    return active, disabled
