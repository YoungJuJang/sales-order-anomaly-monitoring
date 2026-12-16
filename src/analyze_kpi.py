
from pathlib import Path
import sqlite3
import pandas as pd

# ==========================================
# 1. 경로 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

DB_PATH = BASE_DIR / "database" / "sales.db"
REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)


# ==========================================
# 2. 데이터베이스 연결
# ==========================================

conn = sqlite3.connect(DB_PATH)

print("Database connected successfully.")


# ==========================================
# 3. 일별 KPI 분석 SQL
# ==========================================

daily_sql = """
WITH refund_by_order AS (
    SELECT
        order_id,
        SUM(refund_amount) AS refund_amount
    FROM refunds
    GROUP BY order_id
)

SELECT
    o.order_date,

    COUNT(DISTINCT o.order_id) AS total_orders,

    SUM(
        CASE WHEN o.order_status = 'completed'
        THEN 1 ELSE 0 END
    ) AS completed_orders,

    SUM(
        CASE WHEN o.order_status = 'cancelled'
        THEN 1 ELSE 0 END
    ) AS cancelled_orders,

    SUM(
        CASE WHEN o.order_status = 'refunded'
        THEN 1 ELSE 0 END
    ) AS refunded_orders,

    SUM(p.paid_amount) AS total_payment,

    COALESCE(SUM(r.refund_amount), 0) AS total_refund,

    SUM(p.paid_amount)
        - COALESCE(SUM(r.refund_amount), 0)
        AS net_revenue,

    ROUND(
        100.0 *
        SUM(CASE WHEN o.order_status = 'cancelled'
            THEN 1 ELSE 0 END)
        / COUNT(*),
        2
    ) AS cancellation_rate,

    ROUND(
        100.0 * COALESCE(SUM(r.refund_amount), 0)
        / NULLIF(SUM(p.paid_amount), 0),
        2
    ) AS refund_rate,

    ROUND(
        (
            SUM(p.paid_amount)
            - COALESCE(SUM(r.refund_amount), 0)
        ) * 1.0
        / NULLIF(
            SUM(CASE WHEN o.order_status != 'cancelled'
                THEN 1 ELSE 0 END),
            0
        ),
        0
    ) AS average_order_value

FROM orders o

LEFT JOIN payments p
    ON o.order_id = p.order_id

LEFT JOIN refund_by_order r
    ON o.order_id = r.order_id

GROUP BY o.order_date

ORDER BY o.order_date
"""

daily_kpi = pd.read_sql_query(
    daily_sql,
    conn
)


# ==========================================
# 4. 전체 기간 KPI 분석
# ==========================================

summary_sql = """
WITH refund_by_order AS (
    SELECT
        order_id,
        SUM(refund_amount) AS refund_amount
    FROM refunds
    GROUP BY order_id
)

SELECT
    COUNT(*) AS total_orders,

    SUM(
        CASE WHEN o.order_status = 'completed'
        THEN 1 ELSE 0 END
    ) AS completed_orders,

    SUM(
        CASE WHEN o.order_status = 'cancelled'
        THEN 1 ELSE 0 END
    ) AS cancelled_orders,

    SUM(
        CASE WHEN o.order_status = 'refunded'
        THEN 1 ELSE 0 END
    ) AS refunded_orders,

    SUM(p.paid_amount) AS total_payment,

    COALESCE(SUM(r.refund_amount), 0) AS total_refund,

    SUM(p.paid_amount)
        - COALESCE(SUM(r.refund_amount), 0)
        AS net_revenue

FROM orders o

LEFT JOIN payments p
    ON o.order_id = p.order_id

LEFT JOIN refund_by_order r
    ON o.order_id = r.order_id
"""

summary = pd.read_sql_query(
    summary_sql,
    conn
)

# 전체 기간 객단가 계산
summary["average_order_value"] = (
    summary["net_revenue"]
    / (
        summary["total_orders"]
        - summary["cancelled_orders"]
    )
).round(0)


# ==========================================
# 5. 결과 출력
# ==========================================

print("\n========== TOTAL KPI ==========")

print(
    summary.T.to_string(
        header=False
    )
)

print("\n========== DAILY KPI PREVIEW ==========")

print(
    daily_kpi.head(10).to_string(index=False)
)


# ==========================================
# 6. 분석 결과 저장
# ==========================================

daily_kpi.to_csv(
    REPORT_DIR / "daily_kpi.csv",
    index=False,
    encoding="utf-8-sig"
)

summary.to_csv(
    REPORT_DIR / "summary_kpi.csv",
    index=False,
    encoding="utf-8-sig"
)


# ==========================================
# 7. 이상 발생 날짜 확인
# ==========================================

anomaly_dates = [
    "2026-07-16",
    "2026-08-30",
    "2026-10-14"
]

print("\n========== ANOMALY DATE CHECK ==========")

print(
    daily_kpi[
        daily_kpi["order_date"].isin(anomaly_dates)
    ].to_string(index=False)
)


# ==========================================
# 8. 종료
# ==========================================

conn.close()

print("\nSQL KPI ANALYSIS COMPLETE")
print(f"Reports saved at: {REPORT_DIR}")
