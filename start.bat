@echo off
chcp 65001 >nul 2>&1
cd /d "%~dp0"
title Tweet Poster

if not exist ".env" (
    echo.
    echo [ERROR] .env file not found.
    echo Copy .env.example to .env and set your API keys.
    echo.
    pause
    exit /b 1
)

echo.
echo ========================================
echo   Tweet Poster
echo   http://localhost:8501
echo   Close this window to stop the app.
echo ========================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found.
    echo Install Python 3.10+ and try again.
    pause
    exit /b 1
)

echo Stopping old process on port 8501...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8501 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" 2>nul

python -c "import streamlit, tweepy, google.genai, streamlit_paste_button, requests_oauthlib; v = tuple(int(x) for x in streamlit.__version__.split('.')[:2]); assert v >= (1, 45)" >nul 2>&1
if errorlevel 1 (
    echo Installing required packages ^(first run^)...
    python -m pip install --upgrade -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install required packages.
        pause
        exit /b 1
    )
)

python -m streamlit run app.py --server.port 8501 --server.headless false --theme.base light

echo.
echo App stopped.
pause
