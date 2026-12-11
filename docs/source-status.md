# 출처별 작동 여부 (실제 요청 확인)

최종 확인: 2026-12-12 02:10 KST, `uv run python -m bot run --dry-run` 1회 (출처 17개, 11초, 실패 0).
"수집"은 어댑터가 가져온 공고 수, "통과"는 키워드·마감 필터 통과 수, "알림"은 유형(인턴/신입/대외활동)까지 맞아 전송 대상이 된 수.

## 작동 중

| 출처 | 어댑터 | 수집 | 통과 | 알림 | 비고 |
|---|---|---|---|---|---|
| recruiter:ligdna (LIG D&A) | recruiter | 1 | 0 | 0 | 현재 인재DB 공고뿐(제외) |
| recruiter:mobis (현대모비스) | recruiter | 11 | 2 | 2 | 연구직 신입 2건 |
| recruiter:hlgroup (HL만도·HL클레무브) | recruiter | 7 | 2 | 2 | HL그룹 통합 사이트에서 제목 접두어로 구분 |
| recruiter:kefico (현대케피코) | recruiter | 2 | 1 | 1 | |
| greetinghr:suprema (슈프리마) | greetinghr | 21 | 0 | 0 | 현재 전부 경력직 |
| greetinghr:autoever (현대오토에버) | greetinghr | 56 | 0 | 0 | 현재 전부 경력직 |
| eightfold:infineon (인피니언코리아) | eightfold | 6 | 1 | 1 | Internship - Embedded Systems Engineering |
| eightfold:qualcomm (퀄컴코리아) | eightfold | 19 | 2 | 1 | 1건은 유형 키워드 없음(other) |
| workday:nxp (NXP) | workday | 6 | 0 | 0 | 현재 경력직만 |
| oracle:ti (TI) | oracle_hcm | 7 | 0 | 0 | 현재 경력직만 |
| aumovio (AUMOVIO Korea) | aumovio | 34 | 4 | 0 | 통과 4건은 유형 키워드 없음(other) |
| hanwhain:systems (한화시스템) | hanwhain | 5 | 0 | 0 | 현재 경력·인재풀만 |
| lg:magna (LG마그나) | lg_careers | 5 | 2 | 2 | 인턴 2건 |
| lotte:canon (캐논코리아) | lotte | 2 | 1 | 1 | 인턴전형(채용연계형) |
| board:snu-ece-jobs (서울대 전기정보공학부 취업정보) | board | 10 | 1 | 1 | |
| board:snu-cse-notice (서울대 컴퓨터공학부 공지) | board | 20 | 0 | 0 | 채용정보 게시판은 JS 렌더링이라 공지 게시판 사용 |
| wevity (위비티 대외활동) | board | 12 | 0 | 0 | 현재 임베디드 관련 없음 |
| **합계** | | **224** | **18** | **11** | |

## 키 등록 시 자동 활성

| 출처 | 확인 결과 |
|---|---|
| saramin | 엔드포인트 응답 확인 (더미 키 → `code=2 사용 불가능한 access-key`) |
| work24 | 엔드포인트 응답 확인 (더미 키 → "신청하신 OpenApi 서비스가 존재하지 않습니다"). 기업회원 전용일 수 있음 |
| wanted | `/v1/jobs` → 401 확인. 공개 문서가 JS 전용이라 응답 형식은 키 발급 후 첫 실행에서 검증 필요 |

## 비활성 (사유)

| 출처 | 사유 |
|---|---|
| recruiter:satreci (쎄트렉아이) | satreci.recruiter.co.kr robots.txt `Disallow: /`, 채용 사이트 미게시(`NotFoundPostedDesignException`) |
| smartrecruiters:aumovio | api.smartrecruiters.com robots.txt가 일반 봇 전체 차단 → AUMOVIO는 jobs.aumovio.com으로 수집 |
| ninehire | 어댑터 미구현: `/api/` robots 차단, 확인한 공개 예시 페이지 404·sitemap 비어 있음 → 검증 불가 |
| google_news | robots.txt가 `/rss/search` 차단 (켜서 실행하면 `RobotsDisallowed`), 피드 이용 조건도 개인 피드리더 한정 |
| google_alerts | www.google.com robots.txt가 `/alerts/` 차단 |
| greenhouse:example, lever:example | 예시 항목(공개 보드로 동작 검증: Greenhouse 708건, Lever 309건 수집). 초기 회사 중 사용처 없음 |
| 링커리어, 캐치, 자소설닷컴, 잡코리아, 사람인 웹, 원티드 웹, 캠퍼스픽, 인크루트 | 약관/robots.txt상 자동 수집 불가 → 어댑터 없음, README "수동 알림 권장" |
