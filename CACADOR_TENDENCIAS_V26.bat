@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v26
echo   CORRECAO CIRURGICA DOS SHORTS
echo   ────────────────────────────────────────────────────────
echo   PROBLEMA V25: 32/71 shorts stopados = -R$37.40
echo   CAUSA: entradas precoces em pullbacks ainda subindo
echo   ────────────────────────────────────────────────────────
echo   CORRECOES V26:
echo   + Filtro base SHORT obrigatorio em todos os 4 modos:
echo     - Preco ABAIXO da EMA9 (confirma, nao antecipa)
echo     - 2 candles vermelhos consecutivos antes da entrada
echo     - RSI fast menor que 45 (momentum de queda estabelecido)
echo     - MACD caindo por 2 periodos (aceleracao confirmada)
echo     - EMA9 E EMA21 ambas caindo
echo   + Bear forte: ADX de 22 para 25
echo   + Pullback: exige queda de 1%% antes do rally (mom_5)
echo   + Breakdown: close abaixo do minimo anterior (real)
echo   + Momentum short: DI- gap de 8 para 10
echo   ────────────────────────────────────────────────────────
echo   LONGS: identicos v24/v25 (funcionando bem)
echo   ALAVANCAGEM: 10x  STAKE: 2%% da banca  STOP: 5%%
echo   TRAILING: ativa 2.5%%, trava 1.5%%
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v26 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v26.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
pause
