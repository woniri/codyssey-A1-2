# 🧳 국내 여행 추천 프로그램 (Codyssey A1-2)

사용자가 입력한 여행 날짜를 기반으로 **생성형 AI(Google Gemini API)** 와 **국내 지도/장소 검색 API(Kakao Local REST API)** 를 연동하여, 해당 시기에 가기 좋은 여행지를 추천하고 지역별 맛집 정보와 1일 일정을 자동 생성하는 **CLI 기반 Python 프로그램**입니다.

단일 API 호출이 아니라 **LLM → 장소 검색 API → LLM(리포트 생성)** 으로 이어지는 파이프라인을 직접 설계·구현하는 것이 이 과제의 핵심입니다.

---

## 1. 프로젝트 개요

- CLI 기반 실행 프로그램 (`argparse` 사용)
- LLM API(Gemini) + 지도/장소 API(Kakao Local) 2개 연동
- LLM 출력 → JSON 구조화 → 다음 단계 입력으로 연결되는 데이터 파이프라인
- `results/` 폴더에 원본 데이터(JSON)와 최종 리포트(Markdown) 자동 저장
- API 실패에도 프로그램이 죽지 않는 예외 처리 구조
- API 키는 `.env`로 분리 관리 (코드/제출물에 노출 금지)
- **보너스**: 복수 지역 추천, 결과 캐싱

---

## 2. 전체 시스템 구조 (파이프라인)

> 이 구현은 처음부터 필수 요구사항(단일 지역 추천)이 아니라 **보너스 요구사항인 "복수 지역 추천"을 기본 구조로 통합**해서 만들었습니다. 즉 `recommended_city`(단일 문자열) 대신 `recommended_cities`(2~3개 배열)를 1차 스키마의 기본값으로 사용합니다.

```
사용자 입력 (--date "YYYY-MM-DD")
        ↓
CLI 진입점 (travel_planner.py: main())
        ↓
날짜 형식 검증 (utils/validator.py: validate_date)
        ↓
[캐시 검사] results/{date}_raw.json 존재 여부 확인
  ├─ 있음 → API 호출 없이 저장된 데이터로 바로 리포트 재생성 단계로 이동
  └─ 없음 → 아래 파이프라인 정상 진행
        ↓
1차 LLM 호출 (utils/llm.py: call_gemini, Gemini API - POST)
  → recommended_cities(2~3개), weather, events, reason (JSON)
  → 파싱 실패 시 retry_mode=True 프롬프트로 최대 1회 재시도
        ↓
지역별 맛집 검색 루프 (utils/place.py: search_restaurants, Kakao Local API - GET)
  → recommended_cities를 순회하며 도시별로 맛집 최대 5곳 검색
  → { "도시명": [맛집 리스트] } 형태로 결과 분리 저장 (0건/실패해도 중단 없음)
        ↓
원본 데이터 저장 (utils/file_manager.py: save_raw_json)
  → results/{date}_raw.json (1차 추천 + 지역별 맛집 + errors)
        ↓
2차 LLM 호출 (build_report_prompt + call_gemini, Gemini API - POST)
  → 지역별로 구획된 맛집 데이터를 반영한 최종 Markdown 리포트 생성
        ↓
리포트 저장 (utils/report.py: save_markdown_report)
  → results/{date}_travel_plan.md
```

---

## 3. 프로젝트 폴더 구조

```
travel/
├── travel_planner.py       # 메인 실행 파일 (CLI 진입점, 파이프라인 조립)
├── requirements.txt        # 의존성 (requests, python-dotenv)
├── .env                    # 실제 API 키 보관 (Git 제출 제외)
├── .env.example            # 키 없이 형식만 안내하는 예시 파일
├── .gitignore              # .env 및 캐시/결과물 제외 설정
├── utils/
│   ├── __init__.py
│   ├── validator.py         # 날짜 형식(YYYY-MM-DD) 검증
│   ├── llm.py               # Gemini API 통신 (call_gemini)
│   ├── place.py             # Kakao Local API 기반 맛집 검색 (search_restaurants)
│   ├── file_manager.py      # 원본 데이터(raw.json) 저장 (save_raw_json)
│   └── report.py            # 최종 Markdown 리포트 파일 저장 (save_markdown_report)
└── results/                 # 실행 결과 저장 (자동 생성)
    ├── YYYY-MM-DD_raw.json
    └── YYYY-MM-DD_travel_plan.md
```

> `travel_planner.py`는 각 모듈을 순서대로 호출하는 "조립" 역할만 하고, 실제 로직은 `utils/` 아래로 분리했습니다. (단일 책임 원칙 적용)

---

## 4. 설치 및 실행 방법

### 4-1. 의존성 설치
```bash
pip install -r requirements.txt
```

### 4-2. 실행
```bash
python travel_planner.py --date "2026-10-12"
```

### 4-3. 입력값 검증
- `--date`는 필수 옵션이며, `YYYY-MM-DD` 형식이 아니거나 실제 존재하지 않는 날짜인 경우 사용법 안내를 출력하고 프로그램을 즉시 종료합니다.
- 내부적으로 `datetime.strptime()` + `try-except(ValueError)`로 검증합니다.

### 4-4. 실행 예시 로그
```
[INFO] 입력 날짜: 2026-10-12
[1/3] 1차 추천 지역 후보군 생성 중(LLM)...
  - 추천된 후보 도시 목록: ['강릉', '여수', '경주']
[2/3] 총 3개 추천 지역의 맛집 개별 순회 검색 시작...
  - '강릉' 지역 맛집 검색 API 요청 중...
  - '여수' 지역 맛집 검색 API 요청 중...
  - '경주' 지역 맛집 검색 API 요청 중...
  - 원본 API 수집 데이터 백업 완료 (캐시 생성)
[3/3] 지역별 분리 정리가 반영된 최종 여행 리포트 문서 생성 중(LLM)...

🎉 모든 공정이 완료되었습니다!
👉 최종 산출물 경로: results/2026-10-12_travel_plan.md
```

동일한 날짜로 재실행할 경우:
```
[INFO] 입력 날짜: 2026-10-12
🔄 [CACHE] 기존 캐시 파일(results/2026-10-12_raw.json)을 발견하여 외부 API 호출을 생킵합니다.
[3/3] 지역별 분리 정리가 반영된 최종 여행 리포트 문서 생성 중(LLM)...

🎉 모든 공정이 완료되었습니다!
👉 최종 산출물 경로: results/2026-10-12_travel_plan.md
```

---

## 5. API 키 설정 및 보안 주의사항 (필수)

### 5-1. 왜 코드에 직접 작성하지 않고 `.env`로 관리하는가
1. **민감 정보 노출 방지**: GitHub 등 공개 저장소에 코드를 올릴 때 키가 함께 노출되는 사고를 막습니다. 키가 유출되면 무단 과금이나 계정 탈취로 이어질 수 있습니다.
2. **운영 편의성**: 개발/테스트/운영 환경마다 다른 키를 사용해야 할 때, 코드 수정 없이 `.env` 파일만 교체하면 됩니다.
3. **쿼터/과금 사고 예방**: 키가 코드에 박혀 있으면 재배포·공유 시마다 유출 위험이 반복됩니다.

### 5-2. 설정 방법
프로젝트 루트에 `.env` 파일을 생성하고 아래 형식으로 작성합니다. (실제 키 값은 절대 커밋/제출하지 않습니다.)

```
GEMINI_API_KEY="본인의_Gemini_API_키"
GEMINI_MODEL="gemini-1.5-flash"
KAKAO_REST_API_KEY="본인의_Kakao_REST_API_키"
```

> 참고: Kakao REST API 키 사용 시, 카카오 디벨로퍼스 콘솔의 [플랫폼] 설정에 사용 중인 주소(예: `http://localhost`)가 등록되어 있어야 403 오류를 방지할 수 있습니다.

환경변수로 직접 설정하는 방법(참고용, 세션에만 적용):
```bash
# macOS/Linux
export GEMINI_API_KEY="YOUR_KEY"

# Windows PowerShell
$env:GEMINI_API_KEY="YOUR_KEY"
```

### 5-3. 유출 방지 조치
- `.env`는 `.gitignore`에 등록되어 Git에 커밋되지 않습니다.
- 공유용으로는 값이 비어 있는 `.env.example`만 제공합니다.
- 로그, README, 결과 JSON/MD 어디에도 실제 키 값이 출력되지 않도록 처리했습니다.

---

## 6. 기능 상세

### 6-1. LLM 연동 – 복수 지역 및 날씨/행사 정보 (1차 추천)
- 담당 함수: `travel_planner.py`의 `build_prompt()` + `utils/llm.py`의 `call_gemini()`
- 입력: 사용자가 입력한 `date`
- 프롬프트에 엄격한 JSON 스키마를 명시하여, 자유 텍스트가 아닌 **파싱 가능한 JSON**만 출력하도록 강제합니다.
- 1차 스키마 (배열 기반, 처음부터 2~3개 지역을 받도록 설계):
  ```json
  {
    "recommended_cities": ["강릉", "여수", "경주"],
    "weather": "10월 중순 평균 18도 내외, 선선하고 쾌청함",
    "events": ["지역별 가을 축제 후보 1~3개"],
    "reason": "이 도시들을 각각 추천하는 이유 요약 2~4문장"
  }
  ```
- JSON 파싱 실패 시 `build_prompt(date, retry_mode=True)`로 "마크다운 블록/주석 없이 순수 JSON만 반환하라"는 경고 문구를 추가해 **최대 1회** 재요청합니다.
- `parse_json()` 함수가 Gemini 응답에 섞인 ` ```json ` 코드블록 기호를 먼저 제거한 뒤 `json.loads()`로 파싱합니다.

### 6-2. 지도/장소 검색 API 연동 – 지역별 맛집 검색
- 담당 함수: `utils/place.py`의 `search_restaurants(city_name)`
- 입력: 1차 JSON의 `recommended_cities` 배열을 `for` 루프로 순회
- Kakao Local 키워드 검색 API(`GET /v2/local/search/keyword.json`)에 `"{도시명} 맛집"`을 쿼리로 보내 최대 5곳 요청
- 인증은 `Authorization: KakaoAK {키}` 헤더 방식
- 정제 필드: `name`, `address`(도로명 우선, 없으면 지번), `category`(대분류 제거 후 최종 분류만 추출), `url`, `x`, `y`
- 아래 3가지 실패 상황을 모두 처리하며, 어떤 경우에도 빈 리스트 `[]`와 에러 딕셔너리를 반환해 파이프라인이 멈추지 않습니다.
  - `KAKAO_REST_API_KEY` 미설정 → `AUTH_ERROR`
  - HTTP 401/403 → `AUTH_ERROR`, 그 외 HTTP 오류 → `API_ERROR`
  - 검색 결과 0건 → `EMPTY_RESULT`
  - 네트워크/파싱 예외 → `NETWORK_OR_PARSING_ERROR`
- 도시별 결과는 `data["places"][city] = city_places` 형태로 분리 적재됩니다.

### 6-3. LLM 연동 – 지역별 최종 리포트 생성
- 담당 함수: `travel_planner.py`의 `build_report_prompt()` + `call_gemini()`
- 입력: 1차 추천 JSON(`recommended_cities`, `weather`, `reason`) + 도시별 맛집 딕셔너리(`places`)
- `build_report_prompt()` 내부에서 도시마다 맛집 유무를 먼저 텍스트로 정리(`places_text`)한 뒤, 이를 프롬프트에 그대로 삽입해 LLM이 지역별로 명확히 구획된 Markdown을 작성하도록 유도합니다.
- 맛집이 없는 도시는 `"🍽️ 맛집 정보: 데이터 없음 (장소 검색 결과 0건)"`으로 자동 표기됩니다.
- 출력 리포트 구성: 추천 후보지 개요 → 시즌 날씨 정보 → 지역별 상세 안내 및 맛집 → 도시별 당일치기 가이드 → 시스템 에러 요약

---

## 7. 모듈별 코드 상세 설명

### `travel_planner.py` — 파이프라인 조립 및 CLI 진입점
- `main()`이 전체 흐름(검증 → 캐시 확인 → LLM → 장소 검색 → 저장 → 리포트)을 순서대로 호출하는 컨트롤러 역할만 합니다.
- 캐싱 로직이 이 파일 안에 직접 구현되어 있습니다: `results/{date}_raw.json`이 이미 있으면 `use_cache = True`로 표시하고 API 호출 블록 전체를 건너뜁니다.
  ```python
  if os.path.exists(raw_file_path):
      with open(raw_file_path, "r", encoding="utf-8") as f:
          data = json.load(f)
      use_cache = True
  ```
- `errors` 리스트는 함수 전역이 아니라 `main()` 지역 변수로 관리되며, 1차 파싱 실패/재시도 실패, 장소 검색 실패가 모두 이 리스트에 누적된 뒤 `save_raw_json()`으로 함께 저장됩니다.

### `utils/validator.py` — 날짜 검증
```python
def validate_date(date_string):
    try:
        datetime.strptime(date_string, "%Y-%m-%d")
        return True
    except ValueError:
        return False
```
- `strptime`이 `2026-02-30`처럼 형식은 맞지만 실제 존재하지 않는 날짜도 `ValueError`로 걸러주기 때문에, 형식 검증과 실존 날짜 검증을 한 번에 처리합니다.

### `utils/llm.py` — Gemini API 통신
- `.env`에서 `GEMINI_API_KEY`, `GEMINI_MODEL`을 읽어 요청 URL을 동적으로 구성합니다.
- 키가 없으면 `ValueError`를 즉시 발생시켜 상위(`main`)에서 잡지 못하면 프로그램이 종료되도록 설계했습니다(요구사항의 "키 미설정 시 즉시 종료" 충족).
- `response.raise_for_status()`로 HTTP 오류를 먼저 걸러내고, 응답 JSON 구조(`candidates[0].content.parts[0].text`)가 예상과 다르면 별도로 `ValueError`를 던집니다.

### `utils/place.py` — Kakao Local 맛집 검색
- 함수 시그니처가 `tuple[list, dict | None]`으로, **성공/실패와 무관하게 항상 같은 형태**(맛집 리스트, 에러 정보 또는 `None`)를 반환하도록 설계해 호출부(`travel_planner.py`)의 처리 로직을 단순하게 유지합니다.
- `try / except requests.exceptions.HTTPError / except Exception` 3단 구조로 인증 오류, 일반 HTTP 오류, 네트워크·파싱 오류를 구분해서 `type` 필드에 각각 다른 값을 남깁니다.

### `utils/file_manager.py` — 원본 데이터 저장
- `save_raw_json()`이 `recommended_cities`, `weather`, `events`, `reason`, `places`, `errors`를 하나의 `payload` 딕셔너리로 모아 `json.dump(..., ensure_ascii=False)`로 저장합니다. `ensure_ascii=False` 덕분에 한글이 유니코드 이스케이프(`\uXXXX`) 없이 그대로 저장되어 가독성이 좋습니다.

### `utils/report.py` — 리포트 파일 저장
- Gemini가 생성한 Markdown 문자열을 가공 없이 그대로 `results/{date}_travel_plan.md`에 씁니다. 리포트의 내용/형식 제어는 `travel_planner.py`의 `build_report_prompt()`(프롬프트 설계)에서 담당하고, 이 모듈은 "파일 저장"이라는 단일 책임만 가집니다.

---

## 8. 에러 처리 정책

프로그램은 어떤 외부 장애 상황에서도 메인 흐름이 완전히 멈추지 않는 **결함 허용(Fault Tolerance)** 원칙을 따르며, 발생한 오류는 `errors` 리스트에 누적되어 최종 리포트 하단에 표기됩니다.

| 상황 | 대응 |
|---|---|
| API 키 미설정 | 즉시 종료 + 설정 방법 안내 출력 |
| 날짜 형식 오류 | 즉시 종료 + 사용법 안내 |
| 지도/장소 API 실패(401/403/네트워크/쿼터) | 맛집 섹션을 "데이터 없음"으로 처리, 리포트 생성은 계속 진행 |
| 장소 검색 결과 0건 | 재시도 없이 "데이터 없음"으로 다음 단계 진행 |
| LLM JSON 파싱 실패 | "필수 키만 다시 JSON으로 출력"하도록 프롬프트를 수정해 **최대 1회** 재시도, 그래도 실패 시 기본값(빈 필드) 객체로 대체 후 계속 진행 |

예시 (원본 JSON의 오류 요약):
```json
{
  "errors": [
    {"step": "place_search", "type": "EMPTY_RESULT", "message": "0 results for query=..."}
  ]
}
```

---

## 9. 결과물 확인 방법

실행이 완료되면 `results/` 폴더에 날짜 기준으로 아래 2개 파일이 생성됩니다.

- **`results/YYYY-MM-DD_raw.json`**
  1차 추천 JSON(파싱 결과), 맛집 검색 결과(리스트, 0건 가능), 오류 요약(`errors`)을 포함한 원본 데이터입니다. 동일 날짜 재실행 시 캐시로도 활용됩니다.

- **`results/YYYY-MM-DD_travel_plan.md`**
  추천 지역, 날씨, 행사, 맛집, 1일 일정, 오류 요약이 정리된 최종 리포트입니다. VS Code 등에서 Markdown 미리보기(`Ctrl+K V` / `Cmd+K V`)로 확인할 수 있습니다.

---

## 10. 보너스 과제 구현 내용

### 9-1. 복수 지역 추천
- 1차 추천 스키마 자체를 `recommended_city`(단일 문자열)가 아니라 처음부터 `recommended_cities`(2~3개 배열)로 설계했습니다. (`build_prompt()`)
- `main()`에서 `recommended_cities`를 `for` 루프로 순회하며 도시별로 `search_restaurants()`를 호출하고, `data["places"][city] = city_places` 형태의 중첩 구조로 데이터를 분리 적재합니다.
- `build_report_prompt()`가 도시별 맛집 유무를 미리 텍스트로 정리해 프롬프트에 넣어, 최종 리포트가 지역별로 명확히 구획되도록 만들었습니다.
- 배움 포인트: 반복 처리(루프) + API 요청 관리 + 결과 구조 설계

### 9-2. 결과 캐싱
- 동일한 `--date`로 재실행할 경우, `main()`이 API 호출 전에 `results/{date}_raw.json` 캐시 파일의 존재 여부를 먼저 확인합니다.
- 캐시가 있으면 Gemini/Kakao API 호출을 모두 건너뛰고, 저장된 원본 데이터(`data`)로 리포트만(`build_report_prompt` + `call_gemini`) 다시 생성합니다.
- 캐시 파일 읽기 자체가 실패하는 경우(손상된 JSON 등)에는 `use_cache`를 `False`로 되돌려 정상적으로 API를 재호출합니다.
- 배움 포인트: 외부 API 비용/속도 최적화의 기본 원리 체득

---

## 11. 과제 목표에 대한 설명 (구술 대비 요약)

### Q1. REST API의 요청/응답 구조와 GET/POST의 차이는?
- **GET**: 데이터 조회(Read)에 사용. 파라미터가 URL 쿼리 스트링(`?query=강릉`)으로 전송됨. 이 프로그램의 Kakao Local 장소 검색이 GET 방식.
- **POST**: 리소스 생성/변경이나 큰 데이터 전송에 사용. 데이터가 URL이 아닌 HTTP Body에 JSON으로 담겨 전송됨. 이 프로그램의 Gemini API 호출(복잡한 프롬프트 전달)이 POST 방식.

### Q2. LLM 출력을 JSON으로 구조화해 다음 단계 입력으로 쓰는 흐름은?
- LLM은 기본적으로 자유 형식 텍스트를 반환하므로 그대로는 코드에서 활용하기 어렵습니다.
- 프롬프트 안에 엄격한 JSON 스키마와 제약 조건을 명시해 AI가 순수 JSON만 출력하도록 유도합니다.
- 파이썬에서 `json.loads()`로 파싱한 뒤 `recommended_city(s)` 값을 꺼내, 이를 지도 API의 검색 쿼리 인자로 그대로 사용합니다. 이 연결이 파이프라인의 핵심입니다.

### Q3. 외부 API 호출에서 발생하는 대표 오류와 대응 원칙은?
- **인증/권한 오류(401/403)**: 키 미설정 시 즉시 종료 + 안내, 가동 중 발생 시 해당 섹션만 "데이터 없음" 처리 후 계속 진행.
- **쿼터 초과/네트워크 오류/결과 0건**: 예외를 잡아 오류 로그만 남기고 다음 단계로 진행 (Graceful Degradation).
- **JSON 파싱 오류**: 프롬프트를 강화해 최대 1회 재시도, 그래도 실패하면 기본값으로 대체해 무한 재시도를 방지.

### Q4. API 키를 코드에 직접 쓰지 않고 `.env`/환경변수로 관리하는 이유는?
- 코드 공유·협업 시 키가 실수로 공개되는 것을 방지하기 위함입니다.
- 환경별로 다른 키를 코드 수정 없이 교체할 수 있어 운영/배포에 유리합니다.
- 과금이나 쿼터가 걸린 서비스에서 발생할 수 있는 사고를 예방합니다.

---

## 12. 제약 사항 체크리스트

- [x] API 키를 코드/README/결과물에 직접 작성하지 않음 (`.env` 사용)
- [x] 키 미설정 시 즉시 종료 + 안내
- [x] 지도/장소 API 실패 시에도 리포트 생성 계속 진행
- [x] LLM JSON 파싱 실패 시 재시도 최대 1회로 제한 (무한 재시도 금지)
- [x] Python 3.10 이상, 터미널 실행 (웹 UI 없음)

---

## 13. Repository

https://github.com/woniri/codyssey-A1-2
