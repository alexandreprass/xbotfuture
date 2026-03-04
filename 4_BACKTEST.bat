@echo off
echo ========================================
echo   BACKTEST - FREQAI v4
echo   Confianca 0.73, Trailing ajustado,
echo   ADX+EMA100, Custom Exit 0.48
echo ========================================
echo.
echo ATENCAO: O FreqAI vai treinar o modelo antes do backtest.
echo Isso pode demorar 15-30 minutos dependendo do seu PC.
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy EstrategiaML_Agressiva_v4 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --timerange 20260101-20260201 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido! Verifique os resultados acima.
echo Bom resultado: Lucro positivo + Sharpe Ratio maior que 1
pause
