@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v17
echo   STAKE: 10 USDT por entrada = 1%% da banca de 1000 USDT
echo   (antes estava 20 USDT = 2%%)
echo   Trailing nativo v15 (Sharpe 4.89) - sem custom_stoploss
echo   REUTILIZA MODELO DA V15 (sem retreino!)
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v17 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v17.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
