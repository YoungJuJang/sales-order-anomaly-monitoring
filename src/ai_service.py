
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI
import os
import csv


# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

ENV_PATH = BASE_DIR / ".env"
REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

USAGE_LOG_PATH = REPORT_DIR / "api_usage_log.csv"
PROMPT_PATH = REPORT_DIR / "ai_analysis_prompt.md"

# 환경변수 불러오기
load_dotenv(ENV_PATH)

API_KEY = os.getenv("OPENAI_API_KEY")

MODEL = os.getenv(
    "OPENAI_MODEL",
    "gpt-6-luna"
)

RUN_API = (
    os.getenv("RUN_OPENAI_API", "false").lower()
    == "true"
)

MAX_OUTPUT_TOKENS = int(
    os.getenv("MAX_OUTPUT_TOKENS", "1200")
)

# GPT-6 Luna Standard, Short Context 기준
INPUT_PRICE = 0.10
OUTPUT_PRICE = 0.50


# ==========================================
# 2. 비용 계산
# ==========================================

def calculate_cost(input_tokens, output_tokens):

    input_cost = (
        input_tokens / 1_000_000
    ) * INPUT_PRICE

    output_cost = (
        output_tokens / 1_000_000
    ) * OUTPUT_PRICE

    return input_cost + output_cost


# ==========================================
# 3. API 사용량 기록
# ==========================================

def save_usage_log(
    input_tokens,
    output_tokens,
    estimated_cost,
    status
):

    file_exists = USAGE_LOG_PATH.exists()

    with open(
        USAGE_LOG_PATH,
        "a",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.writer(file)

        if not file_exists:

            writer.writerow([
                "timestamp",
                "model",
                "input_tokens",
                "output_tokens",
                "estimated_cost_usd",
                "status"
            ])

        writer.writerow([
            datetime.now().isoformat(
                timespec="seconds"
            ),
            MODEL,
            input_tokens,
            output_tokens,
            round(estimated_cost, 8),
            status
        ])


# ==========================================
# 4. AI 보고서 생성
# ==========================================

def generate_ai_report(
    prompt_text,
    output_path=None
):

    print("\n========== AI SERVICE ==========")

    # API 호출 비활성화 확인
    if not RUN_API:

        print("API CALL DISABLED")
        print("No API request was made.")
        print("No API usage cost was incurred.")

        return {
            "status": "disabled",
            "message": "API 호출이 비활성화되어 있습니다."
        }

    # API 키 확인
    if not API_KEY:

        raise ValueError(
            "OPENAI_API_KEY가 .env에 설정되지 않았습니다."
        )

    if not prompt_text or not prompt_text.strip():

        raise ValueError(
            "AI 분석 입력 데이터가 비어 있습니다."
        )

    # 클라이언트 생성
    client = OpenAI(
        api_key=API_KEY
    )

    try:

        print(f"Model: {MODEL}")
        print("Sending API request...")

        response = client.responses.create(
            model=MODEL,
            input=prompt_text,
            max_output_tokens=MAX_OUTPUT_TOKENS
        )

        report_text = response.output_text

        # 토큰 사용량 확인
        input_tokens = (
            response.usage.input_tokens
            if response.usage else 0
        )

        output_tokens = (
            response.usage.output_tokens
            if response.usage else 0
        )

        estimated_cost = calculate_cost(
            input_tokens,
            output_tokens
        )

        # 보고서 저장
        if output_path is None:

            output_path = (
                REPORT_DIR / "ai_generated_report.md"
            )

        output_path = Path(output_path)

        if not output_path.is_absolute():

            output_path = BASE_DIR / output_path

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        output_path.write_text(
            report_text,
            encoding="utf-8"
        )

        # 사용량 기록
        save_usage_log(
            input_tokens,
            output_tokens,
            estimated_cost,
            "SUCCESS"
        )

        print("\nAI REPORT GENERATED")
        print(f"Input tokens: {input_tokens:,}")
        print(f"Output tokens: {output_tokens:,}")
        print(f"Estimated cost: ${estimated_cost:.6f}")
        print(f"Saved: {output_path}")

        return {
            "status": "success",
            "report_path": str(output_path),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "estimated_cost": estimated_cost
        }

    except Exception as error:

        print("\nAI API ERROR")
        print(type(error).__name__)
        print(str(error))

        save_usage_log(
            0,
            0,
            0,
            "FAILED"
        )

        return {
            "status": "error",
            "message": str(error)
        }



# ==========================================
# 5. AI 입력 데이터 연동 테스트
# ==========================================

if __name__ == "__main__":

    print("\n========== AI SERVICE CONFIGURATION ==========")

    print(f"Model: {MODEL}")
    print(f"API Enabled: {RUN_API}")
    print(f"API Key Configured: {bool(API_KEY)}")
    print(f"Max Output Tokens: {MAX_OUTPUT_TOKENS}")

    # 생성된 AI 프롬프트 확인
    if not PROMPT_PATH.exists():

        print("\nERROR: AI prompt file not found.")
        print(f"Expected path: {PROMPT_PATH}")
        raise SystemExit(1)

    prompt_text = PROMPT_PATH.read_text(
        encoding="utf-8"
    )

    if not prompt_text.strip():

        print("\nERROR: AI prompt file is empty.")
        raise SystemExit(1)

    print("\n========== AI INPUT LOADED ==========")
    print(f"Prompt size: {len(prompt_text):,} characters")

    # API 호출 또는 비활성화 테스트
    result = generate_ai_report(
        prompt_text=prompt_text,
        output_path=REPORT_DIR / "ai_generated_report.md"
    )

    print("\n========== TEST RESULT ==========")
    print(f"Status: {result['status']}")

    if result["status"] == "disabled":

        print("AI input successfully connected.")
        print("API request was not executed.")
        print("No API usage cost was incurred.")

    elif result["status"] == "success":

        print("AI report successfully generated.")

    else:

        print("AI report generation failed.")
        raise SystemExit(1)

