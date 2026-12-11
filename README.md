# 임베디드 인턴·대외활동 공고 → 디스코드 알림 봇

한국의 임베디드 관련 공고(인턴, 채용연계형/체험형 인턴, 신입, 앰배서더, 서포터즈, 기자단, 교육생)를
**허용된 출처**에서 모아 새 공고만 디스코드 채널로 보냅니다. 서버 없이 GitHub Actions가 30분마다 실행합니다.

- 공식 API·회사 채용 페이지 공개 데이터·대학 게시판을 우선 사용하고, robots.txt를 매 실행 확인합니다.
- 로그인이 필요하거나 약관·robots.txt가 수집을 금지한 곳은 수집하지 않습니다 (아래 "수동 알림 권장" 참고).
- 사이트당 요청 간격 1초 이상, User-Agent: `EmbeddedInternBot/1.0 (+저장소 URL)`.

출처별 작동 여부와 수집 건수는 [docs/source-status.md](docs/source-status.md)에 있습니다.

## 구조

```
bot/
  sources/            출처 어댑터 (플러그인. config에서 on/off)
    api/              사람인·고용24·원티드 공식 API
    ats/              회사 채용 시스템: recruiter.co.kr, greetinghr, Eightfold, Workday, Oracle,
                      한화인, LG Careers, 롯데, AUMOVIO, Greenhouse, Lever, SmartRecruiters
    board.py          범용 게시판(목록 URL + CSS selector): 대학 게시판, 위비티
    rss.py            Google News / Google 알리미 / 임의 RSS (기본 off)
  filters.py          키워드 필터·분류 (config/keywords.yaml)
  deadline.py         마감일 파싱 (KST)
  dedup.py            URL id + 회사·제목 유사도(rapidfuzz ≥ 90) 중복 제거
  state.py            state 브랜치의 data/seen.json, postings.json, health.json
  notify/             디스코드 웹후크 / 콘솔(dry-run)
  runner.py           수집 → 필터 → 중복 제거 → 알림 → 저장
config/
  settings.yaml       전역 설정 + API/RSS 출처
  keywords.yaml       포함/유형/제외 키워드 (정규식, 대소문자 무시)
  companies.yaml      회사 채용 페이지
  boards.yaml         대학 게시판, 위비티
```

## 1. 디스코드 웹후크 만들기

채널 4개를 만들고 각각 웹후크를 만듭니다.

| 채널(예시) | 보내는 내용 | Secret 이름 |
|---|---|---|
| #인턴 | 인턴·신입 공고 | `DISCORD_WEBHOOK_INTERN` |
| #대외활동 | 앰배서더·서포터즈·기자단·교육생 | `DISCORD_WEBHOOK_ACTIVITY` |
| #마감임박 | 보낸 공고의 D-3, D-1 리마인드 | `DISCORD_WEBHOOK_DEADLINE` |
| #봇-로그 | 실행 요약, 오류, 3회 연속 실패 경고 | `DISCORD_WEBHOOK_LOG` |

1. 디스코드에서 채널 옆 ⚙️ **채널 편집** → **연동** → **웹후크** → **새 웹후크**
2. 이름을 정하고 **웹후크 URL 복사**
3. 이 URL은 비밀번호처럼 다룹니다. 코드나 이슈에 붙여 넣지 마세요.

웹후크가 없는 채널은 건너뛰고 #봇-로그에 경고를 남깁니다. 그 채널로 갈 공고는 "보낸 것"으로 기록하지 않으므로,
나중에 웹후크를 등록하면 그때 전송됩니다.

## 2. GitHub Secrets 등록

저장소 → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

| Secret | 필수 | 얻는 곳 |
|---|---|---|
| `DISCORD_WEBHOOK_INTERN` / `_ACTIVITY` / `_DEADLINE` / `_LOG` | 필수 | 위 1번 |
| `SARAMIN_API_KEY` | 선택 | https://oapi.saramin.co.kr 에서 이용 신청 → 승인 메일 → 앱 등록 후 access-key. 하루 500회 제한, 알림에 "Powered by 취업 사람인" 표기 |
| `WANTED_CLIENT_ID`, `WANTED_CLIENT_SECRET` | 선택 | https://openapi.wanted.jobs 에서 "채용공고 수집 KEY 발급 신청" (영업일 3일 내 메일) |
| `WORK24_API_KEY` | 선택 | 고용24 로그인 → OPEN-API 신청 (안내상 기업회원 전용이라 개인은 반려될 수 있음) |

API 키가 없으면 해당 출처만 꺼지고 나머지는 그대로 동작합니다.
원티드 API는 공개 문서를 확인할 수 없어 알려진 형식으로 구현했습니다. 키를 넣은 뒤 첫 실행에서 #봇-로그에
`wanted` 실패가 보이면 응답 형식이 다른 것이니 `bot/sources/api/wanted.py`를 맞춰 주세요.

## 3. 첫 실행 (SEED)

첫 실행에서는 알림을 보내지 않고 현재 공고를 "이미 본 것"으로만 기록합니다(알림 폭탄 방지).

1. 저장소 → **Actions** → **notify** → **Run workflow** → `seed` 체크 → 실행
2. `state` 브랜치가 만들어지고 `data/seen.json`이 채워집니다. #봇-로그에 "🌱 SEED 실행" 요약이 옵니다.
3. 이후 30분마다 새 공고만 전송됩니다.

`state` 브랜치가 없으면 seed를 체크하지 않아도 자동으로 SEED로 동작합니다.

또 **출처별로 처음 성공한 실행은 알림 없이 seed** 합니다. 회사를 새로 추가하거나, API 키를 나중에 등록하거나,
첫 실행 때 실패했던 출처가 처음 성공하면 그 출처의 기존 공고를 한꺼번에 보내지 않고 기록만 합니다
(#봇-로그 요약에 "첫 수집 seed N"으로 표시). 그다음 실행부터 새 공고만 보냅니다.
`dry_run`을 체크하면 디스코드 대신 Actions 로그에 출력하고 상태를 저장하지 않습니다.

### 로컬 실행

```bash
uv sync
uv run python -m bot run --dry-run            # 콘솔 출력, 상태 저장 안 함
uv run python -m bot run --dry-run --only recruiter:mobis   # 특정 출처만
uv run pytest                                 # 오프라인 테스트 (저장된 fixture 사용)
```

## 4. 설정 바꾸기

### 회사 추가 (`config/companies.yaml`)

먼저 그 회사 채용 페이지가 어떤 시스템인지 확인합니다. 이미 지원하는 시스템이면 몇 줄만 추가하면 됩니다.

| 채용 페이지 주소 모양 | kind | 필요한 값 |
|---|---|---|
| `xxx.recruiter.co.kr` | `recruiter` | `subdomain: xxx.recruiter.co.kr` |
| `xxx.career.greetinghr.com` 또는 greetinghr 기반 자체 도메인 | `greetinghr` | `base_url`, (필요시) `list_path` |
| `xxx.myworkdayjobs.com/<site>` | `workday` | `host`, `tenant`, `site`, (선택) `facets` |
| `job-boards.greenhouse.io/<board>` | `greenhouse` | `board`, (선택) `location_regex` |
| `jobs.lever.co/<site>` | `lever` | `site`, (선택) `location_regex` |
| Eightfold(`.../careers?...`, `/api/pcsx`) | `eightfold` | `base_url`, `domain`, `location` |
| 한화인 / LG Careers / 롯데 채용 | `hanwhain` / `lg_careers` / `lotte` | 계열사 코드·이름 |

```yaml
  - name: recruiter:newco        # 고유 이름
    kind: recruiter
    company: 새회사
    subdomain: newco.recruiter.co.kr
    topic_filter: false          # 임베디드 키워드 없이 인턴/신입 유형만 맞으면 통과
```

- 한국 회사 ATS는 제목에 "임베디드"가 잘 없어서 `topic_filter: false`(유형 키워드만 요구)를 씁니다.
  외국계는 영문 제목이 구체적이라 기본값(주제 키워드 필터 유지)을 씁니다.
- 추가 후 `uv run python -m bot run --dry-run --only <name>`으로 확인하세요.
- robots.txt가 막는 회사는 실행 시 `RobotsDisallowed`로 실패 처리됩니다. 이 경우 `enabled: false`와
  `disabled_reason`을 적어 두세요.

### 키워드 (`config/keywords.yaml`)

- `topic`: 주제 키워드(OR). 제목 + 본문 일부 + 직무분류에서 검사
- `types`: 유형 분류 (우선순위 intern > activity > newgrad > other)
- `exclude`: 제목에 있으면 제외
- 모두 정규식이며 대소문자를 무시합니다. `MCU`처럼 영문만 있는 단어는 자동으로 영문 단어 경계가 적용됩니다.
- 유형 키워드가 없는 공고(other)는 기본으로 보내지 않습니다. 보내려면 `settings.yaml`의 `send_other: true`.

### 대학 게시판 추가 (`config/boards.yaml`)

```yaml
  - name: board:knu-ee            # 고유 이름
    kind: board
    label: OO대 전자공학부 취업게시판
    list_url: https://example.ac.kr/board/job
    item: table tbody tr          # 게시글 한 줄
    link: td.title a              # 그 안의 링크 (텍스트가 제목)
    date: td.date                 # (선택) 게시일
    deadline: td.deadline         # (선택) 마감일. 없으면 제목의 "~12/20" 같은 표시를 해석
    category: td.category         # (선택) 분류
```

selector는 브라우저 개발자도구(F12)에서 게시글 줄을 우클릭 → 검사로 확인합니다. 먼저 그 사이트의
`/robots.txt`가 목록 경로를 막지 않는지 확인하세요. 게시판이 JavaScript로만 목록을 그리면 HTML에 글이 없어
이 방식으로는 읽을 수 없습니다(실행 시 "no items matched" 오류).

## 5. 수동 알림 설정 권장 플랫폼

아래 사이트는 이용약관이나 robots.txt가 자동 수집을 금지하거나 허용 근거가 없어 **봇이 수집하지 않습니다**.
각 서비스의 앱/메일 알림을 직접 켜 두세요.

| 플랫폼 | 이유 | 권장 설정 |
|---|---|---|
| 링커리어 | 약관 제39조: 자동화 프로그램으로 접근 금지 | 앱 설치 → 관심 분야(IT/SW, 인턴·대외활동) 알림 |
| 캐치 | 약관 제19조: 봇·크롤러 수집 금지 | 관심 기업 구독, 키워드 알림 |
| 자소설닷컴 | 약관 제14조: 수집로봇·스크래퍼 금지 | 관심 기업 즐겨찾기 → 공고 알림 |
| 잡코리아 | 약관: 사전 동의 없는 복제·제공 금지, AI 크롤러 차단 | 맞춤 채용정보 메일 (키워드: 임베디드, 펌웨어 / 인턴) |
| 사람인 (웹) | 약관: 복제·제공 금지 (공식 API는 이 봇이 사용) | 맞춤 공고 알림 |
| 원티드 (웹) | 약관 제19조: 자동화 수단 수집 금지 (공식 API는 이 봇이 사용) | 관심 직무(임베디드 개발자) 알림 |
| 캠퍼스픽(에브리커리어) | 이용규칙: 게시물 크롤링 금지 | 대외활동 키워드 알림 |
| 인크루트 | www.incruit.com robots.txt 전체 차단(공식 RSS 경로 포함) | 맞춤 공고 메일 |
| Google 알리미 | www.google.com robots.txt가 /alerts/ 차단 | 알리미를 **이메일**로 받기 ("임베디드 인턴", "펌웨어 서포터즈" 등) |
| Google 뉴스 | robots.txt가 /rss/search 차단, 피드는 개인 피드리더 한정 | 본인 RSS 리더에서 직접 구독 |

## 6. 운영 메모

- 상태(`data/seen.json`, `postings.json`, `health.json`)는 `state` 브랜치에 커밋됩니다. 60일 지난 항목은 자동 정리됩니다.
- public 저장소의 schedule은 60일간 저장소 활동이 없으면 꺼집니다. 이 봇은 매 실행마다 `health.json`(출처별 최근 성공 시각)이
  바뀌어 state 브랜치에 커밋되므로 활동이 계속 생깁니다. 혹시 꺼졌다면 Actions 탭에서 **Enable workflow**를 누르세요.
- GitHub의 cron은 부하에 따라 수 분~수십 분 늦게 실행될 수 있습니다.
- 출처가 3회 연속 실패하면 #봇-로그에 경고가 갑니다. 대부분 사이트 구조 변경이니 해당 어댑터나 selector를 고치세요.
- 마감 리마인드(D-3, D-1)는 봇이 보낸 공고 중 마감일을 아는 것에 대해 단계별로 한 번씩만 보냅니다.
  처음 알림을 보낸 실행에서는(알림에 이미 D-n이 있으므로) 리마인드를 따로 보내지 않습니다.
- 중복 제거: 같은 URL은 한 번만, 회사+제목 유사도 90 이상은 **서로 다른 출처끼리만** 같은 공고로 봅니다.
  같은 회사가 매월 올리는 "11월 모집/12월 모집"처럼 숫자가 다르면 다른 공고입니다.
- 실행 요약과 실패는 #봇-로그뿐 아니라 Actions 실행 로그에도 항상 남습니다. 웹후크 미설정 같은 설정 경고는
  #봇-로그에 한 번만 보냅니다.
