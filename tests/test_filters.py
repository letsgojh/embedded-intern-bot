from pathlib import Path

import pytest

from bot.filters import Keywords
from bot.models import Posting

KW = Keywords.load(Path("config/keywords.yaml"))


def P(title, snippet="", category=""):
    return Posting(source="t", title=title, url="https://ex.com/" + str(abs(hash(title))), raw_snippet=snippet, category=category)


def test_embedded_experience_intern():
    v = KW.evaluate(P("[현대모비스] 임베디드 SW 체험형 인턴"))
    assert v.passed and v.type == "intern"


def test_activity_supporters():
    v = KW.evaluate(P("펌웨어 서포터즈 3기 모집"))
    assert v.passed and v.type == "activity"


def test_newgrad_english():
    v = KW.evaluate(P("Embedded Firmware Engineer (신입)"))
    assert v.passed and v.type == "newgrad"


def test_english_internship():
    v = KW.evaluate(P("Firmware Engineering Internship 2027"))
    assert v.passed and v.type == "intern"


def test_excluded_career_hire():
    v = KW.evaluate(P("임베디드 SW 경력직 채용"))
    assert not v.passed and "exclude" in v.reason


def test_excluded_years():
    assert not KW.evaluate(P("펌웨어 개발 (경력 5년 이상)")).passed


def test_excluded_senior():
    assert not KW.evaluate(P("Senior Embedded Software Engineer")).passed


def test_sales_only_excluded_but_sales_engineer_ok():
    assert not KW.evaluate(P("IoT 솔루션 영업 인턴")).passed
    assert KW.evaluate(P("IoT 영업 엔지니어 인턴")).passed


def test_topic_mismatch():
    v = KW.evaluate(P("마케팅 인턴"))
    assert not v.passed and "topic" in v.reason


def test_topic_filter_off_passes_type_only():
    v = KW.evaluate(P("마케팅 인턴"), topic_filter=False)
    assert v.passed and v.type == "intern"


def test_type_priority_intern_over_newgrad():
    v = KW.evaluate(P("임베디드 신입/채용연계형 인턴"))
    assert v.type == "intern"


def test_topic_in_snippet_or_category():
    assert KW.evaluate(P("2026 하계 인턴 모집", snippet="AUTOSAR 기반 차량 제어기 개발")).passed
    assert KW.evaluate(P("2026 하계 인턴 모집", category="펌웨어")).passed


def test_case_insensitive_and_word_boundaries():
    assert KW.evaluate(P("EMBEDDED Linux BSP intern")).passed
    # 'MCU' 단어가 아닌 일부 문자열에는 매칭되지 않아야 함
    assert not KW.evaluate(P("SMCUP 마케팅 인턴")).passed


def test_no_type_is_other():
    v = KW.evaluate(P("임베디드 소프트웨어 개발자"))
    assert v.passed and v.type == "other"
