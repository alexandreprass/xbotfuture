@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v18
echo   FILTROS DE ENTRADA MAIS EXIGENTES
echo   + EMA9 inclinada (2 periodos confirmados)
echo   + Candle com corpo solido (sem dojis)
echo   + Volume atual maior que media dos 3 anteriores
echo   + vol_spike min 0.8 (era 0.6)
echo   + rsi_fast min 50 (era 45)
echo   + adx min 15 global (era 10)
echo   STAKE: 10 USDT = 1%% da banca (config_v17.json)
echo   REUTILIZA MODELO DA V15 (sem retreino!)
echo   Meta: reduzir losers de 9 para 5-6, manter winners
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v18 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v17.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
