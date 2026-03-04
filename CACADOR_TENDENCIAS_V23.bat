@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v23
echo   LOGICA ADAPTATIVA DE REGIME DE MERCADO
echo   - BULL: entra facil, trailing largo, deixa lucro correr
echo   - BEAR: so rally forte com volume explosivo
echo   - SIDEWAYS: breakout de volatilidade, sai rapido
echo   - MOMENTUM: funciona em qualquer regime
echo   ALAVANCAGEM: 10x
echo   STAKE: 2 porcento da banca (20 porcento exposicao)
echo   TRAILING STOP: 4 porcento (pedido do usuario)
echo   RISCO MAX DIARIO: 5 porcento da banca
echo   MODELO: cacador_v15 (sem retreino - logica adaptativa)
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v23 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v23.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
pause
