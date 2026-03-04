@echo off 
cd /d "C:\freqtrade-bot" 
.\.venv\Scripts\freqtrade.exe download-data --exchange binance --timeframes 5m 1h --trading-mode futures --days 3 --config config.json 
