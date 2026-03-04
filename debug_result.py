import zipfile, json
from pathlib import Path

results_dir = Path('C:/freqtrade-bot/user_data/backtest_results')
zips = sorted(results_dir.glob('backtest-result-*.zip'), reverse=True)
with zipfile.ZipFile(zips[0]) as zf:
    for n in zf.namelist():
        if n.endswith('.json') and 'config' not in n and 'meta' not in n:
            data = json.loads(zf.read(n))
            s = list(data['strategy'].values())[0]
            
            print('=== METRICAS GERAIS ===')
            print(f"total_trades={s['total_trades']} long={s['trade_count_long']} short={s['trade_count_short']}")
            print(f"profit_total_abs={s['profit_total_abs']:+.3f} profit_total={s['profit_total']*100:+.2f}%")
            print(f"profit_long_abs={s['profit_total_long_abs']:+.3f} profit_short_abs={s['profit_total_short_abs']:+.3f}")
            print(f"winrate={s['winrate']*100:.1f}% wins={s['wins']} losses={s['losses']}")
            print(f"profit_factor={s['profit_factor']:.3f} expectancy={s['expectancy']:.4f}")
            print(f"max_drawdown_abs={s['max_drawdown_abs']:.3f} max_drawdown_account={s['max_drawdown_account']*100:.2f}%")
            print()
            
            print('=== ENTER TAG ===')
            for t in s.get('results_per_enter_tag', []):
                print(json.dumps(t, indent=2))
            print()
            
            print('=== MIX TAG STATS (long/short x exit_reason) ===')
            for t in s.get('mix_tag_stats', []):
                print(f"  enter={t.get('enter_tag','?'):12} exit={t.get('exit_tag','?'):25} trades={t.get('trades',0):3} profit_abs={t.get('profit_total_abs',0):+8.3f} wins={t.get('wins',0)} losses={t.get('losses',0)}")
