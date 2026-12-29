@echo off
rem Сборка APK: build_apk.bat [версия] [versionCode]
setlocal
set "VER=%~1"
if "%VER%"=="" set "VER=1.3.0"
if "%2"=="" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0android\build_apk.ps1" -Version "%VER%"
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0android\build_apk.ps1" -Version "%VER%" -VersionCode %2
)
exit /b %ERRORLEVEL%
