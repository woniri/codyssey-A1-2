import argparse

from utils.validator import validate_date


parser = argparse.ArgumentParser()

parser.add_argument(
    "--date",
    required=True,
    help="여행 날짜 (YYYY-MM-DD)"
)

args = parser.parse_args()

if not validate_date(args.date):
    parser.error("날짜는 YYYY-MM-DD 형식으로 입력하세요.")

print(f"입력한 날짜: {args.date}")