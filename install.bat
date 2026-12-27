@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -3 --version || (echo Please install 64-bit Python 3.11 or 3.12 from python.org first. & pause & exit /b 1)
if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
if not exist "vosk-model-small-cn-0.22\conf\model.conf" (
  powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $z='vosk-cn-model.zip'; Invoke-WebRequest -Uri 'https://alphacephei.com/vosk/models/vosk-model-small-cn-0.22.zip' -OutFile $z; Expand-Archive -LiteralPath $z -DestinationPath '.' -Force"
  if errorlevel 1 goto fail
)
echo Installation complete. Run test-wake.bat first.
pause
exit /b 0
:fail
echo Installation failed. Check network and Python version.
pause
exit /b 1
