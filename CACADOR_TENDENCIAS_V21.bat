@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v21
echo   ALAVANCAGEM: 5x
echo   STOP: -4%% (amplo o suficiente para nao bater no spread)
echo   TRAILING: ativa em 2.2%%, trava 1.2%%
echo   STAKE: 5%% da banca (25%% exposicao por trade)
echo   FILTROS: intermediarios - mais trades que v18, mais qualidade que v19
echo   NOVAS CONDICOES: cond_momentum + cond_breakout
echo   MODELO: cacador_v15 (sem retreino!)
echo   META: 8-15 trades/dia com win rate 60%%+
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v21 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v21.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
