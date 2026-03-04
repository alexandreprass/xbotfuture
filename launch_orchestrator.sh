#!/bin/bash
# Aguarda v45 teste terminar e lança orchestrator
LOG=/c/freqtrade-bot/agentes/logs/v45_teste.log

echo "[$(date +%H:%M:%S)] Monitorando v45 teste..."

while true; do
    if grep -qE "SUMMARY METRICS|Result for strategy|Backtesting report|No trades made" "$LOG" 2>/dev/null; then
        echo "[$(date +%H:%M:%S)] v45 teste concluído!"
        
        # Verifica se houve erro crítico
        if grep -qE "ValueError|TypeError|Traceback" "$LOG" 2>/dev/null; then
            echo "[$(date +%H:%M:%S)] ERRO detectado no v45 teste. Ver log."
            grep -E "ValueError|TypeError|Error" "$LOG" | tail -5
            exit 1
        fi
        
        echo "[$(date +%H:%M:%S)] Sem erros críticos. Cache FreqAI construído."
        echo "[$(date +%H:%M:%S)] Iniciando ORCHESTRATOR para v45-v54..."
        break
    fi
    
    # Mostra progresso
    windows=$(grep -c "Done training" "$LOG" 2>/dev/null || echo "0")
    last_pair=$(grep "Training.*pairs" "$LOG" 2>/dev/null | tail -1 | grep -oE "[0-9]+/25 pairs" || echo "?")
    echo "[$(date +%H:%M:%S)] Treinando... $last_pair | janelas: $windows/675"
    sleep 60
done

cd /c/freqtrade-bot
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe orchestrator.py --batch 10 2>&1 | tee agentes/logs/orchestrator_run1.log
