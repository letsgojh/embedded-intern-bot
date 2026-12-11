"""마감일 파싱 (KST 기준)."""
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

from bot.models import KST

_ROLLING = re.compile(r"채용\s*시|상시|수시|채용\s*완료\s*시|충원\s*시|마감\s*시까지|until\s+filled", re.I)
_DDAY = re.compile(r"D\s*-\s*(\d{1,3})(?!\d)", re.I)
_ISO_DT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?")
_TIME = r"(?:\s*\([^)]{0,6}\))?\s*(?:(?P<h>\d{1,2})\s*[:시]\s*(?P<mi>\d{2})?)?"
_TOKEN = re.compile(
    r"(?<!\d)(?:"
    r"(?P<y>\d{4}|\d{2})\s*[.\-/년]\s*(?P<m>\d{1,2})\s*[.\-/월]\s*(?P<d>\d{1,2})\s*일?"
    r"|(?P<m2>\d{1,2})\s*(?:[./]|월\s*)\s*(?P<d2>\d{1,2})\s*일?"
    r")(?!\d)" + _TIME
)
_EN_MONTH = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)


def _valid(y: int, m: int, d: int) -> bool:
    try:
        date(y, m, d)
        return True
    except ValueError:
        return False


def _end_of_day(d: date) -> datetime:
    return datetime.combine(d, time(23, 59, 59), tzinfo=KST)


def d_day(deadline: datetime, now: datetime) -> int:
    return (deadline.astimezone(KST).date() - now.astimezone(KST).date()).days


def _from_tokens(text: str, today: date) -> datetime | None:
    result: datetime | None = None
    prev: date | None = None
    for m in _TOKEN.finditer(text):
        explicit_year = m.group("y") is not None
        if explicit_year:
            y = int(m.group("y"))
            y = y + 2000 if y < 100 else y
            mo, dd = int(m.group("m")), int(m.group("d"))
        else:
            mo, dd = int(m.group("m2")), int(m.group("d2"))
            y = prev.year if prev else today.year
        try:
            d = date(y, mo, dd)
        except ValueError:
            continue
        if not explicit_year:
            if prev is not None:
                if d < prev:
                    d = d.replace(year=d.year + 1)
            else:
                # 연도 없는 날짜는 오늘에서 가장 가까운 해로 본다 (12월의 "~1/5" → 다음 해, 1월의 "~12/31" → 작년)
                d = min((d.replace(year=y) for y in (d.year - 1, d.year, d.year + 1) if _valid(y, mo, dd)),
                        key=lambda x: abs((x - today).days))
        prev = d
        h = m.group("h")
        if h is not None and int(h) <= 24:
            hour = min(int(h), 23)
            minute = int(m.group("mi") or 0)
            result = datetime.combine(d, time(hour, minute if int(h) < 24 else 59), tzinfo=KST)
        else:
            result = _end_of_day(d)
    return result


def parse_deadline(text: str | None, now: datetime) -> tuple[datetime | None, bool]:
    """마감일 텍스트를 (마감 시각 KST, 상시 여부)로 바꾼다."""
    if not text or not text.strip():
        return None, False
    text = text.strip()
    today = now.astimezone(KST).date()

    iso = _ISO_DT.search(text)
    if iso:
        s = iso.group(0).replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=KST)
            return dt.astimezone(KST), False
        except ValueError:
            pass

    dday = _DDAY.search(text)
    if dday:
        return _end_of_day(today + timedelta(days=int(dday.group(1)))), False

    found = _from_tokens(text, today)
    if found:
        return found, False

    if _ROLLING.search(text):
        return None, True

    if _EN_MONTH.search(text):
        import dateparser

        dt = dateparser.parse(
            text,
            settings={"TIMEZONE": "Asia/Seoul", "RETURN_AS_TIMEZONE_AWARE": True, "PREFER_DATES_FROM": "future"},
        )
        if dt:
            dt = dt.astimezone(KST)
            if dt.time() == time(0, 0):
                return _end_of_day(dt.date()), False
            return dt, False
    return None, False
