# 09. 마일스톤

| 제품 | 버전 | 최종 수정 | 관련 가설 |
|---|---|---|---|
| POSI-SEE | 0.1 | 2026-12-08 | H1~H5 |

마일스톤은 기능 묶음이 아니라 **검증 단위**다. 종료 조건은 `05-metrics.md` 목표치를 인용한다.

## 1. 마일스톤 개요

| ID | 이름 | 기간 | 검증 가설 | 핵심 산출물 | 종료 조건 | No-Go 시 |
|---|---|---|---|---|---|---|
| MS0 | 문제 검증 | W1~W2 | H1 | 인터뷰 10건, 랜딩 페이지 | M1 ≥ 15% | P2 |
| MS1 | 개입 수용성 검증 | W3~W4 | H2 | exe + 이벤트, 참가자 5명 | M2 ≥ 70% | P1 |
| MS2 | 리텐션·효과 검증 | W5~W6 | H3, H4 | 트레이 상주, 참가자 15명 | M3 ≥ 40%, M4 ≥ +10%p | P1 |
| MS3 | 성장 검증 | W7~W8 | H5 | 리포트 공유, 추천 링크 | M5 ≥ 0.3 | P4 |

## 2. 마일스톤 상세

### MS0 — 문제 검증 (W1~W2)
- 검증 가설: H1
- MVP 유형: Landing page
- 산출물: 인터뷰 10건, 다운로드 버튼이 있는 랜딩
- 종료 조건: M1 ≥ 15% (방문자 200명)
- Go: MS1로
- No-Go: M1 < 7% → `10-risks-and-pivot.md` P2. 회색 지대 → 문구 A/B 1회
- 담당: PM

### MS1 — 개입 수용성 검증 (W3~W4)
- 검증 가설: H2
- MVP 유형: Single-feature
- 산출물: exe + PostHog 이벤트, 참가자 5명
- 종료 조건: M2 ≥ 70% (잠금 30회 이상)
- Go: MS2로
- No-Go: M2 < 50% → P1
- 담당: 데스크톱 개발, PM

### MS2 — 리텐션·효과 검증 (W5~W6)
- 검증 가설: H3, H4
- MVP 유형: Single-feature
- 산출물: 트레이 상주, 참가자 15명
- 종료 조건: M3 ≥ 40%, M4 ≥ +10%p
- Go: MS3로
- No-Go: M3 < 20% → P1
- 담당: 데스크톱 개발, PM

### MS3 — 성장 검증 (W7~W8)
- 검증 가설: H5
- MVP 유형: Single-feature
- 산출물: 리포트 공유 이미지, 추천 링크
- 종료 조건: M5 ≥ 0.3
- Go: 유료화 가설 수립
- No-Go: M5 < 0.1 → P4
- 담당: PM, 디자인 외주

## 3. GitHub 매핑

| PRD 요소 | GitHub |
|---|---|
| MS0~MS3 | Milestones (due = 각 2주 종료일) |
| H# | Issue · 라벨 `hypothesis` |
| E# | Issue · 라벨 `experiment` · Projects: Backlog → Running → Analysis → Shipped/Killed |
| MVP In 기능 | Issue · 라벨 `mvp` · 본문 `Validates: H#` |
| M# 지표 | `metrics.yml` 수집 · 임계값 미달 시 자동 Issue |

## 4. 일정

```mermaid
gantt
  title POSI-SEE 마일스톤
  dateFormat YYYY-MM-DD
  section MS0
  문제 검증 :m0, 2026-12-09, 14d
  section MS1
  개입 수용성 검증 :m1, after m0, 14d
  section MS2
  리텐션·효과 검증 :m2, after m1, 14d
  section MS3
  성장 검증 :m3, after m2, 14d
```
