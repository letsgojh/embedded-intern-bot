from datetime import datetime, timedelta
from pathlib import Path

import pytest

from bot.config import Settings, SourceConfig
from bot.models import KST, Posting
from bot.notify.console import ConsoleNotifier
from bot.runner import run
from bot.sources.base import Source, register
from bot.state import State

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=KST)


@register("fake_ok")
class FakeOk(Source):
    async def fetch(self, http):
        return [Posting(source=self.name, company="A사", title=t, url=f"https://ex.com/{i}",
                        deadline=dl)
                for i, (t, dl) in enumerate(self.cfg.extra["items"])]


@register("fake_fail")
class FakeFail(Source):
    async def fetch(self, http):
        raise RuntimeError("boom")


class Capture(ConsoleNotifier):
    def __init__(self):
        self.lines = []
        super().__init__(self.lines.append)
        self.sent = {}

    async def send_postings(self, channel, postings, now):
        self.sent.setdefault(channel, []).extend(p.title for p in postings)
        return await super().send_postings(channel, postings, now)


def settings(items, **kw):
    return Settings(
        sources=[
            SourceConfig(name="ok", kind="fake_ok", items=items),
            SourceConfig(name="bad", kind="fake_fail"),
        ],
        **kw,
    )


ITEMS = [
    ("임베디드 SW 체험형 인턴", NOW + timedelta(days=10)),
    ("펌웨어 서포터즈 모집", None),
    ("마케팅 인턴", None),
    ("임베디드 인턴 (마감됨)", NOW - timedelta(days=1)),
    ("임베디드 소프트웨어 개발자", None),
]


def seeded_state(tmp_path):
    s = State.load(tmp_path)
    s.seen["x"] = {"sent_at": NOW.isoformat(), "company": "Z", "title": "zzz"}
    s.save()


async def test_one_failure_does_not_stop_run(tmp_path):
    seeded_state(tmp_path)
    n = Capture()
    summary = await run(settings(ITEMS), state_dir=tmp_path, notifier=n, now=NOW, keywords_path=Path("config/keywords.yaml"))
    assert n.sent["intern"] == ["임베디드 SW 체험형 인턴"]
    assert n.sent["activity"] == ["펌웨어 서포터즈 모집"]
    assert summary.results["bad"].error and "boom" in summary.results["bad"].error
    assert summary.results["ok"].fetched == 5 and summary.results["ok"].new == 2
    assert any("bad" in line for line in n.lines)  # 요약이 log로 감


async def test_empty_state_auto_seeds(tmp_path):
    n = Capture()
    summary = await run(settings(ITEMS), state_dir=tmp_path, notifier=n, now=NOW, keywords_path=Path("config/keywords.yaml"))
    assert summary.seed and n.sent == {}
    assert len(State.load(tmp_path).seen) == 2


async def test_second_run_sends_nothing_new(tmp_path):
    seeded_state(tmp_path)
    await run(settings(ITEMS), state_dir=tmp_path, notifier=Capture(), now=NOW, keywords_path=Path("config/keywords.yaml"))
    n = Capture()
    await run(settings(ITEMS), state_dir=tmp_path, notifier=n, now=NOW, keywords_path=Path("config/keywords.yaml"))
    assert n.sent == {}


async def test_send_other_true(tmp_path):
    seeded_state(tmp_path)
    n = Capture()
    await run(settings(ITEMS, send_other=True), state_dir=tmp_path, notifier=n, now=NOW, keywords_path=Path("config/keywords.yaml"))
    assert "임베디드 소프트웨어 개발자" in n.sent["intern"]


async def test_dry_run_does_not_save(tmp_path):
    seeded_state(tmp_path)
    await run(settings(ITEMS), state_dir=tmp_path, notifier=Capture(), now=NOW, dry_run=True, keywords_path=Path("config/keywords.yaml"))
    assert len(State.load(tmp_path).seen) == 1


async def test_failure_warning_on_third(tmp_path):
    seeded_state(tmp_path)
    for i in range(3):
        n = Capture()
        await run(settings(ITEMS), state_dir=tmp_path, notifier=n, now=NOW, keywords_path=Path("config/keywords.yaml"))
    assert any("3회 연속" in line for line in n.lines)


def test_disabled_and_missing_env_sources(monkeypatch):
    from bot.sources import build_sources
    monkeypatch.delenv("NOPE_KEY", raising=False)
    s = Settings(sources=[
        SourceConfig(name="a", kind="fake_ok", items=[]),
        SourceConfig(name="b", kind="fake_ok", enabled=False, disabled_reason="robots"),
        SourceConfig(name="c", kind="fake_ok", requires_env=["NOPE_KEY"]),
        SourceConfig(name="d", kind="no_such_kind"),
    ])
    active, disabled = build_sources(s)
    assert [x.name for x in active] == ["a"]
    reasons = dict(disabled)
    assert reasons["b"] == "robots" and "NOPE_KEY" in reasons["c"] and "no_such_kind" in reasons["d"]


async def test_dry_run_on_empty_state_previews(tmp_path):
    n = Capture()
    s = await run(settings(ITEMS), state_dir=tmp_path, notifier=n, now=NOW, dry_run=True, keywords_path=Path("config/keywords.yaml"))
    assert not s.seed and n.sent["intern"] == ["임베디드 SW 체험형 인턴"]
    assert not (tmp_path / "seen.json").exists()
