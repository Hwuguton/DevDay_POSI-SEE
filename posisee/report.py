"""세션 자세 기록과 종료 시 리포트. 순수 로직이라 시간(now)을 주입해 단위 테스트할 수 있다."""
from dataclasses import dataclass

from . import config

CAUSES = {"neck": "구부정함", "face": "머리가 앞으로 나옴", "tilt": "한쪽으로 기울어짐", "chin": "턱 괴기"}
MAX_STEP = 1.0   # 업데이트 간격이 이보다 길면 잘라서 센다(일시정지·끊김 직후 몰아서 세지 않도록)


def score(severity: float) -> int:
    """기준 자세 = 100점, 나쁜 방향으로 벗어난 만큼 감점. severity = 변화율 ÷ 진입 기준."""
    w = min(max(severity, 0.0) / config.SCORE_ZERO_SEVERITY, 1.0)
    return round(100 * (1 - w))


def zone(severity: float) -> str:
    """게이지 구간: 진입 기준의 절반 미만 = 정상, 진입 기준 미만 = 주의, 그 이상 = 나쁜 자세."""
    if severity < 0.5:
        return "good"
    if severity < 1.0:
        return "warn"
    return "bad"


@dataclass
class Sample:
    good: bool      # 판정(히스테리시스) 결과
    neck: float     # B 심각도 (구부정함, Thresholds.severity)
    face: float     # A 심각도 (머리가 앞으로 나옴)
    tilt: float = 0.0   # D 심각도 (한쪽으로 기울어짐)
    chin: bool = False  # 턱 괴기 (이때는 A·B·D를 판단하지 않는다)


class SessionStats:
    """감시 중인 시간만 세어 '얼마나 바르게 앉아 있었는지'를 기록한다."""

    def __init__(self, start: float):
        self.start = start
        self._last = start
        self.measured = 0.0          # 자세를 판정한 시간
        self.good = 0.0              # 그중 바른 자세 시간
        self.cause = {k: 0.0 for k in CAUSES}
        self.score_time = 0.0        # 점수 × 시간 (평균 점수용)
        self.away = 0.0              # 자리 비움 시간
        self.warnings = 0
        self.upright_runs: list[float] = []   # 바르게 앉은 뒤 경고까지 걸린 시간들
        self._run = 0.0
        self._intervening = False
        self.timeline = {}
        self.recoveries = []          # 잠금 시작 → 자세 회복으로 풀릴 때까지 걸린 시간들 (자발 복귀)
        self._warning_start = None
        self.esc_stops = 0            # 잠금 중 Esc로 끈 횟수 (H2 가드레일 M7)
        self.pauses = 0               # 일시정지 횟수

    def record_esc(self, during_lock: bool):
        """Esc 긴급 정지. 잠금 중이었다면 자세를 고치지 않고 끈 것이므로 자발 복귀로 세지 않는다."""
        if during_lock:
            self.esc_stops += 1
        self._warning_start = None

    def record_pause(self):
        """일시정지. 진행 중이던 잠금은 자발 복귀로 세지 않는다."""
        self.pauses += 1
        self._warning_start = None

    def update(self, now: float, sample: Sample | None, intervening: bool, away: bool):
        dt = min(max(0.0, now - self._last), MAX_STEP)
        self._last = now
        if away:
            self.away += dt
        if sample is not None:
            self.measured += dt
            worst = 1.0 if sample.chin else max(sample.neck, sample.face, sample.tilt)   # 턱 괴기 = 진입 기준
            self.score_time += score(worst) * dt
            # Split measured intervals at 30-second boundaries; empty bins stay empty.
            end = max(0.0, now - self.start)
            cursor = max(0.0, end - dt)
            while cursor < end:
                bucket = int(cursor // 30)
                stop = min(end, (bucket + 1) * 30)
                total, duration = self.timeline.get(bucket, (0.0, 0.0))
                self.timeline[bucket] = (total + score(worst) * (stop - cursor), duration + stop - cursor)
                cursor = stop
            if sample.good:
                self.good += dt
            elif sample.chin:
                self.cause["chin"] += dt
            else:
                sev = {"neck": sample.neck, "face": sample.face, "tilt": sample.tilt}
                self.cause[max(sev, key=sev.get)] += dt
            if not intervening:
                self._run += dt
        if intervening and not self._intervening:
            self._warning_start = now
            self.warnings += 1
            self.upright_runs.append(self._run)
            self._run = 0.0
        if self._warning_start is not None and sample is not None and sample.good and not intervening:
            self.recoveries.append(now - self._warning_start)
            self._warning_start = None
        self._intervening = intervening

    def summary(self, now: float) -> dict:
        bad = self.measured - self.good
        return {
            "session_sec": round(now - self.start),
            "measured_sec": round(self.measured),
            "good_pct": round(self.good / self.measured * 100) if self.measured else None,
            "avg_score": round(self.score_time / self.measured) if self.measured else None,
            "warnings": self.warnings,
            "causes_pct": {CAUSES[k]: round(v / bad * 100) for k, v in self.cause.items()} if bad > 0 else {},
            "avg_upright_sec": (round(sum(self.upright_runs) / len(self.upright_runs))
                                if self.upright_runs else None),
            "away_sec": round(self.away),
            "avg_recovery_sec": round(sum(self.recoveries) / len(self.recoveries)) if self.recoveries else None,
            # 실험 측정 필드 (docs/prd/05-metrics.md §4): M2 = self_recoveries ÷ warnings, M7 = esc_stops ÷ warnings
            "self_recoveries": len(self.recoveries),
            "esc_stops": self.esc_stops,
            "pauses": self.pauses,
            "timeline": [{"start_sec": i * 30, "score": round(total / duration)}
                         for i, (total, duration) in sorted(self.timeline.items()) if duration],
        }


def format_duration(sec: float) -> str:
    sec = int(round(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}시간 {m}분"
    if m:
        return f"{m}분 {s}초" if s else f"{m}분"
    return f"{s}초"


def format_report(s: dict) -> str:
    causes = " · ".join(f"{k} {v}%" for k, v in sorted(s["causes_pct"].items(), key=lambda kv: -kv[1]) if v)
    upright = format_duration(s["avg_upright_sec"]) if s["avg_upright_sec"] is not None else "경고 없음"
    lines = [
        f"바른 자세 유지율: {s['good_pct']}%" if s["good_pct"] is not None else "바른 자세 유지율: -",
        f"평균 자세 점수: {s['avg_score']}점" if s["avg_score"] is not None else "평균 자세 점수: -",
        f"경고 횟수: {s['warnings']}회",
        f"자세가 무너진 원인: {causes or '없음'}",
        f"자세가 무너지기까지 평균: {upright}",
        f"측정 시간: {format_duration(s['measured_sec'])} (자리 비움 {format_duration(s['away_sec'])})",
    ]
    return "\n".join(lines)
