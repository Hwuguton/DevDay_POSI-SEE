# POSI-SEE 웹 배포

`deploy/web` 브랜치는 DHub Ubuntu VM에서 서비스할 수 있는 정적 웹 버전입니다.
브라우저에서 MediaPipe로 자세를 분석하므로 서버에 Python, OpenCV, PySide6 또는 GPU가 필요하지 않습니다.
기존 Windows 앱은 `python run.py`로 계속 실행할 수 있습니다.

## 로컬 실행

저장소 루트에서 실행합니다.

```bash
python -m http.server 8000 --bind 127.0.0.1 --directory web
```

브라우저에서 `http://localhost:8000`으로 접속합니다. 카메라를 허용하고 얼굴과 양 어깨를 보여 주세요.
바른 자세를 3초 유지하면 기준을 설정하고 측정합니다. 민감도 변경, 기준 재측정, 일시정지,
Esc 경고 해제 및 종료 리포트를 지원합니다. 기준 자세는 이 브라우저에 저장하며 다음 측정에서 다시 사용합니다.
카메라 위치나 앉는 위치가 바뀌면 **기준 자세 다시 측정**을 누르세요.

### Windows 앱과 비슷하게 사용하는 기능

- 노트북 화면 높이에 맞춰 제목·버튼·카메라 영역을 조정하며, 좁은 화면에서는 세로 배치로 전환합니다.
- 현재 자세는 상시 게이지와 같은 정상·주의·나쁜 자세 3색 구간과 위치 표시로 보여 줍니다.
- **턱 괴기**는 나쁜 자세로 경고하지만 50점으로 환산하지 않습니다. 점수·유지율·자세 측정 시간과
  원인 비율에서는 제외하고, **자리 비움**과 함께 별도 시간으로 화면과 종료 리포트에 표시합니다.

- 나쁜 자세가 3초 지속되면 화면 가장자리에 빨간 테두리, 어두운 배경과 상단 빨간 경고 배너가 표시됩니다.
  경고 중에는 현재 페이지의 배경 조작이 차단되며, 바른 자세를 2초 유지하거나 **Esc / 경고 해제**로 해제합니다.
  감지 실패, 일시정지, 기준 재측정, 종료 시에도 경고가 해제됩니다.
- **상시 게이지**는 현재 페이지 왼쪽 위에 표시됩니다. 끌어서 옮길 수 있으며 위치와 표시 설정을 저장합니다.
  정상(초록), 주의(노랑), 나쁜 자세(빨강) 구간과 현재 위치, 점수를 표시합니다.
- **전체 화면**으로 브라우저 표시 영역을 넓힐 수 있습니다. 브라우저에 따라 Esc를 누르면 전체 화면도 종료됩니다.
- **자세 수치 · 특징점 표시**를 켜면 미리보기에 얼굴·어깨·손 특징점과 A/B/C/D 현재값·기준값, 손-턱 거리를 표시합니다.
- 턱 괴기, 고개 숙임 안내, 민감도 변경, 10프레임 평활화, 자리 비움과 복귀 확인 및 종료 리포트를 지원합니다.

## DHub Ubuntu VM 배포 (Docker Compose)

VM에 Docker Engine과 Compose 플러그인이 설치되어 있어야 합니다.
아래 명령은 **VS Code Remote-SSH로 접속한 Ubuntu VM 터미널**에서 실행합니다.
로컬 Windows 터미널에서 실행하면 VM에 배포되지 않습니다.

### 1. VM에서 웹 서버 실행

처음 저장소를 받는 경우:

```bash
git clone --branch deploy/web https://github.com/Hwuguton/DevDay_POSI-SEE.git
cd DevDay_POSI-SEE
docker compose up -d --build
docker compose ps
curl -f http://localhost:8000/health
```

이미 VM에 저장소가 있다면 해당 폴더에서 실행합니다.

```bash
cd DevDay_POSI-SEE
git fetch origin
git switch deploy/web
git pull --ff-only origin deploy/web
docker compose up -d --build
docker compose ps
curl -f http://localhost:8000/health
```

`curl` 결과가 `ok`이면 VM 내부에서 웹 서버가 실행 중입니다.
컨테이너는 `0.0.0.0:8000`에서 서비스하며 재부팅 후 다시 시작합니다.
이 저장소는 정적 파일만 제공하므로 VM으로 카메라 영상이나 리포트를 업로드하지 않습니다.

### 2. DHub 앱 화면에서 포트 저장

1. DHub에서 해당 VM의 상세 화면을 엽니다.
2. **앱 → 웹** 영역의 **포트** 입력란에 `8000`을 입력합니다.
3. 오른쪽 **저장** 버튼을 눌러 적용합니다. 이미 `8000`으로 저장돼 있다면 그대로 사용합니다.
4. 왼쪽에 표시된 `https://…apps.dauai.org` 주소를 복사해 브라우저에서 엽니다.

웹 주소 끝에 `:8000`을 붙이지 않습니다. DHub가 HTTPS 앱 주소를 VM의 8000번 포트로 연결합니다.
코드에 DHub 도메인을 별도로 입력할 필요는 없습니다.

### 3. 카메라와 리포트 확인

1. HTTPS 앱 주소에서 **카메라 시작**을 누르고 카메라 권한을 허용합니다.
2. 바른 자세로 3초간 기준 자세를 측정합니다.
3. 자세 상태와 점수가 표시되는지 확인합니다.
4. **측정 종료 · 리포트 보기**를 눌러 결과를 확인합니다.

카메라는 접속한 사용자의 기기에서 사용합니다. VM에 웹캠을 연결할 필요가 없습니다.

### 접속이 안 될 때

- `docker: command not found` 또는 Compose 명령 오류: VM에 Docker Engine과 Compose 플러그인이 설치됐는지 확인합니다.
  Docker를 설치하지 않고 확인하려면 아래 **Docker 없이 실행** 방법을 사용할 수 있습니다.
- 앱 주소에서 오류가 표시됨: `docker compose ps`와 `docker compose logs --tail=100 web`으로 실행 상태를 확인하고,
  DHub 포트가 `8000`으로 저장됐는지 확인합니다.
- 카메라를 사용할 수 없음: HTTPS 앱 주소로 접속했는지, 브라우저의 카메라 권한을 허용했는지 확인합니다.
- 모델 준비 단계에서 실패: 접속한 기기에서 jsDelivr와 Google Storage에 접근할 수 있는지 확인합니다.

### Docker 없이 실행

단기 배포 확인용으로 저장소 루트에서 실행할 수 있습니다.
프로젝트 전체 대신 `web` 폴더만 노출합니다.

```bash
nohup python3 -m http.server 8000 --bind 0.0.0.0 --directory web > ~/posisee-web.log 2>&1 &
```

이 방식은 VM 재부팅 후 자동으로 시작되지 않습니다. 지속 운영에는 Compose 구성을 사용하세요.

### 업데이트 / 로그 / 중지

```bash
git switch deploy/web
git pull --ff-only origin deploy/web
docker compose up -d --build
docker compose logs --tail=100 web
```

```bash
docker compose down
```

## 웹 버전의 동작 범위

- 카메라는 HTTPS 또는 `localhost`에서만 사용할 수 있습니다. VM IP의 일반 HTTP 주소로는 카메라가 동작하지 않습니다.
- 모델과 WASM을 Google Storage 및 jsDelivr에서 내려받습니다. 최초 접속에는 인터넷 연결이 필요합니다.
  MediaPipe JS와 WASM 버전은 `0.10.32`로 맞추었습니다.
- 영상은 브라우저 메모리에서만 분석합니다. 서버에 저장하거나 전송하지 않습니다.
- 브라우저 특성상 Windows 전체 입력 차단과 다른 앱 위의 상시 게이지는 지원하지 않습니다.
  빨간 경고 테두리와 상시 게이지는 현재 웹 페이지 안에서만 표시됩니다.
- 다른 탭으로 이동하면 자동으로 일시정지됩니다. 돌아온 뒤 **측정 재개**를 누르세요.
- 사람이 10초 이상 보이지 않으면 자리 비움으로 집계하고, 감지되지 않는 시간은 점수에서 제외합니다.
- **측정 종료 · 리포트 보기**를 눌러 리포트를 확인합니다. 탭을 닫을 때는 팝업을 띄울 수 없으며,
  가능한 경우 마지막 리포트를 브라우저에 저장합니다. 중요한 기록은 종료 버튼으로 마무리하세요.
- 마지막 리포트, 기준 자세, 민감도, 상시 게이지 위치·표시 설정은 현재 기기의 브라우저 localStorage에 저장합니다. 쿠키/사이트 데이터 삭제 시 지워지며,
  저장이 차단된 환경에서도 리포트 JSON 다운로드는 가능합니다. 기기 간 동기화나 사용자 계정은 없습니다.
- 리포트에는 유지율, 평균 점수, 경고 횟수, 복귀 시간, 측정 시간, 자리 비움, 원인 분석 및 개선 가이드를 표시합니다.
  시간별 점수 그래프와 `SESSION SUMMARY`는 표시하지 않습니다.

## 검증

Node.js가 있는 개발 환경에서:

```bash
node --test web/tests/*.test.js
node --check web/app.js
```

MediaPipe API 참고: https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/web_js
