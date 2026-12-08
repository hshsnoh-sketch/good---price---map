# 응모 탭 일일 피드 계약 — `data/daily-entries.json`

천안·아산 지도 웹앱의 7번째 탭 **`응모`**가 읽는 데이터 파일입니다.
페이지(`entries/index.html` + `entries/entries.js` + `entries/entries.css`)는 항목을 코드에 넣지 않고
**이 JSON 하나만 fetch해서** 목록을 그립니다. 매일 07:30 갱신 루틴은 **이 파일만 바꾸면** 되고,
페이지 코드는 건드리지 않습니다.

| 항목 | 값 |
| --- | --- |
| 데이터 파일 | `good-price-map/data/daily-entries.json` (Pages 주소: `https://hshsnoh-sketch.github.io/good---price---map/data/daily-entries.json`) |
| 화면 | `good-price-map/entries/index.html` (Pages: `https://hshsnoh-sketch.github.io/good---price---map/entries/`) |
| 갱신 | 매일 07:30 KST 별도 루틴 → 08:00 반영 확인 |
| 인코딩 | UTF-8, JSON(배열 순서 무관 — 페이지가 마감 임박순으로 다시 정렬) |
| 캐시 | 페이지가 `fetch(url, {cache: 'no-cache'})`로 읽음. Pages 빌드 반영에 1분 안팎 걸릴 수 있음 |

---

## 1. 최상위 구조

```json
{
  "updatedAt": "2026-12-08T09:40:00+09:00",
  "source": "공공기관·지자체 공식 공고와 응모 폼 직접 확인 (이벤트 목록 참고: ddalkak.work)",
  "note": "마감이 지난 항목은 넣지 않습니다. 확인하지 못한 값은 null 또는 '미공지'로 둡니다.",
  "items": [ /* 아래 2번 항목들 */ ]
}
```

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `updatedAt` | string (ISO 8601, KST 오프셋) | ✔ | 이 피드를 마지막으로 확인·갱신한 시각. 화면 상단 “갱신 12.08 09:40”에 그대로 표시됨 |
| `source` | string | ✔ | 자료 출처 요약(사람이 읽는 문장) |
| `note` | string | – | 운영 메모. 화면에 표시되지 않음 |
| `items` | array | ✔ | 응모 항목 목록. **8~15건** 권장. 비우면 화면에 “표시할 응모가 없습니다”가 뜸 |

`updatedAt`이 없거나 형식이 틀리면 화면은 “갱신 시각 미확인”으로 표시하고 목록은 그대로 그립니다.

---

## 2. 항목(`items[]`) 필드

| 필드 | 타입 | 필수 | 규칙 |
| --- | --- | --- | --- |
| `id` | string | ✔ | 항목 고유 키. **딸깍 이벤트 slug**를 그대로 쓰는 것을 권장(예: `kofice-now-december-quiz-2612`). 같은 이벤트가 다음 날에도 남으면 같은 id를 유지 |
| `title` | string | ✔ | **`"{org} · {event}"`** 형식. 페이지는 이 값을 `title` 속성(접근성·툴팁)으로 쓰고, 화면 제목은 `event`로 표시 |
| `event` | string | ✔ | 기관명을 뺀 이벤트명. 화면 큰 제목 |
| `org` | string | ✔ | 주최 기관명. `title` 안에 반드시 포함되어야 함(검증 규칙) |
| `type` | string | ✔ | `"quiz"` 또는 `"survey"`만 허용. 화면 필터(퀴즈/설문)와 배지가 이 값으로 결정됨 |
| `eligibility` | string | – | 참여 대상·조건 한 줄(예: `"누구나 · 로그인 불필요"`). 확인 못 하면 `null` |
| `prize` | string | – | **확인된 경품만.** 금액·인원을 모르면 `null`(화면은 “경품” 줄을 생략). “미공지”라고 적어도 됨 |
| `deadline` | string | ✔(모르면 `null`) | `YYYY-MM-DD` 또는 `YYYY-MM-DDTHH:MM+09:00`. 시각을 모르면 날짜만. **추정해서 채우지 말 것** |
| `deadlineNote` | string | – | 화면에 보이는 마감 문구(예: `"12.9(수) 18:00 마감"`). `deadline`이 `null`이면 “마감 시각 미확인” 대신 이 문구를 씀 |
| `url` | string (https) | ✔ | 기관 공식 공고(블로그·누리집·SNS 게시물) 주소 |
| `applyUrl` | string (https) | ✔ | 실제 응모 폼(네이버 폼·구글 폼) 주소. **본인인증·로그인 필수 링크는 넣지 않음** |
| `announceDate` | string | – | 당첨 발표일 `YYYY-MM-DD`. 공고에 없으면 `null` |
| `announceNote` | string | – | 발표 방식(예: `"개별 문자"`, `"공지에 없음"`). `"공지에 없음"`이면 화면은 “발표 미공지”로 표시 |
| `completed` | boolean | ✔ | 사용자가 이미 응모를 마친 이벤트면 `true`(화면에 `✓ 응모 완료`). **마감이 지나지 않은 건만 `true`** |
| `verifiedAt` | string (ISO 8601) | ✔ | 이 항목의 공고·응모 폼을 실제로 확인한 시각(예: `2026-12-08T09:33:00+09:00`) |
| `source` | string (https) | – | 선별에 참고한 목록 페이지(예: 딸깍 이벤트 페이지) |

### 값 규칙

1. **추정 금지** — 자격·경품·마감 시각을 확인하지 못했으면 `null` 또는 “미공지”로 둡니다.
   `deadline`을 임의의 날짜로 채우면 마감된 이벤트가 계속 노출되거나, 살아 있는 이벤트가 사라집니다.
2. **마감 지난 항목은 넣지 않습니다.** 페이지도 한 번 더 걸러내지만(오늘 KST 기준), 피드에 남기면
   “오늘 마감”이 잘못 표시될 수 있습니다.
3. **개인정보 금지** — 이름·전화번호·이메일·주소 등 사용자 정보를 절대 넣지 않습니다. 페이지는 링크만 안내합니다.
4. `type`은 소문자 `quiz`/`survey`만. 그 외 값은 화면에서 필터에 잡히지 않습니다.
5. 같은 이벤트를 중복으로 넣지 않습니다(`id` 중복 금지).

---

## 3. 실제 예시 (현재 파일의 한 항목)

```json
{
  "id": "kofice-now-december-quiz-2612",
  "title": "한국국제문화교류진흥원 · KOFICE NOW 12월호 퀴즈 이벤트",
  "event": "KOFICE NOW 12월호 퀴즈 이벤트",
  "org": "한국국제문화교류진흥원",
  "type": "quiz",
  "eligibility": "누구나 · 로그인 불필요",
  "prize": "배달의민족 모바일 상품권 1만원권 (5명) · 투썸플레이스 5,000원권 (10명)",
  "deadline": "2026-12-18",
  "deadlineNote": "12.18(금)까지 · 마감 시각 미공지",
  "url": "https://blog.naver.com/kofice/224503940929",
  "applyUrl": "https://docs.google.com/forms/d/e/1FAIpQLSc8wa9Zi0QuaiDMR8vRO9Y6zWN1d9SCJVpQKdSyxHlPpbUndg/viewform",
  "announceDate": null,
  "announceNote": "당첨자 개별 안내",
  "completed": false,
  "verifiedAt": "2026-12-08T09:33:00+09:00",
  "source": "https://ddalkak.work/events/kofice-now-december-quiz-2612"
}
```

시각까지 있는 마감 예시: `"deadline": "2026-12-09T18:00+09:00"`, `"deadlineNote": "12.9(수) 18:00 마감"`.
경품 미확인 예시: `"prize": null`.

---

## 4. 페이지 동작 (갱신 루틴이 기대해도 되는 것)

- **정렬**: 마감 임박순(`deadline` 오름차순). `deadline`이 `null`인 항목은 맨 뒤, 배지는 “마감 미확인”.
- **D-day**: 한국시간 기준. `0`이면 “오늘 마감”, `1~3`은 주황 강조, 그 외 `D-n`.
  `deadline`에 시각이 있고 그 시각이 지났으면 그 항목은 숨김.
- **마감 제외**: `deadline`이 지난 항목은 화면에서 자동 제외(피드가 늦게 갱신돼도 안전).
- **필터**: 전체 / 퀴즈 / 설문. 상단 요약 칩은 전체·퀴즈·설문·3일 내 마감 건수.
- **링크**: 제목·`공고` 버튼 → `url`, `응모하기` 버튼 → `applyUrl`. 모두 새 창(`rel="noopener noreferrer"`).
- **개인정보 입력 없음**: 페이지에는 폼·전송 기능이 없습니다.

### 실패 시 동작

| 상황 | 페이지 |
| --- | --- |
| JSON 404·문법 오류·`items` 없음 | “응모 목록을 불러오지 못했습니다 · 다시 불러오기” 안내. 이전 화면은 남지 않음(새로고침 시) |
| `deadline` 해석 불가 | 그 항목만 “마감 미확인”으로 표시(목록 유지) |
| `url`/`applyUrl`이 https가 아님 | 해당 링크 버튼을 만들지 않음 |
| `event`/`title` 없음 | 그 항목만 건너뜀 |

**조사 실패 시 피드 보존**: 갱신 루틴이 새 목록을 만들지 못했으면(사이트 접속 실패·파싱 실패 등)
`data/daily-entries.json`을 **덮어쓰지 말고 그대로 둡니다**. 기존 파일이 남아 있으면 페이지는 계속 동작합니다.
파일을 쓸 때는 임시 파일에 쓴 뒤 `os.replace()`로 바꿔, 쓰다 만 JSON이 배포되지 않게 합니다.

---

## 5. 갱신 루틴 체크리스트 (07:30)

1. 소스 확인: `https://ddalkak.work/agent.md`(로그인 불필요 목록) + 각 기관 공식 공고.
2. 선별: **전국 누구나**(로그인·본인인증·지역 제한 없는 것 우선) · **현재 응모 기간 열림** · 퀴즈/설문 구분 명확. 8~15건.
3. 각 건 확인:
   - 공식 공고 `url` 열어 이벤트명·기간·경품·발표 확인
   - `applyUrl`이 HTTP 200이고 폼 제목이 맞는지 확인(마감·종료 표시가 없는지)
   - 확인 시각을 `verifiedAt`에 기록
4. `completed`: `scheduled-actions/🎁-매일-공공기관-퀴즈-응모/notes.md`와 대조해 이미 응모한 건만 `true`.
5. 마감 지난 항목 제거 → `updatedAt`을 현재 KST 시각으로 → 임시 파일 작성 → `os.replace()`로 교체.
6. 검증: `python3 tools/validate.py`(응모 피드 규칙 포함) 오류 0건 확인 후 커밋·푸시.
7. 배포 확인: Pages 반영 뒤 `entries/`에서 목록 건수와 상단 갱신 시각이 바뀌었는지 확인.

### 스키마 변경 규칙

- 필드 **추가**는 가능(페이지는 모르는 필드를 무시). 필드 **이름 변경·삭제**는 페이지 수정이 필요하므로 금지.
- `id`·`title`·`event`·`org`·`type`·`deadline`·`url`·`applyUrl`·`completed`·`verifiedAt`는 필수 계약입니다.
- 이 문서를 바꾸면 `tools/validate.py`의 `ENTRY_FIELDS`와 `entries/entries.js`도 함께 맞춰야 합니다.
