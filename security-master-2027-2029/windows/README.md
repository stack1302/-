# 정보보안기사 교재 검색 서버 · Windows

[설치 ZIP](https://raw.githubusercontent.com/stack1302/-/main/security-master-2027-2029/11-Collection/windows-server.zip) · [교재 ZIP](https://raw.githubusercontent.com/stack1302/-/main/security-master-2027-2029/11-Collection/materials.zip) · [자료 목록](https://raw.githubusercontent.com/stack1302/-/main/security-master-2027-2029/11-Collection/catalog.json)

Python 3.12가 설치된 Windows 환경에서 사용합니다. 설치 폴더는 현재 계정의 `%LOCALAPPDATA%\SecurityStudyDesk\current`입니다. 외부 패키지, 관리자 권한과 방화벽 변경이 필요하지 않습니다. 사내 장비에는 해당 회사의 설치 및 네트워크 정책을 적용하세요.

1. 설치 ZIP을 별도 폴더에 압축 해제합니다. 설치 파일을 실행하기 전 GitHub에 공개한 SHA-256과 대조합니다.
2. `Install.cmd`를 실행합니다. GitHub에서 교재 ZIP과 목록을 받고 16개 항목과 원판 해시를 확인합니다. 인터넷이 차단된 경우 다른 PC에서 같은 판본의 materials.zip과 catalog.json을 받아 설치 파일 옆에 그대로 두고 PowerShell에서 `.\Install.cmd --local`을 실행합니다.
3. `Start.cmd`를 실행하고 브라우저에서 [교재 검색](http://127.0.0.1:8765/)을 엽니다. 사용할 때만 실행하며 종료는 서버 창에서 Ctrl+C를 누릅니다. 서비스 등록, 로그인 자동 실행, 사내망 공개는 하지 않습니다.
4. 다음 주 자료가 필요할 때 서버를 종료하고 설치를 다시 실행합니다. 기존 설치 한 개는 previous에 보관합니다. 원판이 변경되면 새 설치 ZIP을 받습니다.
5. 삭제하려면 종료 후 전용 폴더 SecurityStudyDesk와 압축을 푼 설치 파일을 삭제합니다. 개인 메모는 별도 위치에 저장하세요.

## 조회

- `/health`에서 주차와 파일 수를 확인합니다.
- `/search?q=백업` 또는 `/search?q=로그&kind=실기`에서 본문을 검색합니다.
- `/files/master`, `/files/weekly`, `/materials.zip`에서 검증된 자료를 읽습니다.
- 주간 자료와 법령표는 마지막 설치 시점의 판본입니다. 최신 자료는 GitHub 자료실에서 받을 수 있습니다.
