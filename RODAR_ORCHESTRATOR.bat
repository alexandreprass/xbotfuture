@echo off
echo ============================================================
echo   ORCHESTRATOR - Loop Automatico de Otimizacao
echo   ────────────────────────────────────────────────────────
echo   PRE-REQUISITO: CACADOR_TENDENCIAS_V44.bat ja foi rodado
echo   (modelo FreqAI treinado e cache em user_data/models/)
echo   ────────────────────────────────────────────────────────
echo   O orchestrator vai:
echo   1. Gerar 10 variacoes de parametros automaticamente
echo   2. Rodar backtest de cada uma (sequencial, nao trava PC)
echo   3. Registrar resultados em agentes/results.json
echo   4. Se nenhuma atingir 20%%/mes, gera mais 10 e repete
echo   5. Para quando atingir a meta ou voce fechar a janela
echo ============================================================
echo.

cd /d "C:\freqtrade-bot"
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1

echo Iniciando orchestrator (10 estrategias por lote)...
echo Para parar: feche esta janela ou Ctrl+C
echo.
.\.venv\Scripts\python.exe orchestrator.py --batch 10

echo.
echo Orchestrator encerrado.
pause
