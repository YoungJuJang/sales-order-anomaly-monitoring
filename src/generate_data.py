
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

# ==========================================
# 1. 기본 설정
# ==========================================

SEED = 42
rng = np.random.default_rng(SEED)

fake = Faker("ko_KR")
Faker.seed(SEED)

# 프로젝트 루트 경로
BASE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = BASE_DIR / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# 데이터 생성 조건
N_ORDERS = 100_000
N_CUSTOMERS = 10_000
N_PRODUCTS = 300

START_DATE = pd.Timestamp("2026-06-01")
DATES = pd.date_range(START_DATE, periods=180, freq="D")

# 의도적으로 생성할 이상 발생 날짜
REVENUE_ANOMALY = pd.Timestamp("2026-07-16")
CANCEL_ANOMALY = pd.Timestamp("2026-08-30")
REFUND_ANOMALY = pd.Timestamp("2026-10-14")


# ==========================================
# 2. 고객 데이터 생성
# ==========================================

customers = pd.DataFrame({
    "customer_id": [
        f"C{i:05d}" for i in range(1, N_CUSTOMERS + 1)
    ],
    "customer_name": [fake.name() for _ in range(N_CUSTOMERS)],
    "region": rng.choice(
        ["서울", "경기", "인천", "부산", "대구",
         "대전", "광주", "기타"],
        N_CUSTOMERS
    ),
    "signup_date": (
        pd.Timestamp("2024-06-01")
        + pd.to_timedelta(
            rng.integers(0, 730, N_CUSTOMERS), unit="D"
        )
    )
})


# ==========================================
# 3. 상품 데이터 생성
# ==========================================

categories = [
    "패션", "식품", "가전", "뷰티", "생활용품", "스포츠"
]

products = pd.DataFrame({
    "product_id": [
        f"P{i:04d}" for i in range(1, N_PRODUCTS + 1)
    ],
    "product_name": [
        f"{categories[i % len(categories)]}_상품_{i + 1:03d}"
        for i in range(N_PRODUCTS)
    ],
    "category": rng.choice(categories, N_PRODUCTS),
    "unit_price": rng.integers(
        5000, 200001, N_PRODUCTS
    )
})

product_prices = products["unit_price"].to_numpy()


# ==========================================
# 4. 주문 데이터 생성
# ==========================================

# 매출 급락 날짜의 주문 발생 확률을 낮춤
date_weights = np.ones(len(DATES))

revenue_idx = np.where(DATES == REVENUE_ANOMALY)[0][0]
date_weights[revenue_idx] = 0.55

date_probabilities = date_weights / date_weights.sum()

order_dates = pd.to_datetime(
    rng.choice(
        DATES.to_numpy(),
        size=N_ORDERS,
        p=date_probabilities
    )
)

order_ids = np.array([
    f"O{i:06d}" for i in range(1, N_ORDERS + 1)
])

customer_ids = np.array([
    f"C{i:05d}"
    for i in rng.integers(1, N_CUSTOMERS + 1, N_ORDERS)
])

# 날짜별 주문 취소 확률
cancel_prob = np.where(
    order_dates == CANCEL_ANOMALY,
    0.30,
    0.04
)

# 날짜별 환불 확률
refund_prob = np.where(
    order_dates == REFUND_ANOMALY,
    0.18,
    0.03
)

random_status = rng.random(N_ORDERS)

order_status = np.where(
    random_status < cancel_prob,
    "cancelled",
    np.where(
        random_status < cancel_prob + refund_prob,
        "refunded",
        "completed"
    )
)


# ==========================================
# 5. 주문 상세 데이터 생성
# ==========================================

# 주문당 1~3개 상품
item_counts = rng.choice(
    [1, 2, 3],
    size=N_ORDERS,
    p=[0.70, 0.25, 0.05]
)

item_order_ids = np.repeat(order_ids, item_counts)

item_product_idx = rng.integers(
    0, N_PRODUCTS, len(item_order_ids)
)

item_product_ids = products["product_id"].to_numpy()[
    item_product_idx
]

item_prices = product_prices[item_product_idx]

quantities = rng.integers(
    1, 4, len(item_order_ids)
)

gross_amounts = item_prices * quantities

discount_rates = rng.uniform(
    0, 0.16, len(item_order_ids)
)

discount_amounts = np.floor(
    gross_amounts * discount_rates
).astype(int)

line_amounts = gross_amounts - discount_amounts

order_items = pd.DataFrame({
    "order_id": item_order_ids,
    "product_id": item_product_ids,
    "quantity": quantities,
    "unit_price": item_prices,
    "gross_amount": gross_amounts,
    "discount_amount": discount_amounts,
    "line_amount": line_amounts
})

# 주문 단위 금액 집계
order_amounts = (
    order_items.groupby("order_id")
    .agg(
        gross_amount=("gross_amount", "sum"),
        discount_amount=("discount_amount", "sum"),
        order_amount=("line_amount", "sum")
    )
    .reindex(order_ids)
    .reset_index()
)

orders = pd.DataFrame({
    "order_id": order_ids,
    "customer_id": customer_ids,
    "order_date": order_dates,
    "order_status": order_status,
    "sales_channel": rng.choice(
        ["WEB", "APP", "MOBILE_WEB"],
        N_ORDERS,
        p=[0.25, 0.60, 0.15]
    )
})

orders = pd.concat(
    [orders, order_amounts.drop(columns="order_id")],
    axis=1
)


# ==========================================
# 6. 결제 데이터 생성
# ==========================================

payments = pd.DataFrame({
    "payment_id": [
        f"PAY{i:06d}" for i in range(1, N_ORDERS + 1)
    ],
    "order_id": order_ids,
    "payment_date": order_dates,
    "payment_method": rng.choice(
        ["CARD", "BANK", "KAKAO_PAY", "NAVER_PAY"],
        N_ORDERS
    ),
    "payment_status": np.select(
        [
            order_status == "cancelled",
            order_status == "refunded"
        ],
        [
            "voided",
            "refunded"
        ],
        default="captured"
    ),
    "paid_amount": np.where(
        order_status == "cancelled",
        0,
        orders["order_amount"]
    )
})


# ==========================================
# 7. 환불 데이터 생성
# ==========================================

refund_mask = order_status == "refunded"

refund_orders = orders.loc[
    refund_mask, ["order_id", "order_date", "order_amount"]
].copy()

refund_amounts = (
    refund_orders["order_amount"].to_numpy()
    * rng.uniform(0.5, 1.0, len(refund_orders))
).astype(int)

refunds = pd.DataFrame({
    "refund_id": [
        f"R{i:06d}" for i in range(1, len(refund_orders) + 1)
    ],
    "order_id": refund_orders["order_id"].to_numpy(),
    "refund_date": (
        refund_orders["order_date"]
        + pd.to_timedelta(
            rng.integers(1, 8, len(refund_orders)),
            unit="D"
        )
    ),
    "refund_amount": refund_amounts,
    "refund_reason": rng.choice(
        ["단순변심", "상품불량", "배송문제", "기타"],
        len(refund_orders)
    )
})


# ==========================================
# 8. CSV 파일 저장
# ==========================================

datasets = {
    "customers": customers,
    "products": products,
    "orders": orders,
    "order_items": order_items,
    "payments": payments,
    "refunds": refunds
}

for name, df in datasets.items():
    file_path = RAW_DIR / f"{name}.csv"
    df.to_csv(
        file_path,
        index=False,
        encoding="utf-8-sig"
    )
    print(f"{name}: {len(df):,} rows saved")


# ==========================================
# 9. 생성 결과 및 이상 날짜 확인
# ==========================================

print("\n========== DATA GENERATION COMPLETE ==========")

print(f"Total orders: {len(orders):,}")
print(f"Total customers: {len(customers):,}")
print(f"Total products: {len(products):,}")
print(f"Total order items: {len(order_items):,}")
print(f"Total payments: {len(payments):,}")
print(f"Total refunds: {len(refunds):,}")

print("\n[Injected anomaly dates]")
print(f"Revenue decline: {REVENUE_ANOMALY.date()}")
print(f"Cancellation spike: {CANCEL_ANOMALY.date()}")
print(f"Refund spike: {REFUND_ANOMALY.date()}")

print("\n[Order status distribution]")
print(orders["order_status"].value_counts())

print(f"\nSaved directory: {RAW_DIR}")
