@echo off
echo ========================================
echo   HYPEROPT - OTIMIZANDO PARAMETROS COM ML
echo ========================================
echo.
echo O Hyperopt vai testar centenas de combinacoes
echo para encontrar os melhores parametros automaticamente.
echo Isso demora bastante (30min a 2h).
echo.
cd /d "C:\freqtrade-bot"
.\.venv\Scripts\freqtrade.exe hyperopt ^
  --strategy EstrategiaML ^
  --config config.json ^
  --hyperopt-loss SharpeHyperOptLoss ^
  --spaces buy sell ^
  --epochs 200 ^
  --timerange 20241001-20260101
echo.
echo Otimizacao concluida!
echo Use os parametros sugeridos na estrategia.
pause
