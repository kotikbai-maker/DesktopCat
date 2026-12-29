@echo off
rem Сборка APK для планшетов: build_apk.bat [версия] [versionCode]
setlocal
set "VER=%~1"
if "%VER%"=="" set "VER=1.2.0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0android\build_apk.ps1" -Version "%VER%"
exit /b %ERRORLEVEL%
