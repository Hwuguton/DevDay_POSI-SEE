"""자세 지표 계산, 판정(히스테리시스), 지속 시간 상태 머신.

UI·웹캠과 분리된 순수 로직이라 시간(now)을 주입해 단위 테스트할 수 있다.
"""
from collections import deque
from dataclasses import dataclass
from enum import Enum
import math

from . import config
from .config import Baseline

# MediaPipe Pose 랜드마크 인덱스
NOSE, LEFT_EAR, RIGHT_EAR, LEFT_SHOULDER, RIGHT_SHOULDER = 0, 7, 8, 11, 12
KEYPOINTS = (NOSE, LEFT_EAR, RIGHT_EAR, LEFT_SHOULDER, RIGHT_SHOULDER)


@dataclass
class Metrics:
    neck_ratio: float   # (어깨 중점 y − 코·양 귀 중점 y) ÷ 어깨 너비. 감소 = 나쁨
    face_ratio: float   # 양 귀 거리 ÷ 어깨 너비. 증가 = 나쁨


def compute_metrics(landmarks, width: int, height: int) -> Metrics | None:
    """정규화 좌표 랜드마크 → 지표. 신뢰도가 낮거나 계산 불가면 None(감지 실패)."""
    if landmarks is None or len(landmarks) <= RIGHT_SHOULDER:
        return None
    pts = {}
    for i in KEYPOINTS:
        lm = landmarks[i]
        vis = getattr(lm, "visibility", 1.0)
        if vis is None or vis < config.MIN_VISIBILITY:
            return None
        pts[i] = (lm.x * width, lm.y * height)

    ls, rs = pts[LEFT_SHOULDER], pts[RIGHT_SHOULDER]
    shoulder_w = math.dist(ls, rs)
    if shoulder_w < config.MIN_SHOULDER_PX:
        return None
    head_y = (pts[NOSE][1] + pts[LEFT_EAR][1] + pts[RIGHT_EAR][1]) / 3
    shoulder_y = (ls[1] + rs[1]) / 2
    return Metrics(
        neck_ratio=(shoulder_y - head_y) / shoulder_w,
        face_ratio=math.dist(pts[LEFT_EAR], pts[RIGHT_EAR]) / shoulder_w,
    )


class Smoother:
    """최근 N프레임 평균. 감지 실패 시 reset()으로 비운다."""

    def __init__(self, n: int = config.SMOOTHING_FRAMES):
        self._buf: deque[Metrics] = deque(maxlen=n)

    def reset(self):
        self._buf.clear()

    def add(self, m: Metrics) -> Metrics:
        self._buf.append(m)
        k = len(self._buf)
        return Metrics(sum(x.neck_ratio for x in self._buf) / k,
                       sum(x.face_ratio for x in self._buf) / k)


class Reading(Enum):
    GOOD = "good"         # 정상: 10% 미만
    CAUTION = "caution"   # 주의: 10% 이상 → WARN_DELAY(5초) 지속 시 개입
    BAD = "bad"           # 경고: 15% 이상 → SEVERE_DELAY(3초) 지속 시 개입
    NONE = "none"         # 감지 실패


def deviations(m: Metrics, base: Baseline) -> tuple[float, float]:
    """나쁜 방향으로 벗어난 비율(양수 = 나쁨)."""
    neck = (base.neck_ratio - m.neck_ratio) / base.neck_ratio if base.neck_ratio else 0.0
    face = (m.face_ratio - base.face_ratio) / base.face_ratio if base.face_ratio else 0.0
    return neck, face


def classify(m: Metrics, base: Baseline) -> Reading:
    """게이지 구간과 같은 기준으로 판정. 경계 근처 깜빡임은 Monitor의 지속 시간 규칙이 흡수한다."""
    worst = max(deviations(m, base))
    if worst >= config.WARNING_DEVIATION:
        return Reading.BAD
    if worst >= config.CAUTION_DEVIATION:
        return Reading.CAUTION
    return Reading.GOOD


class Phase(Enum):
    NORMAL = "정상"
    SUSPECT = "주의"
    INTERVENING = "개입"


class Monitor:
    """PRD 6절 '지속 시간 및 상태 전이 규칙'의 구현.

    주의(10%~)가 warn_delay(5초), 또는 그중 경고(15%~)가 severe_delay(3초) 이어지면 개입한다.
    """

    def __init__(self, warn_delay=config.WARN_DELAY, severe_delay=config.SEVERE_DELAY,
                 recover=config.RECOVER_TIME, fail_reset=config.FAIL_RESET_TIME):
        self.warn_delay, self.severe_delay = warn_delay, severe_delay
        self.recover, self.fail_reset = recover, fail_reset
        self.reset()

    def reset(self):
        self.phase = Phase.NORMAL
        self.bad_elapsed = 0.0     # 주의 이상 자세 타이머 (감지 실패 중엔 멈춤)
        self.severe_elapsed = 0.0  # 그중 경고 구간에 있던 시간
        self.severe = False        # 마지막 판정이 경고 구간인지
        self.good_streak = 0.0     # 연속 정상 시간
        self.fail_streak = 0.0     # 연속 감지 실패 시간
        self.detected = True
        self._last = None

    @property
    def intervening(self) -> bool:
        return self.phase is Phase.INTERVENING

    @property
    def time_left(self) -> float:
        """개입까지 남은 시간 (SUSPECT일 때 의미 있음)."""
        left = self.warn_delay - self.bad_elapsed
        if self.severe:
            left = min(left, self.severe_delay - self.severe_elapsed)
        return max(0.0, left)

    def update(self, reading: Reading, now: float) -> Phase:
        dt = 0.0 if self._last is None else max(0.0, now - self._last)
        self._last = now
        self.detected = reading is not Reading.NONE
        self.severe = reading is Reading.BAD

        if reading is Reading.NONE:
            self.good_streak = 0.0
            self.fail_streak += dt
            if self.phase is Phase.INTERVENING:
                self._to_normal()                       # 개입 중 감지 실패 → 즉시 중지
            elif self.phase is Phase.SUSPECT and self.fail_streak > self.fail_reset:
                self._to_normal()                       # 3초 넘는 실패 → 타이머 초기화
            return self.phase

        self.fail_streak = 0.0

        if reading in (Reading.CAUTION, Reading.BAD):
            self.good_streak = 0.0
            if self.phase is Phase.NORMAL:
                self.phase = Phase.SUSPECT
                self.bad_elapsed = self.severe_elapsed = 0.0
            elif self.phase is Phase.SUSPECT:
                self.bad_elapsed += dt
                if reading is Reading.BAD:
                    self.severe_elapsed += dt
            if self.phase is Phase.SUSPECT and (self.bad_elapsed >= self.warn_delay
                                                or self.severe_elapsed >= self.severe_delay):
                self.phase = Phase.INTERVENING
            return self.phase

        # GOOD
        if self.phase is Phase.NORMAL:
            return self.phase
        self.good_streak += dt
        if self.phase is Phase.SUSPECT:
            self.bad_elapsed += dt                      # 짧은 정상은 무시: 타이머 유지
        if self.good_streak >= self.recover:
            self._to_normal()
        return self.phase

    def _to_normal(self):
        self.phase = Phase.NORMAL
        self.bad_elapsed = self.severe_elapsed = 0.0
        self.good_streak = 0.0
