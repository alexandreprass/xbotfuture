@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v7
echo   FreqAI + Rota Tecnica Pura (MACD crossover)
echo   Objetivo: 10+ operacoes/dia com win rate > 60%%
echo ============================================================
echo.
echo ATENCAO: Treino do modelo do zero = 20-40 minutos.
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v7 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --timerange 20260101-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 1 + Win rate maior que 60%%
pause
