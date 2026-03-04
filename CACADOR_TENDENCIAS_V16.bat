@echo off
echo ============================================================
echo   BACKTEST - CACADOR DE TENDENCIAS v16
echo   TRAILING DINAMICO POR MOMENTUM
echo   Lucro 0-1.5%%: trailing 1.3%%  (protecao)
echo   Lucro 1.5-3%%: trailing 2.5%%  (respira)
echo   Lucro 3-5%%:   trailing 4.0%%  (segura)
echo   Lucro +5%%:    trailing 5.5%%  (deixa andar!)
echo   REUTILIZA MODELO DA V15 (sem retreino!)
echo ============================================================
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v16 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v15.json ^
  --timerange 20260125-20260223 ^
  --pairs BTC/USDT:USDT ETH/USDT:USDT SOL/USDT:USDT XRP/USDT:USDT ADA/USDT:USDT DOGE/USDT:USDT AVAX/USDT:USDT LINK/USDT:USDT DOT/USDT:USDT BNB/USDT:USDT
echo.
echo Backtest concluido!
echo Bom resultado: Lucro positivo + Sharpe maior que 2 + Win rate maior que 65%%
pause
