"""
CICLO_OTIMIZACAO.py
Roda backtest 6 meses, analisa resultado, gera nova versao, repete.
Meta: +20% ao mes (120%+ no periodo de 6 meses)
"""
import subprocess, json, zipfile, re, time, shutil
from datetime import datetime
from pathlib import Path

BASE      = Path("C:/freqtrade-bot")
STRAT_DIR = BASE / "user_data/strategies"
RES_DIR   = BASE / "user_data/backtest_results"
FT        = BASE / ".venv/Scripts/freqtrade.exe"
LOG       = BASE / "ciclo_log.txt"

TARGET_MENSAL = 20.0   # % por mes
PERIODO_MESES = 6.5    # duracao do backtest
TARGET_TOTAL  = TARGET_MENSAL * PERIODO_MESES  # ~130% no periodo
MAX_ITER      = 20

# Timerange: 2 anos de dados disponiveis (jan/24 a fev/26)
# FreqAI treina em 180 dias e testa nos restantes
# Backtest efetivo: ~12 meses (apos os 6 meses de treino inicial)
TIMERANGE_BT  = "20240101-20260224"
PERIODO_MESES = 12.0   # periodo de backtest efetivo

PAIRS = [
    "ETH/USDT:USDT","SOL/USDT:USDT","XRP/USDT:USDT","BNB/USDT:USDT",
    "DOGE/USDT:USDT","ADA/USDT:USDT","AVAX/USDT:USDT","LINK/USDT:USDT",
    "DOT/USDT:USDT","LTC/USDT:USDT","BCH/USDT:USDT","UNI/USDT:USDT",
    "NEAR/USDT:USDT","ARB/USDT:USDT","OP/USDT:USDT","INJ/USDT:USDT",
    "FIL/USDT:USDT","ENA/USDT:USDT","SUI/USDT:USDT","AAVE/USDT:USDT",
    "TRX/USDT:USDT","TAO/USDT:USDT","ZEC/USDT:USDT","1000PEPE/USDT:USDT",
    "APT/USDT:USDT","ATOM/USDT:USDT","ETC/USDT:USDT","AGLD/USDT:USDT",
    "WIF/USDT:USDT","WLD/USDT:USDT","TRUMP/USDT:USDT","ESP/USDT:USDT",
    "BERA/USDT:USDT","DENT/USDT:USDT","ACH/USDT:USDT","ALGO/USDT:USDT",
    "BAND/USDT:USDT","BAT/USDT:USDT","COMP/USDT:USDT","CRV/USDT:USDT",
    "DASH/USDT:USDT","FLOW/USDT:USDT","GRT/USDT:USDT","SNX/USDT:USDT",
    "SAND/USDT:USDT","ICP/USDT:USDT","RUNE/USDT:USDT","VET/USDT:USDT",
    "HBAR/USDT:USDT","KAVA/USDT:USDT"
]

def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line.encode("ascii", errors="replace").decode("ascii"), flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def run_bt(version):
    cfg = BASE / f"config_v{version}.json"
    if not cfg.exists():
        cfg.write_text(json.dumps({
            "freqai": {"identifier": "cacador_v16_grande"},
            "stoploss": -0.05, "stake_amount": 10,
            "tradable_balance_ratio": 0.99, "max_open_trades": 10
        }, indent=2))
    cmd = [str(FT), "backtesting",
           "--strategy", f"CacadorDeTendencias_v{version}",
           "--freqaimodel", "LightGBMClassifier",
           "--config", str(BASE / "config_grande.json"),
           "--config", str(cfg),
           "--timerange", TIMERANGE_BT,
           "--pairs", *PAIRS]
    log(f"  Backtest v{version} | {TIMERANGE_BT} | {len(PAIRS)} pares")
    t0 = time.time()
    r = subprocess.run(cmd, cwd=str(BASE), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=7200)
    log(f"  Fim em {time.time()-t0:.0f}s | rc={r.returncode}")
    if r.returncode != 0:
        log(f"  ERR: {r.stderr[-1500:]}")
        return False
    return True

def ler_resultado(version):
    strat = f"CacadorDeTendencias_v{version}"
    for zp in sorted(RES_DIR.glob("backtest-result-*.zip"), reverse=True)[:6]:
        mp = zp.with_suffix("").with_suffix(".meta.json")
        try:
            if mp.exists() and strat in mp.read_text(encoding="utf-8"):
                with zipfile.ZipFile(zp) as z:
                    for n in z.namelist():
                        if n.endswith(".json") and "meta" not in n and "config" not in n:
                            d = json.loads(z.read(n))
                            sd = d.get("strategy", {})
                            if strat in sd:
                                return sd[strat]
        except Exception as e:
            log(f"  Err zip: {e}")
    return None

def metricas(r):
    trades  = r.get("total_trades", 0)
    wins    = r.get("wins", 0)
    profit  = r.get("profit_total", 0) * 100
    p_usdt  = r.get("profit_total_abs", 0)
    pf      = r.get("profit_factor", 0)
    wr      = r.get("winrate", 0) * 100
    dd      = r.get("max_drawdown_account", 0) * 100
    sharpe  = r.get("sharpe", 0)
    lt      = r.get("trade_count_long", 0)
    st      = r.get("trade_count_short", 0)
    lu      = r.get("profit_total_long_abs", 0)
    su      = r.get("profit_total_short_abs", 0)

    stops = tw = 0
    for er in r.get("exit_reason_summary", []):
        k = er.get("key", "")
        t = er.get("trades", 0) or 0
        if k == "stop_loss": stops = t
        if k == "trailing_stop_loss": tw = t

    pair_stats = {}
    for p in r.get("results_per_pair", []):
        k = p.get("key", "")
        if "TOTAL" not in k and p.get("trades", 0) > 0:
            pair_stats[k] = {
                "trades": p.get("trades", 0),
                "profit": p.get("profit_total_abs", 0),
                "wr": p.get("winrate", 0) * 100
            }

    stop_r   = stops / max(trades, 1) * 100
    avg_w    = p_usdt / max(tw, 1) if tw else 0
    mensal   = profit / PERIODO_MESES
    td       = trades / (PERIODO_MESES * 30)  # trades por dia

    return dict(
        trades=trades, wins=wins, wr=round(wr,1),
        profit=round(profit,2), p_usdt=round(p_usdt,2),
        pf=round(pf,3), sharpe=round(sharpe,2), dd=round(dd,2),
        lt=lt, st=st, lu=round(lu,2), su=round(su,2),
        stops=stops, tw=tw, stop_r=round(stop_r,1),
        avg_w=round(avg_w,3), mensal=round(mensal,2),
        td=round(td,1), pair_stats=pair_stats
    )

def nova_versao(vf, m, hist):
    """Analisa metricas e gera nova versao melhorada."""
    vt   = vf + 1
    src  = STRAT_DIR / f"CacadorDeTendencias_v{vf}.py"
    dst  = STRAT_DIR / f"CacadorDeTendencias_v{vt}.py"
    code = src.read_text(encoding="utf-8")
    adj  = []

    code = code.replace(f"CacadorDeTendencias_v{vf}", f"CacadorDeTendencias_v{vt}")

    ps = m["pair_stats"]
    td = m["td"]  # trades por dia

    # ── 1. Volume de trades insuficiente ─────────────────────────
    if td < 3:
        adj.append(f"td={td}<3/dia: afrouxando filtros")
        # Reduz ADX
        for adx in [28, 25, 22, 20]:
            s = f'(dataframe["adx"] > {adx})'
            if s in code:
                code = code.replace(s, f'(dataframe["adx"] > {max(14, adx-4)})', 3)
                adj.append(f"  ADX {adx}->{max(14,adx-4)}")
                break
        # Afrouxa RSI fast
        for rsi in [36, 38, 40, 42, 44, 47]:
            s = f'(dataframe["rsi_fast"] < {rsi})'
            if s in code:
                code = code.replace(s, f'(dataframe["rsi_fast"] < {rsi+7})', 4)
                adj.append(f"  rsi_fast {rsi}->{rsi+7}")
                break
        # Remove exigencia de dois_vermelhos do filtro base (mantém no cond5)
        if 'dataframe["dois_vermelhos"] &' in code:
            # Troca por um filtro mais fraco: apenas 1 vela vermelha anterior
            code = code.replace(
                'dataframe["dois_vermelhos"] &',
                'dataframe["prev_red"] &'
            )
            adj.append("  dois_vermelhos -> prev_red (1 candle)")
        # Afrouxa vol_spike
        for vs in ["2.0", "1.5", "1.0", "0.4"]:
            s = f'(dataframe["vol_spike"] > {vs})'
            nv = str(round(float(vs) * 0.6, 1))
            if s in code:
                code = code.replace(s, f'(dataframe["vol_spike"] > {nv})', 2)
                adj.append(f"  vol_spike {vs}->{nv}")
                break
        # Afrouxar mom_5
        for mv in ["-0.010", "-0.008", "-0.007"]:
            s = f'(dataframe["mom_5"] < {mv})'
            nv = str(round(float(mv) * 0.6, 4))
            if s in code:
                code = code.replace(s, f'(dataframe["mom_5"] < {nv})', 3)
                adj.append(f"  mom_5 {mv}->{nv}")
                break

    # ── 2. Stop ratio alto ───────────────────────────────────────
    if m["stop_r"] > 40:
        adj.append(f"stop_r={m['stop_r']}%: endurecendo entradas")
        # Volta a exigir dois_vermelhos se foi removido
        if 'dataframe["prev_red"] &' in code and 'dataframe["dois_vermelhos"]' in code:
            code = code.replace('dataframe["prev_red"] &', 'dataframe["dois_vermelhos"] &', 1)
            adj.append("  prev_red -> dois_vermelhos")
        # Mais DI-
        for di in [4, 6, 8]:
            s = f'(dataframe["minus_di"] > dataframe["plus_di"] + {di})'
            if s in code:
                code = code.replace(s, f'(dataframe["minus_di"] > dataframe["plus_di"] + {di+2})', 2)
                adj.append(f"  DI gap {di}->{di+2}")
                break
        # Bloqueia pares ruins
        piores = sorted(
            [(p, d) for p, d in ps.items() if d["profit"] < -1.5],
            key=lambda x: x[1]["profit"]
        )
        for par, d in piores[:3]:
            token = par.split("/")[0]
            skip_line = f'if pair in self.PARES_SKIP'
            if skip_line in code:
                # Adiciona par ao set PARES_SKIP
                old = 'PARES_SKIP = {"BTC/USDT:USDT"}'
                if old in code:
                    code = code.replace(old, f'PARES_SKIP = {{"BTC/USDT:USDT", "{par}"}}')
                else:
                    # Tenta adicionar no set existente
                    code = re.sub(
                        r'(PARES_SKIP\s*=\s*\{)([^}]*)\}',
                        lambda m2: m2.group(1) + m2.group(2) + f', "{par}"' + '}',
                        code, count=1
                    )
                adj.append(f"  Bloqueou {par} ({d['profit']:.1f})")

    # ── 3. Profit Factor baixo ────────────────────────────────────
    if m["pf"] < 1.2 and m["trades"] > 20:
        adj.append(f"pf={m['pf']}<1.2: melhorando qualidade")
        for di in [4, 6, 8, 10]:
            s = f'(dataframe["minus_di"] > dataframe["plus_di"] + {di})'
            if s in code:
                code = code.replace(s, f'(dataframe["minus_di"] > dataframe["plus_di"] + {di+3})', 1)
                adj.append(f"  DI principal {di}->{di+3}")
                break

    # ── 4. Bom WR mas avg winner pequeno ─────────────────────────
    if m["wr"] > 60 and m["avg_w"] < 0.5 and m["tw"] > 20:
        adj.append(f"wr={m['wr']}% bom mas avg_w={m['avg_w']}: trailing agressivo")
        code = re.sub(r"trailing_stop_positive = \d+\.\d+", "trailing_stop_positive = 0.008", code)
        code = re.sub(r"trailing_stop_positive_offset = \d+\.\d+", "trailing_stop_positive_offset = 0.013", code)
        # Saida mais tardia
        code = code.replace(
            'if current_profit > 0.045 and last["rsi"] < 22: return "short_oversold"',
            'if current_profit > 0.060 and last["rsi"] < 20: return "short_oversold"'
        )
        code = code.replace(
            'if current_profit > 0.025: return "short_scalp_alto"',
            'if current_profit > 0.035: return "short_scalp_alto"'
        )
        adj.append("  trailing: 1.3%/0.8% | saida mais tardia")

    # ── 5. Lucrativo mas abaixo da meta ──────────────────────────
    if 5 < m["mensal"] < TARGET_MENSAL and m["wr"] > 58:
        adj.append(f"mensal={m['mensal']}%<{TARGET_MENSAL}%: escalando")
        # Trailing mais agressivo
        code = re.sub(r"trailing_stop_positive = \d+\.\d+", "trailing_stop_positive = 0.007", code)
        code = re.sub(r"trailing_stop_positive_offset = \d+\.\d+", "trailing_stop_positive_offset = 0.012", code)
        # Saida mais tardia em bear
        for old, new in [
            ('if current_profit > 0.030 and last["rsi_fast"] < 25: return "short_scalp_bear"',
             'if current_profit > 0.040 and last["rsi_fast"] < 22: return "short_scalp_bear"'),
            ('if current_profit > 0.018 and last["rsi"] < 35: return "short_scalp"',
             'if current_profit > 0.025 and last["rsi"] < 30: return "short_scalp"'),
        ]:
            code = code.replace(old, new)
        adj.append("  trailing: 1.2%/0.7% | saida mais tardia")

    # ── 6. Estagnacao: mudanca radical ────────────────────────────
    if len(hist) >= 3:
        ults = [h["mensal"] for h in hist[-3:]]
        if max(ults) - min(ults) < 2.0 and max(ults) < TARGET_MENSAL:
            adj.append("Estagnacao: mudanca radical")
            # Remove restricao de prev_red/dois_vermelhos do filtro base
            for old_r in ['dataframe["dois_vermelhos"] &', 'dataframe["prev_red"] &']:
                if old_r in code:
                    code = code.replace(old_r, "")
                    adj.append(f"  Removeu {old_r.strip()}")
                    break
            # ADX muito mais baixo
            for adx in [20, 18, 16, 14]:
                s = f'(dataframe["adx"] > {adx})'
                if s in code:
                    code = code.replace(s, f'(dataframe["adx"] > {max(12, adx-4)})', 3)
                    adj.append(f"  ADX {adx}->{max(12,adx-4)}")
                    break
            # Abre todos os pares
            code = re.sub(r'PARES_SKIP\s*=\s*\{[^}]*\}', 'PARES_SKIP = set()', code)
            adj.append("  Abriu todos os pares (PARES_SKIP vazio)")

    dst.write_text(code, encoding="utf-8")
    log(f"  v{vt} criada | {len(adj)} ajustes:")
    for a in adj: log(f"    {a}")
    return vt

def main():
    log("=" * 68)
    log("CICLO DE OTIMIZACAO | Meta: +20%/mes em 6.5 meses")
    log(f"Timerange backtest: {TIMERANGE_BT} | {len(PAIRS)} pares")
    log("=" * 68)

    # Encontra versao atual
    versoes = sorted([
        int(re.search(r"_v(\d+)\.py$", f.name).group(1))
        for f in STRAT_DIR.glob("CacadorDeTendencias_v*.py")
        if re.search(r"_v(\d+)\.py$", f.name)
    ])
    v = max(versoes)
    log(f"Partindo da v{v}")

    best = {"v": v, "mensal": -999, "m": {}}
    hist = []

    for i in range(MAX_ITER):
        log(f"\n{'='*68}")
        log(f"ITER {i+1}/{MAX_ITER} | v{v}")

        if not (STRAT_DIR / f"CacadorDeTendencias_v{v}.py").exists():
            log("Arquivo nao encontrado")
            break

        ok = run_bt(v)
        if not ok:
            m = best["m"] or {"trades":0,"wr":0,"profit":0,"p_usdt":0,"pf":0,
                               "sharpe":0,"dd":0,"lt":0,"st":0,"lu":0,"su":0,
                               "stops":0,"tw":0,"stop_r":100,"avg_w":0,
                               "mensal":-1,"td":0,"pair_stats":{}}
            v = nova_versao(v, m, hist)
            continue

        time.sleep(2)
        r = ler_resultado(v)
        if not r:
            log("Resultado nao encontrado")
            v += 1
            continue

        m = metricas(r)
        hist.append({"v": v, "mensal": m["mensal"], "m": m})

        log(f"\n  RESULTADO v{v}:")
        log(f"  Trades: {m['trades']} total | {m['td']:.1f}/dia")
        log(f"  Long: {m['lt']} ({m['lu']:+.1f}USD) | Short: {m['st']} ({m['su']:+.1f}USD)")
        log(f"  WR: {m['wr']}% | PF: {m['pf']} | Sharpe: {m['sharpe']}")
        log(f"  Profit total: {m['profit']:+.1f}% = {m['p_usdt']:+.1f} USDT")
        log(f"  Profit MENSAL: {m['mensal']:+.2f}% (meta: {TARGET_MENSAL}%)")
        log(f"  Stops: {m['stops']} ({m['stop_r']}%) | Trailing wins: {m['tw']}")
        log(f"  Avg winner: {m['avg_w']:.3f} USDT | DD: {m['dd']}%")

        # Top 10 pares
        top = sorted(m["pair_stats"].items(), key=lambda x: x[1]["profit"], reverse=True)
        log("  TOP pares:")
        for par, s in top[:10]:
            log(f"    {par}: {s['trades']}T | {s['profit']:+.1f}USD | {s['wr']:.0f}%W")
        if len(top) > 10:
            log("  PIORES pares:")
            for par, s in top[-5:]:
                log(f"    {par}: {s['trades']}T | {s['profit']:+.1f}USD | {s['wr']:.0f}%W")

        if m["mensal"] > best["mensal"]:
            best = {"v": v, "mensal": m["mensal"], "m": m}
            log(f"\n  *** NOVO MELHOR: v{v} = {m['mensal']:+.2f}%/mes ***")

        if m["mensal"] >= TARGET_MENSAL:
            log(f"\n{'='*68}")
            log(f"META ATINGIDA! v{v} = {m['mensal']:+.2f}%/mes")
            log(f"Profit total 6.5m: {m['profit']:+.1f}%")
            log(f"{'='*68}")
            break

        v = nova_versao(v, m, hist)

    log(f"\n{'='*68}")
    log("HISTORICO COMPLETO:")
    for h in hist:
        f = " <-- BEST" if h["v"] == best["v"] else ""
        log(f"  v{h['v']}: {h['mensal']:+.2f}%/mes | trades={h['m']['trades']} wr={h['m']['wr']}%{f}")
    log(f"\nMELHOR: v{best['v']} com {best['mensal']:+.2f}%/mes")

if __name__ == "__main__":
    main()
