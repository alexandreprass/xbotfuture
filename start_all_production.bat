@echo off
echo ============================================================
echo   HFTBrain - STARTING ALL 10 PRODUCTION STRATEGIES
echo   Mode: DRY-RUN (Simulated Trading)
echo   Dashboard: http://localhost:8080
echo   Settings: 20 pairs, 2 timeframes (aligned with backtest)
echo ============================================================
echo.

:: Check disk space first
for /f "tokens=3" %%a in ('dir C:\ /-c 2^>nul ^| findstr "bytes free"') do set FREE_BYTES=%%a
echo Disk space available: check logs for details
echo.

:: Create required directories
if not exist "user_data\dbs" mkdir "user_data\dbs"
if not exist "logs" mkdir "logs"

:: Stop any leftover processes from previous runs
echo Cleaning up old processes...
taskkill /F /IM freqtrade.exe >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8080" ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)
timeout /t 2 /nobreak >nul
echo [OK] Cleanup done.
echo.

:: Copy production strategies to main strategies folder
echo Copying production strategies...
copy /Y "user_data\strategies\production\*.py" "user_data\strategies\" >nul 2>&1
echo [OK] Strategies copied.
echo.

:: Start Dashboard Server
echo Starting Dashboard Server on port 8080...
start "HFTBrain Dashboard" /MIN cmd /c ".venv\Scripts\python.exe dashboard\serve.py"
timeout /t 3 /nobreak >nul
echo [OK] Dashboard server started.
echo.

:: Start each strategy with 30s delay (prevents disk/CPU overload during model training)
echo Starting strategy instances (30s delay between each to prevent overload)...
echo.

echo [1/10] Starting PROD_01_V3 (port 8081)...
start "PROD_01_V3" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_01.json --strategy HFTBrain_PROD_01_V3 --freqaimodel LightGBMRegressor --logfile logs\prod_01.log"
echo        Waiting 30s for initial setup...
timeout /t 30 /nobreak >nul

echo [2/10] Starting PROD_02_V2 (port 8082)...
start "PROD_02_V2" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_02.json --strategy HFTBrain_PROD_02_V2 --freqaimodel LightGBMRegressor --logfile logs\prod_02.log"
echo        Waiting 30s...
timeout /t 30 /nobreak >nul

echo [3/10] Starting PROD_03_T2 (port 8083)...
start "PROD_03_T2" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_03.json --strategy HFTBrain_PROD_03_T2 --freqaimodel LightGBMRegressor --logfile logs\prod_03.log"
echo        Waiting 30s...
timeout /t 30 /nobreak >nul

echo [4/10] Starting PROD_04_V1 (port 8084)...
start "PROD_04_V1" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_04.json --strategy HFTBrain_PROD_04_V1 --freqaimodel LightGBMRegressor --logfile logs\prod_04.log"
echo        Waiting 30s...
timeout /t 30 /nobreak >nul

echo [5/10] Starting PROD_05_R1 (port 8085)...
start "PROD_05_R1" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_05.json --strategy HFTBrain_PROD_05_R1 --freqaimodel LightGBMRegressor --logfile logs\prod_05.log"
echo        Waiting 30s...
timeout /t 30 /nobreak >nul

echo.
echo   --- First 5 strategies started. Continuing with remaining 5... ---
echo.

echo [6/10] Starting PROD_06_M3 (port 8086)...
start "PROD_06_M3" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_06.json --strategy HFTBrain_PROD_06_M3 --freqaimodel LightGBMRegressor --logfile logs\prod_06.log"
echo        Waiting 30s...
timeout /t 30 /nobreak >nul

echo [7/10] Starting PROD_07_S3 (port 8087)...
start "PROD_07_S3" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_07.json --strategy HFTBrain_PROD_07_S3 --freqaimodel LightGBMRegressor --logfile logs\prod_07.log"
echo        Waiting 30s...
timeout /t 30 /nobreak >nul

echo [8/10] Starting PROD_08_U1 (port 8088)...
start "PROD_08_U1" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_08.json --strategy HFTBrain_PROD_08_U1 --freqaimodel LightGBMRegressor --logfile logs\prod_08.log"
echo        Waiting 30s...
timeout /t 30 /nobreak >nul

echo [9/10] Starting PROD_09_Q1 (port 8089)...
start "PROD_09_Q1" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_09.json --strategy HFTBrain_PROD_09_Q1 --freqaimodel LightGBMRegressor --logfile logs\prod_09.log"
echo        Waiting 30s...
timeout /t 30 /nobreak >nul

echo [10/10] Starting PROD_10_M1 (port 8090)...
start "PROD_10_M1" /MIN cmd /c ".venv\Scripts\freqtrade.exe trade --config configs\config_prod_10.json --strategy HFTBrain_PROD_10_M1 --freqaimodel LightGBMRegressor --logfile logs\prod_10.log"
timeout /t 5 /nobreak >nul

echo.
echo ============================================================
echo   ALL 10 STRATEGIES STARTED!
echo ============================================================
echo.
echo   Dashboard: http://localhost:8080
echo   API Ports: 8081-8090
echo   Logs: logs\prod_01.log through logs\prod_10.log
echo.
echo   NOTE: Each strategy trains its FreqAI model on first start.
echo   Training takes ~5-15 min per strategy with lighter settings.
echo   Total startup time: ~5-10 minutes (strategies start 30s apart).
echo.
echo   To stop all: run stop_all_production.bat
echo.
echo Opening dashboard in browser...
start "" "http://localhost:8080"
echo.
pause
