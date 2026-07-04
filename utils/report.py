import os

def save_markdown_report(date_str: str, report_content: str) -> str:
    """
    Gemini가 생성한 마크다운 형식의 여행 리포트를 results/YYYY-MM-DD_travel_plan.md 파일로 저장합니다.
    
    :param date_str: 사용자가 입력한 날짜 문자열 (예: "2026-07-15")
    :param report_content: Gemini가 작성한 최종 마크다운 텍스트
    :return: 저장된 파일의 상대 경로 문자열
    """
    output_dir = "results"
    os.makedirs(output_dir, exist_ok=True)
    
    file_path = os.path.join(output_dir, f"{date_str}_travel_plan.md")
    
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(report_content)
        
    return file_path