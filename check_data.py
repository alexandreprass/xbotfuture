import pandas as pd
df = pd.read_feather(r'C:\freqtrade-bot\user_data\data\binance\futures\BTC_USDT_USDT-5m-futures.feather')
print('Inicio:', df['date'].min())
print('Fim:', df['date'].max())
print('Dias:', (df['date'].max() - df['date'].min()).days)
