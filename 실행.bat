@echo off
chcp 65001 > nul
cd /d "%~dp0"
where python > nul 2>&1
if errorlevel 1 (
  echo Python이 설치되어 있지 않습니다. https://www.python.org 에서 설치한 뒤 다시 실행하세요.
  echo 설치할 때 "Add python.exe to PATH"에 꼭 체크하세요.
  pause
  exit /b
)
python owner_watch.py
pause
