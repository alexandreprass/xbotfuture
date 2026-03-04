@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v9
echo   APENAS LONGS (74%+ win rate historico)
echo   Target 1.0%%/20min = mais sinais do modelo
echo   Objetivo: 6-12 trades/dia com win rate maior que 68%%
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v9 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --timerange 20260101-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 1.5 + Win rate maior que 65%%
pause
