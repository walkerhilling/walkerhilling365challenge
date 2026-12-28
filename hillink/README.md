# HILLINK 소스 범위

- HILLINK 시뮬레이터의 추적 가능한 제품 코드와 테스트 포함
- 공개 범위에 포함되는 데이터 비의존 제품 코드 포함
- 기업 제공 런타임 데이터 번들 미포함
- 고객별 프로필, 후기 원문, 실제 실행 산출물 미포함
- 재배포 권리 미확인 이미지와 운영 데이터 미포함
- 내부 파일럿·프로필 추출 절차 및 행사별 일정·조건·가격 자료 미포함
- 공개 실행의 행사 선택지 제한: 행사 없음
- 입력 데이터 누락에 따른 전체 서비스 실행 제한
- 외부 LLM 호출 키와 비용 원장 미포함

## 개발 환경

Python 3.11 및 `requirements-dev.txt` 기준의 개발 환경. 데이터 의존 테스트 제외 상태에서의 코드 검토와 단위 테스트 실행.

```bash
python -m venv .venv
python -m pip install -r requirements-dev.txt
PYTHONPATH=tools/offline_test_guard .venv\Scripts\python -m pytest -q timeline\viewer\tests\test_public_stay_contract.py
```

운영 데이터 또는 실사용자 자료가 필요한 기능의 실행은 별도 승인된 비공개 환경에서만 수행.
