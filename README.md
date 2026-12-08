# YT Clip Monkey

유튜브 재생 위치를 시작점과 종료점으로 지정하여 다운로드 권한을 보유한 영상의 구간을 MP4로 저장하는 Tampermonkey 사용자 스크립트 및 Windows 로컬 도우미.

## 설치

1. [Releases](https://github.com/Hemu-ER/YT-Clip-Monkey/releases)에서 `YT-Clip-Monkey-helper.zip`을 다운로드하고 압축 해제.
2. Python 3.10 이상, Deno 2.3 이상 또는 Node.js 22 이상, Tampermonkey 설치.
3. `START.bat` 실행, 로컬 페이지에서 사용자 스크립트를 설치하고 연결 키 등록.
4. 유튜브 우측 하단의 **구간 저장** 버튼에서 원하는 시간을 선택.

자세한 내용은 [사용 설명서](README.txt)를 참고. 실제 제공 화질과 영상 구조에 따라 다운로드가 실패할 수 있으며, DRM·비공개 등 인증이 필요한 영상은 지원하지 않는다.

## 배포 및 업데이트

- [배포 안내](PUBLISH.md)
- `CONFIGURE.bat`: GitHub 및 Greasy Fork 배포 채널 설정.
- `START.bat`: 새 릴리스 확인 및 승인 후 업데이트.
- `UPDATE.bat`: yt-dlp 엔진 업데이트.

현재 버전: **1.2.0**. 모의 사용자 스크립트·로컬 HTTP·FFmpeg 및 업데이트 테스트를 완료했으며 실제 Windows/Chrome/YouTube 조합의 검증은 남아 있다.
