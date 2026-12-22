# YearDream — 공공 웹사이트 광고 탐지·검토 도구

공개 웹페이지에서 위장·은닉 특징과 도박·성인물 홍보 후보를 찾고, 원문과 요소 위치를 확인하는 **로컬 실행 도구**입니다. 공공 웹사이트 불법광고 탐지 도구 개발 공모전을 계기로 개발했습니다.

Python 규칙과 DOM·스타일 분석을 사용합니다. 외부 AI API, 생성형 모델, RAG는 사용하지 않습니다. 탐지 결과는 검토 후보이며 법적 위반 확정이나 사이트 전체의 광고 부재를 뜻하지 않습니다.

## 주요 기능

- **기본·동적 분석:** 응답 HTML 또는 Microsoft Edge가 렌더링한 DOM을 수집하고, 같은 호스트의 링크·게시글·iframe을 설정 한도 안에서 탐색
- **탐지와 근거:** HOMOGLYPH·JAMO·TRANSPARENT·OFFSCREEN 특징과 홍보 내용 후보를 구분하고 원문·URL·CSS 위치 제공
- **진행·범위 확인:** 수집·분석·실패 건수, 현재 URL, 경과 시간, 미방문 사유 표시 및 중단 후 부분 결과 보존
- **결과 저장:** 필수·추가 JSON 다운로드, SQLite 분석 이력, 검토자·이유를 포함한 누적 검토 기록

화면 구성은 [화면설계서](docs/SCREEN_DESIGN.md), 처리 구조와 API는 [설계 문서](wiki.md)를 참고하세요.

<details>
<summary>결과 화면 보기 — 합성 테스트 자료</summary>

![합성 문서의 분석 범위와 위장·은닉 특징, 홍보 후보를 표시한 결과 화면](docs/images/result-cards.png)

2026-12-22 실제 Edge 통합검사에서 생성한 화면입니다. 실제 사이트의 성능 사례가 아니며, 표시된 로컬 URL은 테스트 프로세스에서만 허용한 합성 fixture입니다. 일반 실행에서는 내부 주소를 수집하지 않습니다.

</details>

## 지원 환경

| 항목 | 기준 |
|---|---|
| 운영체제 | Windows 11 x64 |
| Python | CPython 3.14.6 x64 |
| 동적 분석 | 설치된 Microsoft Edge와 Playwright |
| 프런트엔드 검사 | Node.js |
| 실행 형태 | 본인 PC의 loopback 서버와 브라우저 UI |

다른 OS·Python 조합은 별도 검증이 필요합니다. 현재 공개 저장소는 소스와 문서를 제공하며, 다운로드할 실행 파일 Release는 없습니다. Windows 실행 파일을 직접 만들려면 [빌드 설명서](docs/BUILD_MANUAL.md)를 참고하세요.

## 소스에서 실행

저장소를 내려받은 뒤 프로젝트 루트의 PowerShell에서 실행합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -B run_app.py
```

서버가 준비되면 브라우저가 열립니다. 기본 주소는 `http://127.0.0.1:8000`이며 포트가 사용 중이면 `--port 8010`을 지정합니다. 종료는 실행한 터미널에서 `Ctrl+C`로 합니다.

동적 분석을 사용하려면 추가 환경을 설치합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-browser.txt
```

Playwright용 Chromium을 따로 내려받지 않고 설치된 Edge를 사용합니다. 개발·브라우저 검사를 함께 준비하려면 `requirements-dev.txt`, Windows 빌드는 `requirements-build.txt`를 사용합니다.

동적 분석은 HTTP 리디렉션을 차단하므로 안내가 나오면 최종 공개 URL을 직접 입력하세요. POST 요청·WebSocket에 의존하는 콘텐츠는 수집되지 않을 수 있습니다.

## 사용 흐름

1. 공개 HTTP(S) URL과 기본·동적 분석 방식을 선택합니다.
2. 문서 수·링크 깊이·시간 예산을 설정합니다. 화면 기본값은 **100문서·깊이 4·25분**입니다.
3. 진행 상태와 실제 분석 범위를 확인하고, 필요하면 중단합니다.
4. 후보의 원문·위치·검출 이유를 확인한 뒤 JSON을 저장하거나 이력 화면에 검토를 남깁니다.

소스 실행의 `result.json`·`result_extra.json`은 프로젝트 루트에, 이력 DB는 `%LOCALAPPDATA%\YearDream\history.sqlite3`에 저장됩니다. 결과 파일은 다음 성공 분석에서 갱신되므로 필요한 결과는 별도로 보관하세요. 다운로드·이력·오류 처리의 자세한 사용법은 [사용 설명서](docs/USER_MANUAL.md)를 따릅니다.

## 테스트

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider
node scripts/test_frontend.cjs
```

실제 Edge를 이용하는 검사는 `scripts/test_browser.py`, `scripts/test_jobs_browser.py`, `scripts/test_history_browser.py` 등으로 분리되어 있습니다. 각 검사의 환경·역할은 [검증 안내](docs/VALIDATION.md)를 참고하세요. 합성 회귀검사 통과는 실제 사이트 탐지 정확도를 의미하지 않습니다.

## 알려진 한계

- 같은 호스트와 설정한 한도 안에서 관찰한 HTML/DOM을 분석합니다. 자동 클릭·스크롤·로그인·OCR·Shadow DOM·외부 호스트 iframe 분석은 지원하지 않습니다.
- 규칙 밖 표현과 정상 문맥에서 미탐·오탐이 생길 수 있습니다. 정상 문구의 아래아(`ㆍ`) JAMO 검출과 반복 후보의 검토 부담이 남아 있습니다.
- 시간 예산과 중단은 협력적으로 처리하므로 진행 중인 작업의 즉시 강제 종료를 보장하지 않습니다.
- 전체 사이트 정답과 독립 평가셋이 없어 일반 탐지 정확도·재현율은 확정하지 않았습니다. 후보 수는 고유 광고 수가 아닙니다.
- 로컬 단일 사용자 도구입니다. 중앙 서비스·계정·다중 사용자 운영·RAG는 구현하지 않았습니다.

현재 구현·검증 범위와 미해결 항목은 [프로젝트 상태](project.md), URL 수집 및 로컬 실행의 보안 범위는 [보안 안내](SECURITY.md)를 참고하세요.

## 문서

| 목적 | 문서 |
|---|---|
| 사용·실행 파일 빌드 | [사용 설명서](docs/USER_MANUAL.md) · [빌드 설명서](docs/BUILD_MANUAL.md) |
| 기능·구조 | [요구사항](요구사항정의서.md) · [설계·API](wiki.md) · [화면설계](docs/SCREEN_DESIGN.md) · [DB 설계](docs/DATABASE_DESIGN.md) |
| 현재 상태·검증 | [프로젝트 상태](project.md) · [검증 안내](docs/VALIDATION.md) · [오프라인 평가](docs/EVALUATION.md) |
| 점검표 | [실사이트](docs/SITE_VALIDATION_CHECKLIST.md) · [다른 PC](docs/OTHER_PC_CHECKLIST.md) · [제출 준비](docs/SUBMISSION_CHECKLIST.md) |
| 개발·이력 | [기여 지침](CONTRIBUTING.md) · [2026년 10월 개발 기록](docs/history/DEVELOPMENT_2026-10.md) |
| 발표 자료 | [발표 자료 안내](docs/presentation/README.md) |

## 라이선스

이 프로젝트에서 직접 작성한 코드와 관련 문서는 [MIT 라이선스](LICENSE)로 제공합니다. 사용·수정·재배포·상업적 이용이 가능하며, 저작권 표시와 라이선스 고지를 유지해야 합니다.

공모전 모집요강 등 제3자 자료와 외부 라이브러리에는 이 프로젝트의 MIT 라이선스를 적용하지 않습니다. 해당 자료·라이브러리는 각 권리자의 이용 조건과 원래 라이선스를 따릅니다.
