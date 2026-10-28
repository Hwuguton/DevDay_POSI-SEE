"""기본 설정값과 기준 자세 저장/불러오기.

MVP는 PRD 기본값(민감도 보통, 대기 5초, 제어 강도 낮음, 긴급 정지 Esc)으로 동작한다.
설정 화면(P1)이 붙으면 이 값들을 settings.json에서 덮어쓰면 된다.
"""
import json
import os
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

APP_NAME = "POSI-SEE"

# 자세 판단 (PRD 6절 제안값)
ENTER_DEVIATION = 0.15     # 기준 대비 나쁜 방향 15% 이상 → 나쁜 자세 진입
EXIT_DEVIATION = 0.10      # 10% 이내로 돌아와야 정상 복귀
SMOOTHING_FRAMES = 5       # 최근 N프레임 평균으로 판단
MIN_VISIBILITY = 0.5       # 코·귀·어깨 visibility 최소값 (팀 테스트로 조정)
MIN_SHOULDER_PX = 40       # 어깨 너비가 이보다 작으면 감지 실패

# 지속 시간 (초)
WARN_DELAY = 5.0           # 나쁜 자세 지속 → 개입
RECOVER_TIME = 1.0         # 정상 연속 유지 → 개입 중지 / 타이머 초기화
FAIL_RESET_TIME = 3.0      # 대기 중 감지 실패가 이보다 길면 타이머 초기화
CALIBRATION_TIME = 3.0     # 기준 자세 측정 시간
FRAME_TIMEOUT = 1.0        # 이 시간 동안 프레임이 없으면 웹캠 끊김으로 보고 감지 실패

# 화면 제어 방식: "lock" = 화면 잠금(Esc 외 모든 키보드·마우스 입력 차단), "scroll" = 강제 스크롤
INTERVENTION = "lock"

# 강제 스크롤 (INTERVENTION = "scroll"일 때, 강도 낮음)
SCROLL_DELTA = -120        # 휠 한 칸 아래로
SCROLL_INTERVAL_MS = 300

# 웹캠
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480


def resource_path(rel: str) -> Path:
    """PyInstaller 번들과 소스 실행 모두에서 동작하는 리소스 경로."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / rel


MODEL_PATH = resource_path("models/pose_landmarker_lite.task")


def data_dir() -> Path:
    root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    d = root / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class Baseline:
    neck_ratio: float
    face_ratio: float


def baseline_file() -> Path:
    return data_dir() / "baseline.json"


def load_baseline() -> Baseline | None:
    try:
        data = json.loads(baseline_file().read_text(encoding="utf-8"))
        return Baseline(float(data["neck_ratio"]), float(data["face_ratio"]))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_baseline(b: Baseline) -> None:
    baseline_file().write_text(json.dumps(asdict(b), indent=2), encoding="utf-8")
