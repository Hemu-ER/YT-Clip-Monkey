# YT Clip Monkey Portable — v1.4.0 Preview

**Windows 10/11 x64 · 별도 Python / Deno / FFmpeg 설치 불필요**

1. 포터블 ZIP 전체를 원하는 폴더에 압축 해제한다. ZIP 안에서 직접 실행하지 않는다.
2. 기존 START.bat 도우미가 있다면 종료한다.
3. `YT-Clip-Monkey.exe` 실행. 시스템 트레이의 붉은 아이콘을 확인한다.
4. 연결 페이지에서 Greasy Fork 사용자 스크립트(v1.3.2 이상) 설치 및 새 연결 키 등록.
5. 트레이 아이콘 우클릭 → Windows 로그인 시 자동 실행: 원하는 경우에만 체크.

트레이 메뉴: 연결 설정 열기, 저장 폴더 열기, 로그인 시 자동 실행, 새 버전 확인, 종료.
다운로드 도중에는 종료를 거부한다. 중복 실행 시 기존 도우미 연결 페이지를 연다. 다른 도우미와 포트 충돌 시 오류를 표시한다.
자동 실행을 등록한 경우 폴더를 이동하기 전에 해제하고, 이동한 뒤 다시 등록한다.

기존 설치에서 이전: 기존 도우미 종료 → 포터블을 먼저 실행한 후 종료 → 기존 폴더의 .pairing-token 및 clip-settings.json을 포터블 data/ 폴더에 복사(선택). 이전 Clips 폴더는 그대로 보존. 사용 권한이 있는 영상만 저장한다.

다운로드와 설정은 로컬에 저장된다. 실행 파일과 bin/, _internal/을 함께 보관한다.
업데이트는 도우미 종료 후 새 ZIP의 프로그램 파일로 교체한다. data/를 삭제하거나 덮어쓰지 않는다.
실행 실패 시 data/helper.log 확인. 미서명 미리보기 실행 파일은 Windows 보안 정책의 제한을 받을 수 있으며 보안 경고를 무시하지 않는다.

## 개발/빌드

기존 v1.3.2 사용자 스크립트와 HTTP API를 공유한다. 기존 BAT 방식도 계속 사용할 수 있다.
Windows 64비트 + Python 3.12에서 `python -m pip install -r portable-requirements.txt`, `python portable_build.py`.
공식 바이너리 릴리스의 SHA256 및 크기를 확인하고 패키징한다. 실제 Windows에서 실행 파일의 엔진 버전/FFmpeg/Deno, 트레이 모듈 로딩, 인증된 로컬 API 연결 검사 후 ZIP을 생성한다.
CI의 기능 검증은 합성 데이터 및 로컬 테스트이며, 실제 YouTube 다운로드 및 사용자 트레이 조작의 수동 검증은 별도이다.
