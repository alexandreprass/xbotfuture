@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v22
echo   NOVIDADE: CUSTOM STOPLOSS DINAMICO BASEADO EM ATR
echo   ALAVANCAGEM: 5x - STAKE: 5 porcento da banca
echo   FILTROS: identicos v21 (59 porcento win rate, 61 trades)
echo   MODELO: cacador_v15 (sem retreino!)
echo   META: manter volume de trades e losers menores
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v22 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v22.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
pause
