import unittest
from types import SimpleNamespace

from posisee.config import Baseline
from posisee.posture import (Changes, ChinRest, Classifier, Metrics, Monitor, Phase, Presence, Reading, Smoother,
                             Thresholds, changes, compute_chin_ratio, compute_metrics, nodding)

G, B, N = Reading.GOOD, Reading.BAD, Reading.NONE


def run(monitor, readings, start=0.0, step=0.1):
    """readings를 step초 간격으로 넣고 (마지막 시각, 단계) 반환."""
    t = start
    for r in readings:
        monitor.update(r, t)
        t += step
    return t, monitor.phase


class MonitorTest(unittest.TestCase):
    def test_2s_bad_no_intervention_3s_intervenes(self):
        m = Monitor()
        _, phase = run(m, [B] * 21)          # 0.0~2.0초
        self.assertIs(phase, Phase.SUSPECT)
        run(m, [B] * 11, start=2.1)          # ~3.1초
        self.assertIs(m.phase, Phase.INTERVENING)

    def test_short_good_ignored(self):
        m = Monitor()
        t, _ = run(m, [B] * 15)
        t, _ = run(m, [G] * 10, start=t)     # 1초 정상 (회복 2초 미만)
        run(m, [B] * 10, start=t)
        self.assertIs(m.phase, Phase.INTERVENING)

    def test_two_seconds_good_resets_timer(self):
        m = Monitor()
        t, _ = run(m, [B] * 15)
        t, _ = run(m, [G] * 22, start=t)
        self.assertIs(m.phase, Phase.NORMAL)
        self.assertEqual(m.bad_elapsed, 0.0)

    def test_recovery_needs_two_seconds(self):
        m = Monitor()
        t, _ = run(m, [B] * 60)
        self.assertTrue(m.intervening)
        t, _ = run(m, [G] * 15, start=t)     # 1.4초
        self.assertTrue(m.intervening)
        run(m, [G] * 7, start=t)             # 2초 넘김
        self.assertIs(m.phase, Phase.NORMAL)

    def test_detection_failure_stops_intervention_immediately(self):
        m = Monitor()
        t, _ = run(m, [B] * 60)
        m.update(N, t)
        self.assertIs(m.phase, Phase.NORMAL)
        self.assertFalse(m.detected)

    def test_failure_pauses_timer_then_resets_after_3s(self):
        m = Monitor()
        t, _ = run(m, [B] * 21)              # 2초
        t, _ = run(m, [N] * 20, start=t)     # 2초 실패: 타이머 정지
        self.assertIs(m.phase, Phase.SUSPECT)
        self.assertAlmostEqual(m.bad_elapsed, 2.0, places=5)
        self.assertAlmostEqual(m.time_left, 1.0, places=5)
        run(m, [N] * 15, start=t)            # 누적 3초 초과
        self.assertIs(m.phase, Phase.NORMAL)

    def test_esc_reset_restarts_timer(self):
        m = Monitor()
        t, _ = run(m, [B] * 60)
        m.reset()                            # Esc 긴급 정지
        t, _ = run(m, [B] * 21, start=t)     # 2초: 아직 재개입 안 함
        self.assertIs(m.phase, Phase.SUSPECT)
        run(m, [B] * 11, start=t)
        self.assertTrue(m.intervening)


class PresenceTest(unittest.TestCase):
    def test_brief_false_detections_do_not_reset_away(self):
        p = Presence()
        p.missing(0.0)
        for i in range(1, 23):               # 0.5초 간격 11초, 세 프레임마다 한 번 오검출
            t = i * 0.5
            if i % 3 == 0:
                self.assertFalse(p.seen(t))  # 비운 뒤 한 프레임 → 복귀 아님
            else:
                p.missing(t)
        self.assertTrue(p.away(11.0))

    def test_short_dropout_returns_quickly(self):
        p = Presence()
        p.missing(0.0)
        self.assertFalse(p.seen(0.2))        # 0.2초 끊김 → 0.2초 보이면 복귀
        self.assertTrue(p.seen(0.4))

    def test_return_needs_one_second_after_long_absence(self):
        p = Presence()
        p.missing(0.0)
        self.assertFalse(p.seen(12.0))
        self.assertFalse(p.seen(12.5))
        self.assertTrue(p.seen(13.0))


class ChinRestTest(unittest.TestCase):
    def test_touch_and_band_keeps_state(self):
        c = ChinRest()
        self.assertTrue(c.update(0.25))
        self.assertTrue(c.update(0.35))      # 0.3~0.4 구간은 턱 괴기 유지

    def test_release_at_04_is_immediate(self):
        c = ChinRest()
        c.update(0.2)
        self.assertFalse(c.update(0.4))

    def test_band_without_touch_does_not_start(self):
        self.assertFalse(ChinRest().update(0.35))

    def test_hand_not_visible_resets(self):
        c = ChinRest()
        c.update(0.2)
        self.assertFalse(c.update(None))


class ClassifierTest(unittest.TestCase):
    def setUp(self):
        self.c = Classifier(Thresholds.for_level("normal"))   # A +15% / B −20%

    def test_a_enter_and_recover(self):
        c = self.c
        self.assertIs(c.classify(Changes(0.14, 0, 0)), G)
        self.assertIs(c.classify(Changes(0.15, 0, 0)), B)    # A +15% 진입
        self.assertIs(c.classify(Changes(0.08, 0, 0)), B)    # +8%: 아직 회복 범위(+7%) 밖
        self.assertIs(c.classify(Changes(0.07, 0, 0)), G)

    def test_b_enter_and_recover(self):
        c = self.c
        self.assertIs(c.classify(Changes(0, -0.19, 0)), G)
        self.assertIs(c.classify(Changes(0, -0.20, 0)), B)   # B −20% 진입
        self.assertIs(c.classify(Changes(0, -0.11, 0)), B)   # −11%: 회복 범위(−10%) 밖
        self.assertIs(c.classify(Changes(0, -0.10, 0)), G)

    def test_recovery_needs_both_a_and_b(self):
        c = self.c
        c.classify(Changes(0.2, 0, 0))
        self.assertIs(c.classify(Changes(0.0, -0.15, 0)), B)  # A는 회복, B가 회복 범위 밖

    def test_d_shoulder_tilt_either_side(self):
        c = self.c                                            # D ±0.12, 회복 ±0.06
        self.assertIs(c.classify(Changes(0, 0, 0, 0.11)), G)
        self.assertIs(c.classify(Changes(0, 0, 0, -0.12)), B)  # 반대쪽으로 기울어도 나쁨
        self.assertIs(c.classify(Changes(0, 0, 0, 0.08)), B)   # 회복 범위 밖
        self.assertIs(c.classify(Changes(0, 0, 0, 0.05)), G)

    def test_c_does_not_make_bad(self):
        self.assertIs(self.c.classify(Changes(0, 0, 0.5)), G)
        self.assertTrue(nodding(Changes(0, 0, 0.25)))
        self.assertFalse(nodding(Changes(0, 0, 0.2)))

    def test_sensitivity_levels(self):
        self.assertIs(Classifier(Thresholds.for_level("high")).classify(Changes(0.10, 0, 0)), B)
        self.assertIs(Classifier(Thresholds.for_level("low")).classify(Changes(0.19, -0.24, 0)), G)

    def test_changes_from_baseline(self):
        c = changes(Metrics(0.36, 0.8, 0.5, 0.15), Baseline(0.3, 1.0, 0.4, 0.02))
        self.assertAlmostEqual(c.face, 0.2)
        self.assertAlmostEqual(c.neck, -0.2)
        self.assertAlmostEqual(c.nod, 0.25)
        self.assertAlmostEqual(c.tilt, 0.13)


class MetricsTest(unittest.TestCase):
    def lm(self, x, y, v=0.9):
        return SimpleNamespace(x=x, y=y, visibility=v)

    def landmarks(self, eye_vis=0.9, nose_vis=0.9, left_shoulder_y=0.7):
        pts = [self.lm(0.5, 0.5)] * 13
        pts[0] = self.lm(0.5, 0.40, nose_vis)     # 코
        pts[2] = self.lm(0.45, 0.35, eye_vis)     # 왼눈
        pts[5] = self.lm(0.55, 0.35)              # 오른눈
        pts[11] = self.lm(0.3, left_shoulder_y)
        pts[12] = self.lm(0.7, 0.7)
        return pts

    def test_compute(self):
        m = compute_metrics(self.landmarks(), 640, 480)
        self.assertAlmostEqual(m.face_ratio, 0.25, places=5)              # 64px ÷ 256px
        self.assertAlmostEqual(m.neck_ratio, (0.7 - 0.4) * 480 / 256, places=5)
        self.assertAlmostEqual(m.nod_ratio, 0.05 * 480 / 64, places=5)

    def test_shoulder_tilt(self):
        self.assertAlmostEqual(compute_metrics(self.landmarks(), 640, 480).tilt_ratio, 0.0)
        tilted = compute_metrics(self.landmarks(left_shoulder_y=0.6), 640, 480)
        self.assertLess(tilted.tilt_ratio, -0.15)            # 왼어깨가 올라감

    def chin_landmarks(self, hand=(0.52, 0.48), wrist=(0.6, 0.6), hand_vis=0.9, face_vis=0.9):
        pts = self.landmarks(eye_vis=face_vis)
        pts += [self.lm(0.5, 0.9, 0.1)] * 8        # 13~20: 기본은 안 보이는 손
        pts[9] = self.lm(0.47, 0.45, face_vis)      # 입 왼끝
        pts[10] = self.lm(0.53, 0.45, face_vis)     # 입 오른끝 → 턱 (0.5, 0.45), 코 y 0.40
        pts[15] = self.lm(*wrist, hand_vis)         # 왼손목 (턱 아래)
        pts[19] = self.lm(*hand, hand_vis)          # 왼검지 (턱 근처)
        return pts

    def test_chin_ratio_uses_closest_hand_point(self):
        r = compute_chin_ratio(self.chin_landmarks(), 640, 480)
        expected = ((0.02 * 640) ** 2 + (0.03 * 480) ** 2) ** 0.5 / 256
        self.assertAlmostEqual(r, expected, places=5)
        self.assertLess(r, 0.3)

    def test_chin_ratio_ignores_low_visibility_hand(self):
        self.assertIsNone(compute_chin_ratio(self.chin_landmarks(hand_vis=0.3), 640, 480))

    def test_raised_hand_is_not_chin_rest(self):
        # 손목이 턱보다 위 (손을 들어 얼굴 옆에 둠)
        self.assertIsNone(compute_chin_ratio(self.chin_landmarks(wrist=(0.56, 0.42)), 640, 480))

    def test_points_above_nose_ignored(self):
        # 손목은 턱 아래지만 멀고, 검지는 코보다 위(눈 비비기) → 가까운 점으로 치지 않음
        r = compute_chin_ratio(self.chin_landmarks(hand=(0.5, 0.36), wrist=(0.65, 0.7)), 640, 480)
        self.assertGreater(r, 0.4)

    def test_chin_ratio_works_when_face_hidden(self):
        pts = self.chin_landmarks(face_vis=0.1)       # 손이 얼굴을 가림
        self.assertIsNone(compute_metrics(pts, 640, 480))
        self.assertLess(compute_chin_ratio(pts, 640, 480), 0.3)

    def test_low_eye_visibility_is_failure(self):
        self.assertIsNone(compute_metrics(self.landmarks(eye_vis=0.2), 640, 480))

    def test_nose_visibility_not_checked(self):
        self.assertIsNotNone(compute_metrics(self.landmarks(nose_vis=0.2), 640, 480))

    def test_smoother_averages_ten_frames(self):
        s = Smoother()
        for i in range(12):
            out = s.add(Metrics(i, 0, 0, 0))
        self.assertAlmostEqual(out.face_ratio, sum(range(2, 12)) / 10)


if __name__ == "__main__":
    unittest.main()
