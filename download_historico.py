"""Download de historico maximo para todos os pares"""
import subprocess, time, os
from pathlib import Path

os.environ['PYTHONIOENCODING'] = 'utf-8'
BASE = Path('C:/freqtrade-bot')
FT   = BASE / '.venv/Scripts/freqtrade.exe'
LOG  = BASE / 'download_log.txt'

PAIRS = list(dict.fromkeys([
    "BTC/USDT:USDT","ETH/USDT:USDT","SOL/USDT:USDT","XRP/USDT:USDT",
    "BNB/USDT:USDT","DOGE/USDT:USDT","ADA/USDT:USDT","AVAX/USDT:USDT",
    "LINK/USDT:USDT","DOT/USDT:USDT","LTC/USDT:USDT","BCH/USDT:USDT",
    "UNI/USDT:USDT","NEAR/USDT:USDT","ARB/USDT:USDT","OP/USDT:USDT",
    "INJ/USDT:USDT","FIL/USDT:USDT","ENA/USDT:USDT","SUI/USDT:USDT",
    "AAVE/USDT:USDT","TRX/USDT:USDT","TAO/USDT:USDT","ZEC/USDT:USDT",
    "1000PEPE/USDT:USDT","APT/USDT:USDT","ATOM/USDT:USDT","ETC/USDT:USDT",
    "AGLD/USDT:USDT","HYPE/USDT:USDT","WIF/USDT:USDT","WLD/USDT:USDT",
    "TRUMP/USDT:USDT","ESP/USDT:USDT","BERA/USDT:USDT","STEEM/USDT:USDT",
    "DENT/USDT:USDT","ACH/USDT:USDT","ALGO/USDT:USDT","BAND/USDT:USDT",
    "BAT/USDT:USDT","CELO/USDT:USDT","CHR/USDT:USDT","COMP/USDT:USDT",
    "CRV/USDT:USDT","CYBER/USDT:USDT","DASH/USDT:USDT","FLOW/USDT:USDT",
    "GRT/USDT:USDT","SNX/USDT:USDT","SAND/USDT:USDT","MANA/USDT:USDT",
    "GALA/USDT:USDT","ICP/USDT:USDT","RUNE/USDT:USDT","VET/USDT:USDT",
    "THETA/USDT:USDT","FTM/USDT:USDT","HBAR/USDT:USDT","KAVA/USDT:USDT"
]))

def log(msg):
    ts = __import__('datetime').datetime.now().strftime('%H:%M:%S')
    line = f'[{ts}] {msg}'
    print(line.encode('ascii','replace').decode('ascii'), flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')

# Baixa cada timeframe separado para evitar timeout
for tf in ['5m', '15m', '1h']:
    log(f'=== Baixando {tf} | 20240101-20260224 | {len(PAIRS)} pares ===')
    cmd = [
        str(FT), 'download-data',
        '--config', str(BASE / 'config_grande.json'),
        '--timeframe', tf,
        '--timerange', '20240101-20260224',
        '--trading-mode', 'futures',
        '--pairs', *PAIRS
    ]
    t0 = time.time()
    r = subprocess.run(cmd, cwd=str(BASE), capture_output=True,
                       text=True, encoding='utf-8', errors='replace', timeout=7200)
    elapsed = time.time() - t0
    log(f'  {tf} concluido em {elapsed:.0f}s | rc={r.returncode}')
    if r.returncode != 0:
        log(f'  STDERR: {r.stderr[-500:]}')
    else:
        # Conta arquivos baixados
        n = len(list((BASE/'user_data/data/binance/futures').glob(f'*-{tf}-futures.feather')))
        log(f'  Arquivos {tf}: {n} pares')

log('DOWNLOAD CONCLUIDO!')
