import unittest

from posisee.report import Sample, SessionStats, format_duration, format_report, score, zone

GOOD = Sample(True, 0.0, 0.0)
NECK = Sample(False, 1.2, 0.3)    # 구부정함 (B 심각도가 큼)
FACE = Sample(False, 0.3, 1.2)    # 머리가 앞으로 나옴 (A 심각도가 큼)


def feed(stats, samples, start, step=1.0, intervening=False, away=False):
    t = start
    for s in samples:
        t += step
        stats.update(t, s, intervening, away)
    return t


class ScoreTest(unittest.TestCase):
    def test_score(self):
        self.assertEqual(score(0.0), 100)
        self.assertEqual(score(-0.1), 100)   # 기준보다 좋으면 만점
        self.assertEqual(score(1.0), 50)     # 진입 기준 = 50점
        self.assertEqual(score(3.0), 0)

    def test_zone(self):
        self.assertEqual(zone(0.4), "good")
        self.assertEqual(zone(0.8), "warn")
        self.assertEqual(zone(1.0), "bad")


class SessionStatsTest(unittest.TestCase):
    def test_good_pct_and_causes(self):
        s = SessionStats(0.0)
        t = feed(s, [GOOD] * 6, 0.0)
        t = feed(s, [NECK] * 3, t)
        feed(s, [FACE] * 1, t)
        r = s.summary(10.0)
        self.assertEqual(r["good_pct"], 60)
        self.assertEqual(r["causes_pct"], {"구부정함": 75, "머리가 앞으로 나옴": 25, "한쪽으로 기울어짐": 0,
                                           "턱 괴기": 0})

    def test_chin_rest_cause_and_score(self):
        s = SessionStats(0.0)
        t = feed(s, [GOOD] * 2, 0.0)
        feed(s, [Sample(False, 0.0, 0.0, chin=True)] * 2, t)
        r = s.summary(4.0)
        self.assertEqual(r["causes_pct"]["턱 괴기"], 100)
        self.assertEqual(r["avg_score"], 75)          # 100점 2초 + 50점 2초
        self.assertIn("턱 괴기 100%", format_report(r))

    def test_tilt_cause(self):
        s = SessionStats(0.0)
        feed(s, [Sample(False, 0.2, 0.3, tilt=1.5)] * 2, 0.0)
        self.assertEqual(s.summary(2.0)["causes_pct"]["한쪽으로 기울어짐"], 100)

    def test_warnings_and_time_until_collapse(self):
        s = SessionStats(0.0)
        t = feed(s, [GOOD] * 10, 0.0)
        t = feed(s, [NECK] * 2, t, intervening=True)   # 첫 경고: 10초 만에
        t = feed(s, [GOOD] * 20, t)
        feed(s, [NECK] * 1, t, intervening=True)       # 두 번째 경고: 20초 만에
        r = s.summary(t + 1)
        self.assertEqual(r["warnings"], 2)
        self.assertEqual(r["avg_upright_sec"], 15)

    def test_away_and_gaps_not_measured(self):
        s = SessionStats(0.0)
        t = feed(s, [None] * 5, 0.0, away=True)
        s.update(t + 60, GOOD, False, False)           # 긴 공백은 1초로 잘림
        r = s.summary(t + 60)
        self.assertEqual(r["away_sec"], 5)
        self.assertEqual(r["measured_sec"], 1)

    def test_empty_report(self):
        r = SessionStats(0.0).summary(0.0)
        self.assertIsNone(r["good_pct"])
        self.assertIn("경고 없음", format_report(r))

    def test_timeline_keeps_unmeasured_bins_empty(self):
        s = SessionStats(0.0)
        s.update(1, GOOD, False, False)
        s.update(61, NECK, False, False)
        self.assertEqual(s.summary(61)["timeline"],
                         [{"start_sec": 0, "score": 100}, {"start_sec": 60, "score": 40}])

    def test_recovery_requires_measured_good_posture(self):
        s = SessionStats(0.0)
        s.update(1, NECK, True, False)
        s.update(2, None, False, True)
        self.assertIsNone(s.summary(2)["avg_recovery_sec"])
        s.update(5, GOOD, False, False)
        self.assertEqual(s.summary(5)["avg_recovery_sec"], 4)

    def test_self_recovery_vs_esc_vs_pause(self):
        """M2 측정 장치: 자세 회복으로 풀린 잠금만 self_recoveries, Esc·일시정지로 끝난 잠금은 제외."""
        s = SessionStats(0.0)
        s.update(1, NECK, True, False)      # 잠금 1 → 자세 회복
        s.update(3, GOOD, False, False)
        s.update(4, NECK, True, False)      # 잠금 2 → Esc
        s.record_esc(during_lock=True)
        s.update(5, GOOD, False, False)     # Esc 뒤의 바른 자세는 자발 복귀가 아님
        s.update(6, NECK, True, False)      # 잠금 3 → 일시정지
        s.record_pause()
        s.update(7, GOOD, False, False)
        s.record_esc(during_lock=False)     # 대기 중 Esc는 잠금을 끈 것이 아님
        r = s.summary(7)
        self.assertEqual((r["warnings"], r["self_recoveries"], r["esc_stops"], r["pauses"]), (3, 1, 1, 1))


class FormatTest(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(format_duration(45), "45초")
        self.assertEqual(format_duration(200), "3분 20초")
        self.assertEqual(format_duration(3900), "1시간 5분")


if __name__ == "__main__":
    unittest.main()
