# 00. 제품 개요

| 제품 | 버전 | 최종 수정 | 관련 가설 |
|---|---|---|---|
| POSI-SEE | 0.2 | 2026-12-08 | 전체 |

> 기본 가정 (사용자 미응답 항목): 팀 1인·주 20시간, 예산 월 5만 원, 2주 × 4 마일스톤. 현재 단계는 저장소에서 판별 (프로토타입, 실사용자 0)

## 1. 한 줄 정의

**노트북으로 장시간 공부하는 대학생**이 **몰입할수록 자세가 무너지는 문제**를 겪을 때 **POSI-SEE**로 **바로 앉아야만 화면이 풀리는 강제 교정**을 얻는다.

## 2. 비전과 현재 단계

- 비전 (3년): 책상 앞에서 일하는 모든 사람이 별도 기기 없이 웹캠만으로 바른 자세를 습관으로 만든다
- 현재 단계: 프로토타입 — DevDay 출품 exe 동작, 실사용 검증 전. 다음 할 일: MS0 잠금 수용성 검증(H2)
- 이번 PRD의 범위: MS0~MS3 (8주, 2026-12-09 ~ 2027-02-02)

## 3. Lean Canvas 요약

| 칸 | 내용 (2줄 이내) | 상세 |
|---|---|---|
| 문제 | 몰입하면 자세를 잊음 / 알림은 무시됨 / 교정 기기는 비쌈 | [01](01-problem-and-hypotheses.md) |
| 고객 세그먼트 | Windows 노트북으로 장시간 공부하는 공대생 | [02](02-target-customer.md) |
| 고유 가치 제안 | 바로 앉아야만 풀리는 화면 잠금 | [03](03-solution-and-mvp.md) |
| 솔루션 | 자세 판단, 3초 잠금·자동 해제, 종료 리포트(+ 자발 복귀·Esc 기록) | [03](03-solution-and-mvp.md) |
| 채널 | 학과 동기·DevDay 참가자 10명 → 학과 단톡·에브리타임 100명 | [02](02-target-customer.md) |
| 수익 흐름 | 가설 단계 (M6 유료 의향 측정만) | [01](01-problem-and-hypotheses.md) |
| 비용 구조 | 서버·SaaS 고정비 $0 (로컬 처리), 참가자 보상 월 4만 원 | [08](08-tech-stack.md) |
| 핵심 지표 | NSM 주간 바른 자세 시간, M2 자발 복귀율 ≥ 70%, M3 주 4일 사용 ≥ 40% | [05](05-metrics.md) |
| 경쟁 우위 | 아직 없음 (강제 개입 방식은 복제 쉬움, 영상 무전송 원칙이 신뢰 요소 후보) | [10](10-risks-and-pivot.md) |

## 4. 문서 맵

| 파일 | 답하는 질문 | 변경 빈도 |
|---|---|---|
| [01-problem-and-hypotheses](01-problem-and-hypotheses.md) | 무엇이 틀리면 망하는가? | 사이클마다 |
| [02-target-customer](02-target-customer.md) | 첫 10명은 누구인가? | 세그먼트 Pivot 시 |
| [03-solution-and-mvp](03-solution-and-mvp.md) | 가장 싼 검증 제품은? | 사이클마다 |
| [04-requirements](04-requirements.md) | 개발자는 무엇을 만드는가? | MVP 범위 변경 시 |
| [05-metrics](05-metrics.md) | 어떤 숫자로 판단하는가? | 목표치 보정 시 |
| [06-experiment-plan](06-experiment-plan.md) | 어떻게 검증하는가? | 사이클마다 |
| [07-team](07-team.md) | 누가 하는가? | 마일스톤 통과 시 |
| [08-tech-stack](08-tech-stack.md) | 무엇으로, 왜? | 드묾 |
| [09-milestones](09-milestones.md) | 언제 무엇을 보고 넘어가는가? | 사이클마다 |
| [10-risks-and-pivot](10-risks-and-pivot.md) | 언제 어디로 바꾸는가? | Pivot 시 |
| [11-bml-log](11-bml-log.md) | 무엇을 배웠는가? | 사이클마다 추가 |
