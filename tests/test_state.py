from datetime import datetime, timedelta

from bot.models import KST, Posting
from bot.state import State

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=KST)


def P(title="임베디드 인턴", deadline=None, url="https://ex.com/1"):
    return Posting(source="t", title=title, url=url, deadline=deadline, type="intern")


def test_load_missing_dir_is_empty(tmp_path):
    s = State.load(tmp_path / "nope")
    assert s.is_empty


def test_roundtrip(tmp_path):
    s = State.load(tmp_path)
    p = P(deadline=NOW + timedelta(days=5))
    s.mark_sent(p, NOW)
    s.track(p)
    s.save()
    s2 = State.load(tmp_path)
    assert not s2.is_empty
    assert p.id in s2.seen
    assert s2.seen[p.id]["title"] == "임베디드 인턴"
    assert p.id in s2.postings


def test_track_ignores_posting_without_deadline(tmp_path):
    s = State.load(tmp_path)
    s.track(P())
    assert s.postings == {}


def test_prune_60_days(tmp_path):
    s = State.load(tmp_path)
    old, new = P(url="https://ex.com/old"), P(url="https://ex.com/new")
    s.mark_sent(old, NOW - timedelta(days=61))
    s.mark_sent(new, NOW - timedelta(days=59))
    s.track(old)
    s.prune(NOW)
    assert old.id not in s.seen and new.id in s.seen
    assert old.id not in s.postings


def test_prune_keeps_tracked_posting_with_future_deadline(tmp_path):
    s = State.load(tmp_path)
    p = P(deadline=NOW + timedelta(days=90))
    s.mark_sent(p, NOW - timedelta(days=61))
    s.track(p)
    s.prune(NOW)
    assert p.id in s.seen and p.id in s.postings


def test_reminders_once_per_stage(tmp_path):
    s = State.load(tmp_path)
    p = P(deadline=datetime(2026, 12, 14, 23, 59, 59, tzinfo=KST))  # D-3
    s.track(p)
    due = s.due_reminders(NOW)
    assert [(x.id, st) for x, st in due] == [(p.id, "D-3")]
    s.mark_reminded(p.id, "D-3")
    assert s.due_reminders(NOW) == []
    later = datetime(2026, 12, 13, 9, 0, tzinfo=KST)  # D-1
    assert [st for _, st in s.due_reminders(later)] == ["D-1"]


def test_reminder_not_sent_when_stage_window_passed(tmp_path):
    s = State.load(tmp_path)
    p = P(deadline=datetime(2026, 12, 13, 23, 59, 59, tzinfo=KST))  # D-2 now
    s.track(p)
    assert s.due_reminders(NOW) == []


def test_reminder_after_deadline_change(tmp_path):
    s = State.load(tmp_path)
    p = P(deadline=datetime(2026, 12, 14, 23, 59, 59, tzinfo=KST))
    s.track(p)
    s.mark_reminded(p.id, "D-3")
    moved = P(deadline=datetime(2026, 12, 21, 23, 59, 59, tzinfo=KST))
    s.track(moved)
    assert s.postings[p.id]["reminded"] == []
    assert s.due_reminders(datetime(2026, 12, 18, 9, 0, tzinfo=KST))[0][1] == "D-3"


def test_health_consecutive_failures(tmp_path):
    s = State.load(tmp_path)
    assert [s.record_health("x", False, NOW) for _ in range(3)] == [1, 2, 3]
    assert s.record_health("x", True, NOW) == 0


def test_still_listed_posting_without_deadline_not_pruned(tmp_path):
    # I2: 마감일 없는 공고가 계속 목록에 있으면 seen에서 지우지 않는다
    s = State.load(tmp_path)
    p = P(url="https://ex.com/nodl")
    s.mark_sent(p, NOW - timedelta(days=61))
    s.touch(p.id, NOW - timedelta(days=1))
    s.prune(NOW)
    assert p.id in s.seen


def test_deadline_removed_drops_tracking(tmp_path):
    # M6: 마감일이 상시로 바뀌면 리마인드 추적 해제
    s = State.load(tmp_path)
    p = P(deadline=datetime(2026, 12, 14, 23, 59, 59, tzinfo=KST))
    s.track(p)
    s.track(P(deadline=None))
    assert p.id not in s.postings
