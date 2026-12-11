"""한 번의 실행: 수집 → 필터 → 중복 제거 → 알림 → 상태 저장."""
from __future__ import annotations

import asyncio
import logging
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from bot.config import Settings
from bot.dedup import dedupe
from bot.filters import Keywords
from bot.http import Http, redact
from bot.models import Posting, now_kst
from bot.notify import Notifier
from bot.notify.discord import COLORS, PartialSendError
from bot.sources import build_sources
from bot.sources.base import Source
from bot.state import State

log = logging.getLogger(__name__)

TYPE_CHANNEL = {"intern": "intern", "newgrad": "intern", "activity": "activity", "other": "intern"}


@dataclass
class SourceResult:
    fetched: int = 0
    passed: int = 0
    new: int = 0
    seeded: int = 0
    error: str | None = None


@dataclass
class RunSummary:
    seed: bool = False
    results: dict[str, SourceResult] = field(default_factory=dict)
    disabled: list[tuple[str, str]] = field(default_factory=list)
    sent: dict[str, int] = field(default_factory=dict)
    reminders: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    new_postings: list[Posting] = field(default_factory=list)


async def _collect(src: Source, http: Http, timeout: float) -> list[Posting]:
    return await asyncio.wait_for(src.fetch(http), timeout=timeout)


def _format_error(e: BaseException) -> str:
    if isinstance(e, asyncio.TimeoutError):
        return "timeout"
    msg = str(e) or type(e).__name__
    return f"{type(e).__name__}: {msg}"[:300]


def _summary_text(s: RunSummary, now: datetime, dry_run: bool) -> tuple[str, list[dict]]:
    total_new = sum(r.new for r in s.results.values())
    failed = [n for n, r in s.results.items() if r.error]
    head = (
        f"{'🌱 SEED 실행' if s.seed else '✅ 실행 완료'}{' (dry-run)' if dry_run else ''} "
        f"{now:%Y-%m-%d %H:%M} KST — 출처 {len(s.results)}개, 신규 {total_new}건, "
        f"실패 {len(failed)}개, 리마인드 {s.reminders}건"
    )
    lines = []
    for name, r in sorted(s.results.items()):
        status = f"❌ {r.error}" if r.error else "ok"
        seeded = f" / 첫 수집 seed {r.seeded}" if r.seeded else ""
        lines.append(f"`{name}` 수집 {r.fetched} / 통과 {r.passed} / 신규 {r.new}{seeded} — {status}")
    embeds = []
    body = "\n".join(lines)
    for i in range(0, len(body), 4000):
        embeds.append({"title": "출처별 결과" if i == 0 else "출처별 결과 (계속)",
                       "description": body[i : i + 4000], "color": COLORS["log"]})
    return head, embeds[:10]


async def run(
    settings: Settings,
    *,
    state_dir: Path,
    notifier: Notifier,
    keywords_path: Path,
    now: datetime | None = None,
    dry_run: bool = False,
    seed: bool = False,
    http: Http | None = None,
) -> RunSummary:
    now = now or now_kst()
    state = State.load(state_dir)
    keywords = Keywords.load(keywords_path)
    # dry-run은 저장하지 않으므로 state가 비어 있어도 보낼 목록을 그대로 보여준다
    summary = RunSummary(seed=seed or (state.is_empty and not dry_run))
    sources, summary.disabled = build_sources(settings)

    own_http = http is None
    http = http or Http(min_interval=settings.min_interval_seconds)
    try:
        outcomes = await asyncio.gather(
            *(_collect(s, http, settings.source_timeout_seconds) for s in sources), return_exceptions=True
        )

        candidates: list[Posting] = []
        origin: dict[str, str] = {}
        for src, out in zip(sources, outcomes):
            res = summary.results.setdefault(src.name, SourceResult())
            if isinstance(out, BaseException):
                res.error = _format_error(out)
                if not isinstance(out, (asyncio.TimeoutError,)) and log.isEnabledFor(logging.DEBUG):
                    log.debug("".join(traceback.format_exception(out)))
                continue
            res.fetched = len(out)
            for p in out:
                v = keywords.evaluate(p, topic_filter=src.topic_filter)
                if not v.passed:
                    continue
                p.type = v.type
                if p.deadline is not None and p.deadline < now:
                    continue
                res.passed += 1
                candidates.append(p)
                origin.setdefault(p.id, src.name)

        # 이미 보낸 공고: 마감 정보 갱신 + 아직 목록에 있음을 기록(정리 기준)
        for p in candidates:
            if p.id in state.seen:
                state.track(p)
                state.touch(p.id, now)

        if not settings.send_other:
            candidates = [p for p in candidates if p.type != "other"]
        fresh = dedupe(candidates, state.seen)

        # 처음 성공한 출처(첫 실행, 새로 추가한 회사, 새 API 키, 첫 실행 때 실패했던 출처)는 알림 없이 seed
        # dry-run은 저장하지 않으므로 --seed가 아니면 보낼 목록을 그대로 보여준다
        def seeding(src_name: str) -> bool:
            return summary.seed or (not dry_run and not state.source_initialized(src_name))

        to_seed = [p for p in fresh if seeding(origin[p.id])]
        to_send = [p for p in fresh if not seeding(origin[p.id])]
        for p in to_seed:
            state.mark_sent(p, now)
            state.track(p)
            summary.results[origin[p.id]].seeded += 1

        sent_now: set[str] = set()
        by_channel: dict[str, list[Posting]] = {}
        for p in to_send:
            by_channel.setdefault(TYPE_CHANNEL[p.type], []).append(p)
        for channel, items in by_channel.items():
            try:
                n = await notifier.send_postings(channel, items, now)
            except PartialSendError as e:  # 앞부분은 전송됨
                n = e.sent
                summary.errors.append(f"{channel} 전송 실패({n}/{len(items)}건 전송): {e}")
            except Exception as e:  # 알림 실패도 실행은 계속
                n = 0
                summary.errors.append(f"{channel} 전송 실패: {_format_error(e)}")
            summary.sent[channel] = n
            for p in items[:n]:
                state.mark_sent(p, now)
                state.track(p)
                sent_now.add(p.id)
                summary.new_postings.append(p)
                summary.results[origin[p.id]].new += 1

        due = state.due_reminders(now)
        if summary.seed:
            for p, stage in due:
                state.mark_reminded(p.id, stage)
        else:
            # 이번 실행에서 처음 보낸 공고는 그 알림에 D-n이 이미 있으므로 리마인드는 표시만 하고 보내지 않음
            for p, stage in [x for x in due if x[0].id in sent_now]:
                state.mark_reminded(p.id, stage)
            due = [x for x in due if x[0].id not in sent_now]
            if due:
                try:
                    summary.reminders = await notifier.send_reminders(due, now)
                except PartialSendError as e:
                    summary.reminders = e.sent
                    summary.errors.append(f"리마인드 전송 실패: {e}")
                except Exception as e:
                    summary.errors.append(f"리마인드 전송 실패: {_format_error(e)}")
                for p, stage in due[: summary.reminders]:
                    state.mark_reminded(p.id, stage)

        for name, res in summary.results.items():
            count = state.record_health(name, res.error is None, now, res.error or "")
            if res.error and count == settings.failure_warn_threshold:
                summary.warnings.append(f"⚠️ `{name}` 출처가 {count}회 연속 실패했습니다: {res.error}")

        head, embeds = _summary_text(summary, now, dry_run)
        try:
            await notifier.send_log(head, embeds)
            for w in summary.warnings + summary.errors:
                await notifier.send_log(w)
        except Exception as e:
            summary.errors.append(f"#봇-로그 전송 실패: {_format_error(e)}")

        # 웹후크 미설정 같은 설정 경고는 상태당 한 번만 #봇-로그로 (매 실행 반복 방지)
        notices = state.health.setdefault("_notices", {})
        new_notices = [w for w in getattr(notifier, "warnings", []) if w not in notices]
        for w in new_notices:
            try:
                await notifier.send_log(f"⚠️ {w}")
            except Exception:
                pass
            notices[w] = now.isoformat()
        summary.warnings.extend(getattr(notifier, "warnings", []))

        # Actions 로그(stderr)에도 항상 남긴다: 로그 웹후크가 없거나 실패해도 보이도록
        log.info(head)
        for name, r in sorted(summary.results.items()):
            (log.warning if r.error else log.info)(
                "%s: 수집 %d / 통과 %d / 신규 %d / seed %d%s", name, r.fetched, r.passed, r.new, r.seeded,
                f" — {r.error}" if r.error else "")
        for w in summary.warnings + summary.errors:
            log.warning(w)

        if not dry_run:
            state.prune(now)
            state.save()
        return summary
    finally:
        if own_http:
            await http.__aexit__(None, None, None)


__all__ = ["run", "RunSummary", "SourceResult", "redact"]
