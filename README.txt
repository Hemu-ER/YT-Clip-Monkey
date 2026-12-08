YT Clip Monkey v1.2 — Windows + Chrome + Tampermonkey

[한 번만 설치]
1. 이 ZIP을 압축 해제하고 폴더를 원하는 위치에 둔다.
2. Python 3.10 이상이 필요하다. 이미 설치되어 있으면 생략.
   https://www.python.org/downloads/
3. Chrome에서 Tampermonkey를 설치한다.
   https://www.tampermonkey.net/
   Chrome 확장 프로그램 상세 설정에서 '사용자 스크립트 허용'을 켠다.
   해당 옵션이 없는 구버전 Chrome이면 확장 프로그램 개발자 모드를 켠다.
4. START.bat를 실행한다. 처음에는 Python 환경 및 yt-dlp, FFmpeg 보조 패키지를 다운로드한다.
   Deno 2.3 이상 또는 Node.js 22 이상이 반드시 필요하다. 없거나 구버전이면 최신 Deno를 설치한다.
   명령 프롬프트: winget install --id DenoLand.Deno --exact
   설치 후 START.bat를 다시 실행한다.
5. 첫 실행 때 브라우저에 열린 로컬 페이지(http://127.0.0.1:17943/)에서
   '탬퍼몽키 사용자 스크립트 설치'를 클릭하고 설치한다.
   설치 화면이 뜨지 않으면 Tampermonkey 메뉴 > 새 스크립트 만들기.
   기존 내용을 지우고 YT-Clip-Monkey.user.js의 전체 내용을 붙여 넣고 Ctrl+S.
6. 로컬 페이지의 연결 키를 복사한다.
   YouTube를 새로고침한 뒤 오른쪽 아래 '구간 저장' > '연결 설정'에 붙여 넣는다.
   키는 이 PC의 로컬 프로그램과 연결하기 위한 것으로, 외부에 공유하지 않는다.

[평소 사용]
1. START.bat를 실행해 창을 열어 둔다.
2. YouTube 동영상에서 오른쪽 아래 '구간 저장'을 누른다.
3. 영상의 원하는 시작/끝 위치에서 각 '현재 위치' 버튼을 누른다.
   시간을 직접 입력해도 된다. 예: 1:23.450 또는 83.450
4. 최대 해상도를 고르고 '구간 다운로드'.
5. 완료 시 이 프로그램 폴더의 Clips에 MP4가 저장된다.

[문제 해결]
- 버튼이 없으면 Tampermonkey 스크립트 활성화 여부 / Chrome 사용자 스크립트 허용을 확인하고 새로고침.
- 연결 실패: START.bat가 열려 있는지 확인. 다른 프로그램이 포트 17943을 쓰면 종료해야 한다.
- 연결 키 오류: http://127.0.0.1:17943/에서 다시 확인.
- 영상 추출 실패: UPDATE.bat로 yt-dlp 갱신 후 재시작. Deno 2.3+ / Node.js 22+ 설치 확인.
- MP4 호환성을 우선하여 H.264 계열 영상 / AAC 계열 음성을 선호한다. 실제 제공 화질에 따라 낮아질 수 있다.
- DRM, 멤버십/비공개, 인증이 필요한 영상, 진행 중 라이브 등은 지원하지 않는다.
  YouTube 변경과 서버의 요청 제한 등으로 공개 영상도 실패할 수 있다.
- 지정 구간을 받되, 서버 영상 구조에 따라 주변 데이터나 더 넓은 범위가 전송될 수 있다.
  정확한 시작점을 위해 재인코딩하므로 다운로드/처리에 시간이 걸릴 수 있다. 실제 컷은 원본 프레임/오디오 단위의 영향을 받는다.
- 다운로드 권한을 보유한 영상에만 사용한다.
- 광고 재생 중에는 시간 지정과 다운로드를 막는다. 동시에 하나의 구간만 저장한다. 처리 중 START 창을 닫지 않는다.
- 삭제: 프로그램 종료 후 폴더 삭제 및 Tampermonkey 스크립트 삭제. Clips는 필요한 경우 먼저 백업.

공식 자료:
https://github.com/yt-dlp/yt-dlp
https://github.com/yt-dlp/yt-dlp/wiki/EJS
https://www.tampermonkey.net/documentation.php

[기존 v1.0 / v1.1 사용 중이라면]
START 창을 닫고 새 파일들로 교체한다 (이번 배포 구조 도입은 1회 수동 교체). 기존 Clips 및 .pairing-token은 보존한다.
http://127.0.0.1:17943/ 에서 새 사용자 스크립트를 설치하거나 수동으로 교체한다.

[검증 범위]
Python 테스트 5개: 요청 검증, 런타임 버전, 명령 생성, 로컬 HTTP 인증/응답,
실제 FFmpeg 프로세스로 MP4 생성 및 실패 감지. 사용자 스크립트의 시간 지정,
버튼 이벤트, API 요청/응답, 광고 방지 및 페이지 이동은 모의 DOM으로 검증.
실제 Windows CMD, Chrome/Tampermonkey, YouTube 다운로드는 실환경 검증 필요.


[배포 채널 설정]
CONFIGURE.bat에서 실제 공개 GitHub 저장소 owner/repo와 Greasy Fork 스크립트 페이지 주소를 입력한다.
아직 등록하지 않았다면 빈 값으로 두어도 기존 기능을 사용할 수 있다.
공개 GitHub Release가 만들어진 뒤부터 START.bat 실행 시 버전을 확인하고 y/N으로 설치 여부를 묻는다.
Greasy Fork에서 스크립트를 설치한 경우 스크립트 매니저가 업데이트를 확인한다.
로컬 설치본에서 Greasy Fork 설치본으로 전환할 때 중복 실행을 피하려면 기존 스크립트를 비활성화한다.
UPDATE_HELPER.bat: 로컬 도우미 업데이트 수동 확인 (도우미 종료 후 실행).
UPDATE.bat: yt-dlp/FFmpeg 보조 패키지 업데이트 (도우미 종료 후 실행).
업데이트는 HTTPS 및 GitHub Release SHA-256을 확인하며, 지정된 코어 파일만 교체한다.
Clips, .pairing-token, release-config.json, .venv, .bin은 교체하지 않는다.
최신 릴리스가 없거나 네트워크 오류가 발생하면 기존 버전으로 실행한다.
설치 도중 실패하면 .update-backup에 직전 코어 파일이 보존된다.
강제 종료 등으로 .update.lock이 남으면 모든 도우미와 업데이트 창을 닫고,
.update-backup의 server.py, update_helper.py, YT-Clip-Monkey.user.js, README.txt, version.json을
프로그램 폴더에 복사하여 복원한 다음 .update.lock 및 .update-recovery가 있다면 제거한다.
START.bat 등 런처 자체 변경 또는 API 호환성 변경은 새 설치 패키지로 수동 교체해야 한다.
