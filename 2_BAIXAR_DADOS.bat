@echo off
echo ========================================
echo   BAIXANDO DADOS - TOP 50 PARES BINANCE
echo   Automatico por volume - 90 dias
echo ========================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\python.exe baixar_top50.py
pause
