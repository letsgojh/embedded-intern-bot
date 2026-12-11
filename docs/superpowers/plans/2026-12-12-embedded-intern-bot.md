# Embedded Intern Bot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 허용된 출처에서 임베디드 인턴·대외활동 공고를 모아 새 공고만 디스코드로 보내는 GitHub Actions 봇.

**Architecture:** `bot/sources/*` 어댑터가 `async fetch(ctx) -> list[Posting]`만 구현하고, `runner`가 병렬 수집(출처별 예외 격리) → 필터·분류 → 마감 지난 것 제외 → 중복 제거 → 알림 → state 저장을 한다. 상태는 `state` 브랜치의 JSON.

**Tech Stack:** Python 3.12, uv, httpx(async), protego, feedparser, selectolax, pydantic v2, pyyaml, dateparser, rapidfuzz, pytest, pytest-asyncio, respx.

**Spec:** `docs/superpowers/specs/2026-12-12-embedded-intern-bot-design.md`

## Global Constraints
- UA: `EmbeddedInternBot/1.0 (+https://github.com/letsgojh/embedded-intern-bot)`; 같은 호스트 요청 간격 ≥ 1.0s.
- robots.txt: protego, 4xx → 허용, 5xx/연결 실패 → 해당 호스트 차단. 차단이면 어댑터는 `RobotsDisallowed` 예외.
- 모든 시각은 KST(`Asia/Seoul`) aware datetime.
- id = sha1(normalize_url(url)).hexdigest()[:16].
- 웹후크 URL은 어떤 로그/예외 메시지에도 출력 금지.
- 출처 하나 실패해도 실행 계속. 실패는 health.json에 누적, 3회 연속이면 LOG 경고.
- 어댑터마다 `tests/fixtures/<name>/` 저장본 + 오프라인 테스트. 실제 요청 1회 확인 후 결과를 `docs/source-status.md`에 기록.

## Review Focus
- 응답이 JSON 대신 HTML 오류/차단 페이지 → 어댑터가 예외를 내고 실패로 집계(빈 목록으로 성공 처리 금지). 각 JSON 어댑터 테스트에 `test_<name>_html_response_raises`.
- 연도 없는 마감일("~1/5")을 12월에 파싱 → 다음 해로. `test_parse_year_rollover`.
- UTC 러너에서 KST 자정 근처 실행 → D-n 계산이 KST 날짜 기준. `test_dday_uses_kst_date`.
- 특정 채널 웹후크 Secret 미설정 → 그 채널만 건너뛰고 LOG에 경고, 다른 채널 정상. `test_missing_webhook_skips_channel`.
- 마감일이 나중에 바뀐 공고 → postings.json 갱신, 리마인드 단계는 새 마감 기준. `test_reminder_after_deadline_change`.

---

### Task 1: 프로젝트 골격, 모델, URL 정규화
**Files:** Create `pyproject.toml`, `bot/__init__.py`, `bot/models.py`, `bot/urlnorm.py`, `tests/test_models.py`
**Produces:** `Posting` (spec 스키마 + `rolling: bool=False`, `category: str=""`), `PostingType = Literal["intern","activity","newgrad","other"]`, `normalize_url(url:str)->str`, `make_id(url:str)->str`, `KST`.
- [ ] 테스트: `normalize_url("https://A.com/x?utm_source=a&b=2&a=1#f") == "https://a.com/x?a=1&b=2"`; fbclid/gclid/utm_*/ref/trk 제거; `make_id` 길이 16, 추적 파라미터만 다른 URL끼리 같은 id. Posting은 `id` 미지정 시 url로 자동 생성.
- [ ] 실패 확인 → 구현 → 통과 → 커밋.

### Task 2: 키워드 필터·분류
**Files:** Create `config/keywords.yaml`, `bot/filters.py`, `tests/test_filters.py`
**Produces:** `Keywords.load(path) -> Keywords`; `Keywords.evaluate(p: Posting, topic_filter: bool=True) -> Verdict(passed: bool, type: PostingType, reason: str)`.
- yaml: `topic`, `exclude`, `types: {intern:[...], activity:[...], newgrad:[...]}`; 각 항목은 정규식, `re.I`. spec의 포함/제외/유형 키워드 + 추가안(ECU, 전장, ADAS, 자율주행, SoC, Yocto, Zephyr, 반도체 / `경력\s*[3-9]\s*년\s*이상`, `경력직`, `\bSenior\b`, `\bStaff\b`, `\bPrincipal\b`, 영업 단독 = `^(?!.*(엔지니어|개발|SW|소프트웨어)).*영업`). 영어 `\bintern(ship)?\b`도 intern.
- [ ] 테스트: "[현대모비스] 임베디드 SW 체험형 인턴" → passed, intern; "펌웨어 서포터즈 3기" → activity; "Embedded Firmware Engineer (신입)" → newgrad; "임베디드 경력직 채용" → 제외; "마케팅 인턴" → 주제 불일치; topic_filter=False면 "마케팅 인턴" 통과; 유형 우선순위 intern > activity > newgrad.
- [ ] 구현 → 통과 → 커밋.

### Task 3: 마감일 파싱
**Files:** Create `bot/deadline.py`, `tests/test_deadline.py`
**Produces:** `parse_deadline(text: str|None, now: datetime) -> tuple[datetime|None, bool]` (마감 시각 KST 23:59:59, rolling); `d_day(deadline, now) -> int` (KST 날짜 차).
- [ ] 테스트 (now=2026-12-11 10:00 KST): "~12/20"→2026-12-20; "D-7"→2026-12-18; "2026.12.07 ~ 12.20"→12-20; "2026-12-07~2027-01-05"→2027-01-05; "채용 시 마감"/"상시채용"/"수시"→(None, True); "~1/5"→2027-01-05 (rollover); ISO "2026-12-24T15:00:00Z"→12-25 00:00 KST; 빈값→(None, False); `test_dday_uses_kst_date`: now=2026-12-11 23:30 KST, 마감 12-12 → 1.
- [ ] 범위 표기는 마지막 날짜를 마감으로, 정규식 우선·실패 시 dateparser(`TIMEZONE=Asia/Seoul`). 구현 → 통과 → 커밋.

### Task 4: 중복 제거
**Files:** Create `bot/dedup.py`, `tests/test_dedup.py`
**Produces:** `dedupe(postings: list[Posting], seen: dict[str, SeenEntry]) -> list[Posting]` — seen id 제외, 배치 내 같은 id 제외, `fuzz.token_sort_ratio(norm(company+title)) >= 90`이면 제외(seen + 배치). norm: 소문자, 괄호·대괄호 내용 유지하되 특수문자 제거, 공백 정리.
- [ ] 테스트: 같은 공고가 사람인과 회사 ATS에서 제목 약간 다르게("[현대모비스] 2026 동계 체험형 인턴 모집" vs "현대모비스 2026 동계 체험형 인턴") → 1건; 회사 다르고 제목 같음 → 2건; seen에 있는 제목 유사 → 제외.
- [ ] 구현 → 커밋.

### Task 5: 상태 저장
**Files:** Create `bot/state.py`, `tests/test_state.py`
**Produces:** `State.load(dir: Path) -> State` (파일 없으면 빈 상태, `is_empty`), `State.save()`, `State.prune(now, days=60)`, `mark_sent(p, now)`, `track(p)`(postings.json upsert, 마감 변경 시 `reminded` 초기화), `due_reminders(now) -> list[tuple[Posting,str]]` ("D-3","D-1" 단계, 미발송만), `mark_reminded(id, stage)`, `record_health(source, ok: bool, now) -> int`(연속 실패 수).
- [ ] 테스트: 61일 지난 seen 삭제; D-3 당일 1회만 반환 → mark 후 재호출 시 없음; `test_reminder_after_deadline_change`; 연속 실패 1,2,3 후 성공 시 0.
- [ ] 구현 → 커밋.

### Task 6: HTTP 클라이언트 (rate limit, 재시도, robots)
**Files:** Create `bot/http.py`, `tests/test_http.py`
**Produces:** `class Http` (async context manager): `get(url, **kw) -> httpx.Response`, `post(url, **kw)`, `get_json`, `post_json`; 호스트별 asyncio.Lock + 마지막 요청 시각으로 ≥1s 간격; 재시도 3회(연결오류·5xx·429, 지수 백오프 1/2/4s, Retry-After 우선); 요청 전 robots 확인 (호스트별 캐시) → `RobotsDisallowed`. `get_json`은 content-type이 JSON이 아니거나 파싱 실패면 `SourceError`.
- [ ] 테스트(respx): robots가 `Disallow: /api` → `RobotsDisallowed`; robots 404 → 허용; 같은 호스트 2회 요청 간격 ≥1s(시계 모킹); 503 2회 후 200 → 성공; HTML 응답에 `get_json` → `SourceError`.
- [ ] 구현 → 커밋.

### Task 7: 디스코드·콘솔 알림
**Files:** Create `bot/notify/__init__.py`, `bot/notify/discord.py`, `bot/notify/console.py`, `tests/test_discord.py`
**Produces:** `Notifier` 프로토콜: `send_postings(channel: str, postings: list[Posting], now)`, `send_reminders(items, now)`, `send_log(text: str, embeds=None)`. `DiscordNotifier(webhooks: dict[str,str|None], client)`; `ConsoleNotifier`. `build_embed(p, now) -> dict` (title=제목, url, fields 회사/유형/마감(D-n 또는 "상시"/"미정")/출처, footer 수집 시각, color: intern 0x3498DB, activity 0x2ECC71, newgrad 0x9B59B6, other 0x95A5A6, reminder 0xE74C3C).
- [ ] 테스트(respx): 23건 → 요청 3번(10,10,3); 429 + Retry-After 0.01 후 성공; `test_missing_webhook_skips_channel`; 예외 메시지에 웹후크 URL 문자열이 포함되지 않음; title 256자, field 1024자 잘림.
- [ ] 구현 → 커밋.

### Task 8: 설정 로더, 소스 레지스트리, runner, CLI
**Files:** Create `config/settings.yaml`, `bot/config.py`, `bot/sources/__init__.py`, `bot/sources/base.py`, `bot/runner.py`, `bot/cli.py`, `bot/__main__.py`, `tests/test_runner.py`
**Produces:** `Source` 추상: `name: str`, `topic_filter: bool`, `async fetch(http: Http) -> list[Posting]`; `@register("kind")` 데코레이터, `build_sources(settings) -> list[Source]` (settings.yaml `sources:` 리스트의 `kind`, `enabled`, `requires_env`, 어댑터별 옵션; companies.yaml/boards.yaml 항목을 펼쳐 넣음; `requires_env` 미설정이면 비활성 + 사유). `run(settings, dry_run, seed, now) -> RunSummary`.
- runner 순서: 수집(asyncio.gather, 출처별 try → 실패 사유 기록) → evaluate → 마감 지남 제외 → dedupe → seed면 mark_sent만 → 아니면 채널별 전송 후 mark_sent → track → 리마인드 → health 경고(정확히 3이 된 순간 1회) → 요약 LOG → prune → save.
- CLI: `python -m bot run [--dry-run] [--seed] [--state-dir data] [--config config]`; env `SEED_MODE=true` 동일. dry-run은 ConsoleNotifier, state 저장 안 함.
- [ ] 테스트: 가짜 소스 2개(하나 예외) → 다른 소스 결과 전송, summary에 실패 1; 빈 state → 자동 seed, 전송 0, seen 채워짐; 마감 지난 공고 전송 안 함; `send_other: false`면 other 미전송.
- [ ] 구현 → `python -m bot run --dry-run` (소스 없는 설정) 동작 → 커밋.

### Task 9–N: 출처 어댑터 (하나씩, 각각 같은 절차)
각 어댑터 절차: (1) 실제 1회 요청 → 응답을 `tests/fixtures/<kind>/` 저장 (2) fixture 기반 테스트 작성: 건수, 첫 항목의 title/url/company/deadline 매핑, HTML 응답 예외 (3) 구현 (4) 실제 실행 결과 건수를 `docs/source-status.md`에 기록 (5) 실패 시 `enabled: false` + `disabled_reason` 후 다음으로 (6) 커밋.

| Task | kind (파일 `bot/sources/...`) | 설정 | 핵심 |
|---|---|---|---|
| 9 | `recruiter` (`ats/recruiter.py`) | companies.yaml: ligdna, mobis, hlcompany(title_prefixes: [HL만도], [HL Klemove]), hyundai-kefico, satreci(disabled) | POST jobflex, header prefix, `IN_SUBMISSION` 필터, url `https://{sub}/career/jobs/{positionSn}`, deadline=endDateTime |
| 10 | `greetinghr` (`ats/greetinghr.py`) | suprema, hyundai-autoever | `__NEXT_DATA__` → queryKey `["openings"]`, url `{base}/ko/o/{openingId}` |
| 11 | `eightfold` | infineon, qualcomm | `/api/pcsx/search?domain=..&location=Korea&start=n`, 페이지 10개씩 |
| 12 | `workday` | nxp (Korea facet) | POST cxs jobs, url `{host}/{site}{externalPath}` |
| 13 | `oracle_hcm` | ti | recruitingCEJobRequisitions finder |
| 14 | `aumovio` | aumovio | form POST, countryLabel == "Korea, Republic of" |
| 15 | `hanwhain` | hanwha-systems sdSeq [215,328] | search-rcrt |
| 16 | `lg_careers` | lg-magna MAGNA | retrieveJobNoticesList |
| 17 | `lotte` | canon-korea | HTML 카드, p.company == 캐논코리아 |
| 18 | `greenhouse`, `lever`, `ninehire`, `smartrecruiters` | 예시 회사 비활성 | 공개 보드 1곳으로 검증; smartrecruiters는 robots로 비활성 |
| 19 | `saramin`, `work24`, `wanted` (`api/*.py`) | requires_env | 키 없음 → 문서 예시 응답 fixture로만 테스트, 실요청 불가 사유 기록 |
| 20 | `google_news`, `google_alerts` (`rss.py`) | enabled: false | feedparser; robots 차단 사유 기록 |
| 21 | `board` (`board.py`) | boards.yaml: 서울대 전기정보, 컴퓨터공학부 | list_url, item/title/link/date selector, company=None, 상대 URL 절대화 |
| 22 | `wevity` | | 공모전/대외활동 목록 HTML, 제목+링크 |

### Task 23: GitHub Actions, README, 최종 보고
**Files:** Create `.github/workflows/notify.yml`, `README.md`, `docs/source-status.md`(완성)
- workflow: `on: schedule */30 + workflow_dispatch(inputs seed: boolean, dry_run: boolean)`; `concurrency: {group: notify, cancel-in-progress: false}`; `timeout-minutes: 10`; `permissions: contents: write, actions: write`; `astral-sh/setup-uv` 캐시; state 브랜치를 `state/` 워크트리로 체크아웃(없으면 orphan 생성); 웹후크 `::add-mask::`; `uv run python -m bot run --state-dir state/data`; 변경 시 state 커밋·push; 일요일 실행 때 `gh api -X PUT repos/$REPO/actions/workflows/notify.yml/enable`.
- [ ] `actionlint` 있으면 검사, 전체 `pytest` 통과, `python -m bot run --dry-run` 실제 실행해 출처별 건수 표 작성.
- [ ] README(한국어): 웹후크 만들기, Secrets, 첫 seed 실행, 회사·키워드·게시판 추가, 수동 알림 권장 플랫폼.
- [ ] 커밋. (GitHub 저장소 생성·push는 사용자 확인 후)
