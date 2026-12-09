@echo off
chcp 65001 >nul
echo Stopping Smart Urban Bus local services...
taskkill /FI "WINDOWTITLE eq Smart Urban Bus - Backend (8000)*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Smart Urban Bus - Web (5173)*" /T /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Smart Urban Bus - Mobile (Expo)*" /T /F >nul 2>&1
echo Done.
pause
