@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v24
echo   MELHORIAS SOBRE V23:
echo   - Filtro EMA200 obrigatorio em todas as entradas
echo   - Bloqueio em macro_bearish_forte (EMA50 abaixo e caindo)
echo   - Trailing ativa em 2.5%% de lucro (era 4%%)
echo   - Confirmacao: candle anterior verde + volume crescendo
echo   - Timeouts mais curtos: 3min bear, 6min outros
echo   - Probabilidade minima do modelo: 0.52 bull / 0.60 bear
echo   ALAVANCAGEM: 10x
echo   STAKE: 2 porcento da banca (20 porcento exposicao)
echo   STOP FALLBACK: 5 porcento (era 4 porcento)
echo   TRAILING: ativa 2.5%%, trava 1.5%%
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v24 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v24.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
pause
