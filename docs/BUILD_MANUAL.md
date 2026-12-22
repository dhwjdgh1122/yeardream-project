# Windows 빌드·패키지 검증

대상은 **Windows 11 x64 / CPython 3.14.6 x64**입니다. 다른 OS에서 Windows 실행 파일을 교차 빌드하지 않습니다. 공개 저장소에 실행 파일이 포함되어 있지 않으므로 필요한 경우 아래 절차로 새 빌드를 만듭니다.

## 준비

프로젝트 루트의 PowerShell에서 실행합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

실행·빌드 의존성은 저장소 requirements와 constraints를 사용합니다. 기본 소스 실행은 [README](../README.md#소스에서-실행)를 따릅니다.

## 새 실행 파일 빌드

```powershell
.\.venv\Scripts\python.exe -B scripts/build_windows.py --output dist/release-01
```

출력 폴더는 새 경로여야 합니다. 생성되는 실행 파일은 `dist/release-01/YearDream/YearDream.exe`, 전달 ZIP은 `dist/release-01/YearDream-windows-x64.zip`입니다.

PyInstaller onedir 배포이므로 `_internal`을 포함한 전체 폴더를 전달합니다. Python 런타임·Playwright 드라이버·화면 리소스를 포함하며, 동적 분석에는 대상 PC의 Microsoft Edge가 필요합니다. 실제 사용자 DB·수집 HTML·기존 결과·가상환경은 포함하지 않습니다.

새 빌드에는 프로젝트의 [MIT 라이선스](../LICENSE)를 실행파일 옆에 포함하고, 제출 후보 묶음의 소스와 실행 폴더에도 고지를 유지합니다. 제3자 라이브러리·자료는 원래 라이선스와 이용 조건을 따릅니다. 라이선스 추가 전에 만든 로컬 ZIP은 자동 갱신되지 않으므로 새 배포에는 다시 빌드한 파일을 사용합니다.

빌드는 코드 서명·설치 프로그램·자동 업데이트·비트 단위 재현성을 제공하지 않습니다. 매니페스트는 생성 시각·버전·소스/배포 해시를 기록하며 테스트 통과 인증서가 아닙니다.

## 해당 빌드 검사

```powershell
.\.venv\Scripts\python.exe -B scripts/test_packaged.py dist/release-01/YearDream --report .validation/packaged-release-01.json
```

검사는 원본 대신 임시 복사본을 사용하며 다른 작업 폴더·Python 경로가 제거된 환경에서 기동·화면·Host/Origin 보호·내부 주소 차단·기존 결과 보존·이력 분리를 확인합니다. 실행 파일의 목적지 정책을 우회하여 로컬 사이트 수집을 허용하지 않습니다. 분석 성공·JS/iframe·다운로드·후보 검토 흐름은 소스 Edge 통합검사에서 별도로 확인합니다. 보고서는 새 경로에 저장하며 실제 결과와 남은 범위는 [현재 상태](../project.md)에 기록합니다.

현재 소스의 기능 회귀검사는 [검증 안내](VALIDATION.md)를 따릅니다. 빌드 PC의 통과를 다른 PC의 독립 검증으로 바꾸어 쓰지 말고 [다른 PC 점검표](OTHER_PC_CHECKLIST.md)를 별도로 수행합니다.

## 선택 사항: 제출 후보 묶음

공모전용 파일을 다시 준비할 경우에만 사용합니다. 먼저 접수 가능 여부·공식 서류·최종 요구조건을 [제출 점검표](SUBMISSION_CHECKLIST.md)에서 확인합니다.

소스·문서를 커밋해 작업 트리가 깨끗한 상태에서, 바로 위에서 검사한 빌드와 보고서를 지정합니다.

```powershell
.\.venv\Scripts\python.exe -B scripts/package_submission.py --bundle dist/release-01/YearDream --validation-report .validation/packaged-release-01.json --output dist/submission-01
```

실제 사용한 경로가 다르면 세 인자를 함께 맞춥니다. 기존 출력 경로를 재사용하지 않습니다. 도구는 빌드 입력·실행 파일·검사 보고서의 해시를 확인하고 소스 ZIP·문서·양식 참고자료·검증 근거를 새 후보 폴더에 묶습니다.

실행 코드·리소스·의존성이 바뀌었다면 새 빌드와 검사가 필요합니다. 문서만 바뀌었어도 기존 실행 ZIP의 설명서가 자동 갱신되는 것은 아닙니다. 묶음 생성은 공식 서류 작성·서명·다른 PC 전체 검사·이메일 접수 완료를 대신하지 않습니다.

과거 release-20261025 계열의 생성·삭제 기록은 [개발 이력](history/DEVELOPMENT_2026-10.md)에 보존합니다. 당시 로컬 경로를 현재 공개 산출물이나 새 소스와 동일한 실행본으로 취급하지 않습니다.
