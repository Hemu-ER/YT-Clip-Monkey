YT Clip Monkey v1.3.2 — Windows + Chrome + Tampermonkey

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
5. Greasy Fork에서 사용자 스크립트를 설치한다.
   https://greasyfork.org/ko/scripts/609683-yt-clip-monkey
   로컬 페이지(http://127.0.0.1:17943/)에도 오프라인 설치 링크가 있다.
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
4. 영상의 지원 화질을 자동 조회한다. 화질을 고르고 파일명을 입력한다(비우면 영상 제목 + 구간).
   선호 화질이 없으면 해당 영상에서만 선택 가능한 하위 최고 화질을 적용한다.
   화질 확인에 실패하면 '화질 새로 확인'으로 다시 조회하거나 선택한 해상도 이하로 다운로드를 시도한다.
   미세 조절(±0.1/1초), 구간 미리보기·반복, 전체 구간(2시간 이하)을 이용할 수 있다.
5. '변경'에서 저장할 기존 로컬 폴더를 직접 입력 후 경로 저장하거나 폴더 선택 창을 이용한다.
   선택한 경로와 선호 화질은 이후에도 유지된다. 설정하지 않으면 기본 Clips 폴더.
6. '구간 다운로드'를 누른다. 진행 상태를 확인하고 취소할 수 있다.
   완료 후 '저장 폴더 열기'로 해당 파일의 폴더를 연다. 같은 이름은 (2), (3) 등을 붙인다.
   단축키(패널을 연 상태): Alt+Shift+S 시작, E 종료, P 미리보기, D 다운로드.

[문제 해결]
- 버튼이 없으면 Tampermonkey 스크립트 활성화 여부 / Chrome 사용자 스크립트 허용을 확인하고 새로고침.
- 연결 실패: START.bat가 열려 있는지 확인. 다른 프로그램이 포트 17943을 쓰면 종료해야 한다.
- 연결 키 오류: http://127.0.0.1:17943/에서 다시 확인.
- 영상 추출 실패: UPDATE.bat로 yt-dlp 갱신 후 재시작. Deno 2.3+ / Node.js 22+ 설치 확인.
- MP4 출력은 H.264/AAC 호환 형식으로 변환한다(원본 최고 화질은 해상도 기준이며 무손실 원본 파일 저장이 아님). 고해상도는 변환 시간이 길 수 있다.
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
Python 테스트 13개: 경로·파일명·충돌, 취소·임시 파일 정리, 해상도, 인증, 실제 FFmpeg VP9→H.264 변환, 릴리스 검증 및 업데이트 롤백 등.
사용자 스크립트는 모의 DOM으로 화질 자동 조정·복귀, 미세 조절, 미리보기, 경로 저장 및 페이지 이동을 확인했다.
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
Clips, .pairing-token, release-config.json, clip-settings.json, .venv, .bin은 교체하지 않는다.
최신 릴리스가 없거나 네트워크 오류가 발생하면 기존 버전으로 실행한다.
설치 도중 실패하면 .update-backup에 직전 코어 파일이 보존된다.
강제 종료 등으로 .update.lock이 남으면 모든 도우미와 업데이트 창을 닫고,
.update-backup의 server.py, update_helper.py, YT-Clip-Monkey.user.js, README.txt, version.json을
프로그램 폴더에 복사하여 복원한 다음 .update.lock 및 .update-recovery가 있다면 제거한다.
START.bat 등 런처 자체 변경 또는 API 호환성 변경은 새 설치 패키지로 수동 교체해야 한다.

[v1.3.0 업데이트]
기존 v1.2.0은 START.bat 또는 UPDATE_HELPER.bat로 업데이트하고 Greasy Fork 스크립트도 최신 버전으로 갱신한다.
폴더 선택에 tkinter가 필요하다(Windows 공식 Python 기본 구성). 누락된 경우 경로 직접 입력을 이용한다.
저장 폴더는 기존 로컬 절대 경로만 지원하고 네트워크/장치 경로는 지원하지 않는다.
정상 취소/실패 시 임시 파일을 정리하되 프로그램 강제 종료 시 .ytclip-* 작업 폴더가 남을 수 있다.

[v1.3.1] 유튜브 Trusted Types 정책 호환 수정. HTML 문자열 삽입 대신 DOM 요소를 직접 생성한다. 기존 v1.3.0 로컬 도우미도 호환된다.

[v1.3.2] 별도 다운로드 현황 창: 접어도 진행 단계, 경과 시간, 제공되는 경우 진행률·속도·예상 시간 표시. 완료·실패·취소 상태는 닫기 전까지 유지된다. 페이지 새로고침 시 해당 창의 추적은 초기화된다.
