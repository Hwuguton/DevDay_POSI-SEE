@echo off
rem 단일 exe 빌드: dist\POSI-SEE.exe
.venv\Scripts\python -m pip install pyinstaller
.venv\Scripts\pyinstaller --noconfirm --onefile --windowed --name POSI-SEE ^
  --icon "assets\posisee.ico" ^
  --add-data "assets\posisee.ico;assets" ^
  --add-data "models\pose_landmarker_lite.task;models" ^
  --collect-data mediapipe --collect-binaries mediapipe ^
  run.py
