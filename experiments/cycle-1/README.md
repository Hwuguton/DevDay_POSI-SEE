# Cycle 1 — E1: H2 잠금 수용성 검증 (MS0)

> 상태: **준비 완료, 실행 전.** 아래 "결과" 섹션은 실제 참가자 데이터가 들어온 뒤 채운다. 실제 사용자를 못 구하면 가상 데이터를 쓸 수 있지만, 그때는 파일명과 이 문서, `11-bml-log.md`에 **가상 데이터**라고 명시하고 생성 근거를 적는다(Part C 70% 상한).

## 가설과 판단 기준 (PRD 인용)

- H2: 우리는 POSI-SEE 사용자가 나쁜 자세로 화면이 잠겼을 때 Esc로 끄지 않고 자세를 바로잡아 잠금을 풀 것이라고 믿는다. M2 자발 복귀율이 70% 이상이면 참이다. (`docs/prd/01` §3)
- 왜 이 가설인가: 불확실성 4 × 치명도 5 = 20, 1순위. 화면 잠금은 기존 알림형 앱과 정반대의 강한 개입이고, 사용자가 Esc로 끄면 제품의 차별점이 사라진다.
- 판단 기준 (`docs/prd/06` §3 E1): **통과 M2 ≥ 70% / 실패 M2 < 50% / 사이(회색 지대)는 민감도 "낮음"으로 1회 재실험.** 참가자 5명 미만이거나 잠금 합계 30회 미만이면 실험 무효.
- 가드레일: M7 Esc 정지 비율 (측정만, 30% 이상이면 인터뷰에서 사유 확인)

## Build (2.5일)

| 항목 | 상태 | 위치 |
|---|---|---|
| 리포트 측정 필드 `self_recoveries`·`esc_stops`·`pauses` | 완료 | `posisee/report.py`, `posisee/app.py`, `tests/test_report.py` |
| 집계 스크립트 | 완료 | `experiments/aggregate_reports.py` |
| 참가자 안내 | 완료 | 팀원: `TEAM-GUIDE.md` (레포에서 `python run.py`), 외부: `participant-guide.md` (exe) |
| 사후 설문·인터뷰 질문 | 완료 | `survey-and-interview.md` |
| exe 빌드 (Windows) | **할 일** | `build.bat` → `dist\POSI-SEE.exe`, GitHub Release `v0.2-cycle1` |
| 제출 폼 (Google Forms: 참가자 코드 + 파일 업로드 + 설문) | **할 일** | 폼 링크를 여기에 기록 |
| 실험 Issue (`experiment` 라벨) | **할 일** | `.github/ISSUE_TEMPLATE/experiment.md` |

## 운영 절차

1. 참가자: **팀원 5명 전원** (코드 T01~T05) + 팀원이 1명씩 데려온 외부 참가자 (코드 P01~, 목표 5명). 코드는 개인 메시지로 알려 주고, 코드와 사람의 대응·연락처는 이 저장소 밖에 보관 (공개 저장소)
2. 설치 지원 (대면 또는 화면 공유 10분): SmartScreen 통과, 첫 실행 기준 자세 측정 확인. **민감도는 "보통" 그대로**, 이전 `reports.jsonl`이 있으면 삭제 후 시작
3. 12/09~12/11 3일 동안 공부할 때 켜 두기 (매일 1시간 이상 — 기간이 짧아 잠금 표본 30회를 모으려면 사용 시간이 필요)
4. 2일차(12/10) 중간 점검 메시지 1회 ("잘 쓰고 있나요? 문제 있으면 알려 주세요")
5. 12/11 밤 ~ 12/12 오전: `%APPDATA%\POSI-SEE\reports.jsonl` 제출 + 사후 설문 5문항 + 10분 인터뷰
6. 받은 파일을 `data/T01.jsonl`, `data/P01.jsonl` …로 저장 (내용에 개인정보 없음 — 날짜·수치만) 후 집계:

```bash
python3 experiments/aggregate_reports.py experiments/cycle-1/data --start 2026-12-09 --end 2026-12-11
```

7. 12/12에 출력과 인터뷰 요약을 아래 결과 섹션에 붙이고, Claude Code에서 `/lean-prd cycle` 실행 → `docs/prd/11-bml-log.md` Cycle 1 추가 및 결정에 따른 섹션 갱신

## 참가자 조건 기록

| 코드 | 시작일 | 민감도 | 비고 (환경: 노트북/모니터, 안경 등) |
|---|---|---|---|

## 결과

(실험 후 작성: 집계 스크립트 출력, 설문 집계, 인터뷰 핵심 인용 3개 이상, 스크린샷)
