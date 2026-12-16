
from pathlib import Path
import pandas as pd

# ==========================================
# 1. 경로 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

REPORT_DIR = BASE_DIR / "reports"

INPUT_PATH = REPORT_DIR / "anomaly_report.csv"
OUTPUT_PATH = REPORT_DIR / "ai_daily_report.md"

# API 호출 없이 테스트
USE_OPENAI_API = False


# ==========================================
# 2. 이상 탐지 데이터 불러오기
# ==========================================

df = pd.read_csv(INPUT_PATH)

df["order_date"] = pd.to_datetime(df["order_date"])

print("Anomaly data loaded successfully.")
print(f"Detected records: {len(df)}")


# ==========================================
# 3. 보고서 작성 함수
# ==========================================

def format_amount(value):
    return f"{value:,.0f}원"


def generate_report(df):

    lines = []

    lines.append("# SHOPMATE 일일 운영 이상 징후 보고서")
    lines.append("")
    lines.append(f"- 분석 기준일: {df['order_date'].max().date()}")
    lines.append(f"- 탐지된 이상 징후: {len(df)}건")
    lines.append("")
    lines.append("## 1. 이상 징후 요약")
    lines.append("")

    if df.empty:
        lines.append("현재 탐지된 이상 징후가 없습니다.")

    for _, row in df.iterrows():

        date = row["order_date"].strftime("%Y-%m-%d")

        lines.append(f"### {date}")
        lines.append("")

        lines.append(
            f"- 탐지 유형: {row['anomaly_type']}"
        )

        lines.append(
            f"- 순매출: {format_amount(row['net_revenue'])}"
        )

        lines.append(
            f"- 매출 변화율: {row['revenue_change_pct']:.2f}%"
        )

        lines.append(
            f"- 주문 변화율: {row['orders_change_pct']:.2f}%"
        )

        lines.append(
            f"- 취소율 변화: {row['cancellation_change_pp']:.2f}%p"
        )

        lines.append(
            f"- 환불률 변화: {row['refund_change_pp']:.2f}%p"
        )

        lines.append("")

        # 이상 유형별 후속 조치
        anomaly_type = str(row["anomaly_type"])

        lines.append("**권장 확인 사항**")

        if "매출 급락" in anomaly_type:
            lines.append(
                "- 유입 채널별 매출 및 주문량 변화 확인"
            )
            lines.append(
                "- 상품 카테고리별 매출 감소 여부 확인"
            )

        if "주문 급감" in anomaly_type:
            lines.append(
                "- 방문자 수 및 구매 전환율 변화 확인"
            )

        if "취소율 급증" in anomaly_type:
            lines.append(
                "- 주문 취소 사유 및 상품별 취소 현황 확인"
            )

        if "환불률 급증" in anomaly_type:
            lines.append(
                "- 상품별 환불 금액 및 환불 사유 확인"
            )

        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## 2. 종합 의견")
    lines.append("")
    lines.append(
        "본 보고서는 Python 기반 KPI 이상 탐지 결과를 "
        "바탕으로 자동 생성되었습니다."
    )
    lines.append("")
    lines.append(
        "이상 징후의 실제 원인은 추가적인 데이터 분석과 "
        "담당 부서 확인을 통해 검증해야 합니다."
    )

    return "\n".join(lines)


# ==========================================
# 4. 보고서 생성 및 저장
# ==========================================

report = generate_report(df)

OUTPUT_PATH.write_text(
    report,
    encoding="utf-8"
)

print("\n========== REPORT GENERATION ==========")

print(report)

print("\n========== FILE SAVED ==========")
print(OUTPUT_PATH)

print("\nREPORT GENERATION COMPLETE")
