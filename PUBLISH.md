# YT Clip Monkey 1.2.0 배포 준비

## 구조
- GitHub 공개 저장소: 전체 소스의 단일 기준.
- GitHub Releases: 고정 파일명 `YT-Clip-Monkey-helper.zip`, 안정 버전 태그 `vX.Y.Z`.
- Greasy Fork: `YT-Clip-Monkey.user.js`의 사용자 스크립트 배포·자동 업데이트.
- 로컬 PC: START 실행 시 업데이트 확인, 동의 후 SHA-256 검증 및 코어 교체.
- 엔진: UPDATE.bat로 yt-dlp와 imageio-ffmpeg 업데이트.
- 현재는 외부 등록 전 상태이며 실제 저장소 주소와 스크립트 ID를 지정해야 한다.

## 최초 배포 (공개 배포에 동의한 경우)
1. GitHub에서 비어 있는 공개 저장소를 만든다. 이름은 자유다.
2. 이 소스 폴더를 저장소에 커밋한다. .gitignore로 Clips, 토큰, 사용자 설정, 가상환경을 제외한다.
   이전 설치 폴더 전체를 올리지 말고 이 배포용 소스만 올린다.
3. Greasy Fork 로그인 → 스크립트 게시에서 YT-Clip-Monkey.user.js 전체를 게시한다.
   설명에 로컬 도우미 필요, 127.0.0.1:17943 통신, 다운로드 권한이 있는 영상에만 사용,
   GitHub Releases의 설치 방법을 명시한다. 승인·정책은 서비스에서 결정한다.
4. 생성된 Greasy Fork 스크립트 페이지 URL을 기록한다.
5. 아래처럼 실제 주소로 패키지를 만든다 (또는 BUILD_RELEASE.bat 실행).
   ```bash
   python build_release.py --repo Hemu-ER/YT-Clip-Monkey --greasyfork "https://greasyfork.org/ko/scripts/ACTUAL_ID"
   ```
   실제 ID를 사용한다. 미등록이면 --greasyfork 옵션을 생략한다.
6. GitHub Releases → Draft a new release → 태그 v1.2.0 → dist/YT-Clip-Monkey-helper.zip 첨부.
   안정 릴리스로 게시한다 (Draft/Prerelease가 아닌 Latest release).
7. 사용자에게 Greasy Fork 스크립트 페이지와 GitHub Release를 전달한다.
   사용자는 설치 패키지 내 START.bat를 실행한 뒤 로컬 연결 키를 등록한다.
   이미 설치한 사용자는 CONFIGURE.bat에 실제 주소를 한 번 입력한다.

## 다음 버전 게시
1. 변경 후 version.json의 version과 스크립트 @version을 동일하게 증가 (예: 1.2.1).
2. python -m unittest discover -v 및 node test_userscript.cjs 실행.
3. build_release.py로 같은 이름의 새 ZIP 생성.
4. GitHub에 커밋하고 신규 안정 릴리스 태그를 만든 뒤 ZIP 첨부.
5. Greasy Fork의 기존 스크립트에 새 소스를 게시한다.
   스크립트 관리 메뉴에서 원본 GitHub Raw URL 동기화를 제공하는 경우 이를 설정할 수 있다.
   단, 자동 동기화는 릴리스 게시 전에 새 코드가 노출되지 않도록 주의한다.
6. 사용자의 Tampermonkey는 Greasy Fork 업데이트를 확인한다. START.bat는 GitHub 업데이트 제안.
   서버와 스크립트의 API 1 호환성을 유지한다. 호환성 또는 기본 런처 변경은 새 설치본 배포.

Greasy Fork는 스크립트 자체를 서비스에서 업데이트하므로 별도의 외부 JS 로더나 eval을 쓰지 않는다.
GitHub API는 공개 저장소만 지원. 개인 access token을 설정에 넣지 않는다.
다운로드 권한이 있는 영상만 대상으로 한다. 게시 전 각 서비스 규칙을 확인한다.

공식 도움말:
- https://greasyfork.org/en/help/api
- https://greasyfork.org/en/help/external-scripts
- https://docs.github.com/en/rest/releases/releases
