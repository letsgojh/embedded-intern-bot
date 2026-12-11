# 출처별 작동 여부 (실제 요청 확인)

확인 시각은 KST. "수집"은 1회 실행 시 어댑터가 가져온 공고 수, "통과"는 키워드 필터·마감 필터를 통과한 수.

| 출처 | 종류 | 상태 | 수집 | 통과 | 확인 시각 | 비고 |
|---|---|---|---|---|---|---|
| recruiter:ligdna | recruiter | ✅ | 1 | 1 | 2026-12-12 01:52 | |
| recruiter:mobis | recruiter | ✅ | 11 | 2 | 2026-12-12 01:52 | |
| recruiter:hlgroup | recruiter | ✅ | 7 | 2 | 2026-12-12 01:52 | HL만도·HL Klemove 접두어만 |
| recruiter:kefico | recruiter | ✅ | 2 | 1 | 2026-12-12 01:52 | |
| recruiter:satreci | recruiter | ⛔ 비활성 | - | - | 2026-12-12 01:52 | robots.txt Disallow: /, 사이트 미게시 |
| greetinghr:suprema | greetinghr | ✅ | 21 | 0 | 2026-12-12 01:53 | 현재 공고 전부 경력직 |
| greetinghr:autoever | greetinghr | ✅ | 56 | 0 | 2026-12-12 01:53 | 현재 공고 전부 경력직 |
| eightfold:infineon | eightfold | ✅ | 6 | 1 | 2026-12-12 01:54 | Internship - Embedded Systems Engineering |
| eightfold:qualcomm | eightfold | ✅ | 19 | 2 | 2026-12-12 01:54 | 2페이지(10개씩) |
| workday:nxp | workday | ✅ | 6 | 0 | 2026-12-12 01:54 | 현재 한국 공고 전부 경력직 |
| oracle:ti | oracle_hcm | ✅ | 7 | 0 | 2026-12-12 01:55 | 현재 한국 공고에 인턴/신입 없음 |
| aumovio | aumovio | ✅ | 34 | 4 | 2026-12-12 01:56 | 5페이지 순회 후 한국만. 통과 4건은 유형(인턴/신입) 키워드 없어 미전송 |
| hanwhain:systems | hanwhain | ✅ | 5 | 0 | 2026-12-12 01:57 | 현재 경력·인재풀만 |
| lg:magna | lg_careers | ✅ | 5 | 2 | 2026-12-12 01:58 | 인턴 2건 |
| lotte:canon | lotte | ✅ | 2 | 1 | 2026-12-12 02:00 | 롯데 채용 32건 중 캐논코리아만. 인턴전형 1건 |
| greenhouse:example | greenhouse | ✅ (예시, 기본 off) | 708 | 0 | 2026-12-12 02:02 | 공개 보드로 동작 검증. 초기 회사 중 사용처 없음 |
| lever:example | lever | ✅ (예시, 기본 off) | 309 | 0 | 2026-12-12 02:02 | 공개 보드로 동작 검증 |
| smartrecruiters:aumovio | smartrecruiters | ⛔ 비활성 | - | - | 2026-12-12 02:02 | api.smartrecruiters.com robots.txt 전체 차단 |
| ninehire | - | ⛔ 미구현 | - | - | 2026-12-12 02:02 | /api/ robots 차단, 활성 예시 페이지 없음(404) → 검증 불가 |
