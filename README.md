# Sales \& Order Anomaly Monitoring

매출·주문 데이터를 기반으로 핵심 KPI를 집계하고, 과거 동일 요일의 통계적 기준과 비교해 이상 징후를 탐지하는 데이터 모니터링 프로젝트이다. 데이터 품질 검증, SQL 기반 KPI 산출, 매출·주문 및 환불 이상 탐지, 규칙 기반 보고서 생성, AI 분석 입력 준비, Streamlit 대시보드까지의 흐름을 Python과 SQLite로 구성하였다.

[대시보드 결과물 PDF](./Sales%20&%20Order%20Analytics.pdf)

## 1\. 프로젝트 개요

|항목|내용|
|-|-|
|프로젝트명|Sales \& Order Anomaly Monitoring|
|분석 대상|매출, 주문, 취소, 환불|
|주요 분석 단위|주문일 기준 일별 KPI, 환불일 기준 환불 지표|
|데이터베이스|SQLite|
|분석 및 처리|Python, SQL, Pandas, NumPy|
|통계 기법|Median, MAD, Robust Z-score|
|시각화|Streamlit, Plotly|
|실행 환경|Windows 11, VS Code, Python 3.10 이상|

### 해결하고자 한 문제

매출이나 주문 지표의 단순 증감만으로는 평소와 다른 변화를 구분하기 어렵다. 본 프로젝트는 일별 지표를 집계하고 과거 동일 요일의 패턴과 비교해 통계적으로 유의미한 변화를 탐지하며, 운영 담당자가 추가로 확인해야 할 항목을 제시하는 데 목적이 있다.

### 데이터 구성 및 활용

본 프로젝트는 실제 고객 및 거래 데이터가 아닌, Python의 Faker와 NumPy를 활용해 생성한 합성 데이터(Synthetic Data)만을 분석 대상으로 사용하였다. 따라서 프로젝트에 포함된 고객 정보와 주문 내역은 실제 개인 또는 거래를 나타내지 않는다.

* 고객 데이터: Faker를 활용해 생성한 가상 고객 정보
* 주문 데이터: 약 10만 건의 가상 주문 데이터
* 상품 데이터: 300개 상품 데이터
* 데이터 재현성: 고정 난수 시드(SEED=42) 적용
* 이상 징후 검증: 특정 날짜에 매출·취소·환불 이상 패턴을 의도적으로 주입

이를 통해 실제 개인정보나 거래 데이터 없이 데이터 품질 검증, KPI 분석, 이상 탐지 및 대시보드 기능을 구현하고 검증하였다.

## 2\. 주요 기능

### 2.1 데이터 품질 검증

* 테이블별 데이터 건수 확인
* NULL 값 및 기본키 중복 검증
* 환불 금액, 환불 사유, 날짜 유효성 검증
* 외래키 참조 무결성 검증
* 검증 결과를 PASS / FAIL로 기록
* 검증 실패 시 후속 분석 중단

### 2.2 SQL 기반 KPI 분석

* 주문일 기준 일별 주문 건수 및 상태별 주문 건수 집계
* 결제 금액, 환불 금액, 순매출 산출
* 취소율, 환불률, 객단가 산출
* 일별 KPI 및 전체 기간 요약 결과 CSV 저장

순매출은 주문일 기준으로 귀속한 결제 금액에서 해당 주문의 환불 금액을 차감한 값이다. 따라서 환불일 기준 환불 모니터링과는 집계 날짜가 다를 수 있다.

### 2.3 매출·주문 이상 징후 탐지

최근 8주간 과거 동일 요일 데이터를 기준으로 활용한다.

* 동일 요일 기준값: 중앙값(Median)
* 변동성 측정: MAD(Median Absolute Deviation)
* 이상 점수: Robust Z-score
* MAD가 0인 경우 표준편차를 보조 기준으로 사용
* 절대 변화율 및 통계적 기준을 함께 적용
* 이상 유형과 심각도를 NORMAL / WARNING / CRITICAL로 분류
* 실제값, 기준값, 변화율, 탐지 사유를 결과 파일에 기록

### 2.4 환불일 기준 분석

* 환불일 기준 환불 건수와 환불 금액 집계
* 최근 8주 동일 요일 중앙값 및 MAD 기반 기준값 산출
* 환불 건수와 환불 금액을 각각 비교
* 변화율, Robust Z-score, 최소 환불 건수 조건을 활용해 이상 여부 판단
* 환불 건수 급증과 환불 금액 급증을 구분해 기록

### 2.5 보고서 생성 및 LLM 분석 입력 준비

* 통계적 이상 탐지 결과를 Python 코드로 규칙 기반 Markdown 보고서로 생성
* 최근 30개 KPI 일자와 이상 탐지 데이터를 JSON으로 구성
* 분석 기준과 주의사항을 포함한 ChatGPT용 프롬프트 생성
* 생성된 프롬프트를 ChatGPT에 수동으로 제공해 LLM 분석 보고서 작성

보고서는 생성 방식에 따라 구분된다.

* `ai\_daily\_report.md`: Python 분석 결과를 바탕으로 코드가 자동 생성하는 규칙 기반 보고서
* `llm\_daily\_report.md`: `ai\_analysis\_prompt.md`에 포함된 분석 지시문과 데이터를 ChatGPT에 수동으로 제공해 작성한 LLM 분석 보고서

현재 `llm\_daily\_report.md`의 생성 과정에는 OpenAI API 자동 호출을 사용하지 않았다. 따라서 `python main.py` 실행만으로 LLM 보고서가 새로 생성되는 것은 아니다.

OpenAI API 호출은 기본 비활성화 상태이다. 기본 실행에는 API 키, API 결제, OpenAI SDK가 필요하지 않다. 실제 API 호출은 사용자가 별도로 설정을 변경하고 필요한 패키지 및 자격 증명을 준비한 경우에만 가능하다.

### 2.7 Slack 이상 징후 알림

* 분석 파이프라인 완료 후 신규 WARNING / CRITICAL 탐지 결과를 Slack 채널로 전송
* 매출·주문 및 환불 결과를 하나의 요약 메시지로 통합
* 전체 신규 탐지 건수, 심각도별 건수, 유형별 건수 집계
* CRITICAL 주요 이상 징후 최대 5건 우선 표시
* CRITICAL이 없으면 WARNING 주요 항목 최대 3건 표시
* SHA256 이벤트 키와 전송 이력으로 동일 이벤트 중복 알림 방지
* 전체 상세 내역은 `reports/anomaly\_report.csv`, `reports/refund\_date\_analysis.csv`에서 확인

Slack에는 요약 메시지만 전송하며 CSV 파일을 Slack에 첨부하지 않는다. 상세 CSV는 분석 파이프라인 실행 환경의 `reports/` 폴더에 생성된다. Webhook URL은 `.env`에서 관리하고 Git 저장소에 포함하지 않는다. OpenAI API 호출이나 별도 LLM 비용은 발생하지 않는다.

### 2.6 Streamlit 대시보드

* 순매출, 총 주문, 환불 금액, 이상 탐지 건수 KPI
* 일별 매출 및 주문 추이
* 이상 징후 상세 내역 및 심각도 요약
* 환불 금액 추이 및 환불 심각도별 건수
* 분석 기간 필터
* CSV 다운로드
* 분석 파이프라인 실행 후 데이터 새로고침

## 3\. 분석 방법론 및 해석 시 유의사항

### 동일 요일 비교

요일별 매출과 주문 패턴의 차이를 고려하기 위해 직전 날짜가 아닌 최근 8주간의 과거 동일 요일 데이터를 비교 기준으로 사용하였다. 기준값 계산에는 중앙값을 사용해 극단값의 영향을 줄였다.

### Robust Z-score

Robust Z-score는 중앙값과 MAD를 활용해 관측값이 과거 분포에서 얼마나 벗어났는지 측정하는 지표이다.

`Robust Z = 0.6745 × (관측값 - 중앙값) / MAD`

MAD가 0인 경우에는 표준편차를 보조 기준으로 사용한다. 실제 탐지 여부는 통계적 기준 외에도 지표별 절대 변화율과 최소 발생 건수 조건을 함께 고려한다.

### 결과 해석의 한계

* 이상 탐지는 통계적 변화를 식별하는 과정이며 실제 원인을 확정하지 않는다.
* 프로모션, 채널 구성, 상품 구성, 재고, 결제 및 배송 이슈는 별도 데이터 확인이 필요하다.
* 정답 라벨이 구축된 데이터가 아니므로 탐지 정확도, 재현율, 오탐률을 검증한 결과로 해석해서는 안 된다.
* 매출·주문은 주문일 기준이며 환불 분석은 환불일 기준이므로 분석 기간과 집계 기준이 다를 수 있다.
* 합성 데이터에 의도적으로 포함한 이상 패턴은 실제 운영 데이터의 분포를 대표하지 않는다.

## 4\. 분석 파이프라인

`main.py`를 실행하면 다음 9개 단계가 순차적으로 실행된다.

1. **Data Quality Validation** — 데이터 품질 검증
2. **SQL KPI Analysis** — 일별 및 전체 기간 KPI 산출
3. **Sales Anomaly Detection** — 매출·주문 이상 징후 탐지
4. **Refund Date Analysis** — 환불일 기준 분석
5. **Offline Report Generation** — 규칙 기반 보고서 생성
6. **AI Input Preparation** — AI 분석용 JSON 및 프롬프트 생성
7. **Optional AI API Service** — 기본 비활성화된 API 설정 확인 단계
8. **Output Validation** — 최종 산출물 검증
9. **Slack Notification** — 신규 이상 탐지 요약 및 중복 방지 알림 전송

각 단계는 별도 Python 모듈로 구성하였다. 하위 모듈에서 오류가 발생하면 파이프라인을 중단하고 `reports/pipeline\_log.txt`에 실행 로그를 기록한다.

## 5\. 기술 스택

|구분|기술|
|-|-|
|Programming|Python|
|Database|SQLite|
|Query|SQL|
|Data Processing|Pandas, NumPy|
|Statistical Analysis|Median, MAD, Robust Z-score|
|Visualization|Streamlit, Plotly|
|Data Generation|Faker|
|Environment|VS Code, Git|

## 6\. 프로젝트 구조

```text
AI\_Sales\_Monitoring/
├── main.py
├── dashboard.py
├── requirements.txt
├── README.md
├── .env.example
├── Sales \& Order Analytics.pdf
├── src/
│   ├── generate\_data.py
│   ├── load\_database.py
│   ├── validate\_data.py
│   ├── analyze\_kpi.py
│   ├── anomaly\_detection.py
│   ├── analyze\_refund\_date.py
│   ├── ai\_report.py
│   ├── prepare\_ai\_input.py
│   ├── ai\_service.py
│   ├── validate\_outputs.py
│   └── notification.py
├── data/
│   └── raw/
├── database/
│   └── sales.db
└── reports/
    ├── ai\_daily\_report.md
    ├── ai\_analysis\_prompt.md
    ├── ai\_input.json
    ├── anomaly\_report.csv
    ├── daily\_anomaly\_monitoring.csv
    ├── daily\_kpi.csv
    ├── data\_quality\_report.csv
    ├── data\_quality\_summary.txt
    ├── pipeline\_log.txt
    ├── refund\_date\_analysis.csv
    ├── summary\_kpi.csv
    └── slack\_notification\_history.json  # 로컬 전용, Git 제외
```

ZIP 실행 패키지에는 합성 원본 데이터와 SQLite 데이터베이스를 포함하였다. `.gitignore`는 해당 데이터와 로컬 DB가 Git에 실수로 추가되지 않도록 기본 제외 대상으로 설정하였다. 공개 저장소에 데이터 파일을 포함하려면 `.gitignore` 정책을 별도로 검토해야 한다.

## 7\. 실행 방법

### 1\) 압축 해제 및 프로젝트 폴더 이동

ZIP 파일을 원하는 경로에 압축 해제한 뒤 해당 폴더를 VS Code에서 연다.

### 2\) 가상환경 생성 및 활성화

Windows PowerShell 기준이다.

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
```

### 3\) 패키지 설치

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4\) 전체 분석 파이프라인 실행

압축 파일에 합성 원본 데이터와 DB가 포함되어 있으므로 기본 실행에서는 데이터 생성이나 DB 적재를 다시 수행할 필요가 없다.

```powershell
python main.py
```

정상 실행 시 `reports/`에 KPI, 이상 탐지, 환불 분석, 규칙 기반 보고서 및 AI 입력 파일이 생성된다. `.env`에 Slack Webhook URL이 설정되어 있으면 신규 이상 탐지 요약도 Slack으로 전송된다.

### 5\) 산출물 검증

```powershell
python src/validate\_outputs.py
```

### 6\) 대시보드 실행

```powershell
streamlit run dashboard.py
```

대시보드는 `reports/`의 분석 결과 CSV를 읽어 표시한다. 파이프라인 실행 후 대시보드를 실행하는 순서를 권장한다.

### 선택: 합성 데이터 재생성 및 DB 재구축

새로운 합성 데이터를 생성하려는 경우에만 아래 명령을 실행한다.

```powershell
python src/generate\_data.py
python src/load\_database.py
python main.py
```

주의: `load\_database.py`는 기존 `database/sales.db`의 테이블을 삭제한 뒤 CSV를 다시 적재한다. 기존 DB를 보존해야 한다면 먼저 백업해야 한다.

## 8\. Slack 알림 설정 및 실행

### 1\) 환경변수 설정

프로젝트 루트의 `.env` 파일에 Slack Incoming Webhook URL을 설정한다.

```env
SLACK\_WEBHOOK\_URL=
```

실제 Webhook URL은 비밀정보이므로 GitHub, README, 화면 캡처 또는 공개 이슈에 포함하지 않는다. `.env`는 Git 추적 대상에서 제외하고 실제 URL이 없는 `.env.example`만 저장소에 포함한다.

### 2\) 알림 실행

`main.py`에 Slack Notification 단계가 연결되어 있으면 전체 파이프라인 실행 시 신규 이상 탐지 요약이 Slack으로 전송된다.

```powershell
python main.py
```

알림 모듈만 별도로 실행하려면 다음 명령을 사용한다.

```powershell
python src/notification.py
```

### 3\) 중복 알림 방지

전송 성공한 이벤트의 SHA256 키를 `reports/slack\_notification\_history.json`에 기록한다. 다음 실행에서 동일한 이벤트 키가 이미 존재하면 다시 전송하지 않는다. 이력 파일은 로컬 실행 상태를 보관하는 파일이므로 Git에 커밋하지 않는다.

알림 이력 파일을 읽을 수 없거나 형식이 올바르지 않으면 중복 전송을 방지하기 위해 알림 실행을 중단한다. 이 경우 이력 파일을 확인한 뒤 복구해야 한다.

### 4\) Slack 메시지 구성

Slack에는 전체 탐지 결과를 길게 나열하지 않고 전체 건수, CRITICAL / WARNING 건수, 매출·주문 / 환불별 건수, 주요 이상 징후를 요약해 전송한다. CRITICAL이 있으면 최대 5건을 우선 표시하고, CRITICAL이 없을 때는 WARNING 주요 항목을 최대 3건 표시한다.

전체 상세 내역은 실행 환경의 `reports/anomaly\_report.csv`, `reports/refund\_date\_analysis.csv`에서 확인한다. 현재 구현은 CSV를 Slack에 파일로 업로드하지 않는다.

## 9\. LLM 분석 보고서 수동 생성 방법

현재 LLM 분석 보고서는 OpenAI API를 통한 자동 생성이 아니라, ChatGPT에 분석 입력 자료를 직접 제공하는 방식으로 작성한다.

1. `python main.py`를 실행해 최신 분석 결과와 AI 입력 자료를 생성한다.
2. `reports/ai\_analysis\_prompt.md`를 확인한다.
3. 해당 Markdown 파일을 ChatGPT 대화에 업로드한다.
4. 프롬프트에 포함된 분석 지시문과 JSON 데이터를 기준으로 보고서를 작성한다.
5. 생성된 결과를 `reports/llm\_daily\_report.md`로 저장한다.

`ai\_analysis\_prompt.md`에는 분석 지시문과 `ai\_input.json`의 데이터가 함께 포함된다. 따라서 일반적인 수동 분석 과정에서는 두 파일을 별도로 업로드할 필요가 없다. 이 과정은 사용자가 직접 수행하며, `python main.py`만으로 LLM 보고서가 자동 갱신되지는 않는다.

## 10\. 검증 범위

프로젝트 수정 및 배포 패키징 과정에서는 Python 파일의 문법 검사, 파이프라인 실행, 산출물 검증, JSON 및 CSV 구조 확인을 수행한다. 실행 결과와 검증 수치는 실제 테스트 환경에서 확인한 값만 기록해야 한다.

새로운 PC에서 실행할 경우 운영체제, Python 버전, 패키지 버전 및 로컬 데이터 상태에 따라 결과가 달라질 수 있다.

## 11\. 향후 개선 과제

* 실제 운영 데이터에 적용하기 위한 데이터 모델 및 품질 규칙 확장
* 이상 탐지 결과에 대한 이벤트 라벨 확보 및 성능 평가
* 채널·상품·고객군 단위의 세부 원인 분석
* 대시보드 배포 및 사용자 권한 관리
* LLM 보고서 생성 결과의 검토·승인 프로세스 구축
