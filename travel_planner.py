import argparse
import json
from dotenv import load_dotenv
from utils.validator import validate_date
from utils.llm import call_gemini
from utils.file_manager import save_raw_json
from utils.place import search_restaurants
from utils.report import save_markdown_report

# 프로그램 실행 시 최우선으로 .env 파일의 환경변수를 로드합니다.
load_dotenv()

def build_prompt(date: str, retry_mode: bool = False) -> str:
    warning_msg = ""
    if retry_mode:
        warning_msg = "\n⚠️ 경고: 이전 응답의 JSON 파싱에 실패했습니다. 절대로 마크다운 블록이나 주석, 앞뒤 설명 없이 오직 순수한 JSON 텍스트만 반환하세요."

    return f"""
당신은 전문 국내 여행 플래너입니다. 사용자가 입력한 날짜(date)의 계절, 기후, 지역별 행사/축제 정보를 고려하여 최적의 국내 여행지 1곳을 추천해주세요.{warning_msg}

[입력 날짜]
{date}

[출력 형식 및 제약 조건]
- 반드시 아래 명시된 JSON 구조와 데이터 타입만 출력하세요. 다른 안내 문구나 추가 설명은 일체 금지합니다.
- 반드시 JSON 파싱이 완벽하게 가능한 텍스트여야 합니다.

[1차 JSON 최소 스키마]
{{
  "recommended_city": "string (예: '제주', '강릉')",
  "weather": "string (해당 시기의 일반적인 날씨 요약)",
  "events": [
    "string (행사/축제 후보 1~3개)"
  ],
  "reason": "string (추천 근거 2~4문장)"
}}
"""

def build_report_prompt(date: str, raw_data: dict) -> str:
    """
    1차 데이터와 맛집 리스트를 바탕으로 최종 마크다운 리포트 작성을 요청하는 프롬프트입니다.
    """
    # 맛집 리스트 마크다운 텍스트화 처리
    places = raw_data.get("places", [])
    if not places:
        places_text = "- 데이터 없음 (장소 검색 결과 0건)"
    else:
        places_text = ""
        for p in places:
            places_text += f"- **{p['name']}** ({p['category']})\n  - 주소: {p['address']}\n  - 링크: {p['url']}\n"

    return f"""
당신은 멋진 여행 리포트를 작성하는 전문 에디터입니다. 
아래 수집된 원본 데이터를 바탕으로 사용자를 위한 깔끔하고 가독성 높은 풍부한 Markdown 형식의 여행 리포트를 작성해 주세요.

[원본 데이터]
- 여행 날짜: {date}
- 추천 지역: {raw_data.get('recommended_city')}
- 날씨 요약: {raw_data.get('weather')}
- 추천 이유: {raw_data.get('reason')}
- 행사/축제 목록: {', '.join(raw_data.get('events', []))}
- 수집된 맛집 정보:
{places_text}

[출력 요구사항 및 형식]
반드시 아래의 마크다운 헤더 구조를 포함하여 작성하세요. 
맛집 리스트가 없을 경우 반드시 '데이터 없음'으로 표기해야 합니다.
사용자에게 친근하고 매력적인 톤앤매너로 하루 일정 제안(오전/오후/저녁)까지 풍부하게 작성해 주세요.

# {date} 국내 여행 추천 리포트

## 📍 추천 지역 및 이유 Summary
(여기에 추천 지역과 추천 이유 요약 작성)

## 🌤️ 날씨 요약
(날씨 정보를 상세하고 친절하게 설명)

## 🥳 행사/축제 안내
(전달받은 행사/축제 목록을 기반으로 소개)

## 🍽️ 맛집 추천
{places_text}

## 🗓️ 추천 1일 일정 제안
(오전 / 오후 / 저녁 동선을 고려하여 풍성하게 제안)

## ⚠️ 에러 요약 (errors)
(진행 중 발생한 오류 목록이 있다면 여기에 작성하고, 없다면 '특이사항 없음'으로 표기)
"""

def parse_json(response: str) -> dict:
    cleaned = response.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
        
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
        
    return json.loads(cleaned.strip())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        nargs='?',
        help="여행 날짜 (YYYY-MM-DD)"
    )
    args = parser.parse_args()

    # 내부적으로 에러 요약을 관리할 리스트 (과제 필수 요구사항)
    errors = []

    # #️⃣ 1. 입력 체크
    if not args.date:
        print("❌ 날짜를 입력해야 합니다.")
        print("사용법: python travel_planner.py --date YYYY-MM-DD")
        exit(1)

    # #️⃣ 2. 형식 검증
    if not validate_date(args.date):
        print("❌ 날짜 형식이 올바르지 않습니다.")
        print("예: 2026-07-15")
        exit(1)
        
    print(f"[INFO] 입력 날짜: {args.date}")

    # #️⃣ 3. Gemini 호출 및 JSON 파싱
    print("[1/3] 1차 추천 생성 중(LLM)...")
    prompt = build_prompt(args.date, retry_mode=False)
    response = call_gemini(prompt)

    data = {}
    try:
        data = parse_json(response)
        print(f"  - 추천된 도시: '{data.get('recommended_city')}'")
    except Exception as e:
        print("⚠️ 1차 JSON 파싱 실패. 다시 시도합니다 (최대 1회)...")
        errors.append({
            "step": "llm_recommendation",
            "type": "JSON_PARSE_FIRST_FAIL",
            "message": str(e)
        })
        
        retry_prompt = build_prompt(args.date, retry_mode=True)
        retry_response = call_gemini(retry_prompt)
        
        try:
            data = parse_json(retry_response)
            print("✅ 2차 재시도 파싱 성공!")
            print(f"  - 추천된 도시: '{data.get('recommended_city')}'")
        except Exception as retry_err:
            print("❌ 2차 재시도 최종 실패. 필수 키만 비어있는 상태로 진행합니다.")
            errors.append({
                "step": "llm_recommendation",
                "type": "JSON_PARSE_FINAL_FAIL",
                "message": str(retry_err)
            })

    # #️⃣ 4. 지도/장소 API 연동 - 맛집 검색
    city_name = data.get("recommended_city")
    places = []
    
    if city_name:
        print("[2/3] 맛집 검색 중(지도/장소 API)...")
        places, place_error = search_restaurants(city_name)
        
        if place_error:
            print(f"  - 안내: 맛집 검색 진행 중 이슈 발생 ({place_error['type']})")
            errors.append(place_error)
        else:
            print(f"  - 맛집 {len(places)}곳 검색 완료")
            
        data["places"] = places
    else:
        print("[2/3] 맛집 검색 중... (추천 도시 정보가 없어 검색을 건너뜁니다)")
        data["places"] = []

    # #️⃣ 5. 중간 취합 데이터 JSON 저장
    raw_file_path = save_raw_json(args.date, data, errors)
    with open(raw_file_path, "r+", encoding="utf-8") as f:
        file_data = json.load(f)
        file_data["places"] = data["places"]
        f.seek(0)
        json.dump(file_data, f, indent=4, ensure_ascii=False)
        f.truncate()
        
    print(f"  - 원본 데이터 업데이트 및 저장 완료: {raw_file_path}")

    # #️⃣ 6. 최종 여행 리포트 마크다운 생성 및 저장
    print("[3/3] 최종 리포트 생성 중(LLM)...")
    report_prompt = build_report_prompt(args.date, data)
    report_response = call_gemini(report_prompt)
    
    # 생성된 리포트 .md 파일로 디스크 저장
    report_file_path = save_markdown_report(args.date, report_response)
    
    print("\n🎉 완료! 모든 프로세스가 성공적으로 끝났습니다.")
    print(f"👉 생성된 최종 리포트 파일 경로: {report_file_path}")

if __name__ == "__main__":
    main()