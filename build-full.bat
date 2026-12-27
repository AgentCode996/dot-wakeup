@echo off
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --onedir --windowed --name DotWakeFull --icon "%~dp0app.ico" --version-file "%~dp0version_info.txt" --add-data "%~dp0app.ico;." --add-data "%~dp0USER_GUIDE.md;." --add-data "%~dp0CHANGELOG.md;." --distpath "%~dp0dist-full-v2" --workpath "%~dp0.full-build" --specpath "%~dp0.full-build" --collect-all sherpa_onnx --collect-all pypinyin --collect-all sentencepiece --collect-all pywinauto --collect-all comtypes --hidden-import win32timezone --hidden-import win32gui --hidden-import sounddevice --add-data "%~dp0.venv\Lib\site-packages\_sounddevice_data;_sounddevice_data" --add-data "%~dp0sherpa-onnx-kws-zipformer-wenetspeech-3.3M-2024-01-01;sherpa-onnx-kws-zipformer-wenetspeech-3.3M-2024-01-01" --add-data "%~dp0.venv\Lib\site-packages\sentencepiece.libs;sentencepiece.libs" --add-data "%~dp0vosk-model-small-cn-0.22;vosk-model-small-cn-0.22" --collect-all vosk --add-data "%~dp0config.example.json;." wake_gui.py
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -B pack_full.py
if errorlevel 1 exit /b 1
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /win32icon:"app.ico" /codepage:65001 /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.IO.Compression.dll /reference:Microsoft.CSharp.dll /out:"dist-full-v2\DotWakeFullSetup.exe" /resource:"dist-full-v2\DotWakeFull.zip",DotWakeFull.zip DotWakeFullSetup.cs VersionInfo.cs
if errorlevel 1 exit /b 1
echo Built dist-full-v2\DotWakeFullSetup.exe

