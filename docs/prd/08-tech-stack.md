# 08. 기술 스택

| 제품 | 버전 | 최종 수정 | 관련 가설 |
|---|---|---|---|
| POSI-SEE | 0.2 | 2026-12-08 | 전체 |

선택 원칙: ① 2주 내 첫 사용자 도달 ② 분석 이벤트 심기 쉬움 ③ Feature Flag 가능 ④ 팀이 이미 아는 것 ⑤ 무료/종량제 시작
제약: 플랫폼 = Windows 10/11 데스크톱 (전역 입력 훅·모든 모니터 오버레이가 핵심 가설 H2에 필요해 브라우저로는 불가). 개인정보 = 영상은 메모리에서만, 전송 없음 (`04-requirements.md` §3). 이 두 제약과 충돌하는 선택지는 후보에서 뺐다.

## 1. 아키텍처 개요

```mermaid
flowchart LR
  subgraph PC[참가자 Windows PC]
    CAM[웹캠] --> CV[camera.py<br/>OpenCV + MediaPipe lite]
    CV --> PO[posture.py<br/>지표·상태 머신]
    PO --> UI[PySide6 메인 창·게이지]
    PO --> OV[overlay.py + winctl.py<br/>잠금 오버레이 · 저수준 훅]
    PO --> RP[report.py<br/>reports.jsonl]
  end
  RP -. 실험 종료 시 참가자가 업로드 .-> FORM[제출 폼<br/>Google Forms 파일 업로드]
  FORM --> AGG[aggregate_reports.py<br/>M2·M3·M4·M7]
  AGG --> ISS[GitHub Issue<br/>experiment E#]
  GHA[GitHub Actions<br/>windows-latest] --> REL[GitHub Releases<br/>POSI-SEE.exe]
  WEB[DevDay 웹페이지] --> REL
```

## 2. 계층별 스택

| 계층 | 선택 | 선택 근거 (MVP 관점) | 검토한 대안 | 월 비용 (예상) | 리스크 / 전환 조건 |
|---|---|---|---|---|---|
| 프론트엔드 | PySide6 데스크톱 UI (기존) | ④ DevDay에서 구현 완료, 반투명 최상단 오버레이·모든 모니터 덮기 가능 → 추가 구축 0일 | Electron (웹캠·훅 조합에 네이티브 모듈 필요, 재작성 2주+), Tkinter (반투명 오버레이·DPI 약함) | $0 — LGPLv3 [S1] | 상용 배포 시 LGPL 고지·동적 링크 확인. 웹 버전이 필요해지면(P3) 브라우저 확장으로 재구현 |
| 백엔드 / API | 없음 (전부 로컬 처리) | ① 서버 없이 H2·H3 측정 가능, ⑤ 고정비 0 | Supabase Edge Functions로 리포트 수신 (참가자 ≤ 15명엔 과함, 동의 화면 필요) | $0 [S2] | 참가자 30명+ 또는 반복 코호트가 필요해지는 MS2에서 opt-in 수신 API 검토 |
| 데이터 | 로컬 JSON/JSONL (`%APPDATA%\POSI-SEE`) (기존) | ① 기존 구현, 개인정보 최소 (집계 수치만) | SQLite (조회 화면이 없어 이점 없음), Supabase Postgres (원격 저장 — 개인정보 원칙과 충돌) | $0 [S2] | 리포트 기록 조회 화면이 가설로 올라오면 SQLite |
| 인증 | 없음 (참가자 코드 P01… 로 식별) | 계정이 검증할 가설이 없음, 설치 단계 하나 줄임 | Supabase Auth (MS2 원격 수집 시) | $0 [S2] | 여러 PC 동기화 요청이 인터뷰 5건 이상이면 |
| 호스팅 / 배포 | GitHub Releases (exe) + 기존 DevDay 웹페이지 | ① 링크 하나로 배포, 다운로드 수 API로 M1 분자 확보, 웹페이지는 이미 있음 | Microsoft Store (심사 기간이 2주 사이클을 늦춤, 개발자 계정 비용) | $0 [S3] | SmartScreen 경고로 설치 포기가 인터뷰 3건 이상이면 코드 서명 인증서 검토 [S6] |
| 분석 · 실험 | `reports.jsonl` + Google Forms 파일 업로드 + `aggregate_reports.py` | ② 필드 3개 추가(1일)로 M2·M3·M4 산출, 참가자 ≤ 15명엔 SDK보다 쌈, 전송 없음 원칙 유지 | PostHog Python SDK (자동 코호트·Feature Flag 강점, 그러나 연동·동의 화면 4일 + 원격 전송) [S4] | $0 [S5] | 참가자 30명+ (MS2 이후) 또는 A/B 반복 시 opt-in PostHog 도입 |
| CI/CD | GitHub Actions — ubuntu(테스트·validate_prd), windows-latest(PyInstaller 빌드·Release) | ① 사람이 잊어도 PRD 검증·빌드가 돔, 기존 `build.bat` 재사용 | 로컬 `build.bat` 수동 빌드 (지금 방식, 실수 가능) | $0 공개 저장소 / private는 무료 분 한도와 Windows 배수 확인 [S3] | Windows 러너 분 소진 시 Release 빌드만 로컬 |
| AI/ML (비전) | MediaPipe Pose Landmarker lite (기존) | ④ 기존 구현, CPU 실시간, 모델 파일 하나 | full/heavy 변형 (정확도↑ 속도↓), MoveNet (패키징 비용) | $0 — Apache 2.0 [S7] | 오탐이 Esc 사유 1위로 나오면 full 모델로 E1 재실험 |

### 출처

생성 환경에서 외부 웹 접속이 막혀 아래 페이지를 직접 열지 못했다. 사용자가 확인한 뒤 확인일을 날짜로 바꾼다.

- [S1] https://doc.qt.io/qtforpython-6/licenses.html — 확인일 미확인(생성일 2026-12-08) — PySide6 LGPLv3/상용 이중 라이선스
- [S2] https://supabase.com/pricing — 확인일 미확인(생성일 2026-12-08) — 현재 미사용, MS2 전환 시 Free 플랜 한도 확인
- [S3] https://docs.github.com/en/billing/concepts/product-billing/github-actions — 확인일 미확인(생성일 2026-12-08) — 공개 저장소 무료 여부, private 무료 분·Windows 배수, Releases 비용
- [S4] https://posthog.com/docs/libraries/python — 확인일 미확인(생성일 2026-12-08) — Python SDK·Feature Flag 지원
- [S5] https://workspace.google.com/products/forms/ — 확인일 미확인(생성일 2026-12-08) — 파일 업로드 질문은 응답자 Google 로그인 필요(제출 편의성 확인)
- [S6] https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options — 확인일 미확인(생성일 2026-12-08) — 코드 서명 옵션과 SmartScreen
- [S7] https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker — 확인일 미확인(생성일 2026-12-08) — 모델 변형(lite/full/heavy), 라이선스

### ADR-1: MS0~MS1 측정은 원격 SDK 없이 로컬 기록 + 수동 제출

- 상황: H2의 지표(자발 복귀율)를 얻으려면 잠금 해제 원인(자세/Esc)을 참가자별로 모아야 한다. PRD v0은 강의 기본 권장 도구인 PostHog SDK를 MVP 필수 항목으로 넣었으나, 웹캠 앱의 "아무것도 전송하지 않는다" 원칙과 충돌하고 동의 화면·연동에 4일이 든다
- 결정: `report.py` 요약에 `self_recoveries`·`esc_stops`·`pauses` 3개 필드를 더하고, 참가자가 실험 종료 시 `reports.jsonl`을 폼으로 제출, `aggregate_reports.py`로 집계한다
- 결과: 추가 구축 2.5일, 서버·계정·동의 화면 불필요. 대신 중간 집계가 늦고 제출 누락 위험 → 중간 점검 1회로 보완
- 되돌릴 조건: 참가자 30명 이상 또는 같은 지표를 3사이클 이상 반복 측정해야 할 때 opt-in PostHog 도입 (ADR-2로 기록)

## 3. 분석 · 실험 · Feature Flag

- 이벤트 수집: 로컬 `reports.jsonl` 세션 요약 — `04-requirements.md` §3 이벤트 표 기준. 제출은 참가자 코드만 적는 폼
- Feature Flag: 참가자 ≤ 15명이라 원격 플래그 대신 **설정 파일 + 참가자별 지정**. 회색 지대 재실험(민감도 "낮음")이나 "게이지 끔" 비교는 `settings.json` 값을 참가자별로 지정해 배포하고, 어떤 참가자가 어떤 조건인지 `experiments/cycle-N/README.md`에 기록
- 일일 지표 수집: MS0~MS1은 주 1회 수동 집계. 원격 수집(MS2+) 도입 시 GitHub Actions `metrics.yml`로 일 1회 집계, 임계값 미달 시 Issue 자동 생성
- 코호트: 실험 참여 시작일 기준 일별 사용(M3)

## 4. 지금 하지 않을 것

| 하지 않을 것 | 다시 검토할 조건 |
|---|---|
| 원격 분석 SDK·서버 수집 | 참가자 30명 이상 또는 3사이클 이상 반복 측정 (ADR-1) |
| macOS·Linux 지원 | Windows에서 M3 ≥ 40% 확인 후, 다른 OS 요청이 인터뷰 5건 이상 |
| 계정·클라우드 동기화 | 여러 PC 사용 요청이 인터뷰 5건 이상 |
| 정면+측면 웹캠 2대 | 오탐이 Esc 사유 1위이고 full 모델로도 해결 안 될 때 |
| 코드 서명 인증서·Microsoft Store | SmartScreen 때문에 설치 포기가 인터뷰 3건 이상 또는 M1 실패 |
| 설정 화면(대기 시간·제어 강도) | Esc 사유 인터뷰에 "대기 시간이 짧음"이 3건 이상 → P1과 함께 |
