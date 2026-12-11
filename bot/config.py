"""config/*.yaml 로더."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field


class SourceConfig(BaseModel):
    """출처 하나. 어댑터별 옵션은 extra 필드로 그대로 전달된다."""

    model_config = ConfigDict(extra="allow")

    name: str
    kind: str
    enabled: bool = True
    disabled_reason: str = ""
    requires_env: list[str] = Field(default_factory=list)
    topic_filter: bool = True
    company: str | None = None

    @property
    def extra(self) -> dict[str, Any]:
        return dict(self.model_extra or {})


class Settings(BaseModel):
    send_other: bool = False
    min_interval_seconds: float = 1.0
    failure_warn_threshold: int = 3
    source_timeout_seconds: float = 240.0
    search_keywords: list[str] = Field(default_factory=list)
    sources: list[SourceConfig] = Field(default_factory=list)


def _yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_settings(config_dir: Path) -> Settings:
    d = Path(config_dir)
    base = _yaml(d / "settings.yaml")
    sources = list(base.pop("sources", None) or [])
    sources += _yaml(d / "companies.yaml").get("companies") or []
    sources += _yaml(d / "boards.yaml").get("boards") or []
    return Settings(**base, sources=sources)
