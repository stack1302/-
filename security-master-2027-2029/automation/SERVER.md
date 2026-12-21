# 정보보안기사 교재 취합 서버

[교재 자료실](../11-Collection/README.md) · [한 번에 받기](https://raw.githubusercontent.com/stack1302/-/main/security-master-2027-2029/11-Collection/materials.zip) · [파일 목록 JSON](https://raw.githubusercontent.com/stack1302/-/main/security-master-2027-2029/11-Collection/catalog.json) · [실행 기록](https://github.com/stack1302/-/actions/workflows/security-study.yml)

## GitHub에서 이용하기

자료실에서 이번 주 자료와 법령 확인 날짜를 확인하고 ZIP을 내려받습니다. 압축을 풀면 01 폴더에 통합판, 07 폴더에 이번 주 교재와 월~금 학습표가 있습니다. 05 폴더의 문항 색인에서 문제와 해설 쪽을 찾을 수 있습니다. ZIP과 JSON은 GitHub에서 직접 제공하며 사용자 PC에 프로그램을 설치할 필요가 없습니다.

GitHub Actions가 한국시간 매일 오전 6시 17분에 실행되도록 예약되어 있습니다. 실제 시작 시각은 변동될 수 있습니다. 기존 법령과 주간 교재를 갱신한 뒤 16개 파일을 취합합니다. 매주 월요일에 주차가 바뀝니다. 수동 실행은 위 실행 기록에서 **Run workflow**와 **main**을 선택합니다.

1. 지정한 파일만 읽습니다. 파일 누락, 심볼릭 링크, 작성된 진도표·오답노트, 문항 수 불일치, PDF와 주차 정보 불일치가 있으면 발행을 중단합니다.
2. ZIP의 구성과 각 파일의 SHA-256을 대조합니다. 실행 환경 안에서 HTTP 서버를 잠시 열어 전체 파일, 검색, 캐시와 오류 처리를 검사합니다.
3. 변경된 자료실 파일을 법령 및 주간 교재와 같은 커밋에 저장합니다. 공개 다운로드 주소에서 해당 커밋의 ZIP과 목록을 다시 받아 바이트 단위로 비교합니다.
4. 법령 조회 일부가 실패해도 최종 확인값을 보존하고 미확인 목록을 기록합니다. 이때 작업이 실패로 표시되므로 법령표에서 날짜와 미확인 항목을 먼저 확인하세요. 생성 단계가 실패했다면 지난번 검증된 묶음을 계속 이용할 수 있습니다.

공개 저장소입니다. 회사 자료, 수험자 정보, 실제 운영 로그, 개인 메모를 올리지 마세요. 작성한 학습 기록은 개인 PC에 따로 보관하세요.

## 선택 기능 · PC에서 검색 서버 실행

GitHub의 고정 다운로드 주소는 파일 전송용입니다. 파일명·제목 검색이 필요하면 내려받은 **저장소**의 `security-master-2027-2029` 폴더에서 Python 3.12로 아래 명령을 실행하세요. 학습 자료 ZIP에는 서버 코드가 들어 있지 않습니다.

```powershell
py -3.12 automation/collection.py serve --port 8765
```

브라우저에서 `http://127.0.0.1:8765` 뒤에 다음 경로를 붙입니다.

| 경로 | 응답 |
|---|---|
| `/health` | 시작할 때 검증한 파일 수, 주차 시작일과 미확인 법령 |
| `/catalog.json` | 전체 목록, 원본 주소, 용량과 SHA-256 |
| `/catalog.json?q=실기` | 제목·경로·자료 ID에 검색어가 들어간 항목 |
| `/files/master` 또는 `/files/weekly` | 통합본 또는 주간 PDF |
| `/files/laws` 또는 `/files/questions` | 법령표 또는 문제 색인 |
| `/materials.zip` | 전체 자료 ZIP |

서버는 현재 PC에만 연결되며 시작 시 검증한 한 판본을 읽기 전용으로 제공합니다. 종료는 Ctrl+C를 누릅니다. 새 판본을 받으면 서버를 다시 시작하세요. GitHub에서 실행이 끝난 뒤에도 이용 가능한 공개 주소는 위의 GitHub 링크입니다.

## 운영 점검

로컬에서 다시 취합할 때는 `python -m pip install -r automation/requirements.txt`로 제작 환경을 준비한 후 아래 순서로 실행합니다.

```powershell
python automation/collection.py build
python -m unittest discover -s automation -v
Get-FileHash -Algorithm SHA256 -LiteralPath .\\11-Collection\\materials.zip
```

ZIP의 해시는 자료실 또는 목록의 `package.sha256`과 대조하세요. 취합 범위를 바꿀 때는 `collection.py`의 FILES 목록, 테스트의 예상 파일 수, 워크플로의 경로 조건을 함께 검토하세요.
