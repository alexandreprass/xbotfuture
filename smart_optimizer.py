"""
SMART_OPTIMIZER.py - Otimizador inteligente CacadorDeTendencias
Objetivo: +20% de lucro no periodo 20260125-20260223 (mercado -28.63%)
"""
import subprocess, json, zipfile, re, time
from datetime import datetime
from pathlib import Path

BASE_DIR    = Path("C:/freqtrade-bot")
STRAT_DIR   = BASE_DIR / "user_data/strategies"
RESULTS_DIR = BASE_DIR / "user_data/backtest_results"
FT_EXE      = BASE_DIR / ".venv/Scripts/freqtrade.exe"
CFG_BASE    = BASE_DIR / "config_backtest.json"
LOG_FILE    = BASE_DIR / "smart_optimizer_log.txt"
TARGET      = 20.0
MAX_ITER    = 12
PAIRS = [
    "BTC/USDT:USDT","ETH/USDT:USDT","SOL/USDT:USDT","XRP/USDT:USDT",
    "ADA/USDT:USDT","DOGE/USDT:USDT","AVAX/USDT:USDT","LINK/USDT:USDT",
    "DOT/USDT:USDT","BNB/USDT:USDT"
]
TIMERANGE = "20260125-20260223"

def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    # Remove chars incompativeis com cp1252
    safe = line.encode("ascii", errors="replace").decode("ascii")
    print(safe)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def read_result(version):
    strategy = f"CacadorDeTendencias_v{version}"
    for zip_path in sorted(RESULTS_DIR.glob("backtest-result-*.zip"), reverse=True)[:8]:
        meta_path = zip_path.with_suffix("").with_suffix(".meta.json")
        try:
            if meta_path.exists() and strategy in meta_path.read_text():
                with zipfile.ZipFile(zip_path) as z:
                    for n in z.namelist():
                        if n.endswith(".json") and "meta" not in n and "config" not in n:
                            data = json.loads(z.read(n))
                            sd = data.get("strategy", {})
                            if strategy in sd:
                                return sd[strategy]
        except Exception as e:
            log(f"  Erro lendo zip: {e}")
    return None

def parse(r):
    trades = r.get("total_trades", 0)
    wins   = r.get("wins", 0)
    profit_pct  = r.get("profit_total", 0) * 100
    profit_usdt = r.get("profit_total_abs", 0)
    pf    = r.get("profit_factor", 0)
    sharpe = r.get("sharpe", 0)
    winrate = r.get("winrate", 0) * 100
    drawdown = r.get("max_drawdown_account", 0) * 100
    long_trades  = r.get("trade_count_long", 0)
    short_trades = r.get("trade_count_short", 0)
    long_usdt    = r.get("profit_total_long_abs", 0)
    short_usdt   = r.get("profit_total_short_abs", 0)

    stops = 0; trailing_wins = 0
    for er in r.get("exit_reason_summary", []):
        reason = er.get("key","")
        t = er.get("trades", 0) or 0
        if reason == "stop_loss": stops = t
        if reason == "trailing_stop_loss": trailing_wins = t

    pair_stats = {}
    for p in r.get("results_per_pair", []):
        pair = p.get("key","")
        if "TOTAL" not in pair:
            pair_stats[pair] = {
                "trades": p.get("trades", 0),
                "profit_abs": p.get("profit_total_abs", 0),
                "winrate": p.get("winrate", 0) * 100,
            }

    stop_ratio = stops / max(trades, 1) * 100
    avg_winner = profit_usdt / max(trailing_wins, 1) if trailing_wins else 0

    return dict(
        trades=trades, wins=wins, losses=trades-wins,
        winrate=round(winrate,1), profit_pct=round(profit_pct,2),
        profit_usdt=round(profit_usdt,3), drawdown=round(drawdown,2),
        pf=round(pf,3), sharpe=round(sharpe,2),
        long_trades=long_trades, long_usdt=round(long_usdt,3),
        short_trades=short_trades, short_usdt=round(short_usdt,3),
        stops=stops, trailing_wins=trailing_wins,
        stop_ratio=round(stop_ratio,1), avg_winner=round(avg_winner,3),
        pair_stats=pair_stats,
    )

def run_backtest(version):
    cfg_v = BASE_DIR / f"config_v{version}.json"
    if not cfg_v.exists():
        cfg_v.write_text(json.dumps({
            "freqai": {"identifier": "cacador_v15"},
            "stoploss": -0.05, "stake_amount": 20,
            "tradable_balance_ratio": 0.99, "max_open_trades": 5
        }, indent=2))
    cmd = [str(FT_EXE), "backtesting",
           "--strategy", f"CacadorDeTendencias_v{version}",
           "--freqaimodel", "LightGBMClassifier",
           "--config", str(CFG_BASE), "--config", str(cfg_v),
           "--timerange", TIMERANGE, "--pairs", *PAIRS]
    log(f"  Rodando backtest v{version}...")
    t0 = time.time()
    res = subprocess.run(cmd, cwd=str(BASE_DIR), capture_output=True, text=True, timeout=600)
    log(f"  Concluido em {time.time()-t0:.0f}s | rc={res.returncode}")
    if res.returncode != 0:
        log(f"  STDERR tail: {res.stderr[-800:]}")
        return False
    return True

# ── helpers para substituicao segura sem aspas escapadas ──────────────────────
def _r(code, old, new, n=1):
    """Replace seguro — nao usa aspas escapadas."""
    return code.replace(old, new, n)

def _ri(code, old_val, new_val, template):
    """Substitui numero em template."""
    return code.replace(template.format(old_val), template.format(new_val), 1)

def _has(code, snippet):
    return snippet in code

# ── GERADOR PRINCIPAL ─────────────────────────────────────────────────────────
def gerar_versao(v_from, m, historico):
    v_to = v_from + 1
    src  = STRAT_DIR / f"CacadorDeTendencias_v{v_from}.py"
    dst  = STRAT_DIR / f"CacadorDeTendencias_v{v_to}.py"
    code = src.read_text(encoding="utf-8")
    adj  = []

    # Renomeia classe
    code = code.replace(f"CacadorDeTendencias_v{v_from}", f"CacadorDeTendencias_v{v_to}")

    pair_stats = m.get("pair_stats", {})

    # ===== BLOCO 1: poucos trades =====
    if m["trades"] < 20:
        adj.append(f"trades={m['trades']} < 20: afrouxando filtros")

        # ADX: reduce do mais restritivo
        for adx in [30, 28, 25, 22, 20]:
            old = f'(dataframe["adx"] > {adx})'
            if old in code:
                code = code.replace(old, f'(dataframe["adx"] > {adx-3})', 1)
                adj.append(f"  ADX {adx}→{adx-3}")
                break

        # RSI fast: afrouxa
        for rsi in [38, 40, 42, 44, 46]:
            old = f'(dataframe["rsi_fast"] < {rsi})'
            if old in code:
                code = code.replace(old, f'(dataframe["rsi_fast"] < {rsi+5})', 2)
                adj.append(f"  rsi_fast {rsi}→{rsi+5}")
                break

        # vol_spike: reduz
        for vs in ["2.0", "1.5", "1.0", "0.7"]:
            old = f'(dataframe["vol_spike"] > {vs})'
            nv  = str(float(vs) - 0.3)
            if old in code:
                code = code.replace(old, f'(dataframe["vol_spike"] > {nv})', 1)
                adj.append(f"  vol_spike {vs}→{nv}")
                break

        # Abre pares bloqueados (ordem de prioridade)
        for par in ['"ADA/USDT:USDT", ', '"AVAX/USDT:USDT", ', '"DOT/USDT:USDT", ', '"XRP/USDT:USDT", ']:
            if par in code and "PARES_BLOQUEADOS" in code:
                code = code.replace(par, '', 1)
                adj.append(f"  Desbloqueou {par.strip()}")
                break

        # Se nao tem cond_bear_simples, adiciona
        if "cond_bear_simples" not in code and "bear_estrutural" in code:
            insert = '''
        # cond_bear_simples: sem dois_vermelhos, para pares premium
        cond_bear_simples = (
            dataframe["bear_estrutural"] &
            dataframe["ema9_caindo"] &
            (dataframe["close"] < dataframe["ema9"]) &
            (dataframe["rsi_fast"] < 45) &
            (dataframe["minus_di"] > dataframe["plus_di"] + 8) &
            (dataframe["adx"] > 22) &
            (dataframe["macd_hist"] < dataframe["macd_hist_prev"]) &
            dataframe["cur_red"] &
            (dataframe["mom_5"] < -0.008)
        )
'''
            code = code.replace(
                "        entrada_short = (",
                insert + "        entrada_short = ("
            )
            code = code.replace(
                "            cond_momentum_short\n        )",
                "            cond_momentum_short |\n            cond_bear_simples\n        )"
            )
            adj.append("  Adicionou cond_bear_simples (sem 2 vermelhos)")

    # ===== BLOCO 2: muitos stops =====
    if m["stop_ratio"] > 45:
        adj.append(f"stop_ratio={m['stop_ratio']}%: endurecendo entradas")

        # 2→3 candles vermelhos
        if "dois_vermelhos" in code and "tres_vermelhos" not in code:
            old_ind = 'dataframe["dois_vermelhos"] = dataframe["prev_red"] & dataframe["prev2_red"]'
            new_ind = (
                'dataframe["dois_vermelhos"] = dataframe["prev_red"] & dataframe["prev2_red"]\n'
                '        dataframe["prev3_red"] = dataframe["close"].shift(3) < dataframe["open"].shift(3)\n'
                '        dataframe["tres_vermelhos"] = dataframe["prev_red"] & dataframe["prev2_red"] & dataframe["prev3_red"]'
            )
            code = code.replace(old_ind, new_ind)
            code = code.replace('dataframe["dois_vermelhos"] &', 'dataframe["tres_vermelhos"] &')
            adj.append("  dois_vermelhos → tres_vermelhos")

        # RSI fast mais restritivo no filtro base
        for rsi in [48, 45, 42]:
            old = f'(dataframe["rsi_fast"] < {rsi}) &               # filtro base'
            if old in code:
                code = code.replace(old, f'(dataframe["rsi_fast"] < {rsi-3}) &               # filtro base', 1)
                adj.append(f"  filtro_base rsi_fast {rsi}→{rsi-3}")
                break

        # Bloqueia pares ruins (< -2 USDT)
        piores = sorted(
            [(p, s) for p, s in pair_stats.items() if s["profit_abs"] < -2],
            key=lambda x: x[1]["profit_abs"]
        )
        for par, stats in piores[:1]:
            token = par.split("/")[0]
            if f'"{par}"' not in code.split("PARES_BLOQUEADOS")[1][:300] if "PARES_BLOQUEADOS" in code else True:
                blk_insert = f'        "{par}",\n'
                code = code.replace("    PARES_BLOQUEADOS = {\n", "    PARES_BLOQUEADOS = {\n" + blk_insert)
                adj.append(f"  Bloqueou {par} ({stats['profit_abs']:.2f} USDT)")

    # ===== BLOCO 3: profit factor baixo =====
    if m["pf"] < 1.3 and m["trades"] > 10:
        adj.append(f"pf={m['pf']}: melhorando qualidade")
        for di_gap in [3, 5, 7]:
            old = f'(dataframe["minus_di"] > dataframe["plus_di"] + {di_gap})'
            if old in code:
                code = code.replace(old, f'(dataframe["minus_di"] > dataframe["plus_di"] + {di_gap+2})', 1)
                adj.append(f"  DI gap {di_gap}→{di_gap+2}")
                break

    # ===== BLOCO 4: winners pequenos — trailing mais agressivo =====
    if m["trailing_wins"] > 5 and m["avg_winner"] < 0.6:
        adj.append(f"avg_winner={m['avg_winner']}: trailing mais agressivo")
        code = re.sub(r"trailing_stop_positive = \d+\.\d+", "trailing_stop_positive = 0.010", code)
        code = re.sub(r"trailing_stop_positive_offset = \d+\.\d+", "trailing_stop_positive_offset = 0.018", code)
        adj.append("  trailing: offset 1.8%, lock 1.0%")

    # ===== BLOCO 5: lucrativo mas abaixo da meta — escalar =====
    if 3 < m["profit_pct"] < TARGET and m["winrate"] > 60:
        adj.append(f"Lucrativo {m['profit_pct']}% mas < {TARGET}%: escalando")

        # Stake maior
        for old_s, new_s in [("* 0.02", "* 0.03"), ("* 0.03", "* 0.04"), ("* 0.04", "* 0.05"), ("* 0.05", "* 0.06")]:
            if old_s in code:
                code = code.replace(old_s, new_s)
                adj.append(f"  Stake {old_s}→{new_s}")
                break

        # Trailing mais agressivo
        code = re.sub(r"trailing_stop_positive = \d+\.\d+", "trailing_stop_positive = 0.010", code)
        code = re.sub(r"trailing_stop_positive_offset = \d+\.\d+", "trailing_stop_positive_offset = 0.016", code)

        # Saida mais tarde — deixa winners correrem
        code = code.replace(
            'if current_profit > 0.030 and last["rsi"] < 25:',
            'if current_profit > 0.045 and last["rsi"] < 22:'
        )
        code = code.replace(
            'if current_profit > 0.020 and last["rsi_fast"] < 28:',
            'if current_profit > 0.030 and last["rsi_fast"] < 24:'
        )
        code = code.replace(
            'if current_profit > 0.015 and last["rsi"] < 38:',
            'if current_profit > 0.020 and last["rsi"] < 32:'
        )
        adj.append("  saida short: rsi < 22, profit > 4.5%")

    # ===== BLOCO 6: estagnacao — mudanca radical =====
    if len(historico) >= 3:
        ultimos = [h["profit_pct"] for h in historico[-3:]]
        if max(ultimos) - min(ultimos) < 1.5 and max(ultimos) < TARGET:
            adj.append("Estagnacao: mudanca radical")

            # Reverte tres→dois vermelhos
            code = code.replace('dataframe["tres_vermelhos"] &', 'dataframe["dois_vermelhos"] &')

            # Abre mais pares
            for par in ['"DOT/USDT:USDT", ', '"BNB/USDT:USDT", ', '"XRP/USDT:USDT", ']:
                if par in code:
                    code = code.replace(par, '', 1)
                    adj.append(f"  Desbloqueou {par.strip()}")
                    break

            # Stake agressivo
            for old_s, new_s in [("* 0.02", "* 0.05"), ("* 0.03", "* 0.05"), ("* 0.04", "* 0.06"), ("* 0.05", "* 0.07")]:
                if old_s in code:
                    code = code.replace(old_s, new_s)
                    adj.append(f"  Stake agressivo: {old_s}→{new_s}")
                    break

    dst.write_text(code, encoding="utf-8")
    log(f"  v{v_to} criada | {len(adj)} ajustes:")
    for a in adj: log(f"    {a}")
    return v_to

def main():
    log("=" * 70)
    log("SMART OPTIMIZER | Meta: +20% | Mercado base: -28.63%")
    log("=" * 70)

    versoes = sorted([
        int(re.search(r"_v(\d+)\.py$", f.name).group(1))
        for f in STRAT_DIR.glob("CacadorDeTendencias_v*.py")
        if re.search(r"_v(\d+)\.py$", f.name)
    ])
    version = max(versoes)
    log(f"Partindo da v{version}")

    best = {"version": version, "profit_pct": -999, "metrics": {}}
    historico = []

    for i in range(MAX_ITER):
        log(f"\n{'='*70}")
        log(f"ITER {i+1}/{MAX_ITER} — v{version}")

        if not (STRAT_DIR / f"CacadorDeTendencias_v{version}.py").exists():
            log("Arquivo nao encontrado, parando")
            break

        ok = run_backtest(version)
        if not ok:
            log("Backtest falhou — gerando correcao")
            m = best["metrics"] or {
                "trades":0,"wins":0,"losses":0,"winrate":0,"profit_pct":-1,
                "profit_usdt":0,"drawdown":0,"pf":0,"sharpe":0,
                "long_trades":0,"long_usdt":0,"short_trades":0,"short_usdt":0,
                "stops":0,"trailing_wins":0,"stop_ratio":100,"avg_winner":0,"pair_stats":{}
            }
            version = gerar_versao(version, m, historico)
            continue

        time.sleep(2)
        r = read_result(version)
        if not r:
            log("Resultado nao encontrado")
            version += 1
            continue

        m = parse(r)
        historico.append({"version": version, "profit_pct": m["profit_pct"], "metrics": m})

        log(f"\n  RESULTADO v{version}:")
        log(f"  Trades: {m['trades']} ({m['long_trades']}L/{m['short_trades']}S) | WR: {m['winrate']}%")
        log(f"  Profit: {m['profit_pct']:+.2f}% = {m['profit_usdt']:+.2f} USDT")
        log(f"  Long: {m['long_usdt']:+.2f} | Short: {m['short_usdt']:+.2f}")
        log(f"  Stops: {m['stops']} ({m['stop_ratio']}%) | Trailing wins: {m['trailing_wins']}")
        log(f"  Avg winner: {m['avg_winner']:.3f} | PF: {m['pf']} | Sharpe: {m['sharpe']}")
        log(f"  Drawdown: {m['drawdown']}%")

        pair_stats = m.get("pair_stats", {})
        for par, s in sorted(pair_stats.items(), key=lambda x: x[1]["profit_abs"], reverse=True):
            if s["trades"] > 0:
                log(f"    {par}: {s['trades']}T | {s['profit_abs']:+.2f}USDT | {s['winrate']:.0f}%W")

        if m["profit_pct"] > best["profit_pct"]:
            best = {"version": version, "profit_pct": m["profit_pct"], "metrics": m}
            log(f"\n  *** NOVO MELHOR: v{version} = {m['profit_pct']:+.2f}% ***")

        if m["profit_pct"] >= TARGET:
            log(f"\n{'='*70}")
            log(f"META ATINGIDA! v{version} = {m['profit_pct']:+.2f}%")
            log(f"{'='*70}")
            break

        version = gerar_versao(version, m, historico)

    log(f"\n{'='*70}")
    log("RELATORIO FINAL")
    for h in historico:
        flag = " <<< BEST" if h["version"] == best["version"] else ""
        log(f"  v{h['version']}: {h['profit_pct']:+.2f}% | T={h['metrics']['trades']} WR={h['metrics']['winrate']}%{flag}")
    log(f"MELHOR: v{best['version']} com {best['profit_pct']:+.2f}%")

if __name__ == "__main__":
    main()
