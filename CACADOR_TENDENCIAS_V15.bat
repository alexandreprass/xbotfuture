@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v15
echo   RESET ESTRATEGICO - VOLTANDO AO ESPIRITO DA V10
echo   Target: 1.0%% em 4 candles (identico v10)
echo   Logica: fb_long simplificado + filtro bear profundo
echo   NOVO MODELO: cacador_v15 (retreino necessario ~15min)
echo   Meta: win rate maior que 70%%, Sharpe maior que 3
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v15 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v15.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
