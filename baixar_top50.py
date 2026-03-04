import urllib.request, json, subprocess, sys

print('Conectando na Binance para buscar top 50 pares...')
url = 'https://fapi.binance.com/fapi/v1/ticker/24hr'
req = urllib.request.urlopen(url, timeout=15)
data = json.loads(req.read())

# Filtra so pares USDT futures e ordena por volume
pares = [x for x in data if x['symbol'].endswith('USDT') and float(x['quoteVolume']) > 0]
pares.sort(key=lambda x: float(x['quoteVolume']), reverse=True)

# Pega top 50 e converte para formato freqtrade
top50 = [p['symbol'].replace('USDT', '/USDT:USDT') for p in pares[:50]]

print('Top 50 pares encontrados:')
for i, p in enumerate(top50, 1):
    print(f'  {i:2}. {p}')

# Salva em arquivo JSON
with open('user_data/pairlists.json', 'w') as f:
    json.dump(top50, f, indent=2)

print('')
print('Lista salva! Iniciando download...')
print('')

# Chama o freqtrade para baixar
subprocess.run([
    r'.venv\Scripts\freqtrade.exe', 'download-data',
    '--exchange', 'binance',
    '--pairs-file', 'user_data/pairlists.json',
    '--timeframes', '5m', '1h',
    '--trading-mode', 'futures',
    '--days', '180',
    '--config', 'config.json'
])
