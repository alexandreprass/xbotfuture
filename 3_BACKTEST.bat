@echo off
echo ========================================
echo   BACKTEST - FREQAI COM MACHINE LEARNING
echo   Treina modelo XGBoost e testa nos dados
echo ========================================
echo.
echo ATENCAO: O FreqAI vai treinar a rede neural antes do backtest.
echo Isso pode demorar 15-30 minutos dependendo do seu PC.
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy EstrategiaML_Agressiva_v3 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --timerange 20260101-20260201 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido! Verifique os resultados acima.
echo Bom resultado: Lucro positivo + Sharpe Ratio maior que 1
pause
