
@echo off

cd /d "%~dp0"

title JARVIS Dynamic Island

chcp 65001 > nul

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8:replace"
set "PYTHONUNBUFFERED=1"

if not exist "logs" mkdir "logs"

call "%USERPROFILE%\miniconda3\Scripts\activate.bat" jarvis >> "logs\island.log" 2>&1

if errorlevel 1 exit /b 1

echo. >> "logs\island.log"
echo ========================================== >> "logs\island.log"
echo JARVIS STARTED: %date% %time% >> "logs\island.log"
echo ========================================== >> "logs\island.log"

"%USERPROFILE%\miniconda3\envs\jarvis\python.exe" -u start_island.py >> "logs\island.log" 2>&1
