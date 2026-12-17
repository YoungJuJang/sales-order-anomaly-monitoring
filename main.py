
from pathlib import Path
import subprocess
import sys
import os
from datetime import datetime


# ==========================================
# 1. 기본 설정 및 UTF-8 인코딩
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

REPORT_DIR = BASE_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

LOG_PATH = REPORT_DIR / "pipeline_log.txt"

START_TIME = datetime.now()

# Python 표준 출력 및 오류 출력 UTF-8 설정
os.environ["PYTHONUTF8"] = "1"
os.environ["PYTHONIOENCODING"] = "utf-8"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(
        encoding="utf-8",
        errors="replace"
    )

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(
        encoding="utf-8",
        errors="replace"
    )


# ==========================================
# 2. 실행할 분석 작업 정의
# ==========================================

PIPELINE_STEPS = [
    {
        "name": "Data Quality Validation",
        "script": "validate_data.py"
    },
    {
        "name": "SQL KPI Analysis",
        "script": "analyze_kpi.py"
    },
    {
        "name": "Sales Anomaly Detection",
        "script": "anomaly_detection.py"
    },
    {
        "name": "Refund Date Analysis",
        "script": "analyze_refund_date.py"
    },
    {
        "name": "Offline Report Generation",
        "script": "ai_report.py"
    },
    {
    "name": "AI Input Preparation",
    "script": "prepare_ai_input.py"
    },
    {
        "name": "Optional AI API Service Check",
        "script": "ai_service.py"
    },
    {
        "name": "Output Validation",
        "script": "validate_outputs.py"
    },
    {
        "name": "Slack Notification",
        "script": "notification.py"
    }
]


# ==========================================
# 3. 로그 작성 함수
# ==========================================

def write_log(message):

    timestamp = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    log_message = f"[{timestamp}] {message}"

    print(log_message, flush=True)

    with open(
        LOG_PATH,
        "a",
        encoding="utf-8"
    ) as file:

        file.write(log_message + "\n")


# ==========================================
# 4. 파이프라인 실행
# ==========================================

def run_pipeline():

    # 이전 실행 로그 초기화
    LOG_PATH.write_text(
        "",
        encoding="utf-8"
    )

    write_log("=" * 55)
    write_log("SALES MONITORING PIPELINE START")
    write_log("=" * 55)

    total_steps = len(PIPELINE_STEPS)

    # 하위 Python 프로세스 환경변수 설정
    process_env = os.environ.copy()

    process_env["PYTHONIOENCODING"] = "utf-8"
    process_env["PYTHONUTF8"] = "1"

    for index, step in enumerate(
        PIPELINE_STEPS,
        start=1
    ):

        script_path = (
            BASE_DIR / "src" / step["script"]
        )

        write_log(
            f"\n[{index}/{total_steps}] {step['name']} START"
        )

        # 파일 존재 여부 확인
        if not script_path.exists():

            write_log(
                f"ERROR: Script not found - {script_path}"
            )

            return False

        try:

            # 하위 Python 파일 실행
            result = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(script_path)
                ],
                cwd=BASE_DIR,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=process_env
            )

            # 실행 결과 출력
            if result.stdout:

                print(
                    result.stdout,
                    end="",
                    flush=True
                )

            if result.stderr:

                print(
                    result.stderr,
                    end="",
                    file=sys.stderr,
                    flush=True
                )

            # 실행 로그 저장
            with open(
                LOG_PATH,
                "a",
                encoding="utf-8"
            ) as file:

                if result.stdout:
                    file.write(result.stdout)

                if result.stderr:
                    file.write(result.stderr)

            # 실행 실패 확인
            if result.returncode != 0:

                write_log(
                    f"FAILED: {step['name']}"
                )

                write_log(
                    "Pipeline stopped due to execution error."
                )

                return False

            write_log(
                f"SUCCESS: {step['name']}"
            )

        except Exception as error:

            write_log(
                f"ERROR: {str(error)}"
            )

            return False

    return True


# ==========================================
# 5. 최종 실행 결과
# ==========================================

if __name__ == "__main__":

    success = run_pipeline()

    END_TIME = datetime.now()

    elapsed = (
        END_TIME - START_TIME
    ).total_seconds()

    if success:

        write_log("=" * 55)
        write_log("PIPELINE COMPLETED SUCCESSFULLY")
        write_log(
            f"Execution time: {elapsed:.2f} seconds"
        )
        write_log("=" * 55)

    else:

        write_log("=" * 55)
        write_log("PIPELINE EXECUTION FAILED")
        write_log(
            f"Execution time: {elapsed:.2f} seconds"
        )
        write_log("=" * 55)

        sys.exit(1)
