@echo off
echo ========================================
echo   CONFIGURANDO ATUALIZACAO AUTOMATICA
echo   Dados novos todo dia as 00:00
echo ========================================
echo.

REM Cria o script de atualizacao diaria
echo @echo off > C:\freqtrade-bot\atualizar_dados.bat
echo cd /d "C:\freqtrade-bot" >> C:\freqtrade-bot\atualizar_dados.bat
echo .\.venv\Scripts\freqtrade.exe download-data --exchange binance --timeframes 5m 1h --trading-mode futures --days 3 --config config.json >> C:\freqtrade-bot\atualizar_dados.bat

REM Agenda no Agendador de Tarefas do Windows para rodar todo dia a meia noite
schtasks /create /tn "FreqtradeAtualizarDados" /tr "C:\freqtrade-bot\atualizar_dados.bat" /sc daily /st 00:00 /f

echo.
echo Agendamento criado com sucesso!
echo Os dados serao atualizados automaticamente todo dia a meia noite.
echo.
echo Para ver a tarefa agendada:
echo Painel de Controle ^> Ferramentas Administrativas ^> Agendador de Tarefas
echo.
pause
