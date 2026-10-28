# POSI-SEE Linux 배포본

이 폴더 전체를 리눅스 PC로 복사하면 됩니다. 원본 Windows 소스와 별도로 실행하는 배포용 사본이며, 모델 파일도 포함되어 있습니다. 원본을 수정해도 이 사본에 자동 반영되지 않습니다.

## 실행 환경

- Ubuntu 22.04/24.04 계열의 x86_64 데스크톱 권장
- Python 3.10–3.12, 웹캠(`/dev/video0`), X11(Xorg) 로그인 세션
- GUI 없는 서버/일반 SSH 세션은 지원하지 않습니다. 웹 서버 배포가 아닌 데스크톱 앱입니다.
- Wayland는 시스템 전체 입력 잠금을 지원하지 않아 실행 스크립트에서 차단합니다. 로그인 화면에서 Xorg 세션을 선택하세요.

## 설치 및 실행

Ubuntu/Debian의 시스템 패키지를 먼저 설치합니다.

```bash
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip libgl1 libegl1 libglib2.0-0 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-xinerama0 fonts-noto-cjk
cd Deploy
bash install.sh
bash start.sh
```

다른 Python을 지정하려면 `PYTHON=python3.12 bash install.sh`로 설치하세요. 앱 자체는 sudo 없이 로그인 사용자로 실행합니다. 첫 설치에는 의존성 다운로드를 위한 인터넷 연결이 필요합니다.

1. 바른 자세로 앉아 **기준 자세 저장**을 누릅니다.
2. 나쁜 자세가 5초 이어지면 경고와 X11 키보드·마우스 입력 잠금이 시작됩니다.
3. 바른 자세를 1초 유지하거나 **Esc**를 누르면 잠금이 풀립니다. 웹캠 감지가 끊겨도 잠금이 해제됩니다.

다른 앱의 입력 grab과 충돌하면 잠금이 실패할 수 있으며 UI에 실패로 표시됩니다. 프로세스가 종료되어 X11 연결이 닫히면 grab도 해제됩니다. Windows의 강제 스크롤 모드는 이 배포본에서 지원하지 않습니다. `posisee/config.py`의 `INTERVENTION = "lock"`을 유지하세요.

기준 자세는 `${XDG_CONFIG_HOME:-~/.config}/POSI-SEE/baseline.json`에 저장됩니다. 카메라 번호는 `posisee/config.py`의 `CAMERA_INDEX`에서 변경합니다. 카메라 접근 오류는 장치 권한과 다른 앱의 카메라 사용 여부를 확인하세요.

## 검증

```bash
.venv/bin/python -m unittest discover -s tests -t .
```

실제 대상 PC에서 웹캠 영상, 기준 자세 저장, 경고, 입력 잠금, Esc 해제, 자세 회복 해제, 카메라 연결 해제 시 잠금 해제를 확인하세요. Windows 환경에서 준비한 배포본이므로 Linux GUI 및 장치 동작은 대상 PC에서 검증해야 합니다.
