#!/usr/bin/env python3
"""
validate_prd.py — lean-prd 스킬이 생성한 docs/prd/ 의 *형식*을 검사한다.

사용법:
    python3 validate_prd.py docs/prd            # 검사
    python3 validate_prd.py docs/prd --strict   # 경고(WARN)도 실패로 처리

검사하는 것 (형식):
    - 12개 파일 존재, 파일명 규격
    - 각 파일의 첫 헤딩과 메타 블록(제품/버전/최종 수정/관련 가설)
    - 파일별 필수 헤딩 (references/prd-section-guide.md 와 동일)
    - 템플릿 자리표시자({{…}})와 TODO 잔존 여부
    - 가설 ID(H#)가 01에 정의되고 05·06·09에서 참조되는지
    - 03의 In 항목에 가설 ID 또는 명시된 예외 사유가 있는지
    - 08 계층별 표의 6열이 비어 있지 않은지
    - 09 마일스톤 블록(MS0~MS3)에 검증 가설·숫자 종료 조건이 있는지
    - 09의 No-Go가 가리키는 Pivot 옵션 P#가 10에 존재하는지
    - 10의 Pivot 트리거에 숫자가 있는지
    - 11에 Cycle 0 블록과 검토 메모 섹션이 있는지

검사하지 않는 것 (내용):
    - 03 성공 기준 · 05 목표치 · 06 임계값 · 09 종료 조건의 숫자가 서로 같은지
    - 기술 스택 근거가 타당한지, 가격이 맞는지
    - 가설이 정말 "가장 위험한" 것인지
  → 이것들은 SKILL.md 4단계(교차 참조 검사)에서 사람이/모델이 확인한다.

ID 네임스페이스: 가설 H#, 지표 M#, 실험 E#, 마일스톤 MS#, Pivot 옵션 P#, 트리거 T#.
  (지표와 마일스톤을 둘 다 M#로 쓰면 "M2 ≥ 50%"가 지표인지 마일스톤인지 읽을 수 없어 분리한다.)

학생 확장 규칙 (CUSTOM_RULES, 과제 Part A-3) — 기본 규칙이 놓치는 "연결의 의미":
    - custom:ms0        09 MS0의 검증 가설이 01 §4 순위 1위인가
    - custom:threshold  같은 M#의 목표 숫자가 03 §4 · 05 §2 · 06 §3 통과 · 09 에서 같은가
                        (위 "검사하지 않는 것" 첫 줄을 이제 검사한다)
    - custom:team       07 §1 FTE가 숫자·담당 MS#가 있고, '본인' FTE 합계 ≤ 00의 주당 시간 가정 ÷ 40
    - custom:events     04 §3 과 05 §4 의 이벤트 이름이 같은가
    - custom:source     08 §2 비용 열마다 출처(URL/[S#]), 08 출처 목록에 확인일, 05에 목표치 출처
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# 규격 정의
# ---------------------------------------------------------------------------

FILES = [
    "00-overview.md",
    "01-problem-and-hypotheses.md",
    "02-target-customer.md",
    "03-solution-and-mvp.md",
    "04-requirements.md",
    "05-metrics.md",
    "06-experiment-plan.md",
    "07-team.md",
    "08-tech-stack.md",
    "09-milestones.md",
    "10-risks-and-pivot.md",
    "11-bml-log.md",
]

REQUIRED_HEADINGS: dict[str, list[str]] = {
    "00-overview.md": ["## 1. 한 줄 정의", "## 2. 비전과 현재 단계", "## 3. Lean Canvas 요약", "## 4. 문서 맵"],
    "01-problem-and-hypotheses.md": ["## 1. 문제 정의", "## 2. 현재 대안과 한계", "## 3. 가설 목록", "## 4. 가장 위험한 가정 순위"],
    "02-target-customer.md": ["## 1. 고객 세그먼트", "## 2. 얼리어답터 페르소나", "## 3. 접근 채널과 첫 10명"],
    "03-solution-and-mvp.md": ["## 1. 솔루션 개요", "## 2. MVP 유형과 선택 이유", "## 3. MVP 범위 (In / Out)", "## 4. MVP 성공 기준"],
    "04-requirements.md": ["## 1. 사용자 스토리", "## 2. 기능 요구사항", "## 3. 비기능 요구사항", "## 4. 우선순위 (MoSCoW)"],
    "05-metrics.md": ["## 1. North Star Metric", "## 2. AARRR 지표", "## 3. Actionable vs Vanity", "## 4. 측정 방법과 이벤트"],
    "06-experiment-plan.md": ["## 1. 실험 우선순위", "## 2. 실험 설계", "## 3. 판단 기준", "## 4. 일정과 샘플"],
    "07-team.md": ["## 1. 역할과 책임", "## 2. 마일스톤별 팀 구성", "## 3. 채용 / 외주 우선순위", "## 4. 의사결정 규칙"],
    "08-tech-stack.md": ["## 1. 아키텍처 개요", "## 2. 계층별 스택", "## 3. 분석 · 실험 · Feature Flag", "## 4. 지금 하지 않을 것"],
    "09-milestones.md": ["## 1. 마일스톤 개요", "## 2. 마일스톤 상세", "## 3. GitHub 매핑", "## 4. 일정"],
    "10-risks-and-pivot.md": ["## 1. 리스크 레지스터", "## 2. Pivot 트리거", "## 3. 사전 정의된 Pivot 옵션", "## 4. Kill 조건"],
    "11-bml-log.md": ["## 사이클 요약", "## 검토 메모"],
}

REQUIRED_LAYERS_08 = ["프론트엔드", "백엔드", "데이터", "인증", "호스팅", "분석", "CI/CD"]

PLACEHOLDER_RE = re.compile(r"\{\{.*?\}\}")
TODO_RE = re.compile(r"\bTODO\b|\bTBD\b")
H_ID_RE = re.compile(r"\bH\d+\b")
M_ID_RE = re.compile(r"\bM\d+\b")
MS_ID_RE = re.compile(r"\bMS\d+\b")
P_ID_RE = re.compile(r"\bP\d+\b")
NUMBER_RE = re.compile(r"\d")

# ---------------------------------------------------------------------------
# 결과 수집
# ---------------------------------------------------------------------------


class Report:
    def __init__(self) -> None:
        self.fails: list[str] = []
        self.warns: list[str] = []
        self.passes: list[str] = []

    def fail(self, msg: str) -> None:
        self.fails.append(msg)

    def warn(self, msg: str) -> None:
        self.warns.append(msg)

    def ok(self, msg: str) -> None:
        self.passes.append(msg)


def read(prd: Path, name: str) -> str:
    p = prd / name
    return p.read_text(encoding="utf-8") if p.exists() else ""


def section(text: str, heading: str) -> str:
    """heading(예: '## 3. MVP 범위 (In / Out)') 아래부터 다음 같은 레벨 헤딩 전까지."""
    level = heading.split(" ")[0]
    lines = text.splitlines()
    out: list[str] = []
    inside = False
    for line in lines:
        if line.strip() == heading:
            inside = True
            continue
        if inside and line.startswith(level + " "):
            break
        if inside:
            out.append(line)
    return "\n".join(out)


def table_rows(text: str) -> list[list[str]]:
    """마크다운 표의 데이터 행(헤더·구분선 제외)을 셀 리스트로."""
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue  # 구분선
        rows.append(cells)
    # 첫 행은 헤더로 간주
    return rows[1:] if rows else []


# ---------------------------------------------------------------------------
# 기본 규칙
# ---------------------------------------------------------------------------


def rule_files_exist(prd: Path, r: Report) -> None:
    missing = [f for f in FILES if not (prd / f).exists()]
    if missing:
        r.fail(f"[files] 누락: {', '.join(missing)}")
    else:
        r.ok("[files] 12개 파일 존재")
    extra = sorted(p.name for p in prd.glob("*.md") if p.name not in FILES and p.name != "README.md")
    if extra:
        r.warn(f"[files] 규격 외 파일 (허용되지만 확인): {', '.join(extra)}")


def rule_header_and_meta(prd: Path, r: Report) -> None:
    for name in FILES:
        text = read(prd, name)
        if not text:
            continue
        num = name[:2]
        first = next((l for l in text.splitlines() if l.strip()), "")
        if not re.match(rf"# {num}\. ", first):
            r.fail(f"[header] {name}: 첫 줄이 '# {num}. <제목>' 형식이 아님 → '{first[:40]}'")
        head = "\n".join(text.splitlines()[:8])
        if "| 제품 |" not in head or "최종 수정" not in head:
            r.fail(f"[meta] {name}: 상단 메타 블록(제품/버전/최종 수정/관련 가설) 없음")
    r.ok("[header/meta] 검사 완료")


def rule_required_headings(prd: Path, r: Report) -> None:
    for name, heads in REQUIRED_HEADINGS.items():
        text = read(prd, name)
        if not text:
            continue
        lines = {l.strip() for l in text.splitlines()}
        for h in heads:
            if h not in lines:
                r.fail(f"[heading] {name}: 필수 헤딩 없음 → '{h}'")
    r.ok("[heading] 검사 완료")


def rule_no_placeholders(prd: Path, r: Report) -> None:
    for name in FILES:
        text = read(prd, name)
        # HTML 주석 안의 안내문은 제외
        stripped = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        ph = PLACEHOLDER_RE.findall(stripped)
        if ph:
            r.fail(f"[placeholder] {name}: 템플릿 자리표시자 {len(ph)}개 잔존 (예: {ph[0][:30]})")
        if TODO_RE.search(stripped):
            r.fail(f"[placeholder] {name}: TODO/TBD 잔존")
    r.ok("[placeholder] 검사 완료")


def rule_hypothesis_references(prd: Path, r: Report) -> None:
    t01 = read(prd, "01-problem-and-hypotheses.md")
    defined = set()
    for row in table_rows(section(t01, "## 3. 가설 목록")):
        if row and H_ID_RE.fullmatch(row[0]):
            defined.add(row[0])
    if not defined:
        r.fail("[H#] 01 §3 가설 목록 표에서 H# 를 찾지 못함")
        return
    if len(defined) < 3:
        r.warn(f"[H#] 가설이 {len(defined)}개 — 최소 가치 2 + 성장 1 권장")
    for name, label in [("05-metrics.md", "지표"), ("06-experiment-plan.md", "실험"), ("09-milestones.md", "마일스톤")]:
        refs = set(H_ID_RE.findall(read(prd, name)))
        orphan = sorted(defined - refs)
        if orphan:
            r.fail(f"[H#] {name}: 가설 {', '.join(orphan)} 가 {label}에서 참조되지 않음")
    # 정의되지 않은 H# 참조
    for name in FILES:
        refs = set(H_ID_RE.findall(read(prd, name)))
        unknown = sorted(refs - defined)
        if unknown and name != "11-bml-log.md":  # 로그는 기각된 가설 이력을 가질 수 있음
            r.warn(f"[H#] {name}: 01에 없는 가설 참조 {', '.join(unknown)}")
    r.ok(f"[H#] 가설 {len(defined)}개 정의·참조 검사 완료")


def rule_metrics_cover_hypotheses(prd: Path, r: Report) -> None:
    t01 = read(prd, "01-problem-and-hypotheses.md")
    t05 = read(prd, "05-metrics.md")
    defined = {row[0] for row in table_rows(section(t01, "## 3. 가설 목록")) if row and H_ID_RE.fullmatch(row[0])}
    rows = table_rows(section(t05, "## 2. AARRR 지표"))
    covered = set()
    for row in rows:
        covered |= set(H_ID_RE.findall(" ".join(row)))
    missing = sorted(defined - covered)
    if missing:
        r.fail(f"[M#] 05 §2 지표 표에 가설 {', '.join(missing)} 를 검증하는 지표가 없음")
    # 가설(H#)에 연결된 지표만 숫자 목표를 요구한다. Revenue처럼 "측정만" 하는 단계는 가설 열이 "—"이면 면제.
    linked = [row for row in rows if len(row) >= 8 and H_ID_RE.search(row[7])]
    no_num = [row[0] for row in linked if not NUMBER_RE.search(row[5])]
    if no_num:
        r.fail(f"[M#] 05 §2: 가설에 연결됐는데 목표(MVP) 열에 숫자가 없는 지표 → {', '.join(no_num)}")
    r.ok("[M#] 지표-가설 커버리지 검사 완료")


def rule_mvp_in_items_have_hypothesis(prd: Path, r: Report) -> None:
    t03 = read(prd, "03-solution-and-mvp.md")
    rows = table_rows(section(t03, "## 3. MVP 범위 (In / Out)"))
    if not rows:
        r.fail("[MVP] 03 §3 In/Out 표를 찾지 못함")
        return
    bad = []
    for row in rows:
        if len(row) < 3:
            continue
        feat, scope, hyp = row[0], row[1], row[2]
        note = row[3] if len(row) > 3 else ""
        if scope.lower().startswith("in"):
            if not H_ID_RE.search(hyp) and not re.search(r"측정 장치|최소 동작", note):
                bad.append(feat)
    if bad:
        r.fail(f"[MVP] 03 §3: 가설 없는 In 항목 → {', '.join(bad)} (측정 장치/최소 동작 조건이면 비고에 명시)")
    if "## 4. MVP 성공 기준" in t03 and not M_ID_RE.search(section(t03, "## 4. MVP 성공 기준")):
        r.fail("[MVP] 03 §4 성공 기준에 M# 인용 없음")
    r.ok("[MVP] In/Out 검사 완료")


def rule_tech_stack_table(prd: Path, r: Report) -> None:
    t08 = read(prd, "08-tech-stack.md")
    rows = table_rows(section(t08, "## 2. 계층별 스택"))
    if not rows:
        r.fail("[stack] 08 §2 계층별 표를 찾지 못함")
        return
    joined = " ".join(row[0] for row in rows if row)
    for layer in REQUIRED_LAYERS_08:
        if layer not in joined:
            r.fail(f"[stack] 08 §2: 계층 '{layer}' 행 없음")
    for row in rows:
        if len(row) < 6:
            r.fail(f"[stack] 08 §2: '{row[0]}' 행이 6열 미만")
            continue
        empty = [i for i, c in enumerate(row[:6]) if not c or c in ("—", "-")]
        if empty:
            r.fail(f"[stack] 08 §2: '{row[0]}' 행의 빈 열 {len(empty)}개 (근거·대안·비용·리스크는 비워 둘 수 없음)")
    if "ADR-" not in t08:
        r.warn("[stack] 08: ADR 블록 없음 (큰 결정 1개 이상 권장)")
    nots = table_rows(section(t08, "## 4. 지금 하지 않을 것"))
    if len(nots) < 3:
        r.fail(f"[stack] 08 §4 '지금 하지 않을 것' {len(nots)}개 — 최소 3개")
    r.ok("[stack] 기술 스택 표 검사 완료")


def rule_milestones(prd: Path, r: Report) -> None:
    t09 = read(prd, "09-milestones.md")
    t10 = read(prd, "10-risks-and-pivot.md")
    blocks = re.split(r"^### (MS\d)", section(t09, "## 2. 마일스톤 상세"), flags=re.M)
    # blocks = [pre, 'MS0', body, 'MS1', body, ...]
    ids = blocks[1::2]
    bodies = blocks[2::2]
    if len(ids) < 4:
        r.fail(f"[milestone] 09 §2: 마일스톤 블록 {len(ids)}개 — '### MS0 — …' ~ '### MS3 — …' 4개 필요 (M0가 아니라 MS0)")
    pivots = set(P_ID_RE.findall(section(t10, "## 3. 사전 정의된 Pivot 옵션")))
    for mid, body in zip(ids, bodies):
        if not re.search(r"검증 가설\s*:\s*.*H\d", body):
            r.fail(f"[milestone] {mid}: '검증 가설: H#' 줄 없음")
        m = re.search(r"종료 조건\s*:\s*(.*)", body)
        if not m or not NUMBER_RE.search(m.group(1)):
            r.fail(f"[milestone] {mid}: 숫자 종료 조건 없음")
        if "No-Go" not in body:
            r.fail(f"[milestone] {mid}: No-Go 분기 없음")
        else:
            refs = set(P_ID_RE.findall(body))
            unknown = sorted(refs - pivots)
            if unknown:
                r.fail(f"[milestone] {mid}: No-Go가 가리키는 {', '.join(unknown)} 가 10 §3에 없음")
    if "gantt" not in t09:
        r.warn("[milestone] 09 §4: Mermaid gantt 없음 (권장)")
    r.ok("[milestone] 마일스톤 검사 완료")


def rule_pivot_triggers_numeric(prd: Path, r: Report) -> None:
    t10 = read(prd, "10-risks-and-pivot.md")
    rows = table_rows(section(t10, "## 2. Pivot 트리거"))
    if not rows:
        r.fail("[pivot] 10 §2 트리거 표 없음")
        return
    for row in rows:
        if len(row) >= 2 and not NUMBER_RE.search(row[1]):
            r.fail(f"[pivot] 10 §2 트리거 '{row[0]}' 조건에 숫자가 없음")
    if not table_rows(section(t10, "## 3. 사전 정의된 Pivot 옵션")):
        r.fail("[pivot] 10 §3 Pivot 옵션 표 없음")
    r.ok("[pivot] Pivot 트리거·옵션 검사 완료")


def rule_bml_log(prd: Path, r: Report) -> None:
    t11 = read(prd, "11-bml-log.md")
    if not re.search(r"^## Cycle 0", t11, flags=re.M):
        r.fail("[log] 11: '## Cycle 0 — 초기 가정' 블록 없음")
    memo = section(t11, "## 검토 메모")
    if not table_rows(memo):
        r.warn("[log] 11 검토 메모가 비어 있음 — 제출 전 검토 내역을 남길 것")
    r.ok("[log] BML 로그 검사 완료")


BASE_RULES = [
    rule_files_exist,
    rule_header_and_meta,
    rule_required_headings,
    rule_no_placeholders,
    rule_hypothesis_references,
    rule_metrics_cover_hypotheses,
    rule_mvp_in_items_have_hypothesis,
    rule_tech_stack_table,
    rule_milestones,
    rule_pivot_triggers_numeric,
    rule_bml_log,
]

# ---------------------------------------------------------------------------
# 학생 확장 지점 (과제 Part A-3): 아래에 함수를 추가하고 CUSTOM_RULES 에 등록
# 예시 규칙 두 개가 주석으로 있다. 참고해서 자신만의 규칙을 최소 2개 작성할 것.
# ---------------------------------------------------------------------------

# 아래 규칙은 기본 규칙이 "형식"만 볼 때 놓치는 *연결의 의미*를 검사한다.
# 변경 이력:
#   2026-12-08  rule_ms0_targets_top_risk, rule_threshold_consistency, rule_team_capacity,
#               rule_events_match, rule_sources 추가. PRD v0에서 기본 규칙은 통과했지만
#               MS0이 1순위 가설이 아니었고(H1 vs H2) 본인 FTE 합계가 주당 시간 가정을
#               넘었던 것을 사람이 발견 → 같은 실수를 스크립트가 잡도록 규칙화.

VALUE_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")


def _first_number(text: str) -> float | None:
    m = VALUE_RE.search(text.replace(",", ""))
    return float(m.group()) if m else None


def _metric_targets(prd: Path) -> dict[str, float]:
    """05 §2 표에서 M# → 목표(MVP) 숫자."""
    out = {}
    for row in table_rows(section(read(prd, "05-metrics.md"), "## 2. AARRR 지표")):
        if len(row) >= 6 and M_ID_RE.fullmatch(row[0]):
            n = _first_number(row[5])
            if n is not None:
                out[row[0]] = abs(n)
    return out


def _ge_claims(text: str) -> list[tuple[str, float]]:
    """'M2 잠금 자발 복귀율 ≥ 70%' 같은 문장에서 (M#, 숫자) 쌍을 뽑는다. 줄을 넘지 않는다."""
    pairs = []
    for m in re.finditer(r"\b(M\d+)\b[^\n≥|]{0,40}≥\s*([-+]?\d+(?:\.\d+)?)", text):
        pairs.append((m.group(1), abs(float(m.group(2)))))
    return pairs


def rule_ms0_targets_top_risk(prd: Path, r: Report) -> None:
    """01 §4 순위 1위 가설을 09 MS0이 검증하는지 (bml-cycle.md §3: MS0 = 가장 위험한 가정)."""
    rank = section(read(prd, "01-problem-and-hypotheses.md"), "## 4. 가장 위험한 가정 순위")
    first = H_ID_RE.search(rank)
    if not first:
        r.fail("[custom:ms0] 01 §4 순위에서 H#를 찾지 못함")
        return
    body = re.split(r"^### MS1", section(read(prd, "09-milestones.md"), "## 2. 마일스톤 상세"), flags=re.M)[0]
    line = re.search(r"검증 가설\s*:\s*(.*)", body)
    if not line or first.group() not in H_ID_RE.findall(line.group(1)):
        got = line.group(1).strip() if line else "없음"
        r.fail(f"[custom:ms0] 09 MS0 검증 가설({got})이 01 §4 순위 1위 {first.group()} 가 아님")
    else:
        r.ok(f"[custom:ms0] MS0이 1순위 가설 {first.group()} 검증")


def rule_threshold_consistency(prd: Path, r: Report) -> None:
    """같은 M#의 목표 숫자가 05 §2 · 06 §3 통과 · 03 §4 · 09 §1·§2 에서 동일한지."""
    targets = _metric_targets(prd)
    if not targets:
        r.fail("[custom:threshold] 05 §2에서 숫자 목표를 가진 M#를 찾지 못함")
        return
    bad = []
    for row in table_rows(section(read(prd, "06-experiment-plan.md"), "## 3. 판단 기준")):
        if len(row) >= 3 and M_ID_RE.search(row[1]):
            mid = M_ID_RE.search(row[1]).group()
            n = _first_number(row[2])
            if mid in targets and n is not None and abs(n) != targets[mid]:
                bad.append(f"06 {row[0]} {mid} 통과 {row[2]} ≠ 05 목표 {targets[mid]:g}")
    sources = [
        ("03 §4", section(read(prd, "03-solution-and-mvp.md"), "## 4. MVP 성공 기준")),
        ("09", read(prd, "09-milestones.md")),
    ]
    for label, text in sources:
        for mid, n in _ge_claims(text):
            if mid in targets and n != targets[mid]:
                bad.append(f"{label} {mid} ≥ {n:g} ≠ 05 목표 {targets[mid]:g}")
    for b in sorted(set(bad)):
        r.fail(f"[custom:threshold] {b}")
    if not bad:
        r.ok("[custom:threshold] 03·05·06·09 목표 숫자 일치")


def rule_team_capacity(prd: Path, r: Report) -> None:
    """07 §1 FTE가 숫자이고 담당 마일스톤이 MS#이며, '본인' 행 FTE 합계가 00의 주당 시간 가정(÷40)을 넘지 않는지."""
    rows = table_rows(section(read(prd, "07-team.md"), "## 1. 역할과 책임"))
    own = 0.0
    for row in rows:
        if len(row) < 6:
            r.fail(f"[custom:team] 07 §1 '{row[0]}' 행이 6열 미만")
            continue
        n = _first_number(row[3])
        if n is None:
            r.fail(f"[custom:team] 07 §1 '{row[0]}' 투입(FTE)에 숫자 없음")
            continue
        if not MS_ID_RE.search(row[4]):
            r.fail(f"[custom:team] 07 §1 '{row[0]}' 담당 마일스톤에 MS# 없음")
        if "본인" in row[5]:
            own += n
    hours = re.search(r"주\s*(\d+)\s*시간", read(prd, "00-overview.md"))
    if hours:
        cap = int(hours.group(1)) / 40
        if own > cap + 1e-9:
            r.fail(f"[custom:team] 07 §1 본인 FTE 합계 {own:g} > 00 가정 주 {hours.group(1)}시간 = {cap:g} FTE")
            return
    r.ok(f"[custom:team] 역할 FTE·마일스톤 검사 완료 (본인 합계 {own:g})")


def rule_events_match(prd: Path, r: Report) -> None:
    """04 §3 이벤트 이름과 05 §4 이벤트 이름이 일치하는지."""
    ev = re.compile(r"`([a-z][a-z0-9_]+)`")
    e04 = set(ev.findall(section(read(prd, "04-requirements.md"), "## 3. 비기능 요구사항")))
    e05 = set(ev.findall(section(read(prd, "05-metrics.md"), "## 4. 측정 방법과 이벤트")))
    if not e05:
        r.fail("[custom:events] 05 §4에 `snake_case` 이벤트가 없음")
    elif e04 != e05:
        r.fail(f"[custom:events] 04/05 이벤트 불일치: 04에만 {sorted(e04 - e05)}, 05에만 {sorted(e05 - e04)}")
    else:
        r.ok(f"[custom:events] 04/05 이벤트 {len(e05)}개 일치")


def rule_sources(prd: Path, r: Report) -> None:
    """과제 §9: 가격·수치 출처를 08과 05에 남긴다. 08 §2 비용 열은 URL 또는 '출처' 각주를 가져야 하고,
    08에는 확인일(YYYY-MM-DD)이 적힌 출처 목록이, 05에는 '출처' 줄이 있어야 한다."""
    t08 = read(prd, "08-tech-stack.md")
    rows = table_rows(section(t08, "## 2. 계층별 스택"))
    before = len(r.fails)
    no_src = [row[0] for row in rows if len(row) >= 5 and not re.search(r"https?://|\[S\d+\]", row[4])]
    if no_src:
        r.fail(f"[custom:source] 08 §2 비용 열에 출처(URL 또는 [S#]) 없음 → {', '.join(no_src)}")
    if not re.search(r"출처[\s\S]*https?://[\s\S]*\d{4}-\d{2}-\d{2}", t08):
        r.fail("[custom:source] 08에 확인일이 있는 출처 목록 없음")
    if "출처" not in read(prd, "05-metrics.md"):
        r.fail("[custom:source] 05에 목표치 출처 없음")
    if len(r.fails) == before:
        r.ok("[custom:source] 08·05 출처 검사 완료")


CUSTOM_RULES: list = [
    rule_ms0_targets_top_risk,
    rule_threshold_consistency,
    rule_team_capacity,
    rule_events_match,
    rule_sources,
]

# ---------------------------------------------------------------------------


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    prd = Path(argv[1])
    strict = "--strict" in argv
    if not prd.is_dir():
        print(f"디렉터리 없음: {prd}")
        return 2

    r = Report()
    for rule in BASE_RULES + CUSTOM_RULES:
        try:
            rule(prd, r)
        except Exception as e:  # 규칙 자체의 버그가 검증을 멈추지 않도록
            r.fail(f"[internal] {rule.__name__} 실행 오류: {e}")

    print(f"validate_prd — {prd}\n")
    for m in r.fails:
        print("FAIL ", m)
    for m in r.warns:
        print("WARN ", m)
    for m in r.passes:
        print("ok   ", m)
    print(f"\n결과: FAIL {len(r.fails)} · WARN {len(r.warns)} · ok {len(r.passes)}")
    failed = bool(r.fails) or (strict and bool(r.warns))
    print("=> " + ("실패 — 위 항목을 고치고 다시 실행" if failed else "통과"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
