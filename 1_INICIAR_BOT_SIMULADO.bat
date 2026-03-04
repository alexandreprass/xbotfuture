@echo off
echo ========================================
echo   FREQTRADE BOT - MODO SIMULADO (DRY RUN)
echo ========================================
echo.
echo Iniciando bot em modo simulado...
echo Nenhum dinheiro real sera usado!
echo.
echo Interface web disponivel em: http://localhost:8080
echo Usuario: freqtrade  Senha: senha123
echo.
cd /d "C:\freqtrade-bot"

REM Remove aiodns se reinstalado (causa erro de DNS no Windows)
.\.venv\Scripts\pip.exe uninstall aiodns -y >nul 2>&1

.\.venv\Scripts\freqtrade.exe trade ^
  --strategy EstrategiaML ^
  --config config.json
pause
