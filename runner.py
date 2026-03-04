"""
RUNNER.py - Roda backtest, le resultado, analisa, cria proxima versao
Uso: python runner.py [versao]
"""
import subprocess, json, zipfile, time, sys, re
from pathlib import Path
from datetime import datetime

BASE_DIR     = Path("C:/freqtrade-bot")
STRATEGY_DIR = BASE_DIR / "user_data/strategies"
RESULTS_DIR  = BASE_DIR / "user_data/backtest_results"
FREQTRADE    = BASE_DIR / ".venv/Scripts/freqtrade.exe"
CONFIG_BASE  = BASE_DIR / "config_backtest.json"
PAIRS = ["BTC/USDT:USDT","ETH/USDT:USDT","SOL/USDT:USDT","XRP/USDT:USDT",
         "ADA/USDT:USDT","DOGE/USDT:USDT","AVAX/USDT:USDT","LINK/USDT:USDT",
         "DOT/USDT:USDT","BNB/USDT:USDT"]

def ts(): return datetime.now().strftime("%H:%M:%S")
def log(m): print(f"[{ts()}] {m}")

def write_config(v):
    p = BASE_DIR / f"config_v{v}.json"
    json.dump({"freqai":{"identifier":"cacador_v15"},"stoploss":-0.05,
               "stake_amount":20,"tradable_balance_ratio":0.99,"max_open_trades":6}, open(p,"w"), indent=2)
    return p

def run_backtest(v):
    write_config(v)
    cmd = [str(FREQTRADE),"backtesting",
           "--strategy", f"CacadorDeTendencias_v{v}",
           "--freqaimodel","LightGBMClassifier",
           "--config", str(CONFIG_BASE),
           "--config", str(BASE_DIR/f"config_v{v}.json"),
           "--timerange","20260125-20260223",
           "--pairs", *PAIRS]
    log(f"Rodando backtest v{v}...")
    r = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True, timeout=600)
    log(f"Finalizado v{v} | code={r.returncode}")
    if r.returncode != 0:
        log("STDERR: " + r.stderr[-1500:])
        return False
    return True

def read_result(v):
    strategy = f"CacadorDeTendencias_v{v}"
    time.sleep(2)
    zips = sorted(RESULTS_DIR.glob("backtest-result-*.zip"), reverse=True)
    for z in zips[:8]:
        meta_p = z.with_suffix("").with_suffix(".meta.json")
        try:
            meta = json.loads(meta_p.read_text())
            if strategy not in meta: continue
            with zipfile.ZipFile(z) as zf:
                for n in zf.namelist():
                    if n.endswith(".json") and "config" not in n and "meta" not in n:
                        data = json.loads(zf.read(n))
                        s = data.get("strategy",{})
                        if strategy in s:
                            return s[strategy]
        except: continue
    return None

def metrics(s):
    exits = {e["key"]: e for e in s.get("exit_reason_summary",[])}
    tags  = {t["key"]: t for t in s.get("results_per_enter_tag",[])}
    pairs = {p["key"]: p for p in s.get("results_per_pair",[])}
    stops = exits.get("stop_loss",{}).get("trades",0)
    trail = exits.get("trailing_stop_loss",{}).get("trades",0)
    return {
        "trades":   s.get("total_trades",0),
        "long":     s.get("trade_count_long",0),
        "short":    s.get("trade_count_short",0),
        "profit_pct": round(s.get("profit_total",0)*100, 2),
        "profit_abs": round(s.get("profit_total_abs",0), 3),
        "long_abs": round(s.get("profit_total_long_abs",0), 3),
        "short_abs":round(s.get("profit_total_short_abs",0), 3),
        "winrate":  round(s.get("winrate",0)*100, 1),
        "wins":     s.get("wins",0),
        "losses":   s.get("losses",0),
        "pf":       round(s.get("profit_factor",0), 3),
        "expectancy": round(s.get("expectancy",0), 4),
        "drawdown": round(s.get("max_drawdown_account",0)*100, 2),
        "stops":    stops,
        "trailing": trail,
        "stop_ratio": round(stops/max(s.get("total_trades",1),1)*100, 1),
        "pairs":    {k: {"profit": round(v.get("profit_total_abs",0),2),
                         "trades": v.get("trades",0),
                         "wins": v.get("wins",0),
                         "losses": v.get("losses",0)}
                     for k,v in pairs.items() if k != "TOTAL"},
    }

def imprimir(v, m):
    print(f"\n{'='*60}")
    print(f"  RESULTADO v{v}")
    print(f"{'='*60}")
    print(f"  Trades: {m['trades']} (long={m['long']}, short={m['short']})")
    print(f"  Profit: {m['profit_pct']:+.2f}% / {m['profit_abs']:+.3f} USDT")
    print(f"  Long:   {m['long_abs']:+.3f} USDT | Short: {m['short_abs']:+.3f} USDT")
    print(f"  Winrate:{m['winrate']}% ({m['wins']}W/{m['losses']}L)")
    print(f"  Stops:  {m['stops']} ({m['stop_ratio']}%) | Trailing: {m['trailing']}")
    print(f"  PF:     {m['pf']} | Expectancy: {m['expectancy']} | DD: {m['drawdown']}%")
    print(f"  --- Por par ---")
    for k,v_data in sorted(m['pairs'].items(), key=lambda x: x[1]['profit'], reverse=True):
        print(f"    {k:22} t={v_data['trades']:2} {v_data['wins']}W/{v_data['losses']}L  {v_data['profit']:+6.2f}")
    print()

if __name__ == "__main__":
    v = int(sys.argv[1]) if len(sys.argv) > 1 else 27
    ok = run_backtest(v)
    if not ok:
        sys.exit(1)
    result = read_result(v)
    if not result:
        log(f"Nao consegui ler resultado v{v}")
        sys.exit(1)
    m = metrics(result)
    imprimir(v, m)
    # Salva metricas em JSON para uso externo
    out = BASE_DIR / f"result_v{v}.json"
    json.dump({"version": v, "metrics": m}, open(out,"w"), indent=2)
    log(f"Metricas salvas em {out}")
