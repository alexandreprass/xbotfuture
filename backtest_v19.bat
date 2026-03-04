@echo off
call "C:\Users\Alexandre Prass\venv\Scripts\activate.bat"
cd /d C:\freqtrade-bot
python -m freqtrade backtesting --strategy CacadorDeTendencias_v19 --config config_v19.json --timerange 20260125-20260223 --freqai-backtest-live-models
pause
