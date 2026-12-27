@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Put these files in the original dot-wakeup folder.
  pause
  exit /b 1
)
echo 1 - Install free local keyword engine
echo 2 - Test wake word only, no UI actions
echo 3 - Wake-only mode; releases microphone during calls
choice /C 123 /N /M "Choose 1, 2 or 3: "
if errorlevel 3 goto live
if errorlevel 2 goto test
".venv\Scripts\python.exe" kws_wake.py --setup
goto done
:test
".venv\Scripts\python.exe" kws_wake.py
goto done
:live
".venv\Scripts\python.exe" kws_wake.py --live
:done
pause
