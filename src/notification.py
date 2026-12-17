
from pathlib import Path
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import hashlib
import json
import os

import pandas as pd
from dotenv import load_dotenv


# ==========================================
# 1. 기본 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[1]
REPORT_DIR = BASE_DIR / "reports"

load_dotenv(BASE_DIR / ".env")

WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "").strip()

SALES_PATH = REPORT_DIR / "anomaly_report.csv"
REFUND_PATH = REPORT_DIR / "refund_date_analysis.csv"

HISTORY_PATH = REPORT_DIR / "slack_notification_history.json"

TARGET_SEVERITIES = ["WARNING", "CRITICAL"]


# ==========================================
# 2. 중복 알림 이력
# ==========================================

def load_history():

    if not HISTORY_PATH.exists():
        return []

    try:
        history = json.loads(
            HISTORY_PATH.read_text(encoding="utf-8")
        )

    except (json.JSONDecodeError, OSError) as error:
        raise RuntimeError(
            f"알림 이력을 읽을 수 없어 중복 전송을 방지하기 위해 실행을 중단합니다: {error}"
        ) from error

    if not isinstance(history, list) or not all(
        isinstance(key, str) for key in history
    ):
        raise RuntimeError(
            "알림 이력 파일 형식이 올바르지 않습니다. 파일을 확인한 뒤 다시 실행해주십시오."
        )

    return history


def make_event_key(source, row):

    fields = {
        "source": source,
        "date": str(row.get("order_date", row.get("refund_date", ""))),
        "severity": str(row.get("severity", "")),
        "anomaly_type": str(row.get("anomaly_type", "")),
        "detection_reason": str(row.get("detection_reason", ""))
    }

    raw = json.dumps(
        fields,
        ensure_ascii=False,
        sort_keys=True
    )

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()


# ==========================================
# 3. 이상 탐지 데이터 읽기
# ==========================================

def load_anomalies(path, source, date_column):

    if not path.exists():
        print(f"WARNING: 파일이 없어 - {path.name}")
        return []

    df = pd.read_csv(
        path,
        encoding="utf-8-sig"
    )

    required = {
        date_column,
        "severity",
        "anomaly_type",
        "detection_reason"
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"{path.name} 필수 컬럼 누락: {sorted(missing)}"
        )

    df["severity"] = (
        df["severity"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    df = df[
        df["severity"].isin(TARGET_SEVERITIES)
    ].copy()

    if "is_anomaly" in df.columns:
        df = df[
            df["is_anomaly"].astype(str).str.lower()
            .isin(["true", "1"])
        ]

    events = []

    for _, row in df.iterrows():

        item = row.to_dict()

        events.append({
            "source": source,
            "date": str(item[date_column]),
            "severity": item["severity"],
            "anomaly_type": str(item["anomaly_type"]),
            "detection_reason": str(item["detection_reason"]),
            "key": make_event_key(source, item),
            "data": item
        })

    return events


# ==========================================
# 4. Slack 메시지 생성
# ==========================================

MAX_CRITICAL_DETAILS = 5
MAX_WARNING_DETAILS = 3
MAX_REASON_LENGTH = 160


def safe_value(value, default="-"):
    """CSV 값이 비어 있거나 NaN이면 기본값을 반환합니다."""
    if value is None or pd.isna(value):
        return default
    return str(value).strip()


def summarize_events(events):
    """신규 알림을 출처와 심각도별로 집계합니다."""
    summary = {}

    for source in ["매출·주문", "환불"]:
        source_events = [event for event in events if event["source"] == source]
        summary[source] = {
            "total": len(source_events),
            "CRITICAL": sum(event["severity"] == "CRITICAL" for event in source_events),
            "WARNING": sum(event["severity"] == "WARNING" for event in source_events)
        }

    return summary


def format_event_summary(event):
    """주요 이상 징후를 한눈에 읽을 수 있도록 간결하게 정리합니다."""
    reason = safe_value(event.get("detection_reason"))
    if len(reason) > MAX_REASON_LENGTH:
        reason = reason[:MAX_REASON_LENGTH].rstrip() + "..."

    date = safe_value(event.get("date"))
    if len(date) >= 10:
        date = date[:10]

    return (
        f"• *{date}* | {event['source']} | "
        f"{safe_value(event.get('anomaly_type'))}\n"
        f"  탐지 사유: {reason}"
    )


def build_slack_message(new_events):
    """집계 정보와 주요 이상 징후만 Slack에 전송합니다."""
    critical_events = [event for event in new_events if event["severity"] == "CRITICAL"]
    warning_events = [event for event in new_events if event["severity"] == "WARNING"]
    summary = summarize_events(new_events)

    lines = [
        "*Sales & Order Monitoring Alert*",
        f"실행 시각: {datetime.now():%Y-%m-%d %H:%M:%S}",
        "",
        f"*신규 이상 탐지: {len(new_events)}건*",
        f"🔴 CRITICAL: {len(critical_events)}건",
        f"🟡 WARNING: {len(warning_events)}건",
        "",
        "*유형별 탐지 현황*"
    ]

    for source in ["매출·주문", "환불"]:
        counts = summary[source]
        lines.append(
            f"• {source}: {counts['total']}건 "
            f"(CRITICAL {counts['CRITICAL']} / WARNING {counts['WARNING']})"
        )

    # CRITICAL이 있으면 우선 표시하고, 없을 때 WARNING 주요 항목을 표시해.
    if critical_events:
        selected_events = critical_events[:MAX_CRITICAL_DETAILS]
        omitted_count = len(critical_events) - len(selected_events)
        detail_title = "*주요 CRITICAL 이상 징후*"
    else:
        selected_events = warning_events[:MAX_WARNING_DETAILS]
        omitted_count = len(warning_events) - len(selected_events)
        detail_title = "*주요 WARNING 이상 징후*"

    if selected_events:
        lines.extend(["", detail_title])
        lines.extend(format_event_summary(event) for event in selected_events)

        if omitted_count > 0:
            lines.append(f"외 {omitted_count}건은 상세 CSV에서 확인해주십시오.")

    lines.extend([
        "",
        "*상세 분석 결과*",
        "• `reports/anomaly_report.csv`",
        "• `reports/refund_date_analysis.csv`",
        "_전체 탐지 내역과 지표는 위 CSV 파일에서 확인할 수 있습니다._"
    ])

    return "\n".join(lines)


# ==========================================
# 5. Slack 전송
# ==========================================

def send_slack_message(message):

    payload = json.dumps({
        "text": message
    }).encode("utf-8")

    request = Request(
        WEBHOOK_URL,
        data=payload,
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urlopen(request, timeout=15) as response:

        result = response.read().decode("utf-8")

        return response.status == 200 and result == "ok"


# ==========================================
# 6. 실행
# ==========================================

def main():

    print("\n========== SLACK NOTIFICATION ==========")

    if not WEBHOOK_URL.startswith(
        "https://hooks.slack.com/services/"
    ):
        print("WARNING: Slack Webhook 설정을 확인해 주십시오.")
        return

    sales_events = load_anomalies(
        SALES_PATH,
        "매출·주문",
        "order_date"
    )

    refund_events = load_anomalies(
        REFUND_PATH,
        "환불",
        "refund_date"
    )

    all_events = sales_events + refund_events

    history = load_history()
    sent_keys = set(history)

    new_events = [
        event for event in all_events
        if event["key"] not in sent_keys
    ]

    print(f"전체 탐지 건수: {len(all_events)}")
    print(f"신규 알림 대상: {len(new_events)}")

    if not new_events:
        print("전송할 신규 이상 탐지 결과가 없습니다.")
        return

    message = build_slack_message(new_events)

    try:

        success = send_slack_message(message)

        if not success:
            print("WARNING: Slack 전송 응답이 정상이 아닙니다.")
            return

        updated_history = list(sent_keys)

        updated_history.extend(
            event["key"] for event in new_events
        )

        HISTORY_PATH.write_text(
            json.dumps(
                updated_history,
                ensure_ascii=False,
                indent=2
            ),
            encoding="utf-8"
        )

        print(
            f"SUCCESS: Slack 알림 {len(new_events)}건 전송 완료"
        )

    except (HTTPError, URLError, TimeoutError, OSError) as error:

        print(
            f"WARNING: Slack 전송 실패 - {error}"
        )

        print(
            "분석 결과는 유지되며, 알림 이력은 갱신하지 않았습니다."
        )


if __name__ == "__main__":
    main()
