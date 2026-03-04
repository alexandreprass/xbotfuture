import zipfile, json
from pathlib import Path

results_dir = Path('C:/freqtrade-bot/user_data/backtest_results')
zips = sorted(results_dir.glob('backtest-result-*.zip'), reverse=True)

for z in zips:
    meta = z.with_suffix('').with_suffix('.meta.json')
    if meta.exists():
        m = json.loads(meta.read_text())
        if 'CacadorDeTendencias_v26' in m:
            with zipfile.ZipFile(z) as zf:
                for n in zf.namelist():
                    if n.endswith('.json') and 'meta' not in n and 'config' not in n:
                        data = json.loads(zf.read(n))
                        strat = data.get('strategy', {}).get('CacadorDeTendencias_v26', {})
                        print("=== RESULTADOS POR PAR v26 ===")
                        for p in strat.get('results_per_pair', []):
                            wins = p.get('wins', 0)
                            losses = p.get('losses', 0)
                            trades = p.get('trades', 0)
                            winrate = round(wins/max(trades,1)*100, 1)
                            print(f"  {p['key']:20s}: {trades:3d} trades | {wins}W {losses}L | {winrate}% win")
                        print()
                        print("=== ENTER TAG SUMMARY ===")
                        for t in strat.get('enter_tag_summary', []):
                            print(f"  {t}")
                        print()
                        print("=== EXIT REASONS ===")
                        for e in strat.get('exit_reason_summary', []):
                            key = e.get('key','?')
                            trades = e.get('trades', 0)
                            avg_pct = round(e.get('profit_mean_pct', 0), 2)
                            total_abs = round(e.get('profit_total_abs', 0), 2)
                            print(f"  {key:25s}: {trades:3d} trades | avg {avg_pct:+.2f}% | total {total_abs:+.2f} USDT")
                        break
            break
