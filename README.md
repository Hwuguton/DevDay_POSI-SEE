# DevDay_POSI-SEE
DevDay 출품 자세교정 프로그램 POSI-SEE

## MVP

웹캠으로 거북목 자세를 감지하고, 나쁜 자세가 5초 이어지면 경고 오버레이를 띄우고 화면을 잠가(키보드·마우스 차단) 자세를 바로잡게 하는 Windows 프로그램. 범위와 규칙은 [POSI-SEE PRD.md](POSI-SEE%20PRD.md) 참고 (P0 기능만 구현).

### 실행

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

1. 바른 자세로 앉아 얼굴과 양 어깨가 보이게 한 뒤 **기준 자세 저장** (3초 측정, `%APPDATA%\POSI-SEE\baseline.json`에 저장되어 재실행 후 유지)
2. 고개를 숙이거나 앞으로 빼고 5초 유지 → 경고 오버레이 + 화면 잠금 (Esc 외 모든 키보드·마우스 입력 차단)
3. 바른 자세로 1초 유지 → 잠금 자동 해제. **Esc**(어느 창에서든) 긴급 정지, **일시정지** 버튼으로 감시 중단

잠금 중에도 Esc와 Ctrl+Alt+Del은 항상 동작하고, 사람이 안 보이거나 웹캠이 끊기면 즉시 풀립니다. 예전 방식(강제 스크롤)을 쓰려면 `config.py`의 `INTERVENTION`을 `"scroll"`로 바꾸면 됩니다.

### 구조

| 파일 | 역할 |
| --- | --- |
| `posisee/config.py` | 기본값(임계 15%/10%, 대기 5초 등), 기준 자세 저장 |
| `posisee/posture.py` | 목 길이·얼굴 크기 비율, 히스테리시스 판정, 상태 머신(정상→의심→개입) |
| `posisee/camera.py` | OpenCV 웹캠 + MediaPipe Pose Landmarker 스레드 |
| `posisee/winctl.py` | 화면 잠금(저수준 입력 훅, Esc 통과), 대상 창 스크롤, 전역 Esc 감지 |
| `posisee/overlay.py` | 포커스·클릭을 가져가지 않는 최상단 경고 오버레이 |
| `posisee/app.py` | 메인 창과 감시 흐름 |

임계값 같은 수치는 PRD의 미결정 사항이라 `config.py` 한 곳에서 바꾸면 됩니다.

### 테스트 / 빌드

```bash
.venv\Scripts\python -m unittest discover -s tests -t .
```

```bash
build.bat
```

`build.bat`는 PyInstaller로 `dist\POSI-SEE.exe` 단일 파일을 만듭니다.
