@echo off
chcp 65001 >nul 2>&1
set "PROJECT_DIR=%~dp0"
set "TARGET=%PROJECT_DIR%start.bat"
set "DESKTOP=%USERPROFILE%\OneDrive\デスクトップ"
if not exist "%DESKTOP%" set "DESKTOP=%USERPROFILE%\Desktop"
set "LINK=%DESKTOP%\Tweet Poster.lnk"

powershell -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_DIR%create_shortcut.ps1" -ProjectDir "%PROJECT_DIR%"
pause
