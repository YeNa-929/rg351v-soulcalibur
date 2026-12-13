# 소울칼리버 아케이드 · RG351V / ROCKNIX

**[설치 파일 다운로드 · ROM 제외](https://github.com/YeNa-929/rg351v-soulcalibur/raw/refs/heads/main/rg351v-soulcalibur-no-rom.tar.gz)**

RG351V(RK3326)에서 첫 경기까지 확인했습니다. 실행 엔진, EGL 라이브러리, 버튼 설정, 실기 세이브가 포함됩니다. 철권 태그 설치는 필요 없습니다.

## 준비할 ROM

MAME 아케이드 **Soul Calibur (World, SOC12/VER.A2)** 의 `soulclbr.zip`을 준비하세요. 드림캐스트판은 지원하지 않습니다. 기기에 넣을 전체 경로는 아래와 같습니다.

```text
/storage/soulcalibur/soulclbr.zip
```

## 설치와 실행

기존 설치가 있다면 게임을 종료하고 `/storage/soulcalibur/`를 백업하세요. 재설치하면 같은 이름의 설정과 세이브가 덮어써집니다.

1. 다운로드한 `rg351v-soulcalibur-no-rom.tar.gz`를 SFTP로 기기의 `/storage/`에 복사합니다.
2. 기기에 SSH로 접속해 아래 명령을 실행합니다. 기기에서 직접 압축을 풀면 실행 권한과 라이브러리 링크가 유지됩니다.

   ```sh
   tar -xzf /storage/rg351v-soulcalibur-no-rom.tar.gz -C /storage
   ```

3. **`soulclbr.zip`은 이름을 바꾸거나 압축을 풀지 않고** 기기의 `/storage/soulcalibur/` 폴더에 복사합니다.
4. 게임 목록을 갱신하거나 기기를 재시작하고 **Ports → Soul Calibur (Arcade)** 를 실행합니다.
5. Select로 동전을 넣고 Start를 누릅니다.

게임이 시작되지 않으면 `/storage/soulcalibur/rg351v-native/convert.log`를 확인하세요. 실행기가 ROM 내부 파일 9개의 크기와 CRC를 검사합니다. 버전이 다르거나 파일이 빠진 경우 ZIP 이름만 바꿔서는 실행되지 않습니다.

## RG351V 키 배치

공격 3개와 가드 1개를 사용합니다. 공략의 A·B·K·G는 원작의 기술 표기입니다.

| 기기 버튼 | 동작 | 원작 표기 |
|---|---|---|
| 방향키 | 이동 | — |
| Y | 가로 베기 | A |
| X | 세로 베기 | B |
| A | 발차기 | K |
| B | 가드 | G |
| Select | 동전 투입 | — |
| Start | 시작 | — |

**종료** — Select와 Start를 함께 누르고 둘 다 뗀 뒤, 첫 입력부터 2초 안에 한 번 더 함께 누릅니다.

## RG351V 실기 테스트 결과

ROCKNIX에서 월드판으로 **스테이지 1 · 킬릭 대 소피티아**를 진행했습니다.

| 항목 | 결과 |
|---|---|
| 화면 출력 해상도 | 640 × 480 |
| 경기 중 에뮬레이션 속도 | 60.0 FPS |
| 경기 중 화면 출력 | 59.9 FPS |
| 조작 확인 | B 가드, A 발차기 등 경기 화면에서 확인 |
| 종료 후 메뉴 | ROCKNIX 메뉴 복귀 확인 |

경기 중 엔진 로그에서 연속 세 구간에 기록된 수치입니다. 화면 출력에는 반복 프레임이 포함되며 순간적인 지연도 있었습니다. 원본 압축본에 포함된 실기 로그는 재실행하면 갱신될 수 있습니다.

실행 엔진은 [무적풍화륜 E2M](https://github.com/AugenKOR/e2m-releases)의 NS12-E2M을 사용합니다.
