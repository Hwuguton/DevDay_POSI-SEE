# DevDay_POSI-SEE
DevDay 출품 자세교정 프로그램 POSI-SEE

## 클라우드 웹 버전

`deploy/web` 브랜치의 브라우저 버전과 Ubuntu VM 배포 방법은 [web/README.md](web/README.md)를 참고하세요.
저장소 루트에서 `docker compose up -d --build`로 8000번 포트에 서비스할 수 있습니다.

### 원격 창에서 웹 실행 (VS Code Remote-SSH)

Ubuntu VM에 연결된 **원격 창의 터미널**에서 아래 명령어를 실행하세요.
이미 프로젝트 폴더에 있다면 `cd`는 생략합니다.

```bash
cd ~/DevDay_POSI-SEE
python3 -m http.server 8000 --bind 0.0.0.0 --directory web
```

DHub의 연결 포트를 `8000`으로 설정하고, 제공된 **HTTPS 주소**로 접속하세요.
서버는 터미널에서 `Ctrl+C`로 종료합니다.

터미널을 닫아도 계속 실행하려면 위 Python 명령어 대신 아래 명령어를 사용하세요.

```bash
nohup python3 -m http.server 8000 --bind 0.0.0.0 --directory web > ~/posisee-web.log 2>&1 &
```

`Address already in use` 오류가 나오면 8000번 포트를 사용하는 서버가 있는지 확인합니다.

```bash
ss -ltnp 'sport = :8000'
curl -I http://localhost:8000
```

HTTP 응답이 오면 해당 포트에 서버가 실행 중입니다. 웹 주소로 접속해 POSI-SEE인지 확인하세요.
다른 포트로 실행하려면 아래 명령어를 사용하고 DHub의 연결 포트도 `8001`로 변경하세요.

```bash
python3 -m http.server 8001 --bind 0.0.0.0 --directory web
```

`git pull`은 코드 업데이트 명령어입니다. Docker로 실행하려면 위 Python 명령어 대신
프로젝트 폴더에서 `docker compose up -d --build`를 사용하세요.

## MVP

웹캠으로 거북목 자세를 감지하고, 나쁜 자세가 3초 이어지면 경고 오버레이를 띄우고 화면을 잠가(키보드·마우스 차단) 자세를 바로잡게 하는 Windows 프로그램. 범위와 규칙은 [POSI-SEE PRD.md](POSI-SEE%20PRD.md) 참고 (P0 기능만 구현).

### 실행

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

1. 바른 자세로 앉아 얼굴과 양 어깨가 보이게 합니다. 처음 실행하면 사람이 보이는 즉시 3초간 기준 자세를 측정하고, 이후엔 **기준 자세 저장** 버튼으로 다시 측정합니다 (`%APPDATA%\POSI-SEE\baseline.json`에 저장)
2. 판단 지표 (MediaPipe 코 0 · 눈 2, 5 · 어깨 11, 12, 최근 10프레임 이동평균, 모두 기준값 대비 변화율)
   - **A 얼굴 크기** = 눈 사이 거리 ÷ 어깨 폭 → 기준보다 15% 이상 커지면 나쁜 자세 (머리가 앞으로 나옴)
   - **B 목 길이** = (어깨 중심 y − 코 y) ÷ 어깨 폭 → 기준보다 20% 이상 줄면 나쁜 자세 (구부정함)
   - **C 고개 숙임** = (코 y − 눈 중심 y) ÷ 눈 사이 거리 → 25% 이상 커지면 경고 메시지만 (개입 없음)
   - **D 어깨 기울기** = (왼어깨 y − 오른어깨 y) ÷ 어깨 폭 → 기준과 0.12 이상 차이 나면 나쁜 자세 (턱 괴기 등 한쪽으로 치우침)
3. A·B·D 중 하나라도 넘거나 **턱 괴기**면 **나쁜 자세** → 3초 지속 시 경고 오버레이 + 화면 잠금 (Esc 외 모든 키보드·마우스 입력 차단)
4. A +7% 이내, B −10% 이내, D ±0.06 이내로 **모두** 돌아와 2초 유지 → 잠금 해제. **Esc**(어느 창에서든) 긴급 정지, **일시정지** 버튼으로 감시 중단
   - **턱 괴기** (나쁜 자세): 손(손목 15·16 / 검지 19·20 중 턱에 가장 가까운 점)과 턱(입 양끝 9·10 중심) 거리 ÷ 어깨 폭 < 0.3 (턱을 받치는 손만: 손목이 턱보다 아래, 코보다 위의 점은 제외 — 그냥 손을 든 건 무시). "턱을 괴지 마세요" 메시지와 함께 3초 뒤 잠금, 0.4 이상 떨어지면 턱 괴기 해제. 감지 실패보다 먼저 판단하고, 턱 괴기 동안은 A·B·C·D를 판단하지 않음. 리포트 원인에 턱 괴기 %로 표시
5. **민감도**: 낮음(A 20% / B 25% / D 0.16) · 보통(A 15% / B 20% / D 0.12, 기본) · 높음(A 10% / B 15% / D 0.08). 메인 창에서 바꾸며 `settings.json`에 저장
6. **테스트 모드** (`.venv\Scripts\python run.py --debug`): 웹캠 미리보기 위에 A·B·C·D 현재값, 기준값, 변화율, 손-턱 거리 비율과 상태(정상 / 나쁜 자세 / 감지 실패)를 실시간 표시. 일반 실행에선 숨김
7. 자세 상태는 **게이지 바**(정상/주의/나쁜 자세 구간 + ▲ 현재 위치, 기준 자세 100점)로 표시되고, **상시 게이지**가 다른 창 위에 떠 있습니다 (처음엔 좌측 상단, 끌어서 옮기면 위치 기억, 버튼으로 숨김/표시)
8. 사람이 10초 이상 안 보이면 **자리 비움**으로 표시하고 기록에서 제외 (빈 의자·배경이 잠깐 사람으로 잡히는 오검출은 무시: 안 보였던 시간만큼, 최대 1초 연속으로 보여야 복귀)
9. 프로그램을 닫으면 **자세 리포트**(바른 자세 유지율, 평균 점수, 경고 횟수, 원인별 비율, 자세가 무너지기까지 평균 시간)를 보여 주고 `%APPDATA%\POSI-SEE\reports.jsonl`에 쌓습니다

눈·어깨 visibility가 0.5 미만이면 감지 실패로 보고 개입을 즉시 멈춥니다. 잠금 중에도 Esc와 Ctrl+Alt+Del은 항상 동작합니다. 예전 방식(강제 스크롤)을 쓰려면 `config.py`의 `INTERVENTION`을 `"scroll"`로 바꾸면 됩니다.

### 구조

| 파일 | 역할 |
| --- | --- |
| `posisee/config.py` | 민감도별 기준(A/B/D), 회복 범위, 대기 3초 등 기본값, 기준 자세·설정 저장 |
| `posisee/posture.py` | A·B·C·D 지표, 히스테리시스 판정, 상태 머신(정상→나쁜 자세→개입) |
| `posisee/camera.py` | OpenCV 웹캠 + MediaPipe Pose Landmarker 스레드 |
| `posisee/winctl.py` | 화면 잠금(저수준 입력 훅, Esc 통과), 대상 창 스크롤, 전역 Esc 감지 |
| `posisee/overlay.py` | 포커스·클릭을 가져가지 않는 최상단 경고 오버레이 |
| `posisee/gauge.py` | 자세 게이지 바, 끌어서 옮길 수 있는 상시 게이지 창 |
| `posisee/report.py` | 점수·구간 계산, 세션 기록, 종료 리포트 |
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
