
from pathlib import Path
import sqlite3
import pandas as pd
import numpy as np


# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

DB_PATH = BASE_DIR / "database" / "sales.db"
REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = REPORT_DIR / "refund_date_analysis.csv"

# 최근 8주 동일 요일 비교
LOOKBACK_WEEKS = 8

# 절대 변화율 기준
WARNING_THRESHOLD = 50.0
CRITICAL_THRESHOLD = 100.0

# Robust Z-score 기준
WARNING_Z = 3.0
CRITICAL_Z = 4.0

# 최소 환불 건수
MIN_WARNING_COUNT = 20
MIN_CRITICAL_COUNT = 25


# ==========================================
# 2. 데이터베이스 조회
# ==========================================

with sqlite3.connect(DB_PATH) as conn:

    refund_sql = """
    SELECT
        refund_date,
        COUNT(*) AS refund_count,
        SUM(refund_amount) AS refund_amount,
        AVG(refund_amount) AS avg_refund_amount,

        SUM(CASE WHEN refund_reason = '단순변심'
            THEN 1 ELSE 0 END) AS simple_change_count,

        SUM(CASE WHEN refund_reason = '상품불량'
            THEN 1 ELSE 0 END) AS defective_count,

        SUM(CASE WHEN refund_reason = '배송문제'
            THEN 1 ELSE 0 END) AS delivery_issue_count,

        SUM(CASE WHEN refund_reason = '기타'
            THEN 1 ELSE 0 END) AS other_count

    FROM refunds
    GROUP BY refund_date
    ORDER BY refund_date
    """

    refund_df = pd.read_sql_query(
        refund_sql,
        conn
    )

    date_range_sql = """
    SELECT MIN(order_date) AS start_date
    FROM orders
    """

    date_range = pd.read_sql_query(
        date_range_sql,
        conn
    )


if refund_df.empty:
    raise ValueError("Refund data is empty.")

if pd.isna(date_range.loc[0, "start_date"]):
    raise ValueError("Order date range is unavailable.")

start_date = pd.to_datetime(
    date_range.loc[0, "start_date"]
)

refund_df["refund_date"] = pd.to_datetime(
    refund_df["refund_date"]
)

max_refund_date = refund_df["refund_date"].max()


# ==========================================
# 3. 날짜별 데이터 정리
# ==========================================

all_dates = pd.date_range(
    start=start_date,
    end=max_refund_date,
    freq="D"
)

df = (
    refund_df
    .set_index("refund_date")
    .reindex(all_dates)
    .rename_axis("refund_date")
    .reset_index()
)

count_columns = [
    "refund_count",
    "simple_change_count",
    "defective_count",
    "delivery_issue_count",
    "other_count"
]

amount_columns = [
    "refund_amount",
    "avg_refund_amount"
]

df[count_columns] = (
    df[count_columns].fillna(0).astype(int)
)

df[amount_columns] = (
    df[amount_columns].fillna(0)
)


# ==========================================
# 4. 최근 8주 동일 요일 기준값
# ==========================================

df["weekday"] = df["refund_date"].dt.day_of_week

metrics = [
    "refund_count",
    "refund_amount"
]


def calculate_mad(values):

    median = np.median(values)

    return np.median(
        np.abs(values - median)
    )


for metric in metrics:

    grouped = df.groupby("weekday")[metric]

    baseline_name = f"baseline_{metric}"

    mad_name = f"{metric}_mad"

    std_name = f"{metric}_std"

    # 과거 8주 동일 요일 중앙값
    df[baseline_name] = grouped.transform(
        lambda x: x.shift(1).rolling(
            window=LOOKBACK_WEEKS,
            min_periods=LOOKBACK_WEEKS
        ).median()
    )

    # MAD
    df[mad_name] = grouped.transform(
        lambda x: x.shift(1).rolling(
            window=LOOKBACK_WEEKS,
            min_periods=LOOKBACK_WEEKS
        ).apply(
            calculate_mad,
            raw=True
        )
    )

    # MAD가 0일 때 대체할 표준편차
    df[std_name] = grouped.transform(
        lambda x: x.shift(1).rolling(
            window=LOOKBACK_WEEKS,
            min_periods=LOOKBACK_WEEKS
        ).std()
    )


# ==========================================
# 5. 기준 대비 변화율
# ==========================================

df["refund_count_change_pct"] = (
    (
        df["refund_count"]
        - df["baseline_refund_count"]
    )
    / df["baseline_refund_count"].replace(0, np.nan)
    * 100
)

df["refund_amount_change_pct"] = (
    (
        df["refund_amount"]
        - df["baseline_refund_amount"]
    )
    / df["baseline_refund_amount"].replace(0, np.nan)
    * 100
)


# ==========================================
# 6. Robust Z-score
# ==========================================

def calculate_robust_z(actual, median, mad, std):

    if pd.notna(mad) and mad > 0:

        return 0.6745 * (actual - median) / mad

    if pd.notna(std) and std > 0:

        return (actual - median) / std

    if pd.notna(median) and actual == median:

        return 0.0

    return np.nan


for metric in metrics:

    df[f"{metric}_robust_z"] = df.apply(
        lambda row: calculate_robust_z(
            row[metric],
            row[f"baseline_{metric}"],
            row[f"{metric}_mad"],
            row[f"{metric}_std"]
        )
        if pd.notna(row[f"baseline_{metric}"])
        else np.nan,
        axis=1
    )


# ==========================================
# 7. 지표별 독립적인 이상 판정
# ==========================================

# 환불 건수 기준값 유효성
has_count_baseline = (
    df["baseline_refund_count"].notna()
    & (df["baseline_refund_count"] > 0)
)

# 환불 금액 기준값 유효성
has_amount_baseline = (
    df["baseline_refund_amount"].notna()
    & (df["baseline_refund_amount"] > 0)
)

# 최소 환불 건수 조건
warning_volume = (
    df["refund_count"] >= MIN_WARNING_COUNT
)

critical_volume = (
    df["refund_count"] >= MIN_CRITICAL_COUNT
)

# 환불 건수 WARNING
count_warning = (
    has_count_baseline
    & warning_volume
    & (
        (df["refund_count_change_pct"] >= WARNING_THRESHOLD)
        | (df["refund_count_robust_z"] >= WARNING_Z)
    )
)

# 환불 금액 WARNING
amount_warning = (
    has_amount_baseline
    & warning_volume
    & (
        (df["refund_amount_change_pct"] >= WARNING_THRESHOLD)
        | (df["refund_amount_robust_z"] >= WARNING_Z)
    )
)

# 환불 건수 CRITICAL
count_critical = (
    has_count_baseline
    & critical_volume
    & (
        (df["refund_count_change_pct"] >= CRITICAL_THRESHOLD)
        | (df["refund_count_robust_z"] >= CRITICAL_Z)
    )
)

# 환불 금액 CRITICAL
amount_critical = (
    has_amount_baseline
    & critical_volume
    & (
        (df["refund_amount_change_pct"] >= CRITICAL_THRESHOLD)
        | (df["refund_amount_robust_z"] >= CRITICAL_Z)
    )
)

warning_condition = (
    count_warning | amount_warning
)

critical_condition = (
    count_critical | amount_critical
)

df["is_anomaly"] = (
    warning_condition | critical_condition
)


# ==========================================
# 8. 심각도 분류
# ==========================================

df["severity"] = "NORMAL"

df.loc[
    warning_condition,
    "severity"
] = "WARNING"

df.loc[
    critical_condition,
    "severity"
] = "CRITICAL"


# ==========================================
# 9. 이상 유형 분류
# ==========================================

def classify_anomaly(row):

    types = []

    if not row["is_anomaly"]:
        return "정상"

    if count_warning.loc[row.name]:
        types.append("환불 건수 급증")

    if amount_warning.loc[row.name]:
        types.append("환불 금액 급증")

    return ", ".join(types)


df["anomaly_type"] = df.apply(
    classify_anomaly,
    axis=1
)


# ==========================================
# 10. 탐지 사유 생성
# ==========================================

def generate_reason(row):

    if not row["is_anomaly"]:
        return "이상 탐지 기준 미충족"

    reasons = []

    if count_warning.loc[row.name]:

        reasons.append(
            f"환불 건수 {row['refund_count_change_pct']:.1f}% 증가"
        )

    if amount_warning.loc[row.name]:

        reasons.append(
            f"환불 금액 {row['refund_amount_change_pct']:.1f}% 증가"
        )

    if count_critical.loc[row.name]:

        reasons.append("환불 건수 CRITICAL 기준 충족")

    if amount_critical.loc[row.name]:

        reasons.append("환불 금액 CRITICAL 기준 충족")

    return " / ".join(reasons)


df["detection_reason"] = df.apply(
    generate_reason,
    axis=1
)


# ==========================================
# 11. 결과 저장
# ==========================================

output_columns = [
    "refund_date",
    "refund_count",
    "refund_amount",
    "avg_refund_amount",

    "simple_change_count",
    "defective_count",
    "delivery_issue_count",
    "other_count",

    "baseline_refund_count",
    "baseline_refund_amount",

    "refund_count_mad",
    "refund_amount_mad",

    "refund_count_robust_z",
    "refund_amount_robust_z",

    "refund_count_change_pct",
    "refund_amount_change_pct",

    "severity",
    "is_anomaly",
    "anomaly_type",
    "detection_reason"
]

result = df[output_columns].copy()

result.to_csv(
    OUTPUT_PATH,
    index=False,
    encoding="utf-8-sig"
)


# ==========================================
# 12. 결과 요약
# ==========================================

anomalies = result[
    result["is_anomaly"]
].copy()

severity_summary = (
    result["severity"]
    .value_counts()
    .reindex(
        ["NORMAL", "WARNING", "CRITICAL"],
        fill_value=0
    )
)

print("\n========== IMPROVED REFUND MONITORING ==========")

print(f"Monitoring days: {len(result)}")

print(
    f"Total refunds: "
    f"{result['refund_count'].sum():,}"
)

print(
    f"Total refund amount: "
    f"{result['refund_amount'].sum():,.0f} KRW"
)

print("\n========== SEVERITY SUMMARY ==========")

print(severity_summary)

print(f"\nTotal anomalies: {len(anomalies)}")


# ==========================================
# 13. 이상 징후 상세 결과
# ==========================================

if not anomalies.empty:

    display_columns = [
        "refund_date",
        "refund_count",
        "refund_amount",
        "refund_count_change_pct",
        "refund_amount_change_pct",
        "refund_count_robust_z",
        "refund_amount_robust_z",
        "severity",
        "anomaly_type",
        "detection_reason"
    ]

    print("\n========== DETECTED REFUND ANOMALIES ==========")

    print(
        anomalies[display_columns].to_string(
            index=False
        )
    )

else:

    print("\nNo refund anomalies detected.")


print("\n========== FILE SAVED ==========")

print(OUTPUT_PATH)

print("\nIMPROVED REFUND MONITORING COMPLETE")
