@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v14
echo   STOP -2.5%% + TRAILING v10 + SEM custom_stoploss
echo   REUTILIZA MODELO DA V12 (sem retreino!)
echo   Corrige bug do v13: stop ativando no mesmo candle
echo   Meta: win rate maior que 65%%, Sharpe maior que 2
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v14 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v14.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
