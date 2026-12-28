@echo off
cd /d "%~dp0"
if not exist logs mkdir logs
call "%USERPROFILE%\miniconda3\Scripts\activate.bat" orion >> "logs\dashboard.log" 2>&1
if errorlevel 1 exit /b 1
"%USERPROFILE%\miniconda3\envs\orion\python.exe" -u launcher.py >> "logs\dashboard.log" 2>&1
