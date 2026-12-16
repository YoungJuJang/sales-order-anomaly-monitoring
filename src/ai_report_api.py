
from pathlib import Path
import json
import pandas as pd

from dotenv import load_dotenv
from openai import OpenAI

# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"

INPUT_PATH = REPORT_DIR / "anomaly_report.csv"
OUTPUT_PATH = REPORT_DIR / "ai_daily_report_api.md"

# API 호출 여부
# False: API 호출 없이 준비 상태 확인
# True: 실제 API 호출 (사용량 과금 가능)
RUN_API = False

MODEL = "gpt-6-luna"
MAX_OUTPUT_TOKENS = 1200

# API 가격: USD / 1M tokens
INPUT_PRICE = 0.10
OUTPUT_PRICE = 0.50

load_dotenv(BASE_DIR / ".env")


# ==========================================
# 2. 이상 탐지 데이터 불러오기
# ==========================================

df = pd.read_csv(INPUT_PATH)

print("Anomaly data loaded.")
print(f"Detected anomalies: {len(df)}")

if df.empty:
    print("No anomalies found. API request skipped.")
    raise SystemExit(0)


# ==========================================
# 3. AI 전달용 데이터 구성
# ==========================================

columns = [
    "order_date",
    "net_revenue",
    "revenue_change_pct",
    "orders_change_pct",
    "cancellation_change_pp",
    "refund_change_pp",
    "anomaly_type"
]

analysis_data = df[columns].copy()

analysis_data["order_date"] = (
    pd.to_datetime(analysis_data["order_date"])
    .dt.strftime("%Y-%m-%d")
)

records = analysis_data.to_dict(orient="records")

input_data = json.dumps(
    records,
    ensure_ascii=False,
    default=str
)


# ==========================================
# 4. AI 분석 지시문
# ==========================================

instructions = """
당신은 온라인 쇼핑몰의 비즈니스 데이터 분석가입니다.

제공된 KPI 이상 탐지 결과를 바탕으로
운영 담당자에게 전달할 분석 보고서를 작성하세요.

[분석 원칙]

1. 제공된 데이터에 근거해서만 분석합니다.
2. 확인되지 않은 원인을 사실처럼 단정하지 않습니다.
3. 지표 변화와 원인 가설을 구분합니다.
4. 매출, 주문, 취소율, 환불률의 관계를 함께 분석합니다.
5. 추가로 확인해야 할 데이터와 실행 가능한 조치를 제안합니다.
6. 수치와 단위를 정확하게 유지합니다.

[보고서 구성]

# SHOPMATE AI 운영 분석 보고서

## 1. 전체 이상 징후 요약
## 2. 날짜별 상세 분석
## 3. 주요 위험 요소
## 4. 추가 분석이 필요한 항목
## 5. 권장 대응 방안

한국어로 작성하고 실무 보고서에 적합한
객관적이고 간결한 문체를 사용하세요.
"""


# ==========================================
# 5. API 호출
# ==========================================

if not RUN_API:

    print("\nAPI CALL DISABLED")
    print("현재 API 호출은 실행되지 않았습니다.")
    print("결제 및 사용 준비 확인 후 RUN_API = True로 변경하세요.")

    raise SystemExit(0)


api_key = __import__("os").getenv("OPENAI_API_KEY")

if not api_key:
    raise ValueError(
        "OPENAI_API_KEY가 .env 파일에 없습니다."
    )

client = OpenAI(api_key=api_key)

print("\nSending data to OpenAI API...")

response = client.responses.create(
    model=MODEL,
    instructions=instructions,
    input=f"다음은 쇼핑몰의 이상 탐지 데이터입니다.\n\n{input_data}",
    max_output_tokens=MAX_OUTPUT_TOKENS,
    store=False
)


# ==========================================
# 6. AI 응답 저장
# ==========================================

ai_report = response.output_text

OUTPUT_PATH.write_text(
    ai_report,
    encoding="utf-8"
)

print("\n========== AI REPORT ==========")
print(ai_report)


# ==========================================
# 7. API 사용량 및 예상 비용 계산
# ==========================================

usage = response.usage

if usage:

    input_tokens = usage.input_tokens
    output_tokens = usage.output_tokens

    estimated_cost = (
        input_tokens * INPUT_PRICE
        + output_tokens * OUTPUT_PRICE
    ) / 1_000_000

    print("\n========== API USAGE ==========")

    print(f"Model: {MODEL}")
    print(f"Input tokens: {input_tokens:,}")
    print(f"Output tokens: {output_tokens:,}")
    print(f"Estimated cost: ${estimated_cost:.6f}")

print(f"\nReport saved: {OUTPUT_PATH}")

print("\nAI REPORT GENERATION COMPLETE")
