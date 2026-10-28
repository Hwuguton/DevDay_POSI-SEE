"""기본 설정값과 기준 자세 저장/불러오기.

MVP는 PRD 기본값(민감도 보통, 대기 3초, 제어 강도 낮음, 긴급 정지 Esc)으로 동작한다.
민감도는 메인 창에서 바꾸며 settings.json에 저장된다.
"""
import json
import os
import sys
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

APP_NAME = "POSI-SEE"

# 자세 판단 — 지표는 모두 기준 자세 대비 변화율
#   A 얼굴 크기 = 눈 사이 거리 ÷ 어깨 폭        (커지면 나쁨: 머리가 앞으로 나옴)
#   B 목 길이   = (어깨 중심 y − 코 y) ÷ 어깨 폭 (줄면 나쁨: 구부정함)
#   C 고개 숙임 = (코 y − 눈 중심 y) ÷ 눈 사이 거리 (커지면 경고 메시지만)
#   D 어깨 기울기 = (왼어깨 y − 오른어깨 y) ÷ 어깨 폭 (기준과의 차이가 커지면 나쁨: 턱 괴기 등 한쪽으로 치우침)
# 민감도별 나쁜 자세 진입 기준 (A 증가율, B 감소율, D 기울기 차이). 초기값이며 테스트 후 조정 예정
SENSITIVITY = {
    "low": (0.20, 0.25, 0.16),
    "normal": (0.15, 0.20, 0.12),
    "high": (0.10, 0.15, 0.08),
}
SENSITIVITY_LABELS = {"low": "낮음", "normal": "보통", "high": "높음"}
DEFAULT_SENSITIVITY = "normal"
FACE_RECOVER = 0.07        # 회복: A가 기준 대비 +7% 이내
NECK_RECOVER = 0.10        #       B가 기준 대비 −10% 이내 (경계선에서 깜빡임 방지)
TILT_RECOVER = 0.06        #       D가 기준과 ±0.06 이내
NOD_DEVIATION = 0.25       # C가 기준 대비 25% 이상 커지면 고개 숙임 경고 메시지 (개입 없음)
# 턱 괴기 (나쁜 자세로 취급 → WARN_DELAY 지속 시 개입)
# 손(손목·검지 중 턱에 가까운 점)과 턱(입 양끝 중심) 거리 ÷ 어깨 폭
CHIN_TOUCH_RATIO = 0.3     # 이 미만이면 턱 괴기
CHIN_RELEASE_RATIO = 0.4   # 이 이상 떨어지면 즉시 해제
SMOOTHING_FRAMES = 10      # 최근 N프레임 이동평균으로 판단
MIN_VISIBILITY = 0.5       # 눈·어깨 visibility 최소값
MIN_SHOULDER_PX = 40       # 어깨 너비가 이보다 작으면 감지 실패

# 지속 시간 (초)
WARN_DELAY = 3.0           # 나쁜 자세 지속 → 개입
RECOVER_TIME = 2.0         # 회복 범위 연속 유지 → 개입 중지 / 타이머 초기화
FAIL_RESET_TIME = 3.0      # 대기 중 감지 실패가 이보다 길면 타이머 초기화
CALIBRATION_TIME = 3.0     # 기준 자세 측정 시간
FRAME_TIMEOUT = 1.0        # 이 시간 동안 프레임이 없으면 웹캠 끊김으로 보고 감지 실패
AWAY_TIME = 10.0           # 사람이 이 시간 이상 안 보이면 자리 비움 (리포트 측정에서 제외)
PRESENT_CONFIRM_TIME = 1.0   # 다시 보일 때 안 보였던 시간만큼(최대 이 값) 연속으로 보여야 복귀 (오검출 무시)

# 게이지·점수: '심각도' = 변화율 ÷ 진입 기준 (A·B 중 큰 값). 1 이상이면 나쁜 자세
GAUGE_MAX_SEVERITY = 1.5     # 게이지 오른쪽 끝 = 진입 기준의 1.5배
SCORE_ZERO_SEVERITY = 2.0    # 기준 자세 100점, 진입 기준의 2배 벗어나면 0점
FLOATING_GAUGE = True        # 시작할 때 상시 게이지 표시 (처음엔 좌측 상단, 이후 옮긴 자리)

# 테스트 모드: 미리보기 위에 A·B·C·D 수치 표시. `python run.py --debug` 또는 POSISEE_DEBUG=1
SHOW_READOUT = "--debug" in sys.argv or os.environ.get("POSISEE_DEBUG") == "1"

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
    root = Path(os.environ.get("APPDATA", Path.home()))
    d = root / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class Baseline:
    face_ratio: float   # A
    neck_ratio: float   # B
    nod_ratio: float    # C
    tilt_ratio: float = 0.0   # D (예전 기준 파일엔 없음 → 0 = 수평으로 간주)


def baseline_file() -> Path:
    return data_dir() / "baseline.json"


def load_baseline() -> Baseline | None:
    try:
        data = json.loads(baseline_file().read_text(encoding="utf-8"))
        # 예전 형식(귀 기준, nod_ratio 없음)은 KeyError → 다시 측정
        return Baseline(float(data["face_ratio"]), float(data["neck_ratio"]), float(data["nod_ratio"]),
                        float(data.get("tilt_ratio", 0.0)))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_baseline(b: Baseline) -> None:
    baseline_file().write_text(json.dumps(asdict(b), indent=2), encoding="utf-8")


def settings_file() -> Path:
    return data_dir() / "settings.json"


def load_sensitivity() -> str:
    try:
        level = json.loads(settings_file().read_text(encoding="utf-8"))["sensitivity"]
    except (OSError, ValueError, KeyError, TypeError):
        return DEFAULT_SENSITIVITY
    return level if level in SENSITIVITY else DEFAULT_SENSITIVITY


def save_sensitivity(level: str) -> None:
    settings_file().write_text(json.dumps({"sensitivity": level}), encoding="utf-8")


def gauge_pos_file() -> Path:
    return data_dir() / "gauge_pos.json"


def load_gauge_pos() -> tuple[int, int] | None:
    try:
        data = json.loads(gauge_pos_file().read_text(encoding="utf-8"))
        return int(data["x"]), int(data["y"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_gauge_pos(x: int, y: int) -> None:
    gauge_pos_file().write_text(json.dumps({"x": x, "y": y}), encoding="utf-8")


def append_report(summary: dict) -> None:
    """종료 리포트를 reports.jsonl에 한 줄씩 쌓는다."""
    line = json.dumps({"date": datetime.now().isoformat(timespec="seconds"), **summary}, ensure_ascii=False)
    with (data_dir() / "reports.jsonl").open("a", encoding="utf-8") as f:
        f.write(line + "\n")
