import importlib.util
import unittest
from datetime import date
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "aggregate_reports", Path(__file__).resolve().parent.parent / "experiments" / "aggregate_reports.py")
agg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(agg)


def row(closed, session_sec, warnings=10, rec=8, esc=1):
    return {"date": closed, "session_sec": session_sec, "measured_sec": session_sec, "good_pct": 80,
            "warnings": warnings, "self_recoveries": rec, "esc_stops": esc, "pauses": 0}


class AggregateTest(unittest.TestCase):
    def test_day_is_session_start_not_close(self):
        # 12/09 22:59에 시작해 자정 넘어 닫은 세션은 12/09 사용이다
        self.assertEqual(agg.day_of(row("2026-12-10T00:09:45", 4228)), date(2026, 12, 9))
        self.assertEqual(agg.day_of(row("2026-12-10T13:05:45", 6035)), date(2026, 12, 10))

    def test_period_filter_uses_start_time(self):
        rows = [row("2026-12-08T22:27:06", 3972), row("2026-12-10T00:09:45", 4228),
                row("2026-12-10T13:05:45", 6035), row("2026-12-12T00:30:00", 3000)]
        p = agg.participant("T04", rows, date(2026, 12, 9), date(2026, 12, 11))
        self.assertEqual(p["sessions"], 3)      # 12/08 제외, 12/11 23:40 시작 세션은 포함
        self.assertEqual(p["excluded"], 1)
        self.assertEqual(p["warnings"], 30)


if __name__ == "__main__":
    unittest.main()
