"""자세 지표 계산, 판정(히스테리시스), 지속 시간 상태 머신.

UI·웹캠과 분리된 순수 로직이라 시간(now)을 주입해 단위 테스트할 수 있다.
지표는 어깨 폭(또는 눈 사이 거리)으로 나눈 비율이라 카메라와의 거리가 바뀌어도 유지된다.
"""
from collections import deque
from dataclasses import dataclass
from enum import Enum
import math

from . import config
from .config import Baseline

# MediaPipe Pose 랜드마크 인덱스
NOSE, LEFT_EYE, RIGHT_EYE, LEFT_SHOULDER, RIGHT_SHOULDER = 0, 2, 5, 11, 12
MOUTH_LEFT, MOUTH_RIGHT = 9, 10
LEFT_WRIST, RIGHT_WRIST, LEFT_INDEX, RIGHT_INDEX = 15, 16, 19, 20
KEYPOINTS = (NOSE, LEFT_EYE, RIGHT_EYE, LEFT_SHOULDER, RIGHT_SHOULDER)
VISIBILITY_CHECKED = (LEFT_EYE, RIGHT_EYE, LEFT_SHOULDER, RIGHT_SHOULDER)
HAND_POINTS = (LEFT_WRIST, LEFT_INDEX, RIGHT_WRIST, RIGHT_INDEX)
DRAW_POINTS = KEYPOINTS + (MOUTH_LEFT, MOUTH_RIGHT) + HAND_POINTS


@dataclass
class Metrics:
    face_ratio: float   # A: 눈 사이 거리 ÷ 어깨 폭. 증가 = 머리가 앞으로 나옴
    neck_ratio: float   # B: (어깨 중심 y − 코 y) ÷ 어깨 폭. 감소 = 구부정함
    nod_ratio: float    # C: (코 y − 눈 중심 y) ÷ 눈 사이 거리. 증가 = 고개 숙임
    tilt_ratio: float   # D: (왼어깨 y − 오른어깨 y) ÷ 어깨 폭. 기준과 차이 = 한쪽으로 치우침


def compute_metrics(landmarks, width: int, height: int) -> Metrics | None:
    """정규화 좌표 랜드마크 → 지표. 눈·어깨 신뢰도가 낮거나 계산 불가면 None(감지 실패)."""
    if landmarks is None or len(landmarks) <= RIGHT_SHOULDER:
        return None
    for i in VISIBILITY_CHECKED:
        vis = getattr(landmarks[i], "visibility", 1.0)
        if vis is None or vis < config.MIN_VISIBILITY:
            return None
    pts = {i: (landmarks[i].x * width, landmarks[i].y * height) for i in KEYPOINTS}

    ls, rs = pts[LEFT_SHOULDER], pts[RIGHT_SHOULDER]
    shoulder_w = math.dist(ls, rs)
    eye_d = math.dist(pts[LEFT_EYE], pts[RIGHT_EYE])
    if shoulder_w < config.MIN_SHOULDER_PX or eye_d <= 0:
        return None
    shoulder_y = (ls[1] + rs[1]) / 2
    eye_y = (pts[LEFT_EYE][1] + pts[RIGHT_EYE][1]) / 2
    nose_y = pts[NOSE][1]
    return Metrics(
        face_ratio=eye_d / shoulder_w,
        neck_ratio=(shoulder_y - nose_y) / shoulder_w,
        nod_ratio=(nose_y - eye_y) / eye_d,
        tilt_ratio=(ls[1] - rs[1]) / shoulder_w,
    )


def _visible(lm) -> bool:
    vis = getattr(lm, "visibility", 1.0)
    return vis is not None and vis >= config.MIN_VISIBILITY


def compute_chin_ratio(landmarks, width: int, height: int) -> float | None:
    """손-턱 거리 ÷ 어깨 폭. 판단할 수 없으면 None.

    입·눈은 손에 가려 visibility가 낮아도 위치 추정값을 그대로 쓴다(감지 실패보다 먼저 판단).
    손 점(손목·검지)은 visibility 0.5 이상인 것만, 양손 중 턱에 가장 가까운 점을 쓴다.
    턱을 '받치는' 손만 센다: 손목이 턱보다 아래에 있어야 하고, 코보다 위에 있는 점은 뺀다.
    그냥 손을 들었을 때(손목이 얼굴 높이 이상)나 이마·눈을 만질 때는 포함하지 않는다.
    """
    if landmarks is None or len(landmarks) <= RIGHT_INDEX:
        return None
    if not (_visible(landmarks[LEFT_SHOULDER]) and _visible(landmarks[RIGHT_SHOULDER])):
        return None

    def pt(i):
        return landmarks[i].x * width, landmarks[i].y * height

    shoulder_w = math.dist(pt(LEFT_SHOULDER), pt(RIGHT_SHOULDER))
    if shoulder_w < config.MIN_SHOULDER_PX:
        return None
    ml, mr = pt(MOUTH_LEFT), pt(MOUTH_RIGHT)
    chin = ((ml[0] + mr[0]) / 2, (ml[1] + mr[1]) / 2)
    nose_y = pt(NOSE)[1]
    dists = []
    for wrist, index in ((LEFT_WRIST, LEFT_INDEX), (RIGHT_WRIST, RIGHT_INDEX)):
        if not _visible(landmarks[wrist]) or pt(wrist)[1] <= chin[1]:
            continue   # 손목이 안 보이거나 턱보다 위 → 턱을 받치는 손이 아님
        dists += [math.dist(pt(i), chin) for i in (wrist, index)
                  if _visible(landmarks[i]) and pt(i)[1] >= nose_y]
    return min(dists) / shoulder_w if dists else None


class ChinRest:
    """손-턱 거리 비율 < 0.3이면 턱 괴기, 0.4 이상 떨어지면 즉시 해제 (그 사이는 이전 상태 유지).

    턱 괴기는 나쁜 자세로 취급하고, 그동안 손에 가려진 랜드마크로 A·B·C·D를 판단하지 않는다.
    """

    def __init__(self, touch=config.CHIN_TOUCH_RATIO, release=config.CHIN_RELEASE_RATIO):
        self.touch, self.release = touch, release
        self.touching = False

    def reset(self):
        self.touching = False

    def update(self, ratio: float | None) -> bool:
        if ratio is None or ratio >= self.release:   # 손이 안 보이거나 떨어짐 → 즉시 해제
            self.touching = False
        elif ratio < self.touch:
            self.touching = True
        return self.touching


class Presence:
    """사람이 안 보이기 시작한 시각을 추적해 자리 비움을 판정한다.

    빈 의자나 배경이 한두 프레임 사람으로 잡히는 일이 있어서, 안 보였던 시간만큼
    (최대 PRESENT_CONFIRM_TIME) 연속으로 보여야 돌아온 것으로 친다.
    한 프레임 끊김은 한 프레임 만에, 오래 비운 뒤엔 1초 만에 복귀한다.
    """

    def __init__(self, away_time=config.AWAY_TIME, confirm_time=config.PRESENT_CONFIRM_TIME):
        self.away_time, self.confirm_time = away_time, confirm_time
        self.missing_since: float | None = None
        self._seen_since: float | None = None

    def missing(self, now: float):
        if self.missing_since is None:
            self.missing_since = now
        self._seen_since = None

    def seen(self, now: float) -> bool:
        """사람이 보인 프레임. 돌아온 것으로 확정되면 True (아직 확인 중이면 False)."""
        if self.missing_since is None:
            return True
        if self._seen_since is None:
            self._seen_since = now
        missing_for = self._seen_since - self.missing_since
        return now - self._seen_since >= min(self.confirm_time, missing_for)

    def away(self, now: float) -> bool:
        return self.missing_since is not None and now - self.missing_since >= self.away_time

    def clear(self):
        self.missing_since = self._seen_since = None


class Smoother:
    """최근 N프레임 이동평균. 감지 실패 시 reset()으로 비운다."""

    def __init__(self, n: int = config.SMOOTHING_FRAMES):
        self._buf: deque[Metrics] = deque(maxlen=n)

    def reset(self):
        self._buf.clear()

    def add(self, m: Metrics) -> Metrics:
        self._buf.append(m)
        k = len(self._buf)
        return Metrics(sum(x.face_ratio for x in self._buf) / k,
                       sum(x.neck_ratio for x in self._buf) / k,
                       sum(x.nod_ratio for x in self._buf) / k,
                       sum(x.tilt_ratio for x in self._buf) / k)


def average(samples: list[Metrics]) -> Baseline:
    k = len(samples)
    return Baseline(sum(s.face_ratio for s in samples) / k,
                    sum(s.neck_ratio for s in samples) / k,
                    sum(s.nod_ratio for s in samples) / k,
                    sum(s.tilt_ratio for s in samples) / k)


class Reading(Enum):
    GOOD = "good"
    BAD = "bad"
    NONE = "none"   # 감지 실패


@dataclass
class Changes:
    """기준값 대비 변화율 (부호 그대로: B는 줄면 음수). D만 기준과의 차이(기준이 0 근처라 비율이 무의미)."""
    face: float
    neck: float
    nod: float
    tilt: float = 0.0


def _rate(value: float, base: float) -> float:
    return (value - base) / abs(base) if base else 0.0


def changes(m: Metrics, base: Baseline) -> Changes:
    return Changes(_rate(m.face_ratio, base.face_ratio),
                   _rate(m.neck_ratio, base.neck_ratio),
                   _rate(m.nod_ratio, base.nod_ratio),
                   m.tilt_ratio - base.tilt_ratio)


@dataclass
class Thresholds:
    face: float                           # A 진입: 기준 대비 +face 이상
    neck: float                           # B 진입: 기준 대비 −neck 이하
    tilt: float                           # D 진입: 기준과 차이 ±tilt 이상
    face_recover: float = config.FACE_RECOVER
    neck_recover: float = config.NECK_RECOVER
    tilt_recover: float = config.TILT_RECOVER

    @classmethod
    def for_level(cls, level: str) -> "Thresholds":
        return cls(*config.SENSITIVITY[level])

    def severity(self, c: Changes) -> tuple[float, float, float]:
        """(A, B, D) 나쁜 방향 변화 ÷ 진입 기준. 1 이상이면 그 지표가 기준을 넘음."""
        return max(c.face, 0.0) / self.face, max(-c.neck, 0.0) / self.neck, abs(c.tilt) / self.tilt


def nodding(c: Changes) -> bool:
    """C 보조 지표: 고개 숙임 경고 메시지만 띄운다 (개입 없음)."""
    return c.nod >= config.NOD_DEVIATION


class Classifier:
    """A·B·D 중 하나라도 진입 기준을 넘으면 나쁜 자세. 모두 회복 범위로 돌아와야 정상."""

    def __init__(self, th: Thresholds):
        self.th = th
        self.bad = False

    def reset(self):
        self.bad = False

    def classify(self, c: Changes) -> Reading:
        th = self.th
        if self.bad:
            if c.face <= th.face_recover and c.neck >= -th.neck_recover and abs(c.tilt) <= th.tilt_recover:
                self.bad = False
        elif c.face >= th.face or c.neck <= -th.neck or abs(c.tilt) >= th.tilt:
            self.bad = True
        return Reading.BAD if self.bad else Reading.GOOD


class Phase(Enum):
    NORMAL = "정상"
    SUSPECT = "나쁜 자세"
    INTERVENING = "개입"


class Monitor:
    """PRD 6절 '지속 시간 및 상태 전이 규칙'의 구현."""

    def __init__(self, warn_delay=config.WARN_DELAY, recover=config.RECOVER_TIME,
                 fail_reset=config.FAIL_RESET_TIME):
        self.warn_delay, self.recover, self.fail_reset = warn_delay, recover, fail_reset
        self.reset()

    def reset(self):
        self.phase = Phase.NORMAL
        self.bad_elapsed = 0.0     # 나쁜 자세 타이머 (감지 실패 중엔 멈춤)
        self.good_streak = 0.0     # 연속 정상 시간
        self.fail_streak = 0.0     # 연속 감지 실패 시간
        self.detected = True
        self._last = None

    @property
    def intervening(self) -> bool:
        return self.phase is Phase.INTERVENING

    @property
    def time_left(self) -> float:
        return max(0.0, self.warn_delay - self.bad_elapsed)

    def update(self, reading: Reading, now: float) -> Phase:
        dt = 0.0 if self._last is None else max(0.0, now - self._last)
        self._last = now
        self.detected = reading is not Reading.NONE

        if reading is Reading.NONE:
            self.good_streak = 0.0
            self.fail_streak += dt
            if self.phase is Phase.INTERVENING:
                self._to_normal()                       # 개입 중 감지 실패 → 즉시 중지
            elif self.phase is Phase.SUSPECT and self.fail_streak > self.fail_reset:
                self._to_normal()                       # 3초 넘는 실패 → 타이머 초기화
            return self.phase

        self.fail_streak = 0.0

        if reading is Reading.BAD:
            self.good_streak = 0.0
            if self.phase is Phase.NORMAL:
                self.phase = Phase.SUSPECT
                self.bad_elapsed = 0.0
            elif self.phase is Phase.SUSPECT:
                self.bad_elapsed += dt
            if self.phase is Phase.SUSPECT and self.bad_elapsed >= self.warn_delay:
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
        self.bad_elapsed = 0.0
        self.good_streak = 0.0
