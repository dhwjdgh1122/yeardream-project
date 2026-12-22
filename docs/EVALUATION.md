# 저장본 수집·정답 검수·오프라인 평가

소스와 Python 개발 환경에서 사용하는 도구입니다. 실행 UI와 별도로 실제 입력·원문·정답·규칙 버전을 연결해 검증합니다. 실제 수집 원문과 검토 자료는 공개 저장소에 포함하지 않습니다.

## 합성 문장 사례

```powershell
.\.venv\Scripts\python.exe -B scripts/benchmark_content.py
.\.venv\Scripts\python.exe -B scripts/benchmark_content.py --output .validation/content-benchmark-new.json
```

`tests/fixtures/content/`의 합성 회귀 사례를 평가합니다. 실제 사이트 정확도나 독립 평가셋 점수로 해석하지 않습니다. 출력 파일이 이미 있으면 새 이름을 사용합니다.

## 공개 페이지 저장

```powershell
$targetUrl = Read-Host "검증할 공개 페이지 URL"
.\.venv\Scripts\python.exe -B scripts/validate_site.py capture $targetUrl --output .validation/run-001 --mode static --max-depth 0
```

동적 수집은 `--mode browser`를 사용합니다. CLI의 기본값은 링크 깊이 0·문서 컨텍스트 8·프레임 깊이 3·공유 시간 60초로 화면 기본값과 다릅니다. `--max-depth`, `--total-timeout-sec`, `--render-wait-ms`로 범위를 설정합니다. 새 수집마다 새 폴더를 사용합니다.

현재 동적 수집은 HTTP 리디렉션을 차단하므로 최종 공개 URL을 입력합니다. POST·WebSocket 의존 콘텐츠의 누락 가능성을 검수 범위에 기록합니다. 과거의 브라우저 수집 기록을 새 정책과 동일한 조건으로 취급하지 않습니다.

capture는 HTML·프레임 관계·시각·설정·해시·코드/패키지 정보·후보·수집 경고를 기록합니다. 동적 저장본에 스타일 관찰값이 있으면 저장한 시점의 스타일을 평가하며, 없는 과거 저장본은 정적 규칙으로 처리합니다. 전체 수집 실패는 정상 0건과 구분합니다. 수집 대상의 네트워크 정책은 [보안 안내](../SECURITY.md)를 따릅니다.

## 정답 검수

새 정답은 `complete:false`, `expected:null`, `reviewed:false`에서 시작합니다. 자동 예측을 그대로 정답으로 복사하지 않습니다. 검출 목록뿐 아니라 놓친 요소·정상 문맥도 원문을 읽고 검수합니다.

| 필드 | 기록 기준 |
|---|---|
| policy | 적용한 특징·정상 예외 기준과 버전 |
| url / location / technique 또는 category | 저장 문서와 실제 요소/프레임·평가 범주 |
| expected | 양성 true, 음성 false, 판단 전 null |
| reviewed / reason | 실제 검수 여부와 판단 근거 |
| complete | 저장 범위의 전체 양성·정상 검수 선언과 한계 |

4종 특징은 `labels.json`, 내용 범주는 `content-labels.json`으로 분리합니다. 이전 저장본에 내용 정답 초안을 추가하려면 다음 명령을 사용합니다.

```powershell
.\.venv\Scripts\python.exe -B scripts/validate_site.py init-content-labels .validation/run-001
```

법적 판단 메모는 내용 존재 정답과 별도이며 API·제출 JSON의 자동 확정으로 전환하지 않습니다.

## 저장본 평가와 인벤토리

```powershell
.\.venv\Scripts\python.exe -B scripts/validate_site.py evaluate .validation/run-001
.\.venv\Scripts\python.exe -B scripts/validate_site.py evaluate .validation/run-001 --kind content
.\.venv\Scripts\python.exe -B scripts/review_inventory.py .validation/run-001 --output .validation/inventory-001.json
```

평가는 네트워크 재요청 없이 원문·capture/정답 해시·선택자 연결을 확인합니다. 부분 검수에서는 검토된 TP/FP/FN/TN만 집계하고 전체 지표를 확정하지 않습니다. 인벤토리는 검출되지 않은 텍스트까지 열거하는 보조 자료이며 생성만으로 검수 완료가 되지 않습니다.

여러 저장본은 `scripts/evaluate_suite.py`에 manifest를 지정해 평가합니다. manifest 형식·평가 단위·반복 집계와 규격은 [wiki 9절](../wiki.md#9-검증변경-원칙)을 참고하세요. 과거 실사이트 수치의 맥락은 [검수 기록](history/VALIDATION_2026-10.md)에 있습니다.

## 제출 후보 수동 검토

```powershell
.\.venv\Scripts\python.exe -B scripts/review_submission.py init .validation/run-001
```

생성된 `submission-review.json`은 모든 판단이 `pending`입니다. 실제 검토한 항목만 `include` 또는 `exclude`로 바꾸고 검토자·이유·시간대 있는 ISO 8601 시각을 기록합니다. `source_text`와 capture 연결 해시는 수정하지 않습니다.

```powershell
.\.venv\Scripts\python.exe -B scripts/review_submission.py export .validation/run-001 --output .validation/run-001-reviewed
```

명시적 include만 새 결과에 포함합니다. pending/exclude를 정상 판정으로 바꾸지 않습니다. 검토 원본 사본·결과·감사 정보를 새 폴더에 보존하며, 원래 capture·정답·API 결과는 유지합니다. 이 CLI는 이력 화면의 내용 분류 검토와 별개이고 추가 유형 파일을 재생성하지 않습니다. 출력 중 오류가 나면 기존 자료를 확인하고 새 출력 폴더를 사용합니다.
