@echo off
echo ============================================================
echo   CACADOR DE TENDENCIAS v44 — TREINO INICIAL
echo   DYNAMIC DUAL-DIRECTION + FreqAI
echo   ────────────────────────────────────────────────────────
echo   PASSO 1: Baixar dados de 100+ pares (12 meses)
echo   PASSO 2: Backtest v44 + TREINO FreqAI
echo            Cache salvo em: user_data/models/modelo_v44_base/
echo            Versoes v45+ reutilizarao esse cache (muito mais rapido)
echo   ────────────────────────────────────────────────────────
echo   Timeframe : 5m
echo   Periodo   : 20250225 - 20260225 (12 meses)
echo   Pares     : ~100 pares Binance Futures
echo   Stake     : 1%% da banca por trade
echo   Leverage  : 10x
echo   Meta      : 20%%/mes, 24+ trades/dia
echo ============================================================
echo.

cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1

echo [1/2] Baixando dados historicos (12 meses, 5m)...
echo       Isso pode levar 30-60 minutos dependendo da conexao.
echo.
.\.venv\Scripts\freqtrade.exe download-data ^
  --config config_backtest.json ^
  --config config_v44.json ^
  --timerange 20250225-20260225 ^
  --timeframes 5m

echo.
echo [2/2] Rodando Backtest v44 + Treinando FreqAI...
echo       PRIMEIRA VEZ: lento (treinando modelo ML)
echo       PROXIMAS VEZES: rapido (usa cache modelo_v44_base)
echo.
.\.venv\Scripts\freqtrade.exe backtesting ^
  --strategy CacadorDeTendencias_v44 ^
  --freqaimodel LightGBMClassifier ^
  --config config_backtest.json ^
  --config config_v44.json ^
  --timerange 20250225-20260225 ^
  --export trades ^
  --export-filename user_data/backtest_results/v44_resultado.json ^
  --logfile agentes/logs/v44.log

echo.
echo ============================================================
echo   Backtest v44 concluido!
echo   Resultado salvo em: user_data/backtest_results/v44_resultado.json
echo   Cache do modelo em: user_data/models/modelo_v44_base/
echo.
echo   PROXIMO PASSO: rode o orchestrator para testar as variacoes
echo   python orchestrator.py
echo ============================================================
pause
