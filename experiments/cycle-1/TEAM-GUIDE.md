# 팀원용 실험 참가 안내 (따라 하기)

**기간: 12/9(수) ~ 12/11(금), 하루 1시간 이상 · 제출: 12/11(금) 밤**

이 실험은 "화면이 잠겼을 때 Esc로 끄는지, 자세를 고쳐서 푸는지"를 봅니다. 평소처럼 쓰면 되고, Esc를 눌러도 괜찮습니다. 그것도 데이터입니다.

## 내 번호

| 번호 | GitHub |
|---|---|
| T01 | yuri473 |
| T02 | gyuhoo1129 |
| T03 | zmjiyam |
| T04 | somin1116 |
| T05 | tangtangcucu |

아래에서 `T0?`라고 쓴 곳은 **내 번호**로 바꿉니다 (예: `T03`).

---

## 0단계. VS Code 터미널 열기

1. VS Code에서 **File → Open Folder** → `DevDay_POSI-SEE` 폴더를 엽니다.
2. 위 메뉴 **Terminal → New Terminal** (단축키 ``Ctrl + ` ``)을 누릅니다.
3. 아래쪽에 `PS C:\...\DevDay_POSI-SEE>` 같은 줄이 나오면 준비 완료입니다.

> 아래 명령은 **한 줄씩** 복사해서 터미널에 붙여 넣고 Enter를 누릅니다.

## 1단계. 최신 코드 받기 (12/9, 한 번만)

측정 기능은 최신 main에만 있습니다. 꼭 하세요.

```
git checkout main
```
```
git pull
```

`Already up to date.` 또는 파일 목록이 나오면 성공입니다.

## 2단계. 실행 환경 확인 (12/9, 한 번만)

터미널 줄 맨 앞에 `(.venv)`가 보이면 **3단계로** 넘어갑니다.

안 보이면:

```
.venv\Scripts\Activate.ps1
```

- `(.venv)`가 생기면 성공.
- **"스크립트를 실행할 수 없으므로"** 오류가 나면 아래를 한 번 실행하고 위 명령을 다시 합니다.
  ```
  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
  ```
- **"경로를 찾을 수 없습니다"**가 나오면 `.venv`가 없는 것입니다. 아래 두 줄로 만듭니다 (몇 분 걸림).
  ```
  python -m venv .venv
  ```
  ```
  .venv\Scripts\python -m pip install -r requirements.txt
  ```
  그다음 `.venv\Scripts\Activate.ps1`을 다시 실행합니다.

## 3단계. 예전 기록 지우기 (12/9, 한 번만, 실험 시작 전)

테스트로 켜 봤던 기록이 섞이면 안 됩니다.

```
Remove-Item "$env:APPDATA\POSI-SEE\reports.jsonl"
```

"경로를 찾을 수 없습니다"라고 나오면 원래 기록이 없던 것이니 그대로 넘어가면 됩니다.

## 4단계. 실행하기 (12/9~12/11, 매일)

```
python run.py
```

- 처음에는 **얼굴과 양 어깨가 보이게 바르게 앉으면** 3초간 기준 자세를 잽니다.
- **민감도는 "보통" 그대로** 두세요.
- 자세가 3초 이상 무너지면 화면이 잠깁니다. 바르게 앉으면 2초 뒤 풀립니다. 급하면 **Esc**.
- 공부가 끝나면 **창의 X를 눌러 닫습니다.** 닫을 때 기록이 저장되고 오늘의 자세 리포트 창이 뜹니다.
- 하루에 여러 번 켜고 꺼도 됩니다. 하루 합계 **1시간 이상**이면 됩니다.

> 매일 할 일은 0단계(터미널 열기) → 터미널 앞에 `(.venv)` 확인(없으면 `.venv\Scripts\Activate.ps1`) → `python run.py` 이것뿐입니다.

## 5단계. 내 기록 보기 (궁금할 때)

마지막으로 켰다 끈 기록 한 줄:

```
Get-Content "$env:APPDATA\POSI-SEE\reports.jsonl" -Tail 1 -Encoding UTF8
```

전체 기록:

```
Get-Content "$env:APPDATA\POSI-SEE\reports.jsonl" -Encoding UTF8
```

한 줄이 프로그램을 한 번 켰다 끈 기록입니다.

| 항목 | 뜻 |
|---|---|
| `date` | 끈 시각 |
| `measured_sec` | 측정 시간 (초) |
| `good_pct` | 바른 자세 유지율 (%) |
| `warnings` | 화면 잠금 횟수 |
| `self_recoveries` | 바르게 앉아서 푼 횟수 |
| `esc_stops` | Esc로 끈 횟수 |
| `pauses` | 일시정지 횟수 |

## 6단계. 제출하기 (12/11 밤)

**① 기록 파일을 내 번호로 복사** (예: T03이면 `T03.jsonl`)

```
Copy-Item "$env:APPDATA\POSI-SEE\reports.jsonl" "experiments\cycle-1\data\T0?.jsonl"
```

**② 소감 파일 만들기**

1. VS Code 왼쪽 탐색기에서 `experiments` → `cycle-1` → `data` 폴더에 마우스 오른쪽 클릭 → **New File**
2. 이름: `T0?.txt`
3. 아래 2줄을 내 생각으로 적고 저장 (`Ctrl + S`)
   ```
   Esc 누른 상황: (예: 급하게 카톡 답장할 때 / 바른 자세인데 잠겨서 / 없음)
   잠금 느낌: (예: 처음엔 짜증 났는데 자세는 확실히 의식하게 됨)
   ```

**③ 커밋하고 올리기**

```
git pull
```
```
git add experiments/cycle-1/data
```
```
git commit -m "Cycle 1 기록 제출 T0?"
```
```
git push
```

- `git push`에서 **rejected**가 나오면 `git pull` 후 `git push`를 다시 합니다.
- GitHub 레포의 `experiments/cycle-1/data` 폴더에 내 파일 두 개가 보이면 제출 완료입니다.

## 7단계. 검토 메모 한 줄 (12/11까지, 각자 제출이라 필수)

1. GitHub에서 https://github.com/Hwuguton/DevDay_POSI-SEE/tree/main/docs/prd 의 파일 하나 이상을 읽습니다.
2. https://github.com/Hwuguton/DevDay_POSI-SEE/blob/main/docs/prd/11-bml-log.md 를 열고 오른쪽 위 **연필 아이콘**을 누릅니다.
3. 맨 아래 표에 내 생각을 한 줄 추가합니다.
   ```
   | 2026-12-09 | 05 | M2 목표 70% 검토 | 3일 실험이라 높을 수 있다고 봄, 일단 유지 |
   ```
   (날짜 | 읽은 파일 번호 | 무엇을 봤거나 고쳤는지 | 왜)
4. **Commit changes…** → **Commit directly to the main branch** → 확인.
   (꼭 **내 계정**으로 로그인한 상태에서)
5. 숫자(목표치·일정)를 바꾸고 싶으면 먼저 단톡에 말해 주세요. 파일끼리 숫자가 연결돼 있습니다.

---

## 자주 나는 문제

| 증상 | 해결 |
|---|---|
| `python run.py` 했는데 웹캠 화면이 검은색 | 줌·카메라 앱 등 웹캠 쓰는 프로그램을 끄고 다시 실행 |
| "감지 실패"만 뜸 | 얼굴과 **양 어깨**가 화면에 다 보이게 노트북 화면 각도 조절 |
| 바른 자세인데 자꾸 잠김 | "기준 자세 저장" 버튼을 바르게 앉아서 다시 누르기 (민감도는 바꾸지 않기) |
| 잠금이 안 풀림 | Esc. 그래도 안 되면 Ctrl+Alt+Del |
| `ModuleNotFoundError` | 터미널 앞에 `(.venv)`가 없는 것 → 2단계 |
| 한글이 깨져 보임 | 명령 끝에 `-Encoding UTF8`을 붙였는지 확인 (파일은 멀쩡함) |

문제가 생기면 터미널 화면을 캡처해서 단톡에 올려 주세요.
