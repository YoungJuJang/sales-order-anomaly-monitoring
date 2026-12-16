
# 매출·주문 데이터 분석 및 이상 징후 모니터링 자동화

## 1. 프로젝트 소개

매출 및 주문 데이터를 기반으로 주요 비즈니스 KPI를 분석하고, 데이터 품질 검증과 이상 징후 탐지를 자동화하는 데이터 분석 프로젝트입니다.

일별 매출, 주문 건수, 환불 현황 등의 지표를 분석하여 평소와 다른 변화를 식별하고, 분석 결과를 보고서 형태로 생성하는 것을 목표로 합니다.

## 2. 프로젝트 목표

- 매출 및 주문 데이터의 품질 검증 자동화
- SQL 기반 핵심 KPI 산출
- 매출·주문 데이터의 이상 징후 탐지
- 환불일 기준 환불 건수 및 금액 분석
- AI 분석을 위한 입력 데이터 및 프롬프트 자동 생성
- 분석 결과물의 자동 검증 및 실행 로그 관리

## 3. 기술 스택

| 구분 | 기술 |
|---|---|
| Programming | Python |
| Database | SQLite |
| Query | SQL |
| Data Processing | Pandas |
| Data Validation | Python |
| AI Integration | OpenAI API |
| Development | VS Code, Git |

## 4. 프로젝트 파이프라인

전체 분석 과정은 `main.py`를 통해 순차적으로 실행됩니다.

1. Data Quality Validation
   - 데이터 누락, 중복 및 유효성 검증
2. KPI Analysis
   - 일별 매출 및 주문 핵심 지표 산출
3. Anomaly Detection
   - 매출 및 주문 지표의 이상 징후 탐지
4. Refund Date Analysis
   - 환불일 기준 환불 건수 및 금액 분석
5. AI Daily Report
   - 분석 결과를 기반으로 규칙 기반 보고서 생성
6. AI Input Preparation
   - 분석 결과를 JSON 및 프롬프트로 변환
7. AI Report Generation
   - OpenAI API 연동 모듈 실행
8. Output Validation
   - 최종 산출물의 존재 여부와 파일 형식 검증

## 5. 주요 분석 내용

### KPI Analysis
- 일별 매출액
- 주문 건수
- 핵심 지표 집계
- 기간별 지표 변화 확인

### Anomaly Detection
- 매출 및 주문 지표의 이상 징후 탐지
- 정상 및 이상 상태 분류
- 모니터링 결과 CSV 생성

### Refund Analysis
- 환불일 기준 환불 건수 및 금액 집계
- 환불 사유별 현황 분석
- 최근 4주 동일 요일 평균과 비교
- 변화율 및 이상 수준 분류

### Data Quality Validation
- 사전에 정의한 데이터 품질 규칙 검증
- PASS / FAIL 결과 기록
- 검증 실패 시 후속 파이프라인 중단

## 6. 프로젝트 구조

```text
project/
│
├── main.py
├── requirements.txt
├── .env
├── .gitignore
│
├── data/
│
├── database/
│
├── reports/
│   ├── daily_kpi.csv
│   ├── summary_kpi.csv
│   ├── daily_anomaly_monitoring.csv
│   ├── anomaly_report.csv
│   ├── refund_date_analysis.csv
│   ├── data_quality_report.csv
│   ├── ai_daily_report.md
│   ├── ai_input.json
│   ├── ai_analysis_prompt.md
│   └── pipeline_log.txt
│
└── src/
    ├── validate_data.py
    ├── analyze_kpi.py
    ├── anomaly_detection.py
    ├── analyze_refund_date.py
    ├── ai_report.py
    ├── prepare_ai_input.py
    ├── ai_service.py
    └── validate_outputs.py
```

## 7. 실행 방법

### 1) 패키지 설치

```bash
pip install -r requirements.txt
```

### 2) 환경 변수 설정

프로젝트 루트의 `.env` 파일에 OpenAI API 관련 설정을 구성합니다.

API 키 등 민감 정보는 외부에 공개하지 않습니다.

### 3) 전체 파이프라인 실행

```bash
python main.py
```

### 4) 결과 확인

실행 결과는 `reports/` 폴더에서 확인할 수 있습니다.

## 8. AI 연동 현황

AI 분석을 위한 입력 데이터와 프롬프트 생성 기능을 구현했습니다.

OpenAI API 호출 모듈도 구현했으며, 현재는 API 호출을 비활성화한 상태에서 연동 및 실행 흐름을 검증하고 있습니다.

실제 API 호출과 AI 생성 보고서는 별도의 API 실행 승인 이후 확인할 수 있습니다.

## 9. 검증 결과

현재 프로젝트의 전체 파이프라인 실행 및 산출물 검증을 완료했습니다.

- 전체 파이프라인 8단계 정상 실행
- 산출물 검증 10개 항목 PASS
- 검증 실패 0건
- 전체 실행 시간 약 7.38초

※ 위 결과는 현재 개발 환경에서 수행한 테스트 결과입니다.
