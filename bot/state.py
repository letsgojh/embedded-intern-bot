"""state 브랜치에 커밋되는 JSON 상태: seen / postings / health."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from bot.deadline import d_day
from bot.models import Posting

RETENTION_DAYS = 60
REMINDER_STAGES = {3: "D-3", 1: "D-1"}


def _read(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8").strip()
    return json.loads(text) if text else {}


class State:
    def __init__(self, directory: Path, seen: dict, postings: dict, health: dict):
        self.dir = Path(directory)
        self.seen: dict[str, dict[str, Any]] = seen
        self.postings: dict[str, dict[str, Any]] = postings
        self.health: dict[str, dict[str, Any]] = health

    @classmethod
    def load(cls, directory: Path) -> "State":
        d = Path(directory)
        return cls(d, _read(d / "seen.json"), _read(d / "postings.json"), _read(d / "health.json"))

    @property
    def is_empty(self) -> bool:
        return not self.seen

    def save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        for name, data in (("seen", self.seen), ("postings", self.postings), ("health", self.health)):
            (self.dir / f"{name}.json").write_text(
                json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8"
            )

    # --- 보낸 공고 ---
    def mark_sent(self, p: Posting, now: datetime) -> None:
        self.seen[p.id] = {"sent_at": now.isoformat(), "company": p.company, "title": p.title, "source": p.source}

    # --- 마감 추적 ---
    def track(self, p: Posting) -> None:
        if p.deadline is None:
            return
        data = p.model_dump(mode="json")
        prev = self.postings.get(p.id)
        reminded: list[str] = []
        if prev and prev.get("deadline") == data["deadline"]:
            reminded = prev.get("reminded", [])
        data["reminded"] = reminded
        self.postings[p.id] = data

    def due_reminders(self, now: datetime) -> list[tuple[Posting, str]]:
        out: list[tuple[Posting, str]] = []
        for pid, data in self.postings.items():
            if not data.get("deadline"):
                continue
            p = Posting.model_validate({k: v for k, v in data.items() if k != "reminded"})
            stage = REMINDER_STAGES.get(d_day(p.deadline, now))
            if stage and stage not in data.get("reminded", []):
                out.append((p, stage))
        return out

    def mark_reminded(self, pid: str, stage: str) -> None:
        if pid in self.postings:
            self.postings[pid].setdefault("reminded", []).append(stage)

    # --- 출처 상태 ---
    def record_health(self, source: str, ok: bool, now: datetime, error: str = "") -> int:
        h = self.health.setdefault(source, {"consecutive_failures": 0})
        if ok:
            h["consecutive_failures"] = 0
            h["last_ok"] = now.isoformat()
            h.pop("last_error", None)
        else:
            h["consecutive_failures"] = int(h.get("consecutive_failures", 0)) + 1
            h["last_error"] = error[:300]
            h["last_fail"] = now.isoformat()
        return h["consecutive_failures"]

    # --- 정리 ---
    def prune(self, now: datetime, days: int = RETENTION_DAYS) -> None:
        cutoff = now - timedelta(days=days)
        for pid, data in list(self.postings.items()):
            dl = data.get("deadline")
            if dl and datetime.fromisoformat(dl) < now - timedelta(days=1):
                del self.postings[pid]
        for pid, entry in list(self.seen.items()):
            if datetime.fromisoformat(entry["sent_at"]) < cutoff and pid not in self.postings:
                del self.seen[pid]
