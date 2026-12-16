
from pathlib import Path
import pandas as pd
import json
from datetime import datetime

# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

KPI_PATH = REPORT_DIR / "daily_kpi.csv"
ANOMALY_PATH = REPORT_DIR / "anomaly_report.csv"
REFUND_PATH = REPORT_DIR / "refund_date_analysis.csv"

JSON_PATH = REPORT_DIR / "ai_input.json"
PROMPT_PATH = REPORT_DIR / "ai_analysis_prompt.md"

# 최근 KPI 분석 기간
KPI_LOOKBACK_DAYS = 30


# ==========================================
# 2. CSV 데이터 읽기
# ==========================================

def load_csv(path):

    if not path.exists():
        raise FileNotFoundError(
            f"Required report not found: {path}"
        )

    return pd.read_csv(
        path,
        encoding="utf-8-sig"
    )


print("\n========== AI INPUT DATA PREPARATION ==========")

kpi_df = load_csv(KPI_PATH)
anomaly_df = load_csv(ANOMALY_PATH)
refund_df = load_csv(REFUND_PATH)

print(f"KPI records: {len(kpi_df):,}")
print(f"Sales anomaly records: {len(anomaly_df):,}")
print(f"Refund records: {len(refund_df):,}")


# ==========================================
# 3. 최근 KPI 데이터 추출
# ==========================================

if "order_date" in kpi_df.columns:

    kpi_df["order_date"] = pd.to_datetime(
        kpi_df["order_date"],
        errors="coerce"
    )

    kpi_df = (
        kpi_df
        .sort_values("order_date")
        .tail(KPI_LOOKBACK_DAYS)
    )

elif "date" in kpi_df.columns:

    kpi_df["date"] = pd.to_datetime(
        kpi_df["date"],
        errors="coerce"
    )

    kpi_df = (
        kpi_df
        .sort_values("date")
        .tail(KPI_LOOKBACK_DAYS)
    )

else:

    raise ValueError(
        "KPI date column not found."
    )


# ==========================================
# 4. 매출·주문 이상 징후 추출
# ==========================================

# 중복 행 제거
anomaly_df = anomaly_df.drop_duplicates()

# 최대 100건으로 제한
anomaly_df = anomaly_df.tail(100)


# ==========================================
# 5. 환불 이상 징후 추출
# ==========================================

if "severity" in refund_df.columns:

    refund_anomalies = refund_df[
        refund_df["severity"].isin(
            ["WARNING", "CRITICAL"]
        )
    ].copy()

elif "is_anomaly" in refund_df.columns:

    refund_anomalies = refund_df[
        refund_df["is_anomaly"].astype(str).str.lower()
        .isin(["true", "1"])
    ].copy()

else:

    refund_anomalies = pd.DataFrame()

refund_anomalies = (
    refund_anomalies
    .tail(100)
)


# ==========================================
# 6. 데이터 JSON 변환
# ==========================================

def dataframe_to_records(df):

    return json.loads(
        df.to_json(
            orient="records",
            force_ascii=False,
            date_format="iso"
        )
    )


kpi_records = dataframe_to_records(kpi_df)

sales_anomaly_records = dataframe_to_records(
    anomaly_df
)

refund_anomaly_records = dataframe_to_records(
    refund_anomalies
)


# ==========================================
# 7. 종합 분석 데이터 구성
# ==========================================

ai_data = {

    "project": "AI Sales Monitoring",

    "generated_at": datetime.now().isoformat(
        timespec="seconds"
    ),

    "analysis_scope": {
        "kpi_period": KPI_LOOKBACK_DAYS,
        "currency": "KRW",
        "baseline_method": "Recent 4 weeks same weekday average"
    },

    "summary": {

        "kpi_records": len(kpi_records),

        "sales_anomaly_count": len(
            sales_anomaly_records
        ),

        "refund_anomaly_count": len(
            refund_anomaly_records
        ),

        "critical_refund_count": (
            sum(
                1 for row in refund_anomaly_records
                if row.get("severity") == "CRITICAL"
            )
        )

    },

    "daily_kpi": kpi_records,

    "sales_anomalies": sales_anomaly_records,

    "refund_anomalies": refund_anomaly_records

}


# ==========================================
# 8. JSON 파일 저장
# ==========================================

with open(
    JSON_PATH,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        ai_data,
        file,
        ensure_ascii=False,
        indent=4
    )


# ==========================================
# 9. AI 분석 프롬프트 생성
# ==========================================

instructions = """
# 역할

너는 이커머스 및 온라인 쇼핑몰 전문
비즈니스 데이터 분석가야.

# 분석 목적

매출, 주문, 취소, 환불 데이터를 종합적으로 분석하여
운영 담당자가 확인해야 할 주요 이상 징후와
실행 가능한 대응 방안을 제시해.

# 분석 원칙

1. 실제 데이터에 근거해서만 분석할 것.
2. 데이터에서 확인되지 않은 원인을 사실처럼 단정하지 말 것.
3. 관측된 사실과 추정 가능한 원인을 구분할 것.
4. 매출, 주문, 취소, 환불 지표를 종합적으로 해석할 것.
5. CRITICAL 항목을 우선적으로 설명할 것.
6. 수치와 변화율을 정확하게 인용할 것.
7. 데이터가 부족한 경우 추가 확인이 필요하다고 명시할 것.
8. 동일한 이상 징후를 중복해서 설명하지 말 것.

# 보고서 작성 형식

## 1. 경영진 요약
전체적인 매출 및 주문 현황과 주요 위험 요약

## 2. 주요 이상 징후
날짜별 이상 징후, 지표 변화, 심각도 설명

## 3. 원인 분석 및 추가 확인 사항
확인된 사실과 추정 원인을 구분

## 4. 운영 개선 및 대응 방안
담당자가 실제 수행할 수 있는 조치 제안

## 5. 종합 의견
가장 우선적으로 대응해야 할 사항 정리

# 작성 기준

- 한국어로 작성
- 전문적이고 객관적인 업무 보고서 문체
- 불필요한 반복 금지
- 수치에는 천 단위 구분 기호 사용
- 근거 없는 원인 단정 금지
- 데이터가 없는 항목은 임의로 생성하지 말 것
"""

prompt_content = f"""
{instructions}

---

# 분석 대상 데이터

아래 JSON 데이터를 기반으로 보고서를 작성해.

```json
{json.dumps(ai_data, ensure_ascii=False, indent=2)}
```
"""

with open(
    PROMPT_PATH,
    "w",
    encoding="utf-8"
) as file:

    file.write(prompt_content.strip())


# ==========================================
# 10. 결과 출력
# ==========================================

print("\n========== AI INPUT SUMMARY ==========")

print(
    f"KPI records: {len(kpi_records)}"
)

print(
    f"Sales anomalies: {len(sales_anomaly_records)}"
)

print(
    f"Refund anomalies: {len(refund_anomaly_records)}"
)

print(
    f"Critical refund anomalies: "
    f"{ai_data['summary']['critical_refund_count']}"
)

print("\n========== FILES SAVED ==========")

print(JSON_PATH)
print(PROMPT_PATH)

print("\nAI INPUT DATA PREPARATION COMPLETE")
