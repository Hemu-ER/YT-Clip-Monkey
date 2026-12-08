# YT Clip Monkey

유튜브 재생 위치를 시작점과 종료점으로 지정하여 다운로드 권한을 보유한 영상의 구간을 MP4로 저장하는 Tampermonkey 사용자 스크립트 및 Windows 로컬 도우미.

## 설치

1. [Releases](https://github.com/Hemu-ER/YT-Clip-Monkey/releases)에서 `YT-Clip-Monkey-helper.zip`을 다운로드하고 압축 해제.
2. Python 3.10 이상, Deno 2.3 이상 또는 Node.js 22 이상, Tampermonkey 설치.
3. [Greasy Fork](https://greasyfork.org/ko/scripts/609683-yt-clip-monkey)에서 사용자 스크립트 설치.
4. `START.bat` 실행, 로컬 페이지에서 연결 키 확인 및 유튜브 패널에서 등록.

## v1.3.2

- 접힌 패널에서도 별도 다운로드 현황 표시: 단계, 실제 진행률(제공되는 경우), 경과 시간, 속도·예상 시간(제공되는 경우).
- 완료·실패·취소 상태를 닫을 때까지 유지하고 완료 시 저장 폴더를 바로 열 수 있음.
- 기존 v1.3.0 이상 도우미와 호환.

## v1.3.1

- 유튜브 Trusted Types 정책에서 구간 저장 버튼이 사라지던 오류 수정.
- 기존 v1.3.0 기능 및 도우미 호환성 유지.

## v1.3.0

- 영상별 지원 화질 조회, 선호 화질 기억 및 해당 영상에서만 하위 화질 자동 선택.
- 저장 폴더 직접 지정 또는 Windows 폴더 선택, 파일명 수정, 중복 이름 자동 처리.
- 시작/종료 시간 미세 조절, 구간 미리보기·반복, 전체 구간(최대 2시간).
- 진행 상태, 취소, 저장 폴더 열기, H.264/AAC MP4 변환.
- 패널을 연 상태에서 Alt+Shift+S / E / P / D: 시작 / 종료 / 미리보기 / 다운로드.

[사용 설명서](README.txt) 참고. DRM·비공개·인증 필요 영상 및 진행 중 라이브는 미지원. 유튜브의 변경 또는 서버 제한으로 다운로드가 실패할 수 있다. 고해상도 변환에는 시간이 걸릴 수 있다.

## 배포 및 업데이트

- [배포 안내](PUBLISH.md)
- `CONFIGURE.bat`: 배포 채널 설정.
- `START.bat` / `UPDATE_HELPER.bat`: 릴리스 확인 및 승인 후 업데이트.
- `UPDATE.bat`: yt-dlp 엔진 업데이트.
- Tampermonkey는 Greasy Fork에서 업데이트. 스크립트와 도우미를 함께 갱신한다.

Python 테스트 13개 및 모의 DOM 테스트 통과. 실제 Windows/Chrome/Tampermonkey/YouTube 환경은 검증 필요.
