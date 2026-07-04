import os
import json

def save_raw_json(date_str: str, gemini_data: dict, errors_list: list) -> str:
    """
    Gemini 추천 결과와 에러 로그를 취합하여 results/YYYY-MM-DD_raw.json 형태로 저장합니다.
    
    :param date_str: 사용자가 입력한 날짜 문자열 (예: "2026-07-15")
    :param gemini_data: Gemini API에서 파싱 완료된 딕셔너리 데이터
    :param errors_list: 프로그램 진행 중 발생한 에러 객체들을 담은 리스트
    :return: 저장된 파일의 상대 경로 문자열
    """
    output_dir = "results"
    os.makedirs(output_dir, exist_ok=True)
    
    # 과제 요구사항에 맞춘 1차 원본 데이터 스키마 구성
    combined_data = {
        "recommended_city": gemini_data.get("recommended_city", ""),
        "weather": gemini_data.get("weather", ""),
        "events": gemini_data.get("events", []),
        "reason": gemini_data.get("reason", ""),
        "places": [],  # Step 2(Kakao API)에서 채울 예정입니다.
        "errors": errors_list
    }
    
    file_path = os.path.join(output_dir, f"{date_str}_raw.json")
    
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(combined_data, f, indent=4, ensure_ascii=False)
        
    return file_path