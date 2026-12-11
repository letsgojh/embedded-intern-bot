from bot.dedup import dedupe
from bot.models import Posting


def P(title, company=None, url=None):
    return Posting(source="t", title=title, company=company, url=url or f"https://ex.com/{abs(hash((title, company)))}")


def test_cross_source_similar_title_dropped():
    a = P("[현대모비스] 2026 동계 체험형 인턴 모집", "현대모비스")
    b = P("현대모비스 2026 동계 체험형 인턴", "현대모비스")
    assert dedupe([a, b], {}) == [a]


def test_same_title_different_company_kept():
    a = P("2026 동계 임베디드 SW 인턴", "현대모비스")
    b = P("2026 동계 임베디드 SW 인턴", "HL만도")
    assert dedupe([a, b], {}) == [a, b]


def test_same_url_dropped():
    a = P("임베디드 인턴", url="https://ex.com/1?utm_source=x")
    b = P("다른 제목 공고", url="https://ex.com/1")
    assert dedupe([a, b], {}) == [a]


def test_seen_id_dropped():
    a = P("임베디드 인턴", url="https://ex.com/1")
    assert dedupe([a], {a.id: {"company": None, "title": "x"}}) == []


def test_seen_similar_title_dropped():
    a = P("현대모비스 2026 동계 체험형 인턴", "현대모비스")
    seen = {"zzz": {"company": "현대모비스", "title": "[현대모비스] 2026 동계 체험형 인턴 모집"}}
    assert dedupe([a], seen) == []


def test_short_unrelated_titles_kept():
    a = P("인턴 모집", "A사")
    b = P("인턴 채용", "B사")
    assert len(dedupe([a, b], {})) == 2


def test_subset_title_not_treated_as_duplicate():
    a = P("현대모비스 인턴", "현대모비스")
    b = P("현대모비스 임베디드 SW 인턴 모집", "현대모비스")
    assert len(dedupe([a, b], {})) == 2
