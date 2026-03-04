@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v13
echo   STOP INTELIGENTE POR TAG + MAIS VOLUME
echo   trend_A: stop -2.5%  rally_B: -3%  range_E: -1.8%
echo   REUTILIZA MODELO DA V12 (sem retreino!)
echo   Meta: 3-5 trades/dia, win rate maior que 68%%
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v13 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v12.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
