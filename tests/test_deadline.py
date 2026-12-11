from datetime import datetime

import pytest

from bot.deadline import d_day, parse_deadline
from bot.models import KST

NOW = datetime(2026, 12, 11, 10, 0, tzinfo=KST)


def end(y, m, d):
    return datetime(y, m, d, 23, 59, 59, tzinfo=KST)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("~12/20", end(2026, 12, 20)),
        ("~ 12.20(금)", end(2026, 12, 20)),
        ("D-7", end(2026, 12, 18)),
        ("D-0", end(2026, 12, 11)),
        ("2026.12.07 ~ 12.20", end(2026, 12, 20)),
        ("2026-12-07~2027-01-05", end(2027, 1, 5)),
        ("2026년 12월 24일 18:00까지", datetime(2026, 12, 24, 18, 0, tzinfo=KST)),
        ("접수기간: 2026.12.01(월) ~ 2026.12.15(월) 23:59", datetime(2026, 12, 15, 23, 59, tzinfo=KST)),
        ("마감 26.12.31", end(2026, 12, 31)),
    ],
)
def test_parse_known_formats(text, expected):
    assert parse_deadline(text, NOW) == (expected, False)


@pytest.mark.parametrize("text", ["채용 시 마감", "채용시까지", "상시채용", "수시 모집", "상시"])
def test_rolling(text):
    assert parse_deadline(text, NOW) == (None, True)


def test_parse_year_rollover():
    assert parse_deadline("~1/5", NOW) == (end(2027, 1, 5), False)


def test_iso_utc_converted_to_kst():
    dt, rolling = parse_deadline("2026-12-24T15:00:00Z", NOW)
    assert dt == datetime(2026, 12, 25, 0, 0, tzinfo=KST) and not rolling


def test_iso_date_only():
    assert parse_deadline("2026-12-24", NOW) == (end(2026, 12, 24), False)


def test_empty_and_garbage():
    assert parse_deadline(None, NOW) == (None, False)
    assert parse_deadline("", NOW) == (None, False)
    assert parse_deadline("모집 공고 안내", NOW) == (None, False)


def test_d_day():
    assert d_day(end(2026, 12, 14), NOW) == 3
    assert d_day(end(2026, 12, 11), NOW) == 0
    assert d_day(end(2026, 12, 10), NOW) == -1


def test_dday_uses_kst_date():
    late = datetime(2026, 12, 11, 23, 30, tzinfo=KST)
    assert d_day(end(2026, 12, 12), late) == 1
    # UTC 러너 기준 시각이 들어와도 KST 날짜로 계산
    from datetime import timezone
    utc = datetime(2026, 12, 11, 15, 30, tzinfo=timezone.utc)  # = 12-12 00:30 KST
    assert d_day(end(2026, 12, 12), utc) == 0


def test_december_date_read_in_january_is_past_not_next_year():
    jan = datetime(2027, 1, 3, 10, 0, tzinfo=KST)
    assert parse_deadline("~12/31", jan) == (end(2026, 12, 31), False)
    assert parse_deadline("12.20(금) 마감", jan) == (end(2026, 12, 20), False)
    assert parse_deadline("12/1~12/20", jan) == (end(2026, 12, 20), False)
