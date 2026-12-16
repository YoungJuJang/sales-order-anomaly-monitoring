
from pathlib import Path
import pandas as pd
import numpy as np


# ==========================================
# 1. 경로 및 탐지 기준
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"
INPUT_PATH = REPORT_DIR / "daily_kpi.csv"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

# 최근 8주 동일 요일 비교
LOOKBACK_WEEKS = 8

# 절대 변화율 기준
REVENUE_WARNING = -20.0
REVENUE_CRITICAL = -35.0

ORDER_WARNING = -20.0
ORDER_CRITICAL = -35.0

CANCEL_WARNING = 5.0
CANCEL_CRITICAL = 10.0

REFUND_WARNING = 5.0
REFUND_CRITICAL = 10.0

# Robust Z-score 기준
WARNING_Z = 3.0
CRITICAL_Z = 4.0


# ==========================================
# 2. 데이터 불러오기 및 검증
# ==========================================

df = pd.read_csv(INPUT_PATH, encoding="utf-8-sig")

required_columns = [
    "order_date",
    "total_orders",
    "net_revenue",
    "cancellation_rate",
    "refund_rate"
]

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns: {missing_columns}"
    )

df["order_date"] = pd.to_datetime(df["order_date"])

df = (
    df.sort_values("order_date")
    .reset_index(drop=True)
)

if df["order_date"].duplicated().any():
    raise ValueError("Duplicate order_date values detected.")

if df[required_columns[1:]].isna().any().any():
    raise ValueError("Missing values detected in KPI columns.")

print("KPI data loaded successfully.")
print(f"Total records: {len(df):,}")


# ==========================================
# 3. 최근 8주 동일 요일 기준값 계산
# ==========================================

df["weekday"] = df["order_date"].dt.day_of_week

metrics = [
    "net_revenue",
    "total_orders",
    "cancellation_rate",
    "refund_rate"
]

baseline_columns = {
    "net_revenue": "baseline_revenue",
    "total_orders": "baseline_orders",
    "cancellation_rate": "baseline_cancellation_rate",
    "refund_rate": "baseline_refund_rate"
}

for metric, baseline_name in baseline_columns.items():

    grouped = df.groupby("weekday")[metric]

    # 과거 8주 동일 요일 중앙값
    df[baseline_name] = grouped.transform(
        lambda x: x.shift(1).rolling(
            window=LOOKBACK_WEEKS,
            min_periods=LOOKBACK_WEEKS
        ).median()
    )

    # 과거 8주 동일 요일 MAD
    def calculate_mad(values):

        median = np.median(values)

        return np.median(
            np.abs(values - median)
        )

    mad_name = f"{metric}_mad"

    df[mad_name] = grouped.transform(
        lambda x: x.shift(1).rolling(
            window=LOOKBACK_WEEKS,
            min_periods=LOOKBACK_WEEKS
        ).apply(
            calculate_mad,
            raw=True
        )
    )

    # MAD가 0일 때 사용할 표준편차
    std_name = f"{metric}_std"

    df[std_name] = grouped.transform(
        lambda x: x.shift(1).rolling(
            window=LOOKBACK_WEEKS,
            min_periods=LOOKBACK_WEEKS
        ).std()
    )


# ==========================================
# 4. 기준 대비 변화율 계산
# ==========================================

df["revenue_change_pct"] = (
    (
        df["net_revenue"] - df["baseline_revenue"]
    )
    / df["baseline_revenue"].replace(0, np.nan)
    * 100
)

df["orders_change_pct"] = (
    (
        df["total_orders"] - df["baseline_orders"]
    )
    / df["baseline_orders"].replace(0, np.nan)
    * 100
)

df["cancellation_change_pp"] = (
    df["cancellation_rate"]
    - df["baseline_cancellation_rate"]
)

df["refund_change_pp"] = (
    df["refund_rate"]
    - df["baseline_refund_rate"]
)


# ==========================================
# 5. Robust Z-score 계산
# ==========================================

def calculate_robust_z(actual, median, mad, std):

    # MAD가 0보다 크면 Robust Z-score 사용
    if pd.notna(mad) and mad > 0:

        return 0.6745 * (actual - median) / mad

    # MAD가 0이면 표준편차로 대체
    if pd.notna(std) and std > 0:

        return (actual - median) / std

    # 과거 데이터가 모두 동일한 경우
    if pd.notna(median) and actual == median:

        return 0.0

    return np.nan


for metric, baseline_name in baseline_columns.items():

    df[f"{metric}_robust_z"] = df.apply(
        lambda row: calculate_robust_z(
            row[metric],
            row[baseline_name],
            row[f"{metric}_mad"],
            row[f"{metric}_std"]
        )
        if pd.notna(row[baseline_name])
        else np.nan,
        axis=1
    )


# 기존 대시보드 호환성을 위한 별칭
df["revenue_robust_z"] = df["net_revenue_robust_z"]
df["orders_robust_z"] = df["total_orders_robust_z"]
df["cancellation_robust_z"] = df["cancellation_rate_robust_z"]
df["refund_robust_z"] = df["refund_rate_robust_z"]


# ==========================================
# 6. 이상 징후 판정
# ==========================================

has_baseline = (
    df["baseline_revenue"].notna()
    & df["baseline_orders"].notna()
    & df["baseline_cancellation_rate"].notna()
    & df["baseline_refund_rate"].notna()
)

# 매출 및 주문 감소
df["revenue_anomaly"] = (
    (df["revenue_change_pct"] <= REVENUE_WARNING)
    | (df["revenue_robust_z"] <= -WARNING_Z)
)

df["orders_anomaly"] = (
    (df["orders_change_pct"] <= ORDER_WARNING)
    | (df["orders_robust_z"] <= -WARNING_Z)
)

# 취소율 및 환불률 증가
df["cancellation_anomaly"] = (
    (df["cancellation_change_pp"] >= CANCEL_WARNING)
    | (df["cancellation_robust_z"] >= WARNING_Z)
)

df["refund_anomaly"] = (
    (df["refund_change_pp"] >= REFUND_WARNING)
    | (df["refund_robust_z"] >= WARNING_Z)
)

anomaly_flags = [
    "revenue_anomaly",
    "orders_anomaly",
    "cancellation_anomaly",
    "refund_anomaly"
]

df["is_anomaly"] = (
    df[anomaly_flags].any(axis=1)
    & has_baseline
)


# ==========================================
# 7. 심각도 분류
# ==========================================

critical_flags = pd.DataFrame({

    "revenue": (
        (df["revenue_change_pct"] <= REVENUE_CRITICAL)
        | (df["revenue_robust_z"] <= -CRITICAL_Z)
    ),

    "orders": (
        (df["orders_change_pct"] <= ORDER_CRITICAL)
        | (df["orders_robust_z"] <= -CRITICAL_Z)
    ),

    "cancellation": (
        (df["cancellation_change_pp"] >= CANCEL_CRITICAL)
        | (df["cancellation_robust_z"] >= CRITICAL_Z)
    ),

    "refund": (
        (df["refund_change_pp"] >= REFUND_CRITICAL)
        | (df["refund_robust_z"] >= CRITICAL_Z)
    )

})

warning_flags = df[anomaly_flags].copy()

df["severity"] = "NORMAL"

df.loc[
    df["is_anomaly"],
    "severity"
] = "WARNING"

df.loc[
    df["is_anomaly"] & critical_flags.any(axis=1) & has_baseline,
    "severity"
] = "CRITICAL"


# ==========================================
# 8. 이상 유형 및 탐지 사유
# ==========================================

def classify_anomaly(row):

    types = []

    if row["revenue_anomaly"]:
        types.append("매출 급락")

    if row["orders_anomaly"]:
        types.append("주문 급감")

    if row["cancellation_anomaly"]:
        types.append("취소율 급증")

    if row["refund_anomaly"]:
        types.append("환불률 급증")

    return ", ".join(types) if types else "정상"


df["anomaly_type"] = df.apply(
    classify_anomaly,
    axis=1
)


def generate_reason(row):

    if not row["is_anomaly"]:
        return "이상 탐지 기준 미충족"

    reasons = []

    if row["revenue_anomaly"]:

        reasons.append(
            f"매출 변화율 {row['revenue_change_pct']:.1f}%"
        )

    if row["orders_anomaly"]:

        reasons.append(
            f"주문 변화율 {row['orders_change_pct']:.1f}%"
        )

    if row["cancellation_anomaly"]:

        reasons.append(
            f"취소율 변화 {row['cancellation_change_pp']:.2f}%p"
        )

    if row["refund_anomaly"]:

        reasons.append(
            f"환불률 변화 {row['refund_change_pp']:.2f}%p"
        )

    return " / ".join(reasons)


df["detection_reason"] = df.apply(
    generate_reason,
    axis=1
)


# ==========================================
# 9. 결과 저장
# ==========================================

monitoring_columns = [
    "order_date",
    "total_orders",
    "net_revenue",
    "cancellation_rate",
    "refund_rate",

    "baseline_revenue",
    "baseline_orders",
    "baseline_cancellation_rate",
    "baseline_refund_rate",

    "net_revenue_mad",
    "total_orders_mad",
    "cancellation_rate_mad",
    "refund_rate_mad",

    "revenue_robust_z",
    "orders_robust_z",
    "cancellation_robust_z",
    "refund_robust_z",

    "revenue_change_pct",
    "orders_change_pct",
    "cancellation_change_pp",
    "refund_change_pp",

    "revenue_anomaly",
    "orders_anomaly",
    "cancellation_anomaly",
    "refund_anomaly",

    "is_anomaly",
    "severity",
    "anomaly_type",
    "detection_reason"
]

monitoring = df[monitoring_columns].copy()

anomaly_report = monitoring[
    monitoring["is_anomaly"]
].copy()

monitoring.to_csv(
    REPORT_DIR / "daily_anomaly_monitoring.csv",
    index=False,
    encoding="utf-8-sig"
)

anomaly_report.to_csv(
    REPORT_DIR / "anomaly_report.csv",
    index=False,
    encoding="utf-8-sig"
)


# ==========================================
# 10. 결과 요약
# ==========================================

print("\n========== IMPROVED ANOMALY DETECTION ==========")

print(f"Total monitoring days: {len(df)}")
print(f"Days with baseline: {has_baseline.sum()}")
print(f"Anomaly detected: {len(anomaly_report)}")

print("\n========== SEVERITY SUMMARY ==========")

print(
    df["severity"].value_counts().reindex(
        ["NORMAL", "WARNING", "CRITICAL"],
        fill_value=0
    )
)

if not anomaly_report.empty:

    display_columns = [
        "order_date",
        "net_revenue",
        "revenue_change_pct",
        "orders_change_pct",
        "cancellation_change_pp",
        "refund_change_pp",
        "severity",
        "anomaly_type",
        "detection_reason"
    ]

    print("\n========== DETECTED ANOMALIES ==========")

    print(
        anomaly_report[display_columns].to_string(
            index=False
        )
    )

else:

    print("\nNo anomalies detected.")


print("\n========== FILE SAVED ==========")

print(REPORT_DIR / "daily_anomaly_monitoring.csv")
print(REPORT_DIR / "anomaly_report.csv")

print("\nIMPROVED ANOMALY DETECTION COMPLETE")
