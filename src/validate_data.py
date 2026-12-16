
from pathlib import Path
import sqlite3
import pandas as pd
import sys

# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]

DB_PATH = BASE_DIR / "database" / "sales.db"
REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = REPORT_DIR / "data_quality_report.csv"
SUMMARY_PATH = REPORT_DIR / "data_quality_summary.txt"

results = []


# ==========================================
# 2. 검증 결과 저장 함수
# ==========================================

def add_result(check_name, table_name, issue_count, details):

    results.append({
        "check_name": check_name,
        "table_name": table_name,
        "status": "PASS" if issue_count == 0 else "FAIL",
        "issue_count": int(issue_count),
        "details": details
    })


# ==========================================
# 3. 데이터베이스 연결
# ==========================================

conn = sqlite3.connect(DB_PATH)

conn.execute("PRAGMA foreign_keys = ON")

tables = pd.read_sql_query(
    """
    SELECT name
    FROM sqlite_master
    WHERE type = 'table'
    AND name NOT LIKE 'sqlite_%'
    ORDER BY name
    """,
    conn
)["name"].tolist()

print("\n========== DATA QUALITY CHECK ==========")

print(f"Database tables: {len(tables)}")


# ==========================================
# 4. 테이블별 데이터 건수 확인
# ==========================================

table_counts = {}

for table in tables:

    count = pd.read_sql_query(
        f'SELECT COUNT(*) AS cnt FROM "{table}"',
        conn
    ).iloc[0]["cnt"]

    table_counts[table] = int(count)

    add_result(
        "ROW_COUNT",
        table,
        0,
        f"Total records: {count:,}"
    )

    print(f"{table}: {count:,} rows")


# ==========================================
# 5. NULL 데이터 검증
# ==========================================

print("\n========== NULL CHECK ==========")

for table in tables:

    info = pd.read_sql_query(
        f'PRAGMA table_info("{table}")',
        conn
    )

    columns = info["name"].tolist()

    for column in columns:

        null_count = pd.read_sql_query(
            f"""
            SELECT COUNT(*) AS cnt
            FROM "{table}"
            WHERE "{column}" IS NULL
            """,
            conn
        ).iloc[0]["cnt"]

        add_result(
            f"NULL_CHECK_{column}",
            table,
            null_count,
            f"NULL values in {column}: {null_count:,}"
        )


# ==========================================
# 6. 기본키 중복 검증
# ==========================================

print("\n========== DUPLICATE CHECK ==========")

for table in tables:

    info = pd.read_sql_query(
        f'PRAGMA table_info("{table}")',
        conn
    )

    primary_keys = (
        info[info["pk"] > 0]
        .sort_values("pk")["name"]
        .tolist()
    )

    if not primary_keys:
        add_result(
            "PRIMARY_KEY_CHECK",
            table,
            0,
            "No declared primary key"
        )
        continue

    group_columns = ", ".join(
        f'"{column}"' for column in primary_keys
    )

    duplicate_count = pd.read_sql_query(
        f"""
        SELECT COUNT(*) AS cnt
        FROM (
            SELECT {group_columns}
            FROM "{table}"
            GROUP BY {group_columns}
            HAVING COUNT(*) > 1
        )
        """,
        conn
    ).iloc[0]["cnt"]

    add_result(
        "PRIMARY_KEY_DUPLICATE_CHECK",
        table,
        duplicate_count,
        f"Duplicate key groups: {duplicate_count:,}"
    )


# ==========================================
# 7. 환불 금액 검증
# ==========================================

print("\n========== REFUND VALIDATION ==========")

if "refunds" in tables:

    refund_columns = pd.read_sql_query(
        'PRAGMA table_info("refunds")',
        conn
    )["name"].tolist()

    if "refund_amount" in refund_columns:

        negative_amount = pd.read_sql_query(
            """
            SELECT COUNT(*) AS cnt
            FROM refunds
            WHERE refund_amount < 0
            """,
            conn
        ).iloc[0]["cnt"]

        add_result(
            "NEGATIVE_REFUND_AMOUNT",
            "refunds",
            negative_amount,
            f"Negative refund amounts: {negative_amount:,}"
        )

    if "refund_reason" in refund_columns:

        invalid_reason = pd.read_sql_query(
            """
            SELECT COUNT(*) AS cnt
            FROM refunds
            WHERE refund_reason IS NOT NULL
            AND refund_reason NOT IN (
                '단순변심',
                '상품불량',
                '배송문제',
                '기타'
            )
            """,
            conn
        ).iloc[0]["cnt"]

        add_result(
            "INVALID_REFUND_REASON",
            "refunds",
            invalid_reason,
            f"Invalid refund reasons: {invalid_reason:,}"
        )

        reason_count = pd.read_sql_query(
            """
            SELECT
                COUNT(*) AS total_count,
                COUNT(refund_reason) AS classified_count
            FROM refunds
            """,
            conn
        ).iloc[0]

        unclassified = (
            reason_count["total_count"]
            - reason_count["classified_count"]
        )

        add_result(
            "REFUND_REASON_COMPLETENESS",
            "refunds",
            unclassified,
            f"Unclassified refunds: {unclassified:,}"
        )


# ==========================================
# 8. 날짜 데이터 검증
# ==========================================

print("\n========== DATE VALIDATION ==========")

date_columns = {
    "orders": ["order_date"],
    "refunds": ["refund_date"]
}

for table, expected_columns in date_columns.items():

    if table not in tables:
        continue

    actual_columns = pd.read_sql_query(
        f'PRAGMA table_info("{table}")',
        conn
    )["name"].tolist()

    for column in expected_columns:

        if column not in actual_columns:
            add_result(
                "DATE_COLUMN_CHECK",
                table,
                1,
                f"Missing column: {column}"
            )
            continue

        invalid_dates = pd.read_sql_query(
            f"""
            SELECT COUNT(*) AS cnt
            FROM "{table}"
            WHERE "{column}" IS NULL
            OR date("{column}") IS NULL
            """,
            conn
        ).iloc[0]["cnt"]

        add_result(
            f"INVALID_DATE_{column}",
            table,
            invalid_dates,
            f"Invalid dates: {invalid_dates:,}"
        )


# ==========================================
# 9. 외래키 무결성 검증
# ==========================================

print("\n========== FOREIGN KEY CHECK ==========")

foreign_key_errors = pd.read_sql_query(
    "PRAGMA foreign_key_check",
    conn
)

add_result(
    "FOREIGN_KEY_INTEGRITY",
    "DATABASE",
    len(foreign_key_errors),
    f"Foreign key errors: {len(foreign_key_errors):,}"
)


# ==========================================
# 10. 검증 결과 저장
# ==========================================

conn.close()

result_df = pd.DataFrame(results)

result_df.to_csv(
    OUTPUT_PATH,
    index=False,
    encoding="utf-8-sig"
)


# ==========================================
# 11. 종합 결과 계산
# ==========================================

total_checks = len(result_df)

passed_checks = (
    result_df["status"] == "PASS"
).sum()

failed_checks = (
    result_df["status"] == "FAIL"
).sum()

total_issues = result_df["issue_count"].sum()

print("\n========== QUALITY SUMMARY ==========")

print(f"Total checks: {total_checks}")
print(f"Passed checks: {passed_checks}")
print(f"Failed checks: {failed_checks}")
print(f"Total detected issues: {total_issues}")

# 실패한 검증 항목 상세 출력
failed_results = result_df[
    result_df["status"] == "FAIL"
]

if not failed_results.empty:

    print("\n[Failed Checks]")

    print(
        failed_results[
            [
                "check_name",
                "table_name",
                "issue_count",
                "details"
            ]
        ].to_string(index=False)
    )

else:

    print("\nAll data quality checks passed.")


# ==========================================
# 12. 요약 파일 저장
# ==========================================

summary = f"""
DATA QUALITY SUMMARY

Database tables: {len(tables)}
Total checks: {total_checks}
Passed checks: {passed_checks}
Failed checks: {failed_checks}
Total detected issues: {total_issues}

Quality check completed.
"""

SUMMARY_PATH.write_text(
    summary.strip(),
    encoding="utf-8"
)

print("\n========== FILE SAVED ==========")
print(OUTPUT_PATH)
print(SUMMARY_PATH)

print("\nDATA QUALITY CHECK COMPLETE")

# 데이터 품질 검증 실패 시 후속 작업 중단
if failed_checks > 0:
    print("\nDATA QUALITY FAILED")
    print("Pipeline execution must be stopped.")
    sys.exit(1)

print("\nDATA QUALITY PASSED")
