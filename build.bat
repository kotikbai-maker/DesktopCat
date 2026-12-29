@echo off
setlocal
cd /d "%~dp0"

if not exist "assets\icon.ico" (
    python make_assets.py
)

python -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name DesktopCat ^
    --icon "assets\icon.ico" ^
    --version-file "version_info.txt" ^
    --add-data "assets;assets" ^
    --collect-all pyaudiowpatch ^
    main.py

if exist "dist\DesktopCat.exe" (
    copy /Y "dist\DesktopCat.exe" "DesktopCat.exe" >nul
    echo.
    echo Done: DesktopCat.exe
) else (
    echo Build failed.
    exit /b 1
)
