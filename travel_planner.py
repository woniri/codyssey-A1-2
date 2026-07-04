import argparse
import json
from utils.validator import validate_date
from utils.llm import call_gemini
from utils.file_manager import save_raw_json

def build_prompt(date: str, retry_mode: bool = False) -> str:
    """
    Gemini에 전달할 프롬프트를 생성합니다.
    retry_mode가 True일 경우, 파싱 실패를 방지하기 위해 제약을 더욱 강조합니다.
    """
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

def parse_json(response: str) -> dict:
    # 🧼 앞뒤 공백 및 줄바꿈 제거
    cleaned = response.strip()
    
    # ✂️ 제미나이가 임의로 붙이는 마크다운 코드 블록 방어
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

    # #️⃣ 3. Gemini 호출 및 JSON 파싱 (에러 처리 및 1회 재시도 포함)
    print("[1/3] 1차 추천 생성 중(LLM)...")
    prompt = build_prompt(args.date, retry_mode=False)
    response = call_gemini(prompt)

    data = {}
    try:
        data = parse_json(response)
    except Exception as e:
        # 1차 실패 시 에러 로깅 후 재시도 수행
        print("⚠️ 1차 JSON 파싱 실패. 다시 시도합니다 (최대 1회)...")
        errors.append({
            "step": "llm_recommendation",
            "type": "JSON_PARSE_FIRST_FAIL",
            "message": str(e)
        })
        
        # 프롬프트를 강화하여 2차 재요청
        retry_prompt = build_prompt(args.date, retry_mode=True)
        retry_response = call_gemini(retry_prompt)
        
        try:
            data = parse_json(retry_response)
            print("✅ 2차 재시도 파싱 성공!")
        except Exception as retry_err:
            # 2차 최종 실패 시 에러 기록 및 프로그램 강제종료가 아닌 빈 데이터 처리 구조 확립
            print("❌ 2차 재시도 최종 실패. 필수 키만 비어있는 상태로 진행합니다.")
            errors.append({
                "step": "llm_recommendation",
                "type": "JSON_PARSE_FINAL_FAIL",
                "message": str(retry_err)
            })

    # #️⃣ 4. 원본 데이터 JSON 저장 (Step 1 과제 목표 점수 구간)
    print("[2/3] 원본 데이터 저장 중...")
    raw_file_path = save_raw_json(args.date, data, errors)
    print(f"  - 원본 데이터 저장 완료: {raw_file_path}")

    # #️⃣ 5. 화면 출력 (중간 점검용)
    print("\n===== 현재까지 파싱된 데이터 =====")
    print(json.dumps(data, indent=2, ensure_ascii=False))
    if errors:
        print("\n===== 발생한 에러 기록 =====")
        print(json.dumps(errors, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()