@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo Running all 5 Mysuru Pilot Conference Demonstration Scenarios...
"backend\.venv\Scripts\python.exe" "scripts\run_demo.py"
pause
