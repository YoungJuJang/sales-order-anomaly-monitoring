
import csv
import json
from pathlib import Path


# ==========================================
# 1. 기본 경로 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
REPORT_DIR = BASE_DIR / "reports"


# ==========================================
# 2. 검증 대상 파일
# ==========================================

CSV_FILES = [
    "daily_kpi.csv",
    "summary_kpi.csv",
    "daily_anomaly_monitoring.csv",
    "anomaly_report.csv",
    "refund_date_analysis.csv",
    "data_quality_report.csv",
]

JSON_FILES = [
    "ai_input.json",
]

TEXT_FILES = [
    "ai_daily_report.md",
    "ai_analysis_prompt.md",
    "data_quality_summary.txt",
]


# ==========================================
# 3. CSV 파일 검증
# ==========================================

def validate_csv(filename):

    file_path = REPORT_DIR / filename

    if not file_path.exists():
        return False, "File not found"

    try:
        with open(
            file_path,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.DictReader(file)

            if not reader.fieldnames:
                return False, "Missing CSV headers"

            row_count = sum(1 for _ in reader)

        return True, f"{row_count:,} rows, {len(reader.fieldnames)} columns"

    except Exception as e:
        return False, str(e)


# ==========================================
# 4. JSON 파일 검증
# ==========================================

def validate_json(filename):

    file_path = REPORT_DIR / filename

    if not file_path.exists():
        return False, "File not found"

    try:
        with open(
            file_path,
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

        return True, f"Valid JSON ({type(data).__name__})"

    except Exception as e:
        return False, str(e)


# ==========================================
# 5. 텍스트 파일 검증
# ==========================================

def validate_text(filename):

    file_path = REPORT_DIR / filename

    if not file_path.exists():
        return False, "File not found"

    try:
        content = file_path.read_text(encoding="utf-8")

        if not content.strip():
            return False, "File is empty"

        return True, f"{len(content):,} characters"

    except Exception as e:
        return False, str(e)


# ==========================================
# 6. 전체 결과물 검증
# ==========================================

def main():

    print("\n========== OUTPUT VALIDATION ==========\n")

    results = []

    for filename in CSV_FILES:
        results.append(
            (filename, *validate_csv(filename))
        )

    for filename in JSON_FILES:
        results.append(
            (filename, *validate_json(filename))
        )

    for filename in TEXT_FILES:
        results.append(
            (filename, *validate_text(filename))
        )

    passed = 0
    failed = 0

    for filename, success, message in results:

        status = "PASS" if success else "FAIL"

        print(f"[{status}] {filename}")
        print(f"       {message}")

        if success:
            passed += 1
        else:
            failed += 1

    print("\n========================================")
    print(f"TOTAL: {len(results)}")
    print(f"PASS: {passed}")
    print(f"FAIL: {failed}")
    print("========================================")

    if failed > 0:
        raise SystemExit(1)

    print("\nALL OUTPUT FILES VALIDATED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
