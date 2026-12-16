
import streamlit as st
import pandas as pd
import re
import html
import plotly.graph_objects as go
from pathlib import Path


# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
REPORT_DIR = BASE_DIR / "reports"

st.set_page_config(
    page_title="Sales & Order Analytics",
    page_icon="📊",
    layout="wide"
)


# ==========================================
# 2. 데이터 로드
# ==========================================

@st.cache_data
def load_data():

    daily = pd.read_csv(
        REPORT_DIR / "daily_kpi.csv", encoding="utf-8-sig"
    )

    anomaly = pd.read_csv(
        REPORT_DIR / "anomaly_report.csv", encoding="utf-8-sig"
    )

    refund = pd.read_csv(
        REPORT_DIR / "refund_date_analysis.csv", encoding="utf-8-sig"
    )

    daily["order_date"] = pd.to_datetime(
        daily["order_date"]
    )

    anomaly["order_date"] = pd.to_datetime(
        anomaly["order_date"]
    )

    refund["refund_date"] = pd.to_datetime(
        refund["refund_date"]
    )

    required_daily = {
        "order_date", "net_revenue", "total_orders"
    }
    required_anomaly = {
        "order_date", "is_anomaly", "severity", "anomaly_type",
        "net_revenue", "baseline_revenue", "revenue_change_pct",
        "total_orders", "baseline_orders", "orders_change_pct",
        "cancellation_change_pp", "refund_change_pp",
        "detection_reason"
    }
    required_refund = {
        "refund_date", "refund_count", "baseline_refund_count",
        "refund_count_change_pct", "refund_count_robust_z",
        "refund_amount", "baseline_refund_amount",
        "refund_amount_change_pct", "refund_amount_robust_z",
        "severity", "anomaly_type", "detection_reason"
    }

    schema_errors = []
    for name, frame, required in [
        ("daily_kpi.csv", daily, required_daily),
        ("anomaly_report.csv", anomaly, required_anomaly),
        ("refund_date_analysis.csv", refund, required_refund)
    ]:
        missing = sorted(required - set(frame.columns))
        if missing:
            schema_errors.append(f"{name}: {', '.join(missing)}")

    if schema_errors:
        raise ValueError(
            "필수 컬럼이 누락됐어. 분석 파이프라인을 다시 실행해 줘. "
            + " / ".join(schema_errors)
        )

    return daily, anomaly, refund


try:
    daily, anomaly, refund = load_data()

except Exception as e:
    st.error(f"데이터 로드 실패: {e}")
    st.stop()

if daily.empty:
    st.error("daily_kpi.csv에 표시할 데이터가 없어. 분석 파이프라인을 확인해 줘.")
    st.stop()

if refund.empty:
    st.error("refund_date_analysis.csv에 표시할 데이터가 없어. 환불 분석 결과를 확인해 줘.")
    st.stop()


# ==========================================
# 3. 대시보드 제목
# ==========================================

st.title("📊 Sales & Order Analytics Dashboard")

st.caption(
    "매출 · 주문 · 이상 징후 · 환불 데이터 통합 모니터링"
)



# ==========================================
# 대시보드 데이터 새로고침
# ==========================================

col_refresh, col_status = st.columns([1, 4])

with col_refresh:

    if st.button("🔄 데이터 새로고침"):

        st.cache_data.clear()

        st.session_state["refresh_notice"] = True

        st.rerun()

with col_status:

    st.caption(
        "분석 파이프라인 실행 후 버튼을 누르면 "
        "최신 CSV 데이터를 다시 불러옵니다."
    )

if st.session_state.pop("refresh_notice", False):

    st.success("데이터 새로고침이 완료됐습니다.")



# ==========================================
# 4. 기간 필터
# ==========================================

min_date = min(
    daily["order_date"].min(),
    refund["refund_date"].min()
).date()

max_date = max(
    daily["order_date"].max(),
    refund["refund_date"].max()
).date()

selected_dates = st.date_input(
    "분석 기간",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if not isinstance(selected_dates, (tuple, list)) or len(selected_dates) != 2:
    st.info("시작일과 종료일을 모두 선택해 줘.")
    st.stop()

start_date, end_date = selected_dates

if start_date > end_date:
    st.error("시작일은 종료일보다 늦을 수 없어.")
    st.stop()


# ==========================================
# 5. 기간별 데이터 필터링
# ==========================================

daily_filtered = daily[
    (daily["order_date"].dt.date >= start_date) &
    (daily["order_date"].dt.date <= end_date)
].copy()

anomaly_filtered = anomaly[
    (anomaly["order_date"].dt.date >= start_date) &
    (anomaly["order_date"].dt.date <= end_date)
].copy()

refund_filtered = refund[
    (refund["refund_date"].dt.date >= start_date) &
    (refund["refund_date"].dt.date <= end_date)
].copy()


# ==========================================
# 6. KPI 요약 카드
# ==========================================

total_revenue = daily_filtered["net_revenue"].sum()
total_orders = daily_filtered["total_orders"].sum()
total_refund = refund_filtered["refund_amount"].sum()

anomaly_flag = (
    anomaly_filtered["is_anomaly"]
    .astype(str)
    .str.strip()
    .str.lower()
    .isin(["true", "1", "yes"])
)

anomaly_count = int(anomaly_flag.sum())


# ==========================================
# 6. 비즈니스 인사이트 생성
# ==========================================

st.divider()

st.subheader("주요 비즈니스 인사이트")

if daily_filtered.empty:

    st.info("선택한 기간에 분석할 KPI 데이터가 없어.")

else:

    avg_revenue = daily_filtered["net_revenue"].mean()
    avg_orders = daily_filtered["total_orders"].mean()

    max_revenue_row = daily_filtered.loc[
        daily_filtered["net_revenue"].idxmax()
    ]

    min_revenue_row = daily_filtered.loc[
        daily_filtered["net_revenue"].idxmin()
    ]

    insight_col1, insight_col2 = st.columns(2)

    with insight_col1:

        st.markdown("**매출 현황**")

        st.write(
            f"- 일평균 순매출: {avg_revenue:,.0f}원"
        )

        st.write(
            f"- 최고 매출일: "
            f"{max_revenue_row['order_date'].strftime('%Y-%m-%d')}"
        )

        st.write(
            f"- 최저 매출일: "
            f"{min_revenue_row['order_date'].strftime('%Y-%m-%d')}"
        )

    with insight_col2:

        st.markdown("**주문 현황**")

        st.write(
            f"- 일평균 주문 건수: {avg_orders:,.0f}건"
        )

        st.write(
            f"- 분석 대상 일수: {len(daily_filtered):,}일"
        )

        st.write(
            f"- 탐지된 이상 징후: {anomaly_count:,}건"
        )

    st.caption(
        "※ 선택한 기간의 데이터에서 산출한 기초 통계이며, "
        "인과관계나 매출 변동 원인을 확정하는 분석은 아닙니다."
    )



# 7. 핵심 KPI
st.subheader("핵심 KPI")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "순매출",
    f"{total_revenue:,.0f}원"
)

col2.metric(
    "총 주문",
    f"{total_orders:,}건"
)

col3.metric(
    "환불 금액",
    f"{total_refund:,.0f}원"
)

col4.metric(
    "이상 탐지",
    f"{anomaly_count}건"
)


# ==========================================
# 8. 매출 추이
# ==========================================

st.divider()

st.subheader("일별 매출 추이")

fig_revenue = go.Figure()

fig_revenue.add_trace(
    go.Scatter(
        x=daily_filtered["order_date"],
        y=daily_filtered["net_revenue"],
        mode="lines",
        name="순매출"
    )
)

if not anomaly_filtered.empty:

    fig_revenue.add_trace(
        go.Scatter(
            x=anomaly_filtered["order_date"],
            y=anomaly_filtered["net_revenue"],
            mode="markers",
            name="이상 탐지",
            marker=dict(
                size=11,
                symbol="x"
            ),
            text=anomaly_filtered["anomaly_type"],
            hovertemplate=(
                "%{x|%Y-%m-%d}<br>"
                "순매출: %{y:,.0f}원<br>"
                "%{text}<extra></extra>"
            )
        )
    )

fig_revenue.update_layout(
    xaxis_title="날짜",
    yaxis_title="순매출(원)",
    hovermode="x unified",
    xaxis=dict(
        tickformat="%Y-%m",
        dtick="M1",
        tickangle=0
    )
)

st.plotly_chart(
    fig_revenue,
    use_container_width=True
)


# ==========================================
# 9. 주문 추이
# ==========================================

st.subheader("일별 주문 추이")

fig_orders = go.Figure()

fig_orders.add_trace(
    go.Scatter(
        x=daily_filtered["order_date"],
        y=daily_filtered["total_orders"],
        mode="lines",
        name="총 주문"
    )
)

fig_orders.update_layout(
    xaxis_title="날짜",
    yaxis_title="주문 건수",
    hovermode="x unified",
    xaxis=dict(
        tickformat="%Y-%m",
        dtick="M1",
        tickangle=0
    )
)

st.plotly_chart(
    fig_orders,
    use_container_width=True
)


# ==========================================
# 10. 이상 징후 모니터링
# ==========================================

st.divider()

st.subheader("이상 징후 모니터링")

if anomaly_filtered.empty:

    st.info("선택한 기간에 이상 탐지 데이터가 없어.")

else:

    anomaly_columns = [
        "order_date",
        "severity",
        "anomaly_type",
        "net_revenue",
        "baseline_revenue",
        "revenue_change_pct",
        "total_orders",
        "baseline_orders",
        "orders_change_pct",
        "cancellation_change_pp",
        "refund_change_pp",
        "detection_reason"
    ]

    display_anomaly = anomaly_filtered[
        anomaly_columns
    ].copy()

    display_anomaly["order_date"] = (
        display_anomaly["order_date"].dt.strftime("%Y-%m-%d")
    )

    display_anomaly = display_anomaly.rename(
        columns={
            "order_date": "발생일",
            "severity": "심각도",
            "anomaly_type": "이상 유형",
            "net_revenue": "실제 매출",
            "baseline_revenue": "기준 매출",
            "revenue_change_pct": "매출 변화율(%)",
            "total_orders": "실제 주문",
            "baseline_orders": "기준 주문",
            "orders_change_pct": "주문 변화율(%)",
            "cancellation_change_pp": "취소율 변화(pp)",
            "refund_change_pp": "환불률 변화(pp)",
            "detection_reason": "탐지 사유"
        }
    )

    st.dataframe(
        display_anomaly,
        use_container_width=True,
        hide_index=True
    )


# ==========================================
# 11. 전체 이상 탐지 심각도 요약
# ==========================================

st.divider()

st.subheader("이상 탐지 심각도 요약")

anomaly_summary = anomaly_filtered["severity"].value_counts()

warning_count = int(
    (anomaly_summary.get("WARNING", 0))
)

critical_count = int(
    (anomaly_summary.get("CRITICAL", 0))
)

summary_col1, summary_col2, summary_col3 = st.columns(3)

summary_col1.metric(
    "WARNING",
    f"{warning_count}건"
)

summary_col2.metric(
    "CRITICAL",
    f"{critical_count}건"
)

summary_col3.metric(
    "이상 탐지 합계",
    f"{len(anomaly_filtered)}건"
)



# ==========================================
# 12. 환불 분석
# ==========================================

st.divider()

st.subheader("환불 모니터링")

col1, col2 = st.columns(2)

with col1:

    fig_refund = go.Figure()

    fig_refund.add_trace(
        go.Scatter(
            x=refund_filtered["refund_date"],
            y=refund_filtered["refund_amount"],
            mode="lines",
            name="환불 금액"
        )
    )

    fig_refund.update_layout(
        title="일별 환불 금액",
        xaxis_title="날짜",
        yaxis_title="환불 금액(원)",
        xaxis=dict(
            tickformat="%Y-%m",
            dtick="M1",
            tickangle=0
        )
    )

    st.plotly_chart(
        fig_refund,
        use_container_width=True
    )


with col2:

    severity_counts = (
        refund_filtered["severity"]
        .value_counts()
        .reindex(
            ["NORMAL", "WARNING", "CRITICAL"],
            fill_value=0
        )
    )

    fig_severity = go.Figure(
        data=[
            go.Bar(
                x=severity_counts.index,
                y=severity_counts.values,
                text=severity_counts.values,
                textposition="auto"
            )
        ]
    )

    fig_severity.update_layout(
        title="환불 심각도별 발생 건수",
        xaxis_title="심각도",
        yaxis_title="일수"
    )

    st.plotly_chart(
        fig_severity,
        use_container_width=True
    )


# ==========================================
# 13. 환불 상세 데이터
# ==========================================

st.subheader("환불 상세 분석")

refund_columns = [
    "refund_date",
    "refund_count",
    "baseline_refund_count",
    "refund_count_change_pct",
    "refund_count_robust_z",
    "refund_amount",
    "baseline_refund_amount",
    "refund_amount_change_pct",
    "refund_amount_robust_z",
    "severity",
    "anomaly_type",
    "detection_reason"
]

display_refund = refund_filtered[
    refund_columns
].copy()

display_refund["refund_date"] = (
    display_refund["refund_date"].dt.strftime("%Y-%m-%d")
)

# 비교 이력이 부족한 초기 날짜의 결측값은 분석 실패가 아니라
# 동일 요일 기준 데이터가 충분하지 않다는 의미다.
refund_reference_columns = [
    "baseline_refund_count",
    "refund_count_change_pct",
    "refund_count_robust_z",
    "baseline_refund_amount",
    "refund_amount_change_pct",
    "refund_amount_robust_z"
]
refund_display_formats = {
    "refund_count": lambda value: f"{value:,.0f}",
    "baseline_refund_count": lambda value: f"{value:,.1f}",
    "refund_count_change_pct": lambda value: f"{value:,.2f}%",
    "refund_count_robust_z": lambda value: f"{value:,.2f}",
    "refund_amount": lambda value: f"{value:,.0f}",
    "baseline_refund_amount": lambda value: f"{value:,.0f}",
    "refund_amount_change_pct": lambda value: f"{value:,.2f}%",
    "refund_amount_robust_z": lambda value: f"{value:,.2f}"
}
for column, formatter in refund_display_formats.items():
    display_refund[column] = display_refund[column].map(
        lambda value: formatter(float(value)) if pd.notna(value) else "비교 기준 부족"
    )

display_refund = display_refund.rename(
    columns={
        "refund_date": "환불일",
        "refund_count": "실제 환불 건수",
        "baseline_refund_count": "기준 환불 건수",
        "refund_count_change_pct": "환불 건수 변화율(%)",
        "refund_count_robust_z": "환불 건수 Robust Z-score",
        "refund_amount": "실제 환불 금액",
        "baseline_refund_amount": "기준 환불 금액",
        "refund_amount_change_pct": "환불 금액 변화율(%)",
        "refund_amount_robust_z": "환불 금액 Robust Z-score",
        "severity": "심각도",
        "anomaly_type": "이상 유형",
        "detection_reason": "탐지 사유"
    }
)

st.dataframe(
    display_refund,
    use_container_width=True,
    hide_index=True
)



# ==========================================
# 14. 분석 결과 다운로드
# ==========================================

st.subheader("분석 결과 다운로드")

download_col1, download_col2, download_col3 = st.columns(3)

# UTF-8 BOM 적용 함수
def convert_csv_to_bytes(dataframe):

    return dataframe.to_csv(
        index=False
    ).encode("utf-8-sig")


with download_col1:

    st.download_button(
        label="일별 KPI 다운로드",
        data=convert_csv_to_bytes(daily_filtered),
        file_name="daily_kpi.csv",
        mime="text/csv"
    )


with download_col2:

    st.download_button(
        label="이상 탐지 결과 다운로드",
        data=convert_csv_to_bytes(anomaly_filtered),
        file_name="anomaly_report.csv",
        mime="text/csv"
    )


with download_col3:

    st.download_button(
        label="환불 분석 결과 다운로드",
        data=convert_csv_to_bytes(refund_filtered),
        file_name="refund_date_analysis.csv",
        mime="text/csv"
    )



# ==========================================
# 15. LLM 분석 보고서
# ==========================================

st.divider()
st.subheader("LLM 분석 보고서")

llm_report_path = REPORT_DIR / "llm_daily_report.md"

if llm_report_path.exists():
    try:
        llm_report_text = llm_report_path.read_text(encoding="utf-8-sig")
        if llm_report_text.strip():
            # Markdown 취소선 표기가 본문에 남아 있으면 서식 기호만 제거한다.
            llm_report_text = re.sub(r"~~(.*?)~~", r"\\1", llm_report_text)
            # 날짜 범위의 물결표가 서식으로 오인되지 않도록 자연어로 바꾼다.
            llm_report_text = re.sub(
                r"(20\\d{2}-\\d{2}-\\d{2})~(20\\d{2}-\\d{2}-\\d{2})",
                r"\\1부터 \\2까지",
                llm_report_text
            )

            try:
                import markdown
                report_html = markdown.markdown(
                    llm_report_text,
                    extensions=["tables", "fenced_code"]
                )
            except ImportError:
                report_html = "<pre>" + html.escape(llm_report_text) + "</pre>"

            html_document = f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>매출·주문 이상 징후 분석 보고서</title>
<style>
body {{ font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif; color:#222; line-height:1.7; max-width:1000px; margin:40px auto; padding:0 28px; }}
h1 {{ font-size:28px; margin:0 0 24px; padding-bottom:14px; border-bottom:2px solid #333; }}
h2 {{ font-size:21px; margin:34px 0 12px; padding-top:8px; }}
h3 {{ font-size:17px; margin:24px 0 10px; }}
p,li {{ font-size:14px; }}
table {{ border-collapse:collapse; width:100%; margin:14px 0 22px; font-size:12px; }}
th,td {{ border:1px solid #d5d9df; padding:8px 10px; text-align:left; vertical-align:top; }}
th {{ background:#f2f4f7; }}
tr {{ page-break-inside:avoid; }}
@media print {{ body {{ margin:12mm auto; padding:0; }} h2 {{ page-break-after:avoid; }} }}
</style></head><body>{report_html}</body></html>"""

            st.download_button(
                label="경영진용 보고서 다운로드 (HTML)",
                data=html_document.encode("utf-8"),
                file_name="llm_daily_report.html",
                mime="text/html"
            )
            with st.expander("LLM 분석 보고서 미리보기", expanded=False):
                st.markdown(
                    """<style>
                    div[data-testid="stMarkdownContainer"] h2 {
                      font-size:1.25rem; line-height:1.4;
                      margin-top:1.7rem; margin-bottom:.55rem;
                      padding-bottom:.25rem; border-bottom:1px solid #e5e7eb;
                    }
                    div[data-testid="stMarkdownContainer"] h3 {
                      font-size:1.05rem; line-height:1.4;
                      margin-top:1.25rem; margin-bottom:.45rem;
                    }
                    </style>""",
                    unsafe_allow_html=True
                )
                # HTML 다운로드와 동일한 정리·변환 결과를 웹 미리보기에도 사용한다.
                # 원본 Markdown을 다시 렌더링하면 ~~취소선~~ 문법이 재적용될 수 있다.
                st.markdown(report_html, unsafe_allow_html=True)
        else:
            st.info("LLM 분석 보고서 파일은 있지만 내용이 비어 있어. reports/llm_daily_report.md 파일을 확인해 줘.")
    except UnicodeDecodeError:
        st.error("LLM 분석 보고서를 UTF-8 형식으로 읽지 못했어. 파일 인코딩을 확인해 줘.")
else:
    st.info("LLM 분석 보고서가 아직 없어. ChatGPT에서 생성한 llm_daily_report.md 파일을 reports 폴더에 저장하면 여기에서 미리보기와 다운로드를 사용할 수 있어.")


# ==========================================

st.divider()

st.caption(
    "데이터 출처: 프로젝트 내부 분석 결과 CSV"
)

st.caption(
    "매출·주문 데이터와 환불 데이터는 원본 분석 기간이 다를 수 있습니다. "
    "각 지표는 해당 데이터에 존재하는 날짜를 기준으로 집계합니다."
)
