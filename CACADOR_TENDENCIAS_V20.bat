@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v20
echo   ALAVANCAGEM: 10x (era 5x)
echo   STOP: -1.5%% (-15%% do stake com 10x)
echo   TRAILING: ativa em 1.5%%, trava 0.8%%
echo   STAKE: 3%% da banca
echo   FILTROS: identicos v18 (69%% win rate)
echo   SAIDAS: custom_exit mais rapido para 10x
echo   MODELO: cacador_v15 (sem retreino!)
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v20 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v20.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
