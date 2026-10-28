import unittest
from types import SimpleNamespace

from posisee.config import Baseline
from posisee.posture import Metrics, Monitor, Phase, Reading, classify, compute_metrics

G, C, B, N = Reading.GOOD, Reading.CAUTION, Reading.BAD, Reading.NONE


def run(monitor, readings, start=0.0, step=0.1):
    """readings를 step초 간격으로 넣고 (마지막 시각, 단계) 반환."""
    t = start
    for r in readings:
        monitor.update(r, t)
        t += step
    return t, monitor.phase


class MonitorTest(unittest.TestCase):
    def test_4s_caution_no_intervention_5s_intervenes(self):
        m = Monitor()
        _, phase = run(m, [C] * 41)          # 0.0~4.0초
        self.assertIs(phase, Phase.SUSPECT)
        run(m, [C] * 11, start=4.1)          # ~5.1초
        self.assertIs(m.phase, Phase.INTERVENING)

    def test_short_good_ignored(self):
        m = Monitor()
        t, _ = run(m, [C] * 30)
        t, _ = run(m, [G] * 5, start=t)      # 0.5초 정상
        run(m, [C] * 25, start=t)
        self.assertIs(m.phase, Phase.INTERVENING)

    def test_one_second_good_resets_timer(self):
        m = Monitor()
        t, _ = run(m, [C] * 30)
        t, _ = run(m, [G] * 12, start=t)
        self.assertIs(m.phase, Phase.NORMAL)
        self.assertEqual(m.bad_elapsed, 0.0)

    def test_recovery_stops_intervention(self):
        m = Monitor()
        t, _ = run(m, [C] * 60)
        self.assertTrue(m.intervening)
        t, _ = run(m, [G] * 5, start=t)
        self.assertTrue(m.intervening)
        run(m, [G] * 7, start=t)
        self.assertIs(m.phase, Phase.NORMAL)

    def test_detection_failure_stops_intervention_immediately(self):
        m = Monitor()
        t, _ = run(m, [C] * 60)
        m.update(N, t)
        self.assertIs(m.phase, Phase.NORMAL)
        self.assertFalse(m.detected)

    def test_failure_pauses_timer_then_resets_after_3s(self):
        m = Monitor()
        t, _ = run(m, [C] * 21)              # 2초
        t, _ = run(m, [N] * 20, start=t)     # 2초 실패: 타이머 정지
        self.assertIs(m.phase, Phase.SUSPECT)
        self.assertAlmostEqual(m.bad_elapsed, 2.0, places=5)
        run(m, [N] * 15, start=t)            # 누적 3초 초과
        self.assertIs(m.phase, Phase.NORMAL)

    def test_warning_intervenes_after_3s(self):
        m = Monitor()
        t, _ = run(m, [B] * 21)              # 0.0~2.0초
        self.assertIs(m.phase, Phase.SUSPECT)
        self.assertTrue(m.severe)
        self.assertAlmostEqual(m.time_left, 1.0, places=5)
        run(m, [B] * 11, start=t)            # ~3.1초
        self.assertTrue(m.intervening)

    def test_caution_then_warning_uses_warning_timer(self):
        m = Monitor()
        t, _ = run(m, [C] * 11)              # 주의 1초
        t, _ = run(m, [B] * 25, start=t)     # 경고 2.4초 (전체 3.5초)
        self.assertIs(m.phase, Phase.SUSPECT)
        run(m, [B] * 7, start=t)             # 경고 3초 넘김
        self.assertTrue(m.intervening)

    def test_caution_4s_then_warning_hits_5s_first(self):
        m = Monitor()
        t, _ = run(m, [C] * 41)              # 주의 4초
        run(m, [B] * 11, start=t)            # 경고 1초 → 전체 5초
        self.assertTrue(m.intervening)

    def test_caution_keeps_intervention_until_normal(self):
        m = Monitor()
        t, _ = run(m, [B] * 35)
        self.assertTrue(m.intervening)
        t, _ = run(m, [C] * 30, start=t)
        self.assertTrue(m.intervening)
        run(m, [G] * 12, start=t)
        self.assertIs(m.phase, Phase.NORMAL)

    def test_esc_reset_restarts_warning_timer(self):
        m = Monitor()
        t, _ = run(m, [B] * 35)
        m.reset()                            # Esc 긴급 정지
        t, _ = run(m, [B] * 21, start=t)     # 2초: 아직 재개입 안 함
        self.assertIs(m.phase, Phase.SUSPECT)
        run(m, [B] * 11, start=t)
        self.assertTrue(m.intervening)


class ClassifyTest(unittest.TestCase):
    def test_zones(self):
        base = Baseline(1.0, 0.5)
        self.assertIs(classify(Metrics(0.92, 0.5), base), G)   # 8%: 정상
        self.assertIs(classify(Metrics(0.88, 0.5), base), C)   # 12%: 주의
        self.assertIs(classify(Metrics(0.84, 0.5), base), B)   # 16%: 경고

    def test_face_ratio_increase_is_bad(self):
        self.assertIs(classify(Metrics(1.0, 0.6), Baseline(1.0, 0.5)), B)


class MetricsTest(unittest.TestCase):
    def lm(self, x, y, v=0.9):
        return SimpleNamespace(x=x, y=y, visibility=v)

    def landmarks(self, vis=0.9):
        pts = [self.lm(0.5, 0.5)] * 13
        pts[0] = self.lm(0.5, 0.35, vis)
        pts[7] = self.lm(0.42, 0.33)
        pts[8] = self.lm(0.58, 0.33)
        pts[11] = self.lm(0.3, 0.7)
        pts[12] = self.lm(0.7, 0.7)
        return pts

    def test_compute(self):
        m = compute_metrics(self.landmarks(), 640, 480)
        self.assertGreater(m.neck_ratio, 0)
        self.assertAlmostEqual(m.face_ratio, 0.4, places=5)

    def test_low_visibility_is_failure(self):
        self.assertIsNone(compute_metrics(self.landmarks(vis=0.2), 640, 480))


if __name__ == "__main__":
    unittest.main()
