# DevDay_POSI-SEE
DevDay 출품 자세교정 프로그램 POSI-SEE

## 과제 5 — BML 기반 Lean PRD Skill

| 제출물 | 위치 |
| --- | --- |
| lean-prd Skill | [`.claude/skills/lean-prd/`](.claude/skills/lean-prd/SKILL.md) — Claude Code에서 `/lean-prd` 또는 "PRD 만들어줘" |
| PRD 12종 + 검증 결과 | [`docs/prd/`](docs/prd/00-overview.md), [`VALIDATION.txt`](docs/prd/VALIDATION.txt) |
| BML 사이클 증빙 | [`docs/prd/11-bml-log.md`](docs/prd/11-bml-log.md), [`experiments/cycle-1/`](experiments/cycle-1/README.md) |
| Skill 호출 기록 | [`docs/skill-session.md`](docs/skill-session.md) |
| 회고 | [`RETROSPECTIVE.md`](RETROSPECTIVE.md) |

```bash
python3 .claude/skills/lean-prd/scripts/validate_prd.py docs/prd
python3 experiments/aggregate_reports.py experiments/cycle-1/data --start 2026-12-09 --end 2026-12-11
```

기존 DevDay PRD는 [`POSI-SEE PRD.md`](POSI-SEE%20PRD.md)(구현 명세), 린 PRD는 `docs/prd/`(가설·실험 계획)입니다.

## 웹페이지링크
https://posi-see-rlaalflso.apps.dauai.org/

## MVP

웹캠으로 거북목·구부정함·한쪽 기울어짐·턱 괴기를 감지하고, 나쁜 자세가 3초 이어지면 경고 오버레이를 띄우고 화면을 잠가(키보드·마우스 차단) 자세를 바로잡게 하는 Windows 프로그램. 프로그램을 닫으면 그날의 자세 리포트를 보여 줍니다. 범위와 규칙은 [POSI-SEE PRD.md](POSI-SEE%20PRD.md) 참고.

### 실행

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

1. 바른 자세로 앉아 얼굴과 양 어깨가 보이게 합니다. 처음 실행하면 사람이 보이는 즉시 3초간 기준 자세를 측정하고, 이후엔 **기준 자세 저장** 버튼으로 다시 측정합니다 (`%APPDATA%\POSI-SEE\baseline.json`에 저장)
2. 판단 지표 (MediaPipe 코 0 · 눈 2, 5 · 어깨 11, 12, 최근 10프레임 이동평균, 모두 기준값 대비 변화율)
   - **A 얼굴 크기** = 눈 사이 거리 ÷ 어깨 폭 → 기준보다 15% 이상 커지면 나쁜 자세 (머리가 앞으로 나옴)
   - **B 목 길이** = (어깨 중심 y − 코 y) ÷ 어깨 폭 → 기준보다 20% 이상 줄면 나쁜 자세 (구부정함)
   - **C 고개 숙임** = (코 y − 눈 중심 y) ÷ 눈 사이 거리 → 25% 이상 커지면 경고 메시지만 (개입 없음)
   - **D 어깨 기울기** = (왼어깨 y − 오른어깨 y) ÷ 어깨 폭 → 기준과 0.12 이상 차이 나면 나쁜 자세 (한쪽으로 치우침)
3. **턱 괴기** (나쁜 자세): 손(손목 15·16 / 검지 19·20 중 턱에 가장 가까운 점)과 턱(입 양끝 9·10 중심) 거리 ÷ 어깨 폭 < 0.3이면 턱 괴기, 0.4 이상 떨어지면 해제. 턱을 받치는 손만 셉니다 (손목이 턱보다 아래, 코보다 위의 점은 제외 — 그냥 손을 든 건 무시). 감지 실패보다 먼저 판단하고, 턱 괴기 동안은 A·B·C·D를 판단하지 않습니다
4. A·B·D 중 하나라도 넘거나 턱 괴기면 **나쁜 자세** → 3초 지속 시 경고 오버레이 + 화면 잠금 (Esc 외 모든 키보드·마우스 입력 차단, 모든 모니터를 덮어 터치패드 스크롤·제스처도 차단)
5. A +7% 이내, B −10% 이내, D ±0.06 이내로 **모두** 돌아와 2초 유지 → 잠금 해제. **Esc**(어느 창에서든) 긴급 정지, **일시정지** 버튼으로 감시 중단
6. **민감도**: 낮음(A 20% / B 25% / D 0.16) · 보통(A 15% / B 20% / D 0.12, 기본) · 높음(A 10% / B 15% / D 0.08). 메인 창에서 바꾸며 `settings.json`에 저장
7. **테스트 모드** (`.venv\Scripts\python run.py --debug` 또는 `POSISEE_DEBUG=1`): 웹캠 미리보기 위에 A·B·C·D 현재값, 기준값, 변화율, 손-턱 거리 비율과 상태(정상 / 나쁜 자세 / 턱 괴기 / 감지 실패)를 실시간 표시. 일반 실행에선 숨김
8. 자세 상태는 **게이지 바**(정상/주의/나쁜 자세 구간 + ▲ 현재 위치, 기준 자세 100점)로 표시되고, **상시 게이지**가 다른 창과 잠금 화면 위에 떠 있습니다 (처음엔 좌측 상단, 끌어서 옮기면 위치 기억, 버튼으로 숨김/표시)
9. 사람이 10초 이상 안 보이면 **자리 비움**으로 표시하고 기록에서 제외 (빈 의자·배경이 잠깐 사람으로 잡히는 오검출은 무시: 안 보였던 시간만큼, 최대 1초 연속으로 보여야 복귀)
10. 프로그램을 닫으면 **자세 리포트** 창이 뜹니다
    - 바른 자세 유지율(링), 평균 자세 점수
    - 자세 경고 횟수, 경고 후 평균 복귀 시간, 측정 시간(전체 세션), 자리 비움 시간
    - 잘못된 자세 원인 분석(구부정함 / 머리가 앞으로 나옴 / 한쪽으로 기울어짐 / 턱 괴기 비율 막대), 경고 전 평균 유지 시간
    - 가장 많은 원인에 맞춘 자세 개선 가이드
    - 요약은 `%APPDATA%\POSI-SEE\reports.jsonl`에 한 줄씩 쌓입니다 (30초 단위 점수 타임라인 포함). 측정 시간이 1초 미만이면 리포트를 생략합니다

눈·어깨 visibility가 0.5 미만이거나 웹캠 프레임이 1초 이상 끊기면 감지 실패로 보고 개입을 즉시 멈춥니다. 잠금 중에도 Esc와 Ctrl+Alt+Del은 항상 동작하고, Windows가 조용히 푸는 입력 훅은 1초마다 다시 겁니다. 예전 방식(강제 스크롤)을 쓰려면 `config.py`의 `INTERVENTION`을 `"scroll"`로 바꾸면 됩니다.

### 구조

| 파일 | 역할 |
| --- | --- |
| `posisee/config.py` | 민감도별 기준(A/B/D), 회복 범위, 대기 3초 등 기본값, 기준 자세·설정·게이지 위치·리포트 저장 |
| `posisee/posture.py` | A·B·C·D 지표, 턱 괴기, 자리 비움, 히스테리시스 판정, 상태 머신(정상→나쁜 자세→개입) |
| `posisee/camera.py` | OpenCV 웹캠 + MediaPipe Pose Landmarker 스레드 |
| `posisee/winctl.py` | 화면 잠금(저수준 입력 훅, Esc 통과, 재설치), 대상 창 스크롤, 전역 Esc 감지 |
| `posisee/overlay.py` | 경고 오버레이 (잠금: 모든 모니터를 덮고 입력 흡수 / 스크롤: 포커스·클릭 통과) |
| `posisee/gauge.py` | 자세 게이지 바, 끌어서 옮길 수 있는 상시 게이지 창 |
| `posisee/report.py` | 점수·구간 계산, 세션 기록, 리포트 요약 |
| `posisee/report_view.py` | 종료 시 자세 리포트 창 |
| `posisee/app.py` | 메인 창과 감시 흐름 |
| `assets/posisee.ico` | 앱·exe 아이콘 |
| `models/pose_landmarker_lite.task` | MediaPipe 자세 모델 |

임계값 같은 수치는 `config.py` 한 곳에서 바꾸면 됩니다.

### 테스트 / 빌드

```bash
.venv\Scripts\python -m unittest discover -s tests -t .
```

```bash
build.bat
```

`build.bat`는 PyInstaller로 아이콘과 모델을 포함한 `dist\POSI-SEE.exe` 단일 파일을 만듭니다.
