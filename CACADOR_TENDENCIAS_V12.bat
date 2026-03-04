@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v12
echo   QUALIDADE + FILTRO BEAR MARKET
echo   A: Tendencia local  B: Rally tecnico  C: Pullback bull
echo   D: Oversold extremo  E: Range em bull
echo   Em bear profundo: bloqueia A e E, permite apenas B/C/D
echo   Meta: 3-6 trades/dia com win rate maior que 65%%
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v12 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v12.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
