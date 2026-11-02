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
Esc 경고 해제 및 종료 리포트를 지원합니다. 새 측정마다 기준을 다시 잡습니다.

## DHub Ubuntu VM 배포 (Docker Compose)

VM에 Docker Engine과 Compose 플러그인이 설치되어 있어야 합니다.
VS Code Remote-SSH로 VM에 연결한 터미널에서 실행합니다.

```bash
git clone --branch deploy/web https://github.com/Hwuguton/DevDay_POSI-SEE.git
cd DevDay_POSI-SEE
docker compose up -d --build
docker compose ps
curl -f http://localhost:8000/health
```

DHub VM 상세 화면에서 서비스 포트를 **8000**으로 저장하고 제공된 **HTTPS 앱 주소**로 접속합니다.
컨테이너는 `0.0.0.0:8000`에서 서비스하며 재부팅 후 다시 시작합니다.
이 저장소는 정적 파일만 제공하므로 VM으로 카메라 영상이나 리포트를 업로드하지 않습니다.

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
  나쁜 자세가 3초 지속되면 현재 페이지에 경고를 표시하고, 바른 자세를 2초 유지하면 해제합니다.
- 다른 탭으로 이동하면 자동으로 일시정지됩니다. 돌아온 뒤 **측정 재개**를 누르세요.
- 사람이 10초 이상 보이지 않으면 자리 비움으로 집계하고, 감지되지 않는 시간은 점수에서 제외합니다.
- **측정 종료 · 리포트 보기**를 눌러 리포트를 확인합니다. 탭을 닫을 때는 팝업을 띄울 수 없으며,
  가능한 경우 마지막 리포트를 브라우저에 저장합니다. 중요한 기록은 종료 버튼으로 마무리하세요.
- 마지막 리포트와 민감도는 현재 기기의 브라우저 localStorage에 저장합니다. 쿠키/사이트 데이터 삭제 시 지워지며,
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
