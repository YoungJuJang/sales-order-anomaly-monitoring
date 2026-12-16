from pathlib import Path
from datetime import datetime
import json
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"

KPI_PATH = REPORT_DIR / "daily_kpi.csv"
ANOMALY_PATH = REPORT_DIR / "anomaly_report.csv"
REFUND_PATH = REPORT_DIR / "refund_date_analysis.csv"

JSON_PATH = REPORT_DIR / "ai_input.json"
PROMPT_PATH = REPORT_DIR / "ai_analysis_prompt.md"

KPI_LOOKBACK_DAYS = 30
MAX_ANOMALY_RECORDS = 100


def load_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required report not found: {path}")
    return pd.read_csv(path, encoding="utf-8-sig")


def to_records(frame: pd.DataFrame) -> list:
    # Convert NaN/NaT to JSON null and timestamps to ISO strings.
    normalized = frame.astype(object).where(pd.notna(frame), None)
    return json.loads(
        normalized.to_json(
            orient="records",
            force_ascii=False,
            date_format="iso"
        )
    )


def main():
    print("\n========== AI INPUT DATA PREPARATION ==========")

    kpi_df = load_csv(KPI_PATH)
    anomaly_df = load_csv(ANOMALY_PATH)
    refund_df = load_csv(REFUND_PATH)

    if "order_date" not in kpi_df.columns:
        raise ValueError("daily_kpi.csv must contain order_date.")

    kpi_df["order_date"] = pd.to_datetime(kpi_df["order_date"], errors="coerce")
    kpi_df = (
        kpi_df.dropna(subset=["order_date"])
        .sort_values("order_date")
        .tail(KPI_LOOKBACK_DAYS)
        .copy()
    )

    if kpi_df.empty:
        raise ValueError("No valid KPI records are available.")

    if "order_date" in anomaly_df.columns:
        anomaly_df["order_date"] = pd.to_datetime(
            anomaly_df["order_date"], errors="coerce"
        )
        anomaly_df = anomaly_df.dropna(subset=["order_date"]).sort_values("order_date")

    # anomaly_report.csv contains detected rows only; prioritize CRITICAL rows.
    if "severity" in anomaly_df.columns:
        severity_order = pd.Categorical(
            anomaly_df["severity"],
            categories=["CRITICAL", "WARNING", "NORMAL"],
            ordered=True
        )
        anomaly_df = (
            anomaly_df.assign(_severity_order=severity_order)
            .sort_values(["_severity_order", "order_date"], ascending=[True, False])
            .drop(columns="_severity_order")
        )
    anomaly_df = anomaly_df.drop_duplicates().head(MAX_ANOMALY_RECORDS)

    if "severity" in refund_df.columns:
        refund_anomalies = refund_df[
            refund_df["severity"].isin(["WARNING", "CRITICAL"])
        ].copy()
    elif "is_anomaly" in refund_df.columns:
        refund_anomalies = refund_df[
            refund_df["is_anomaly"].astype(str).str.strip().str.lower().isin(
                ["true", "1", "yes"]
            )
        ].copy()
    else:
        refund_anomalies = refund_df.iloc[0:0].copy()

    if "refund_date" in refund_anomalies.columns:
        refund_anomalies["refund_date"] = pd.to_datetime(
            refund_anomalies["refund_date"], errors="coerce"
        )
        refund_anomalies = refund_anomalies.dropna(
            subset=["refund_date"]
        ).sort_values("refund_date", ascending=False)

    refund_anomalies = refund_anomalies.head(MAX_ANOMALY_RECORDS)

    kpi_records = to_records(kpi_df)
    sales_records = to_records(anomaly_df)
    refund_records = to_records(refund_anomalies)

    kpi_start = kpi_df["order_date"].min().strftime("%Y-%m-%d")
    kpi_end = kpi_df["order_date"].max().strftime("%Y-%m-%d")

    def count_severity(records, level):
        return sum(1 for row in records if row.get("severity") == level)

    ai_data = {
        "project": "Sales & Order Anomaly Monitoring",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "analysis_scope": {
            "kpi_lookback_days": KPI_LOOKBACK_DAYS,
            "kpi_start_date": kpi_start,
            "kpi_end_date": kpi_end,
            "currency": "KRW",
            "sales_anomaly_method": (
                "최근 8주간 과거 동일 요일 데이터의 중앙값(Median)과 "
                "MAD를 사용하며, MAD가 0인 경우 표준편차를 보조 기준으로 사용"
            ),
            "refund_anomaly_method": (
                "최근 8주간 과거 동일 요일 데이터의 중앙값(Median)과 "
                "MAD를 사용하며, 환불 건수와 환불 금액을 독립적으로 판정"
            ),
            "important_note": (
                "KPI 레코드는 최근 30개 일자이며, 이상 탐지 데이터는 "
                "anomaly_report.csv 및 refund_date_analysis.csv의 전체 탐지 결과 중 "
                "최대 100건이다. 따라서 각 데이터의 분석 기간은 서로 다를 수 있다."
            )
        },
        "summary": {
            "kpi_record_count": len(kpi_records),
            "sales_anomaly_count": len(sales_records),
            "sales_critical_count": count_severity(sales_records, "CRITICAL"),
            "sales_warning_count": count_severity(sales_records, "WARNING"),
            "refund_anomaly_count": len(refund_records),
            "refund_critical_count": count_severity(refund_records, "CRITICAL"),
            "refund_warning_count": count_severity(refund_records, "WARNING")
        },
        "daily_kpi": kpi_records,
        "sales_anomalies": sales_records,
        "refund_anomalies": refund_records
    }

    JSON_PATH.write_text(
        json.dumps(ai_data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    instructions = """# 역할
너는 이커머스 및 온라인 쇼핑몰의 비즈니스 데이터 분석가다.

# 분석 목적
제공된 매출·주문 KPI와 매출/주문 및 환불 이상 탐지 결과를 해석해 운영 담당자가 우선 확인할 사항과 실행 가능한 대응 방안을 제시한다.

# 반드시 지킬 분석 원칙
1. 제공된 JSON 데이터에 존재하는 수치만 사용한다. 수치나 기간을 임의로 만들지 않는다.
2. 관측 사실, 해석, 원인 가설, 권고 조치를 명확히 구분한다.
3. 통계적 이상 징후는 원인 확정이 아니다. 프로모션, 채널, 상품, 재고, 배송, 결제 등의 원인은 데이터로 확인되지 않았다면 가설로만 제시한다.
4. CRITICAL을 우선 설명하고 WARNING은 중요도에 따라 요약한다.
5. 매출·주문 변화율(%)과 취소율·환불률 변화(%p)를 혼동하지 않는다.
6. 실제값, 기준값, 변화율, Robust Z-score가 제공된 경우 정확히 인용한다.
7. 기준값이 0이거나 결측인 경우 변화율을 임의로 계산하지 않는다.
8. KPI 최근 30개 일자와 이상 탐지 데이터의 기간이 다를 수 있다는 점을 유의한다. 각 데이터의 실제 날짜 범위를 확인한다.
9. 동일 날짜의 이상 항목이 여러 지표에 걸쳐 나타나면 중복 나열보다 연관성을 함께 설명한다.
10. 표본이 적거나 근거가 부족하면 판단 유보 및 추가 확인 필요성을 명시한다.
11. 제공된 데이터에 없는 세그먼트(채널·상품·고객군 등)의 결과를 추정해 사실처럼 쓰지 않는다.

# 보고서 구성
## 1. 경영진 요약
전체 KPI 흐름, 주요 위험, 우선 대응 사항을 간결하게 정리한다.

## 2. 핵심 KPI 현황
제공된 최근 KPI 데이터에서 확인되는 매출·주문 추이를 요약한다. 비교 근거가 없으면 증감 원인을 단정하지 않는다.

## 3. 주요 이상 징후
CRITICAL과 WARNING을 구분하고, 날짜·지표·실제값·기준값·변화율·탐지 사유를 표로 정리한다.

## 4. 원인 가설 및 추가 확인 항목
확인된 사실과 가설을 분리한다. 가설별로 검증에 필요한 데이터나 담당 부서를 제시한다.

## 5. 대응 우선순위
우선순위, 권고 조치, 확인할 데이터, 관련 담당 영역을 표로 정리한다.

## 6. 분석 한계 및 종합 의견
분석 기간 차이, 통계적 탐지의 한계, 데이터에 없는 정보 등을 명시한다.

# 작성 형식
- 한국어 업무 보고서 문체로 작성한다.
- 제목은 '매출·주문 이상 징후 분석 보고서'로 한다.
- 숫자는 천 단위 구분 기호를 사용하고 금액 단위는 원으로 표시한다.
- 퍼센트(%)와 퍼센트포인트(%p)를 구분한다.
- 과장된 표현, 근거 없는 인과관계, 불필요한 반복을 피한다.
- 데이터가 없는 항목은 '제공 데이터에서 확인할 수 없음'이라고 쓴다.
- 최종 결과는 Markdown으로 작성하고 파일명은 llm_daily_report.md로 한다.
"""

    prompt_content = (
        instructions
        + "\\n\\n---\\n\\n"
        + "# 분석 대상 데이터\\n\\n"
        + "아래 JSON을 근거로 보고서를 작성한다.\\n\\n"
        + "```json\\n"
        + json.dumps(ai_data, ensure_ascii=False, indent=2)
        + "\\n```\\n"
    )
    PROMPT_PATH.write_text(prompt_content, encoding="utf-8")

    print(f"KPI records: {len(kpi_records)} ({kpi_start} ~ {kpi_end})")
    print(f"Sales anomalies: {len(sales_records)}")
    print(f"Refund anomalies: {len(refund_records)}")
    print(f"JSON saved: {JSON_PATH}")
    print(f"Prompt saved: {PROMPT_PATH}")
    print("AI input preparation complete.")


if __name__ == "__main__":
    main()
