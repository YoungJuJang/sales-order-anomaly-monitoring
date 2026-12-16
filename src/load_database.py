
from pathlib import Path
import sqlite3
import pandas as pd

# ==========================================
# 1. 경로 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
DB_DIR = BASE_DIR / "database"

DB_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DB_DIR / "sales.db"


# ==========================================
# 2. CSV 파일 불러오기
# ==========================================

datasets = {
    "customers": pd.read_csv(RAW_DIR / "customers.csv"),
    "products": pd.read_csv(RAW_DIR / "products.csv"),
    "orders": pd.read_csv(RAW_DIR / "orders.csv"),
    "order_items": pd.read_csv(RAW_DIR / "order_items.csv"),
    "payments": pd.read_csv(RAW_DIR / "payments.csv"),
    "refunds": pd.read_csv(RAW_DIR / "refunds.csv")
}

# 주문 상세 데이터에 고유 식별자 추가
datasets["order_items"].insert(
    0,
    "order_item_id",
    range(1, len(datasets["order_items"]) + 1)
)


# ==========================================
# 3. SQLite 연결 및 테이블 생성
# ==========================================

with sqlite3.connect(DB_PATH) as conn:

    conn.execute("PRAGMA foreign_keys = ON")

    # 기존 테이블 제거
    # 재실행 시에도 중복 적재되지 않도록 초기화
    conn.executescript("""
        DROP TABLE IF EXISTS refunds;
        DROP TABLE IF EXISTS payments;
        DROP TABLE IF EXISTS order_items;
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS customers;
    """)

    # 고객 테이블
    conn.execute("""
        CREATE TABLE customers (
            customer_id TEXT PRIMARY KEY,
            customer_name TEXT,
            region TEXT,
            signup_date TEXT
        )
    """)

    # 상품 테이블
    conn.execute("""
        CREATE TABLE products (
            product_id TEXT PRIMARY KEY,
            product_name TEXT,
            category TEXT,
            unit_price INTEGER
        )
    """)

    # 주문 테이블
    conn.execute("""
        CREATE TABLE orders (
            order_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            order_date TEXT,
            order_status TEXT,
            sales_channel TEXT,
            gross_amount INTEGER,
            discount_amount INTEGER,
            order_amount INTEGER,
            FOREIGN KEY (customer_id)
                REFERENCES customers(customer_id)
        )
    """)

    # 주문 상세 테이블
    conn.execute("""
        CREATE TABLE order_items (
            order_item_id INTEGER PRIMARY KEY,
            order_id TEXT NOT NULL,
            product_id TEXT NOT NULL,
            quantity INTEGER,
            unit_price INTEGER,
            gross_amount INTEGER,
            discount_amount INTEGER,
            line_amount INTEGER,
            FOREIGN KEY (order_id)
                REFERENCES orders(order_id),
            FOREIGN KEY (product_id)
                REFERENCES products(product_id)
        )
    """)

    # 결제 테이블
    conn.execute("""
        CREATE TABLE payments (
            payment_id TEXT PRIMARY KEY,
            order_id TEXT UNIQUE NOT NULL,
            payment_date TEXT,
            payment_method TEXT,
            payment_status TEXT,
            paid_amount INTEGER,
            FOREIGN KEY (order_id)
                REFERENCES orders(order_id)
        )
    """)

    # 환불 테이블
    conn.execute("""
        CREATE TABLE refunds (
            refund_id TEXT PRIMARY KEY,
            order_id TEXT UNIQUE NOT NULL,
            refund_date TEXT,
            refund_amount INTEGER,
            refund_reason TEXT,
            FOREIGN KEY (order_id)
                REFERENCES orders(order_id)
        )
    """)

    print("[1] Database tables created")


    # ======================================
    # 4. 데이터 적재
    # ======================================

    for table_name, df in datasets.items():

        df.to_sql(
            table_name,
            conn,
            if_exists="append",
            index=False
        )

        print(
            f"[2] {table_name}: "
            f"{len(df):,} rows inserted"
        )


    # ======================================
    # 5. 인덱스 생성
    # ======================================

    conn.executescript("""
        CREATE INDEX idx_orders_date
        ON orders(order_date);

        CREATE INDEX idx_orders_status
        ON orders(order_status);

        CREATE INDEX idx_orders_customer
        ON orders(customer_id);

        CREATE INDEX idx_order_items_order
        ON order_items(order_id);

        CREATE INDEX idx_payments_order
        ON payments(order_id);

        CREATE INDEX idx_refunds_order
        ON refunds(order_id);
    """)

    print("[3] Indexes created")


    # ======================================
    # 6. 데이터 건수 검증
    # ======================================

    print("\n========== DATABASE VALIDATION ==========")

    for table_name in datasets.keys():

        result = conn.execute(
            f"SELECT COUNT(*) FROM {table_name}"
        ).fetchone()[0]

        print(f"{table_name}: {result:,} rows")


    # ======================================
    # 7. 참조 무결성 검증
    # ======================================

    fk_errors = conn.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    integrity = conn.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

    print("\n========== INTEGRITY CHECK ==========")

    print(f"Foreign Key Errors: {len(fk_errors)}")
    print(f"Database Integrity: {integrity}")

    if fk_errors:
        print(fk_errors)
        raise ValueError("Foreign key validation failed")

    if integrity != "ok":
        raise ValueError("Database integrity validation failed")


print("\nDATABASE LOAD COMPLETE")
print(f"Database location: {DB_PATH}")
