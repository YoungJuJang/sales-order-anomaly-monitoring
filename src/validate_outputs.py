import csv
import json
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
REPORT_DIR = BASE_DIR / "reports"

CSV_SCHEMAS = {
    "daily_kpi.csv": {"order_date", "total_orders", "net_revenue"},
    "summary_kpi.csv": {"total_orders", "net_revenue"},
    "daily_anomaly_monitoring.csv": {"order_date", "is_anomaly", "severity"},
    "anomaly_report.csv": {"order_date", "is_anomaly", "severity", "anomaly_type"},
    "refund_date_analysis.csv": {
        "refund_date", "refund_count", "refund_amount",
        "refund_count_robust_z", "refund_amount_robust_z", "severity"
    },
    "data_quality_report.csv": {"check_name", "status", "issue_count"},
}
JSON_FILES = ["ai_input.json"]
TEXT_FILES = ["ai_daily_report.md", "ai_analysis_prompt.md", "data_quality_summary.txt"]


def validate_csv(filename):
    path = REPORT_DIR / filename
    if not path.exists():
        return False, "File not found"
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            headers = set(reader.fieldnames or [])
            missing = CSV_SCHEMAS[filename] - headers
            if missing:
                return False, f"Missing columns: {', '.join(sorted(missing))}"
            row_count = sum(1 for _ in reader)
        if row_count == 0 and filename not in {"anomaly_report.csv"}:
            return False, "No data rows"
        return True, f"{row_count:,} rows, {len(headers)} columns"
    except Exception as exc:
        return False, str(exc)


def validate_json(filename):
    path = REPORT_DIR / filename
    if not path.exists():
        return False, "File not found"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        required = {
            "project", "generated_at", "analysis_scope", "summary",
            "daily_kpi", "sales_anomalies", "refund_anomalies"
        }
        missing = required - set(data) if isinstance(data, dict) else required
        if missing:
            return False, f"Missing JSON keys: {', '.join(sorted(missing))}"
        if not isinstance(data["daily_kpi"], list):
            return False, "daily_kpi must be a list"
        return True, (
            f"Valid JSON; KPI={len(data['daily_kpi'])}, "
            f"sales anomalies={len(data['sales_anomalies'])}, "
            f"refund anomalies={len(data['refund_anomalies'])}"
        )
    except Exception as exc:
        return False, str(exc)


def validate_text(filename):
    path = REPORT_DIR / filename
    if not path.exists():
        return False, "File not found"
    try:
        content = path.read_text(encoding="utf-8")
        if not content.strip():
            return False, "File is empty"
        if filename == "ai_analysis_prompt.md":
            required_phrases = [
                "최근 8주", "중앙값", "MAD", "llm_daily_report.md"
            ]
            missing = [phrase for phrase in required_phrases if phrase not in content]
            if missing:
                return False, f"Prompt is missing current analysis guidance: {', '.join(missing)}"
        return True, f"{len(content):,} characters"
    except Exception as exc:
        return False, str(exc)


def main():
    print("\n========== OUTPUT VALIDATION ==========\n")
    results = []

    for filename in CSV_SCHEMAS:
        results.append((filename, *validate_csv(filename)))
    for filename in JSON_FILES:
        results.append((filename, *validate_json(filename)))
    for filename in TEXT_FILES:
        results.append((filename, *validate_text(filename)))

    passed = failed = 0
    for filename, success, message in results:
        print(f"[{'PASS' if success else 'FAIL'}] {filename}")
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

    if failed:
        raise SystemExit(1)
    print("\nALL OUTPUT FILES VALIDATED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
