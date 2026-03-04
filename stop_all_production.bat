@echo off
echo ============================================================
echo   HFTBrain - STOPPING ALL PRODUCTION INSTANCES
echo ============================================================
echo.
echo Killing all freqtrade processes...
taskkill /F /IM freqtrade.exe >nul 2>&1
echo [OK] All freqtrade instances stopped.
echo.
echo Killing dashboard server...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8080" ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
echo [OK] Dashboard server stopped.
echo.
pause
