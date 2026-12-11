from bot.models import KST, Posting
from bot.urlnorm import make_id, normalize_url


def test_normalize_url_strips_tracking_sorts_query_and_fragment():
    assert normalize_url("https://A.com/x?utm_source=a&b=2&a=1#f") == "https://a.com/x?a=1&b=2"


def test_normalize_url_removes_known_trackers():
    url = "https://ex.com/p?id=3&fbclid=zz&gclid=yy&ref=home&trk=1&utm_medium=m"
    assert normalize_url(url) == "https://ex.com/p?id=3"


def test_normalize_url_drops_trailing_slash_and_default_port():
    assert normalize_url("https://ex.com:443/jobs/") == "https://ex.com/jobs"


def test_make_id_is_stable_across_tracking_variants():
    a = make_id("https://ex.com/p?id=3")
    b = make_id("https://ex.com/p?utm_campaign=x&id=3")
    assert a == b
    assert len(a) == 16


def test_posting_autofills_id_from_url():
    p = Posting(source="t", title="임베디드 인턴", url="https://ex.com/p?id=3&utm_source=x")
    assert p.id == make_id("https://ex.com/p?id=3")
    assert p.type == "other"
    assert p.rolling is False
    assert p.deadline is None


def test_kst_offset():
    from datetime import datetime, timedelta
    assert datetime(2026, 1, 1, tzinfo=KST).utcoffset() == timedelta(hours=9)
