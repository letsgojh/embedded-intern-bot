# 임베디드 인턴·대외활동 공고 → 디스코드 알림 봇 설계 (승인: 2026-12-12)

## 의도
한국의 임베디드 관련 인턴/채용연계형/체험형/신입/앰배서더/서포터즈/기자단/교육생 공고를 가능한 많은
*허용된* 출처에서 모아 새 공고만 디스코드로 보낸다. 서버 없이 GitHub Actions cron(30분)으로 돈다.

## 목표 / 비목표 / 반목표
- 목표: 다수 출처 수집, 키워드 필터·분류, 출처 간 중복 제거, 마감 리마인드(D-3, D-1), 실행 요약·실패 경고.
- 비목표: 로그인 필요한 곳, robots.txt·약관상 금지된 곳 수집. 우회(브라우저 UA 위장, 캡차 회피).
- 반목표: 첫 실행 알림 폭탄(시드 모드로 방지), 웹후크 URL 노출, 출처 하나 실패로 전체 중단.

## 제약
- 사이트당 요청 간격 ≥1s, UA `EmbeddedInternBot/1.0 (+https://github.com/letsgojh/embedded-intern-bot)`.
- robots.txt는 RFC 9309 방식(protego)으로 실행 시 확인. 4xx → 허용, 5xx/네트워크오류 → 차단.
- Python 3.12, httpx async, feedparser, selectolax, pydantic v2, pyyaml, dateparser, rapidfuzz, pytest, uv.

## 접근법
1. (채택) 출처 어댑터 플러그인 + 단일 runner. 어댑터는 `fetch() -> list[Posting]`만 책임지고 필터/중복/알림은 공통.
2. (기각) 출처별 독립 스크립트: 중복 제거·상태 공유가 어려움.
3. (기각) Scrapy 기반: Actions 단발 실행엔 과하고 Scrapy UA는 일부 사이트가 차단.

## 출처 (조사 결과, 2026-12-11)
| 그룹 | 출처 | 기본 | 비고 |
|---|---|---|---|
| A | 사람인 OpenAPI `job-search` | 키 있을 때 | job_type=4+11, 500회/일 |
| A | 고용24 공채속보 API (L21) | 키 있을 때 | empWantedCareerCd=40, XML |
| A | 원티드 OpenAPI | 키 있을 때 | client id/secret |
| B | Google News RSS / Google 알리미 RSS | **off** | robots.txt 차단 + 피드 약관(개인 피드리더 한정) |
| C | recruiter.co.kr: ligdna, mobis, hlcompany(HL만도/HL Klemove 접두어), hyundai-kefico | on | `POST api-recruiter.recruiter.co.kr/position/v1/jobflex`, header `prefix` |
| C | recruiter.co.kr: satreci | **off** | robots Disallow:/, 사이트 미게시 |
| C | greetinghr: 슈프리마(hr-suprema.career.greetinghr.com), 현대오토에버(career.hyundai-autoever.com) | on | `__NEXT_DATA__` 파싱 |
| C | Eightfold: Infineon, Qualcomm | on | `/api/pcsx/search?location=Korea` |
| C | Workday: NXP | on | `nxp.myworkdayjobs.com/wday/cxs/nxp/careers/jobs`, Korea facet |
| C | Oracle HCM: TI | on | siteNumber=CX, locationId=300000000361535 |
| C | AUMOVIO (jobs.aumovio.com TYPO3 API) | on | countryLabel 필터 |
| C | 한화인: 한화시스템 sdSeq 215, 328 | on | |
| C | LG Careers: LG마그나 MAGNA | on | |
| C | 롯데 채용 HTML: 캐논코리아 | on | |
| C | Greenhouse / Lever / ninehire 공용 어댑터 | 회사 없음 | 공개 보드로 동작 검증 |
| C | SmartRecruiters | **off** | api.smartrecruiters.com robots Disallow:/ |
| D | 범용 board(목록 URL + CSS selector): 서울대 전기정보공학부, 컴퓨터공학부 | on | |
| E | 위비티 | on | 제목+링크만, 비상업 |
| E | 링커리어, 캐치, 자소설, 잡코리아, 사람인 웹, 원티드 웹, 캠퍼스픽, 인크루트 | 수집 안 함 | 약관/robots. README에 수동 알림 안내 |

## 데이터 스키마
`Posting(id, source, company, title, type, url, deadline, rolling, posted_at, location, raw_snippet)`.
id = sha1(정규화 URL)[:16] (추적 파라미터 utm_*, fbclid, gclid 등 제거, 쿼리 정렬, 프래그먼트 제거, 호스트 소문자).
출처 간 중복: `{company} {title}` 정규화 후 rapidfuzz token_sort_ratio ≥ 90 (seen 기록 + 이번 배치).

## 필터·분류 (config/keywords.yaml, 정규식·대소문자 무시)
- 통과 = 주제 키워드 ≥1 AND 제외 키워드 0. 대상 텍스트: 제목 + snippet + 직무분류.
- 출처별 `topic_filter: false`로 주제 검사 생략 가능.
- 유형: intern(인턴/채용연계형/체험형/전환형) > activity(앰배서더/서포터즈/기자단/교육생) > newgrad(신입) > other.
- `send_other: false` 기본 (other는 저장만, 전송 안 함).

## 마감일 파싱 (KST)
"~12/20", "D-7", "2026.12.07 ~ 12.20", "채용 시 마감"/"상시"(rolling), ISO 문자열 등. 연도 없는 날짜는
기준일 이전이면 다음 해로. 마감 지난 공고(마감일 < 오늘 KST)는 보내지 않는다.

## 상태 (state 브랜치)
`data/seen.json`, `data/postings.json`, `data/health.json`. 60일 지난 항목 정리. 시드 모드:
state 없음 / seen 비어 있음 / SEED_MODE=true → 알림 없이 seen만 채움.

## 디스코드
INTERN(intern, newgrad), ACTIVITY(activity), DEADLINE(D-3/D-1 리마인드, 단계별 1회), LOG(요약, 예외,
3회 연속 실패 경고). embed ≤10개/메시지, 429 → Retry-After 준수. 유형별 색상.

## GitHub Actions
cron `*/30 * * * *` + workflow_dispatch(seed, dry_run). concurrency 그룹, pip/uv 캐시, timeout 10분.
state 브랜치 커밋 + 주 1회 `actions/workflows/notify.yml/enable` API 호출로 60일 비활성 방지.
웹후크 URL은 `::add-mask::`, 코드에서도 로그에 출력 금지.

## 빌더에게 남긴 것
어댑터별 세부 필드 매핑, 위비티·대학 게시판 selector, 재시도 횟수/백오프 수치.
