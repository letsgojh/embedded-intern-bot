from bot.dedup import dedupe
from bot.models import Posting


def P(title, company=None, url=None, source="t"):
    return Posting(source=source, title=title, company=company, url=url or f"https://ex.com/{abs(hash((title, company)))}")


def test_cross_source_similar_title_dropped():
    a = P("[현대모비스] 2026 동계 체험형 인턴 모집", "현대모비스")
    b = P("현대모비스 2026 동계 체험형 인턴", "현대모비스", source="saramin")
    assert dedupe([a, b], {}) == [a]


def test_same_title_different_company_kept():
    a = P("2026 동계 임베디드 SW 인턴", "현대모비스")
    b = P("2026 동계 임베디드 SW 인턴", "HL만도", source="saramin")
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


def test_same_source_monthly_repeat_not_dropped():
    # C1: 같은 출처의 다음 달 공고는 다른 공고다
    a = Posting(source="recruiter:hlgroup", company="HL만도", title="[HL만도] 2026년 하반기 월간 신입 채용(12월 모집)", url="https://ex.com/12")
    seen = {"old": {"company": "HL만도", "title": "[HL만도] 2026년 하반기 월간 신입 채용(11월 모집)", "source": "recruiter:hlgroup"}}
    assert dedupe([a], seen) == [a]


def test_same_source_similar_roles_not_dropped():
    a = Posting(source="s", company="A", title="연구직 인턴 (임베디드 SW)", url="https://ex.com/a")
    b = Posting(source="s", company="A", title="연구직 인턴 (임베디드 HW)", url="https://ex.com/b")
    assert len(dedupe([a, b], {})) == 2


def test_cross_source_different_numbers_not_dropped():
    a = Posting(source="s1", company="캐논코리아", title="2026년 11월 캐논코리아 인턴전형", url="https://ex.com/a")
    b = Posting(source="s2", company="캐논코리아", title="2026년 12월 캐논코리아 인턴전형", url="https://ex.com/b")
    assert len(dedupe([a, b], {})) == 2
