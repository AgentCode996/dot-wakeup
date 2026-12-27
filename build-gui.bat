@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" (
  echo .NET Framework C# compiler was not found.
  exit /b 1
)
if not exist dist mkdir dist
"%CSC%" /nologo /target:winexe /win32icon:"app.ico" /codepage:65001 /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /out:"dist\DotWake.exe" DotWakeLauncher.cs VersionInfo.cs
if errorlevel 1 exit /b 1
"%CSC%" /nologo /target:winexe /win32icon:"app.ico" /codepage:65001 /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /out:"dist\DotWakeSetup.exe" /resource:"dist\DotWake.exe",DotWake.exe /resource:"wake_gui.py",wake_gui.py /resource:"update_check.py",update_check.py /resource:"app.ico",app.ico /resource:"USER_GUIDE.md",USER_GUIDE.md /resource:"CHANGELOG.md",CHANGELOG.md /resource:"kws_wake.py",kws_wake.py /resource:"vosk_wake.py",vosk_wake.py /resource:"dot_wake.py",dot_wake.py /resource:"config.example.json",config.json /resource:"install_model.py",install_model.py /resource:"requirements-gui.txt",requirements-gui.txt /resource:"README-GUI.txt",README-GUI.txt /resource:"installer_ui.py",installer_ui.py DotWakeBootstrap.cs VersionInfo.cs
if errorlevel 1 exit /b 1
copy /y "dist\DotWakeSetup.exe" "dist\DotWakeSetup-v3.3.0.exe" >nul
if errorlevel 1 exit /b 1
echo Built dist\DotWake.exe and dist\DotWakeSetup.exe
