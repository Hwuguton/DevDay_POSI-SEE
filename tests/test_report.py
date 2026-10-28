import unittest

from posisee.report import Sample, SessionStats, format_duration, format_report, score, zone

GOOD = Sample(True, 0.0, 0.0)
NECK = Sample(False, 0.2, 0.05)   # 고개 숙임
FACE = Sample(False, 0.05, 0.2)   # 모니터에 가까움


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
        self.assertEqual(score(0.2), 50)
        self.assertEqual(score(1.0), 0)

    def test_zone(self):
        self.assertEqual(zone(0.05), "good")
        self.assertEqual(zone(0.12), "warn")
        self.assertEqual(zone(0.15), "bad")


class SessionStatsTest(unittest.TestCase):
    def test_good_pct_and_causes(self):
        s = SessionStats(0.0)
        t = feed(s, [GOOD] * 6, 0.0)
        t = feed(s, [NECK] * 3, t)
        feed(s, [FACE] * 1, t)
        r = s.summary(10.0)
        self.assertEqual(r["good_pct"], 60)
        self.assertEqual(r["causes_pct"], {"고개 숙임": 75, "모니터에 가까움": 25})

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


class FormatTest(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(format_duration(45), "45초")
        self.assertEqual(format_duration(200), "3분 20초")
        self.assertEqual(format_duration(3900), "1시간 5분")


if __name__ == "__main__":
    unittest.main()
