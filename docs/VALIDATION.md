# 검증 안내와 근거 범위

이 문서는 현재 검사를 재현하는 방법과 공개된 근거의 범위를 안내합니다. 실제 수행 결과는 [프로젝트 상태](../project.md)에, 2026년 10월의 상세 검수는 [보존 기록](history/VALIDATION_2026-10.md)에 분리했습니다.

## 검사 종류

| 검사 | 확인할 수 있는 것 | 확인할 수 없는 것 |
|---|---|---|
| Python·Node 회귀검사 | 합성 입력의 규칙·API·화면 스크립트·실패/보존 동작 | 실제 사이트의 일반 탐지 정확도 |
| 실제 Edge 검사 | 관찰한 DOM·스타일·프레임·UI와 다운로드 흐름 | 모든 사이트·브라우저·사용 조건 |
| 패키지 검사 | 해당 exe의 기동·화면·요청/목적지 보호·결과 보존·이력 분리 | 분석 성공 흐름 전체·다른 PC의 독립 실행 |
| 저장본 수동 검수 | 저장한 범위에서 사람이 결정한 정답과 결과 비교 | 수집하지 않은 영역·미검수 내용 |
| 다른 PC 점검 | 기록한 배포본·환경·사용 흐름 | 새 빌드나 미실시 기능 |

## 개발 환경과 기본 검사

Windows 11 x64 / CPython 3.14.6 기준입니다. 실제 Edge 검사는 설치된 Edge, 프런트엔드 스크립트 검사는 Node.js가 필요합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider
node scripts/test_frontend.cjs
.\.venv\Scripts\python.exe scripts/check_repository.py
```

기동 확인은 `scripts/smoke_test.py`, 브라우저 흐름은 아래 스크립트로 분리되어 있습니다. 실제 실행한 항목만 결과에 포함합니다.

```powershell
.\.venv\Scripts\python.exe -B scripts/smoke_test.py
.\.venv\Scripts\python.exe -B scripts/test_browser.py
.\.venv\Scripts\python.exe -B scripts/test_jobs_browser.py
.\.venv\Scripts\python.exe -B scripts/test_history_browser.py
.\.venv\Scripts\python.exe -B scripts/test_warnings_browser.py
```

검사는 로컬 합성 자료·임시 파일과 DB를 사용합니다. 제품의 공개 URL 정책과 테스트용 로컬 fixture 환경은 구분합니다. 패키지 검사는 [빌드 설명서](BUILD_MANUAL.md), 실제 사이트의 수집·정답 작성·평가는 [오프라인 평가 안내](EVALUATION.md)를 따릅니다.

## GitHub 자동 검사

[Validate 워크플로](../.github/workflows/ci.yml)는 Windows에서 Python 회귀검사·Node 화면 스크립트·저장소 정합성·서버 기동을 검사합니다. 별도 작업은 개발·빌드 의존성을 `pip-audit`로 점검합니다. Action 버전은 커밋으로 고정하고 저장소 읽기 권한만 부여합니다.

실제 Edge와 새 실행파일 검사는 CI에 포함하지 않습니다. 해당 실행 환경에서 위 스크립트를 별도로 수행하고 결과를 기록합니다. CI의 Node.js는 24이며, 2026-12-22 로컬 화면 스크립트 검사는 Node.js 20.12.2에서 수행했습니다. Dependabot의 업데이트 제안은 자동 병합하지 않으며 검사 후 적용합니다.

## 결과 기록

검사 기록에는 수행 날짜, commit 또는 소스 식별 정보, Python·OS·Edge/Node 버전, 명령, 종료 결과, 입력 범위, 남은 문제를 남깁니다. 실패·미실시·경고를 생략하거나 과거 통과를 새 변경의 검사 결과로 재사용하지 않습니다.

- 합성 fixture와 테스트 코드는 저장소에 있어 재현할 수 있습니다.
- 당시 실사이트 원문·수동 정답·스크린샷·상세 보고서는 로컬 `.validation/`에 보관한 자료이며 공개 저장소에는 포함하지 않았습니다.
- 보존 기록의 경로·해시·수치는 당시 검증 설명입니다. 원자료가 공개되어 제3자가 모두 독립 확인할 수 있다는 뜻은 아닙니다.
- 검수된 항목에서 FP/FN이 0이어도 미검수 영역이 남으면 전체 정확도·재현율·F1을 확정하지 않습니다.
- 서로 다른 실행의 문서 수·후보 수·시간을 합쳐 하나의 측정 결과로 만들지 않습니다.

## 과거 기록

| 자료 | 내용 |
|---|---|
| [개발 기록](history/DEVELOPMENT_2026-10.md) | 최초 오류부터 버전별 변경·검사·배포·최종 문서 점검 |
| [실사이트 검수 기록](history/VALIDATION_2026-10.md) | 부분 정답·미검수 영역·반복 후보·100문서 시험 |
| [다른 PC 확인 기록](history/OTHER_PC_2026-10.md) | 당시 사용자 확인과 미기록 환경 항목 |
| [제출 후보 기록](history/SUBMISSION_2026-10.md) | 당시 준비 상태와 실제 접수 미확인 |

과거 문서 안의 ‘현재’, ‘최신’, ‘다음 작업’은 작성 당시를 뜻합니다. 현행 상태는 [project.md](../project.md)를 기준으로 확인합니다.
