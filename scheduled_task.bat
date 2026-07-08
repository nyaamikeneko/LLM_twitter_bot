@echo off
cd /d "%~dp0"
python run_scheduled.py >> scheduled.log 2>&1
