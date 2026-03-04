@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v19
echo   STAKE: 3%% da banca (era 1%%)
echo   STOP: -3%% (era -5%%)
echo   TRAILING OFFSET: 2.0%% (era 2.8%%)
echo   FILTROS MAIS PERMISSIVOS: mais trades
echo   NOVA CONDICAO: cond_momentum
echo   REUTILIZA MODELO cacador_tendencias_v2 (sem retreino!)
echo   Meta: 20%% de lucro no periodo
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v19 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v19.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
