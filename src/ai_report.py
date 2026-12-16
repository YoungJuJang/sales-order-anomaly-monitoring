from pathlib import Path
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"
INPUT_PATH = REPORT_DIR / "anomaly_report.csv"
OUTPUT_PATH = REPORT_DIR / "ai_daily_report.md"


def fmt_number(value, digits=0):
    if pd.isna(value):
        return "확인 불가"
    return f"{value:,.{digits}f}"


def generate_report(frame: pd.DataFrame) -> str:
    lines = [
        "# SHOPMATE 일일 운영 이상 징후 보고서",
        "",
        f"- 탐지 데이터 건수: {len(frame):,}건",
    ]

    if frame.empty:
        lines += [
            "",
            "## 1. 이상 징후 요약",
            "",
            "현재 분석 결과에서 탐지된 매출·주문 이상 징후가 없다.",
            "",
            "## 2. 종합 의견",
            "",
            "이상 징후가 탐지되지 않았다는 사실이 모든 운영 위험의 부재를 의미하지는 않는다. "
            "데이터 품질과 모니터링 기준을 함께 확인해야 한다.",
        ]
        return "\n".join(lines) + "\n"

    dates = pd.to_datetime(frame["order_date"], errors="coerce").dropna()
    if not dates.empty:
        lines.append(f"- 마지막 탐지일: {dates.max():%Y-%m-%d}")

    lines += ["", "## 1. 이상 징후 요약", ""]

    if "severity" in frame.columns:
        counts = frame["severity"].value_counts()
        lines.append(
            "- 심각도: "
            + ", ".join(
                f"{level} {int(counts.get(level, 0))}건"
                for level in ["CRITICAL", "WARNING"]
            )
        )
        lines.append("")

    ordered = frame.copy()
    if "severity" in ordered.columns:
        ordered["_severity_rank"] = ordered["severity"].map(
            {"CRITICAL": 0, "WARNING": 1, "NORMAL": 2}
        ).fillna(3)
        ordered = ordered.sort_values(
            ["_severity_rank", "order_date"],
            ascending=[True, True]
        )

    for _, row in ordered.iterrows():
        date = pd.to_datetime(row["order_date"]).strftime("%Y-%m-%d")
        lines += [
            f"### {date}",
            "",
            f"- 심각도: {row.get('severity', '미분류')}",
            f"- 탐지 유형: {row.get('anomaly_type', '확인 불가')}",
            f"- 순매출: {fmt_number(row.get('net_revenue'))}원",
            f"- 매출 변화율: {fmt_number(row.get('revenue_change_pct'), 2)}%",
            f"- 주문 변화율: {fmt_number(row.get('orders_change_pct'), 2)}%",
            f"- 취소율 변화: {fmt_number(row.get('cancellation_change_pp'), 2)}%p",
            f"- 환불률 변화: {fmt_number(row.get('refund_change_pp'), 2)}%p",
            f"- 탐지 사유: {row.get('detection_reason', '제공되지 않음')}",
            "",
            "**권장 확인 사항**",
        ]

        anomaly_type = str(row.get("anomaly_type", ""))
        if "매출 급락" in anomaly_type:
            lines += [
                "- 유입 채널별 매출 및 주문량 변화 확인",
                "- 상품 카테고리별 매출 감소 여부 확인",
            ]
        if "주문 급감" in anomaly_type:
            lines.append("- 방문자 수 및 구매 전환율 변화 확인")
        if "취소율 급증" in anomaly_type:
            lines.append("- 주문 취소 사유 및 상품별 취소 현황 확인")
        if "환불률 급증" in anomaly_type:
            lines.append("- 상품별 환불 금액 및 환불 사유 확인")
        lines.append("")

    lines += [
        "---",
        "",
        "## 2. 종합 의견",
        "",
        "본 문서는 Python 기반 통계적 이상 탐지 결과를 정리한 규칙 기반 보고서이다. "
        "이상 징후는 추가 확인이 필요한 신호이며 실제 원인을 확정하지 않는다.",
        "",
        "매출·주문 지표의 변동 원인은 채널, 상품, 프로모션, 재고, 결제 및 배송 데이터를 "
        "추가로 확인한 뒤 판단해야 한다.",
    ]
    return "\n".join(lines) + "\n"


def main():
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Anomaly report not found: {INPUT_PATH}")

    frame = pd.read_csv(INPUT_PATH, encoding="utf-8-sig")
    report = generate_report(frame)
    OUTPUT_PATH.write_text(report, encoding="utf-8")
    print(f"Offline report saved: {OUTPUT_PATH}")
    print(f"Detected records: {len(frame):,}")


if __name__ == "__main__":
    main()
