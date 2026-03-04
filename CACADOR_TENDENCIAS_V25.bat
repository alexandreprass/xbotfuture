@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v25
echo   LONG + SHORT BIDIRECIONAL
echo   ────────────────────────────────────────────────────────
echo   SHORTS:
echo   1. Bear Estrutural: todas EMAs alinhadas para baixo
echo   2. Pullback Fraco:  vende rally sem volume em downtrend
echo   3. Breakdown:       rompimento BB lower com volume alto
echo   4. Momentum Short:  queda forte com DI- dominante
echo   ────────────────────────────────────────────────────────
echo   LONGS (v24): filtro EMA200 + macro_bearish_forte
echo   ────────────────────────────────────────────────────────
echo   ALAVANCAGEM: 10x  STAKE: 2%% da banca  STOP: 5%%
echo   TRAILING: ativa 2.5%%, trava 1.5%%
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v25 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v25.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
pause
