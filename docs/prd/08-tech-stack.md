# 08. 기술 스택

| 제품 | 버전 | 최종 수정 | 관련 가설 |
|---|---|---|---|
| POSI-SEE | 0.1 | 2026-12-08 | 전체 |

선택 원칙: ① 2주 내 첫 사용자 도달 ② 분석 이벤트 심기 쉬움 ③ Feature Flag 가능 ④ 팀이 이미 아는 것 ⑤ 무료/종량제 시작

## 1. 아키텍처 개요

```mermaid
flowchart LR
  U[사용자 PC 웹캠] --> APP[POSI-SEE exe<br/>PySide6 + MediaPipe]
  APP -. 이벤트 .-> PH[PostHog<br/>분석 + Feature Flag]
  L[랜딩 페이지<br/>Vercel] -. download_clicked .-> PH
  L --> GHR[GitHub Releases<br/>exe 배포]
```

## 2. 계층별 스택

| 계층 | 선택 | 선택 근거 (MVP 관점) | 검토한 대안 | 월 비용 (예상) | 리스크 / 전환 조건 |
|---|---|---|---|---|---|
| 프론트엔드 | PySide6 데스크톱 UI (기존) | ④ 이미 구현 완료, 오버레이·전체 화면 입력 흡수 가능 | Electron (웹캠·훅 가능하나 재작성 2주+), Tkinter (반투명 오버레이 약함) | $0 | 다국어·복잡 UI 필요 시 재검토 |
| 백엔드 / API | 없음 (로컬 처리) | ① 서버 없이 MVP 성립 | Supabase (계정·리포트 동기화, 지금은 불필요) | $0 | 리포트 동기화 필요 시 Supabase |
| 데이터 | 로컬 JSON/JSONL (`%APPDATA%\POSI-SEE`) | ① 기존 구현, 개인정보 최소 | SQLite (조회 필요 없음) | $0 | 기록 조회 화면 생기면 SQLite |
| 인증 | 없음 | 계정이 검증할 가설 없음 | Supabase Auth | $0 | 동기화 도입 시 |
| 호스팅 / 배포 | GitHub Releases + Vercel 랜딩 | ① 무료, 링크 하나로 배포 | Microsoft Store (심사 대기), 자체 서버 | $0 (확인 필요: https://vercel.com/pricing) | 다운로드 급증 시 CDN 검토 |
| 분석 · 실험 | PostHog | ②③ 이벤트·코호트·Feature Flag 한 도구 | Amplitude, GA4 | $0 무료 티어 (확인 필요: https://posthog.com/pricing) | 무료 한도 초과 시 샘플링 |
| CI/CD | GitHub Actions | 테스트 + validate_prd 자동 실행 | 로컬 빌드 | $0 (확인 필요) | Windows 러너 분 소진 시 로컬 빌드 |
| AI/ML | MediaPipe Pose Landmarker lite | ④ 기존 구현, CPU에서 실시간 | OpenPose(무거움), MoveNet | $0 | 오탐이 H2 실패 원인이면 full 모델 |

### ADR-1: 분석은 PostHog
- 상황: 잠금 해제 원인(자세/Esc)을 사용자별로 모아야 함
- 결정: PostHog Python SDK로 이벤트 전송
- 결과: 대시보드·코호트를 바로 씀
- 되돌릴 조건: 참가자가 전송을 거부하면 수동 수집

## 3. 분석 · 실험 · Feature Flag

- 이벤트 수집: PostHog — `04-requirements.md` §3 이벤트 표 기준
- Feature Flag: PostHog — 잠금/스크롤 개입 방식을 50%씩 노출
- 일일 지표 수집: GitHub Actions `.github/workflows/metrics.yml` — 임계값 미달 시 Issue 자동 생성
- 코호트: 설치 주차 기준 리텐션

## 4. 지금 하지 않을 것

| 하지 않을 것 | 다시 검토할 조건 |
|---|---|
| macOS·Linux 지원 | Windows에서 M3 ≥ 40% 확인 후 |
| 계정·클라우드 동기화 | 여러 PC 사용 요청이 인터뷰 5건 이상 |
| 정면+측면 웹캠 2대 | 오탐이 H2 실패의 주원인일 때 |
| 코드 서명 인증서 | 다운로드 전환(M1)이 SmartScreen 경고 때문에 낮다는 증거가 있을 때 |
