#!/usr/bin/env python3
"""참가자들이 제출한 reports.jsonl을 모아 PRD 지표(M2·M3·M4·M7)를 계산한다.

사용법:
    python3 experiments/aggregate_reports.py experiments/cycle-1/data
    python3 experiments/aggregate_reports.py experiments/cycle-1/data --start 2026-12-09 --end 2026-12-11

data 폴더에는 참가자 코드로 이름 붙인 파일을 둔다: 팀원 T01.jsonl~T05.jsonl, 외부 참가자 P01.jsonl, …
(팀원·외부를 따로도 집계한다 — 개발자 본인 평가 편향 확인, PRD 10 §1 R7)
(POSI-SEE가 %APPDATA%\\POSI-SEE\\reports.jsonl 에 세션마다 한 줄씩 쌓는 파일 그대로)

지표 정의는 docs/prd/05-metrics.md §2:
    M2 잠금 자발 복귀율 = Σ self_recoveries ÷ Σ warnings
    M7 Esc 정지 비율    = Σ esc_stops ÷ Σ warnings
    M3 주 4일 이상 사용 = 첫 7일 중 measured_sec 합 ≥ 1800초인 날이 4일 이상인 참가자 비율
    M4 유지율 상승폭    = 5일차 이후 세션 평균 good_pct − 1일차 평균 good_pct (%p)
세션 날짜는 시작 시각(= date − session_sec)으로 정한다. 앱은 창을 닫은 시각을 date에 남기므로,
밤에 시작해 자정 넘어 닫은 세션이 다음 날로 밀리지 않게 하기 위해서다. --start/--end도 시작 시각 기준.
판단 기준(06 §3 E1): M2 통과 ≥ 70%, 실패 < 50%, 잠금 합계 30회 미만이면 실험 무효.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ACTIVE_DAY_SEC = 1800
PASS, FAIL, MIN_LOCKS = 70.0, 50.0, 30
MEASURE_FIELDS = ("self_recoveries", "esc_stops", "pauses")


def load(path: Path) -> list[dict]:
    rows = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            print(f"  ! {path.name}:{i} JSON 아님 — 건너뜀", file=sys.stderr)
    return rows


def started_at(row: dict) -> datetime:
    """세션 시작 시각. date는 창을 닫은 시각이라 session_sec만큼 거슬러 올라간다."""
    return datetime.fromisoformat(row["date"]) - timedelta(seconds=row.get("session_sec") or 0)


def day_of(row: dict) -> date:
    return started_at(row).date()


def participant(code: str, rows: list[dict], start: date | None, end: date | None = None) -> dict:
    total = len(rows)
    if start:
        rows = [r for r in rows if day_of(r) >= start]
    if end:
        rows = [r for r in rows if day_of(r) <= end]
    rows.sort(key=started_at)
    old = sum(1 for r in rows if any(f not in r for f in MEASURE_FIELDS))
    first = day_of(rows[0]) if rows else None
    per_day: dict[int, float] = defaultdict(float)
    good_by_day: dict[int, list[float]] = defaultdict(list)
    for r in rows:
        d = (day_of(r) - first).days + 1   # 1일차부터
        per_day[d] += r.get("measured_sec", 0)
        if r.get("good_pct") is not None:
            good_by_day[d].append(r["good_pct"])
    active = sum(1 for d, sec in per_day.items() if d <= 7 and sec >= ACTIVE_DAY_SEC)
    day1 = good_by_day.get(1, [])
    later = [g for d, gs in good_by_day.items() if d >= 5 for g in gs]
    m4 = (sum(later) / len(later) - sum(day1) / len(day1)) if day1 and later else None
    return {
        "code": code,
        "sessions": len(rows),
        "excluded": total - len(rows),
        "old_format": old,
        "hours": sum(r.get("measured_sec", 0) for r in rows) / 3600,
        "warnings": sum(r.get("warnings", 0) for r in rows),
        "self_recoveries": sum(r.get("self_recoveries", 0) for r in rows),
        "esc_stops": sum(r.get("esc_stops", 0) for r in rows),
        "pauses": sum(r.get("pauses", 0) for r in rows),
        "active_days": active,
        "m4": m4,
    }


def pct(a: float, b: float) -> str:
    return f"{a / b * 100:.0f}%" if b else "-"


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    folder = Path(argv[1])
    start = date.fromisoformat(argv[argv.index("--start") + 1]) if "--start" in argv else None
    end = date.fromisoformat(argv[argv.index("--end") + 1]) if "--end" in argv else None
    files = sorted(folder.glob("*.jsonl"))
    if not files:
        print(f"{folder}에 *.jsonl 없음")
        return 2
    ps = [participant(f.stem, load(f), start, end) for f in files]

    print("| 참가자 | 세션 | 측정 시간 | 잠금 | 자발 복귀 | Esc | 일시정지 | M2 | M7 | 7일 중 활성일 | M4 (%p) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for p in ps:
        m4 = f"{p['m4']:+.0f}" if p["m4"] is not None else "-"
        print(f"| {p['code']} | {p['sessions']} | {p['hours']:.1f}h | {p['warnings']} | {p['self_recoveries']} | "
              f"{p['esc_stops']} | {p['pauses']} | {pct(p['self_recoveries'], p['warnings'])} | "
              f"{pct(p['esc_stops'], p['warnings'])} | {p['active_days']} | {m4} |")

    locks = sum(p["warnings"] for p in ps)
    rec = sum(p["self_recoveries"] for p in ps)
    esc = sum(p["esc_stops"] for p in ps)
    m3 = sum(1 for p in ps if p["active_days"] >= 4)
    m4s = [p["m4"] for p in ps if p["m4"] is not None]
    print()
    print(f"참가자 {len(ps)}명 · 잠금 합계 {locks}회")
    print(f"M2 잠금 자발 복귀율 = {rec}/{locks} = {pct(rec, locks)}")
    print(f"M7 Esc 정지 비율    = {esc}/{locks} = {pct(esc, locks)}")
    print(f"M3 주 4일 이상 사용 = {m3}/{len(ps)} = {pct(m3, len(ps))}")
    print(f"M4 유지율 상승폭    = " + (f"{sum(m4s) / len(m4s):+.1f}%p (n={len(m4s)})" if m4s else "- (5일차 이후 기록 없음)"))
    groups = {"팀원(T)": [p for p in ps if p["code"].upper().startswith("T")],
              "외부(P)": [p for p in ps if not p["code"].upper().startswith("T")]}
    if all(groups.values()):
        for name, g in groups.items():
            gl = sum(p["warnings"] for p in g)
            gr = sum(p["self_recoveries"] for p in g)
            ge = sum(p["esc_stops"] for p in g)
            print(f"  {name} {len(g)}명: M2 {gr}/{gl} = {pct(gr, gl)} · M7 {pct(ge, gl)}")
    excluded = [f"{p['code']} {p['excluded']}개" for p in ps if p["excluded"]]
    if excluded:
        print(f"기간 밖이라 제외한 세션 (시작 시각 기준 {start or '-'} ~ {end or '-'}): " + ", ".join(excluded))
    old = sum(p["old_format"] for p in ps)
    if old:
        print(f"주의: 측정 필드가 없는 예전 형식 세션 {old}개 — 자발 복귀·Esc가 0으로 집계됨. 측정 필드가 추가된 exe로 기록했는지 확인")

    if locks < MIN_LOCKS or len(ps) < 5:
        verdict = f"실험 무효 (참가자 {len(ps)}명 / 잠금 {locks}회 — 최소 5명·{MIN_LOCKS}회) → 결론 없이 재실행 (09 MS0 No-Go)"
    else:
        m2 = rec / locks * 100
        verdict = ("통과 → Persevere 제안 (MS1로)" if m2 >= PASS else
                   "실패 → Pivot 제안 (P1, 10 §2 T1 확인)" if m2 < FAIL else
                   "회색 지대 → 재실험 제안 (민감도 '낮음', 2회 연속이면 T5 → P1)")
    print(f"E1 판정 (06 §3: 통과 ≥ {PASS:.0f}%, 실패 < {FAIL:.0f}%): {verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
