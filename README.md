# QWER TUBE · RG351V v2.1.2

Anbernic RG351V의 ROCKNIX와 PortMaster를 위한 비공식 YouTube 클라이언트입니다. [josepilas의 PilasTube](https://github.com/josepilas/PilasTube/tree/22ce00e8218e5b6b653f8c18e57153050e68eb4d) v0.3.9를 수정했습니다. 원작 소스와 저작권 고지는 유지하며 변경된 앱 소스도 [MPL-2.0](LICENSE)으로 배포합니다. YouTube 및 Google과 제휴하지 않습니다.

**[설치 ZIP 받기](https://github.com/YeNa-929/rg351v-youtube/releases/download/v2.1.2/RG351V-QWER-TUBE-v2.1.2.zip)** · [릴리스와 체크섬](https://github.com/YeNa-929/rg351v-youtube/releases/tag/v2.1.2)

> RG351V / ROCKNIX 실기에서 영상 재생, 목록 및 재생 UI 개선, Auto 코덱 재생과 상주 추출을 확인했습니다. 전체 영상 호환성, 음성 싱크 및 새 설치 전체는 미검증입니다.

## 두 테마, 하나의 앱

**Ports → QWER TUBE**를 실행하고 **설정 → 일반 → 테마**에서 방향키로 선택하세요. **A**를 누르면 바로 적용되고 **B**로 취소할 수 있습니다. 처음 실행하거나 이전 버전에서 업데이트하면 GEN TUBE가 열립니다. 이후에는 마지막 선택이 유지됩니다. 두 테마는 로그인, 시청 기록, 즐겨찾기와 재생 설정을 공유합니다.

| GEN TUBE · 보라색과 노란색 | WIGE TUBE · 청록색과 라임색 |
|:--:|:--:|
| ![GEN TUBE](https://raw.githubusercontent.com/YeNa-929/rg351v-youtube/v2.1.2/docs/gen.png) | ![WIGE TUBE](https://raw.githubusercontent.com/YeNa-929/rg351v-youtube/v2.1.2/docs/wige.png) |

[테마 선택 화면 보기](https://github.com/YeNa-929/rg351v-youtube/blob/v2.1.2/docs/theme.png) · 화면은 PC에서 SDL로 캡처했습니다.

## 설치

### Windows PowerShell에서 SSH로 바로 설치 (SD 카드 분리 불필요)

> **필수 조건: RG351V가 인터넷에 연결된 Wi-Fi에 접속되어 있을 때만 이 설치 방법을 사용할 수 있습니다.** PC도 기기와 같은 네트워크에 연결되어 있어야 합니다. Wi-Fi 연결이 불가능하면 아래의 SD 카드 수동 설치 방법을 이용하세요.

ROCKNIX의 SSH 서비스를 활성화하고, PC와 기기를 같은 네트워크에 연결합니다. QWER TUBE가 실행 중이면 종료하고 기존 설치가 있다면 먼저 백업하세요. Windows 기본 OpenSSH 클라이언트가 필요하며 Git, GitHub CLI, Python은 PC에 설치하지 않아도 됩니다. 기기에 인터넷 연결과 ZIP 압축 해제에 필요한 여유 공간이 있어야 합니다.

#### 1. 게임기 IP 주소 확인하기

RG351V에서 START 버튼을 눌러 네트워크 설정(Network Settings)을 열고 IP 주소(IP Address)를 확인하세요. SSH 서비스도 활성화되어 있어야 합니다.

#### 2. Windows PowerShell 열고 게임기 IP 주소 입력하기

아래 첫 번째 명령어를 복사하여 PowerShell에 붙여 넣고 Enter를 누르세요. **`게임기 IP 주소 입력`이라는 안내가 나오면 방금 확인한 본인 게임기의 IP 주소를 숫자로 입력하세요.** 예를 들어 게임기 IP가 `192.168.0.123`이라면 `192.168.0.123`만 입력하고 Enter를 누르면 됩니다. 예시 주소를 그대로 입력하지 마세요.

```powershell
$ip = Read-Host '게임기 IP 주소 입력 (RG351V 네트워크 설정에서 확인)'
```

#### 3. 자동 설치 명령어 실행하기

같은 PowerShell 창에서 아래 명령어 전체를 복사하여 붙여 넣고 Enter를 누르세요. `$ip`에는 2단계에서 입력한 게임기 IP 주소가 자동으로 적용되므로 명령어를 수정할 필요가 없습니다.

```powershell
ssh "root@$ip" 'set -e; tmp=$(mktemp -d /storage/qwer-install.XXXXXX); cd $tmp; curl -fL --retry 3 -O https://github.com/YeNa-929/rg351v-youtube/releases/download/v2.1.2/RG351V-QWER-TUBE-v2.1.2.zip; curl -fL --retry 3 -O https://github.com/YeNa-929/rg351v-youtube/releases/download/v2.1.2/RG351V-QWER-TUBE-v2.1.2.zip.sha256; tr -d \\015 < RG351V-QWER-TUBE-v2.1.2.zip.sha256 | sha256sum -c -; mkdir -p /storage/roms/ports; unzip -o RG351V-QWER-TUBE-v2.1.2.zip -d /storage/roms/ports; echo \# ---- user overrides >> /storage/roms/ports/pilastube/device.txt; echo force_screen_width=640 >> /storage/roms/ports/pilastube/device.txt; echo force_screen_height=480 >> /storage/roms/ports/pilastube/device.txt; echo ui_scale=1.0 >> /storage/roms/ports/pilastube/device.txt; echo scale_mode=fit >> /storage/roms/ports/pilastube/device.txt; chmod +x /storage/roms/ports/QWER\ TUBE.sh /storage/roms/ports/pilastube/yt-dlp /storage/roms/ports/pilastube/qjs /storage/roms/ports/pilastube/ffmpeg-linux-arm64 /storage/roms/ports/pilastube/ffmpeg-linux-arm64.qwer-original; cd /storage; rm -f $tmp/RG351V-QWER-TUBE-v2.1.2.zip $tmp/RG351V-QWER-TUBE-v2.1.2.zip.sha256; rmdir $tmp; sync; echo INSTALL_COMPLETE'
```

처음 SSH 접속 시 연결 확인 질문이 나오면 본인 기기 주소가 맞는지 확인한 후 `yes`를 입력하세요. `password:`가 나오면 게임기의 SSH 비밀번호를 입력하고 Enter를 누르세요. 비밀번호 입력 중 화면에 글자가 나타나지 않는 것은 정상입니다. 설치 ZIP(74.4 MB)은 PC가 아니라 기기로 직접 내려받습니다. Windows CRLF 체크섬도 LF로 정규화해 검증하며, 검증에 실패하면 압축을 풀지 않습니다. RG351V의 실제 화면 크기인 640×480도 자동 설정합니다. 성공하면 다운로드한 ZIP과 체크섬만 삭제됩니다. 다른 포트 게임과 기존 개인 설정은 건드리지 않습니다. 실패한 경우 출력된 오류를 확인하세요(임시 다운로드가 `/storage/qwer-install.*`에 남을 수 있습니다).

#### 4. 설치 완료 및 재부팅

`INSTALL_COMPLETE`가 표시되면 설치가 완료된 것입니다. 같은 PowerShell 창에서 다음 명령어를 실행하고, 게임기가 재부팅되면 Ports → QWER TUBE를 실행하세요.

```powershell
ssh "root@$ip" 'sync; reboot'
```

### SD 카드로 수동 설치

**기존 버전 업데이트** — 기존 앱의 실행 스크립트만 SD 카드의 ports 폴더 밖으로 옮기세요. 설정과 기록이 있는 `pilastube` 폴더는 백업 후 유지하세요. 새 ZIP을 같은 위치에 덮어 풀고 게임 목록을 갱신하면 실행 항목이 하나만 남습니다.

1. ROCKNIX에서 Wi-Fi와 날짜·시간을 확인하고 PortMaster를 설치 또는 업데이트한 뒤 한 번 실행하세요. 기기를 정상 종료하고 게임 SD 카드를 PC에 연결합니다.
2. 위의 설치 ZIP을 받으세요. GitHub의 Source code ZIP은 설치용이 아닙니다. 기존 설치가 있다면 pilastube 폴더를 백업하세요.
3. SD 카드의 **ports 폴더 안에 바로** 압축을 풉니다. 압축 파일 이름의 하위 폴더가 한 겹 더 생기지 않게 하세요.

~~~text
ports/
├── QWER TUBE.sh
└── pilastube/
    ├── PilasTube.py
    ├── yt-dlp
    ├── ffmpeg-linux-arm64
    ├── qjs
    └── ... 나머지 파일
~~~

4. 카드를 안전하게 분리해 기기에 넣고 부팅합니다. 게임 목록을 갱신한 뒤 **Ports → QWER TUBE**를 실행하세요. 앱 상단에는 선택한 테마 이름이 표시됩니다.
5. X로 검색창을 열고 방향키와 A로 자모를 입력합니다. 예를 들어 ㅎ ㅏ ㄴ ㄱ ㅡ ㄹ 순으로 누르면 한글이 됩니다. 아래쪽 첫 버튼으로 한글 → ABC → 기호를 전환합니다. START로 검색하고 결과에서 A를 누르세요.

## 키 배치

|버튼|목록과 검색|영상 재생|
|---|---|---|
|방향키 / 스틱|상하 선택, 좌우 탭 이동, 자판 탐색|좌우 기본 10초 이동, 아래 조작창 표시, 조작창에서 항목 이동|
|A|확인, 재생, 글자 입력|조작창을 닫은 상태에서 일시정지·재개, 창 안에서는 선택|
|B|취소, 뒤로|메뉴나 조작창부터 닫고 영상 종료|
|X|검색, 자판에서 추천어|화질|
|Y|즐겨찾기, 자판에서 한 글자 삭제|속도|
|L1 / R1|목록 탐색|이전 / 다음 영상|
|L2 / R2|탭 이동|30초 뒤로 / 앞으로|
|START|영상 옵션, 자판에서 검색 실행|옵션|
|SELECT|대기열|시각 표시|
|START + SELECT|앱 종료|앱 종료|

실시간 방송은 탐색이 제한됩니다. [ROCKNIX SDL DB](https://github.com/ROCKNIX/distribution/blob/next/projects/ROCKNIX/packages/apps/gamecontrollerdb/config/gamecontrollerdb.txt)와 [PortMaster DB](https://github.com/PortsMaster/PortMaster-GUI/blob/main/PortMaster/gamecontrollerdb.txt)의 OpenSimHardware OSH PB 설정을 대조했습니다. USB 1209:3100 장치를 우선 선택하고 실제 SDL GUID로 매핑합니다. A/B/X/Y는 b0/1/2/3, L1/R1은 b4/5, START/SELECT는 b6/7, L2/R2는 b10/11, 방향키는 hat 0입니다. 다른 장치는 SDL 기본 설정을 따릅니다.

## 계정

로그인 없이 검색할 수 있습니다. **설정 → 계정 → YouTube 로그인**에서 코드를 받고 휴대폰이나 PC에서 [기기 인증 페이지](https://yt.be/activate)를 열어 연결할 계정과 권한을 확인하세요. 비밀번호를 게임기에 입력하지 마세요. 로그인 코드는 로그에 남기지 않습니다. 토큰은 SD 카드의 pilastube/oauth_token.json에 암호화 없이 저장됩니다. 카드 공유 전 로그아웃하고 토큰과 기록을 삭제하세요. 인증 코드 발급까지 확인했습니다. Google 승인, 구독 및 기록 동기화는 미검증이며 서비스 변경으로 제한될 수 있습니다.

## 성능과 호환성

- RK3326 / ARM64 / 1GB / 640×480 기준입니다. 화면 비율을 유지하고 남는 공간은 검정으로 채웁니다. 기본 360p, 선택 240p·360p·480p입니다. 480p 재생 부하와 H.264 강제 선택 시 일부 영상의 재생 실패가 보고되어 360p + Auto를 권장합니다. 코덱 Auto 기본, 출력 최대 30fps, 영상 디코더 2스레드, 프레임 대기열 3장, 기본 검색 8개입니다. 하드웨어 가속을 보장하지 않습니다.
- 시스템에 Python 3.9 이상과 ssl·ctypes, glibc, zlib, SDL2 및 SDL2_ttf가 필요합니다. 썸네일에는 SDL2_image가 필요합니다. Python 및 SDL 네이티브 라이브러리는 포함하지 않습니다. 런처는 /storage/.config/PortMaster/control.txt를 먼저 확인합니다.
- 실행 환경은 ARM64 yt-dlp 단일 실행 파일, QuickJS, FFmpeg 및 상주 엔진용 Python zipapp으로 구성합니다. 중복 Node.js와 별도 onedir yt-dlp 런타임은 배포하지 않습니다. `runtime-manifest.json`에 파일별 SHA-256이 있습니다. 라이선스 고지는 유지합니다.
- UI와 검색, 계정 화면은 한국어 중심이며 일부 고급 메뉴와 오류 문구는 영어입니다. [갈무리 2.40.3](https://github.com/quiple/galmuri)와 [나눔고딕](https://github.com/google/fonts/tree/main/ofl/nanumgothic)은 SIL OFL입니다. 폰트·PySDL2·각 실행 파일의 고지는 pilastube 폴더에 있습니다. [FFmpeg 빌드 소스](https://johnvansickle.com/ffmpeg/old-releases/), [FFmpeg 원본](https://ffmpeg.org/releases/ffmpeg-7.0.2.tar.xz), [yt-dlp 배포판 라이선스](https://github.com/yt-dlp/yt-dlp#license)도 참고하세요.

## v2.1.2 · 실기 최적화

- 검은 화면 영역, 목록 스크롤 및 재생 중 UI 표시 개선.
- visionOS 추출 경로와 상주 Python 엔진, 기존 추출 경로 및 메모리 내 캐시 유지. 재생 버튼을 누르기 전에는 영상 메타데이터를 선행 요청하지 않습니다.
- 상주 엔진 메타데이터 추출 3.62~10.47초 사례를 확인했습니다. 첫 프레임까지의 시간이 아니며 영상과 네트워크마다 달라집니다.
- 기본 화질 360p, 코덱 Auto. 이전 설정은 유지되므로 기존 설치는 설정에서 Auto를 선택하세요.
- 기존 앱의 리소스 보호 설정을 실기 소스 그대로 유지했습니다. 실행 중 수동 변경한 메모리 제한은 배포 기본값으로 간주하지 않습니다.
- 상주 엔진 스트림 검사 및 기존 추출 경로 복귀 코드 포함. 모든 서버 오류 해결을 보장하지 않습니다.

이 버전의 설치 ZIP에는 전체 실행 파일이 포함됩니다. 소스 재빌드용 런타임 ZIP을 별도로 설치할 필요는 없습니다.


## 경량 배포 변경 사항

- 기존 2.1.0에 포함된 두 Node.js 사본과 추가 yt-dlp 런타임을 제거했습니다. 기존 번들 QuickJS와 단일 yt-dlp 실행 파일을 공유합니다.
- 상주 엔진, visionOS 추출, UI 및 캐시 로직은 유지됩니다. 콜드 폴백의 속도 및 QuickJS 호환성은 실기에서 재검증이 필요합니다.
- 기존 2.1.0에서 덮어쓰는 경우 앱 종료 및 백업 후 `pilastube/node`와 `pilastube/yt-fast-runtime/`만 삭제하면 남은 구형 런타임 공간도 회수할 수 있습니다. 개인 데이터와 다른 포트 게임은 삭제하지 마세요.

## 문제 해결

**화면 또는 UI가 잘리는 경우 (RG351V):** 일부 ROCKNIX 환경에서 프레임버퍼의 가상 크기 640×960을 실제 패널 크기로 잘못 읽습니다. v2.1.2 설치 ZIP을 SD 카드에 직접 푼 경우, 앱을 종료하고 `ports/pilastube/device.txt` 파일 맨 아래에 다음 줄을 추가한 뒤 실행하세요. SSH 자동 설치 명령은 이 설정을 이미 적용합니다.

```ini
# ---- user overrides
force_screen_width=640
force_screen_height=480
ui_scale=1.0
scale_mode=fit
```

기존 설정 파일과 계정 정보는 삭제할 필요가 없습니다. `main` 소스에는 RG351V 화면 크기 자동 감지 수정도 반영되어 있지만, 기존 v2.1.2 ZIP 자체는 변경하지 않았습니다.

|증상|확인할 내용|
|---|---|
|Ports에 없음|QWER TUBE.sh 경로와 중복 폴더를 확인하고 게임 목록을 갱신합니다.|
|바로 메뉴로 돌아옴|pilastube/logs/simple.txt와 detailed.txt 마지막 줄을 확인합니다. Python, SDL2_ttf, 실행 권한, 저장 공간을 확인하세요.|
|검색이나 재생 실패|기기 시간과 Wi-Fi를 확인하고 설정의 네트워크 메뉴에서 yt-dlp를 업데이트하세요. 다른 공개 영상도 시험하세요. 403 오류가 발생하면 360p 및 코덱 Auto인지 확인하세요.|
|소리 끊김·발열|X에서 240p로 낮추고 Y에서 1배속으로 재생하세요. 기기 음량과 오디오 출력도 확인합니다.|
|버튼 반응 없음|외부 패드를 분리하고 재시작합니다. detailed.txt에서 pad GUID와 RG351V mapping result를 확인합니다.|
|로그인 실패|기기 시간을 맞추고 코드를 새로 발급하세요. 계정 기능 없이도 검색을 사용할 수 있습니다.|

로그에는 검색어와 영상 주소 등이 포함될 수 있으므로 그대로 공개하지 마세요.

## 소스와 테스트

[수정 소스](https://github.com/YeNa-929/rg351v-youtube/tree/v2.1.2)에서 python tests.py로 한글 조합·화질 제한·음성 트랙·패드 매핑을 검사합니다. SDL2와 SDL2_ttf가 있는 환경에서 python tests.py --sdl로 가상 렌더링, 테마 변경·취소·저장, 게임패드 입력을 테스트합니다. python package.py는 Git HEAD에서 설치 ZIP과 SHA-256 파일을 생성합니다. Python 앱이므로 별도 네이티브 컴파일은 필요 없습니다. 런타임 ZIP을 내려받을 때 GitHub CLI가 필요합니다. 로컬 런타임 ZIP이 있다면 `python package.py dist /path/to/QWER-TUBE-runtime-v2.1.2.zip`으로 재빌드할 수 있습니다.
