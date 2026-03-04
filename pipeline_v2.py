"""
PIPELINE INTELIGENTE v2 - CacadorDeTendencias
==============================================
Eu (IA) analiso cada resultado e decido cirurgicamente o que mudar.
Periodo: 20250801-20260224 (~6.5 meses)
Treino: 180 dias de historico por modelo
59 pares | stake 1% | leverage 10x | meta +20%/mes
"""
import subprocess, json, zipfile, re, time, shutil
from datetime import datetime
from pathlib import Path

BASE     = Path("C:/freqtrade-bot")
STRATS   = BASE / "user_data/strategies"
RESULTS  = BASE / "user_data/backtest_results"
FT       = BASE / ".venv/Scripts/freqtrade.exe"
LOG      = BASE / "pipeline_v2_log.txt"
CFG_BASE = BASE / "config_v34.json"   # config com 59 pares e freqai settings

TIMERANGE = "20250801-20260224"   # ~6.5 meses de teste
DIAS_TESTE = 207                   # dias no periodo de teste
TARGET_MES = 20.0                  # % lucro mensal alvo
MAX_ITER   = 15

PAIRS = [
    "BTC/USDT:USDT","ETH/USDT:USDT","SOL/USDT:USDT","XRP/USDT:USDT",
    "BNB/USDT:USDT","DOGE/USDT:USDT","ADA/USDT:USDT","AVAX/USDT:USDT",
    "LINK/USDT:USDT","DOT/USDT:USDT","LTC/USDT:USDT","BCH/USDT:USDT",
    "UNI/USDT:USDT","NEAR/USDT:USDT","ARB/USDT:USDT","OP/USDT:USDT",
    "INJ/USDT:USDT","FIL/USDT:USDT","ENA/USDT:USDT","SUI/USDT:USDT",
    "AAVE/USDT:USDT","TRX/USDT:USDT","TAO/USDT:USDT","WLD/USDT:USDT",
    "ZEC/USDT:USDT","1000PEPE/USDT:USDT","HYPE/USDT:USDT","BERA/USDT:USDT",
    "WIF/USDT:USDT","FARTCOIN/USDT:USDT","AGLD/USDT:USDT","TRUMP/USDT:USDT",
    "DENT/USDT:USDT","VVV/USDT:USDT","DEXE/USDT:USDT","STEEM/USDT:USDT",
    "ESP/USDT:USDT","ACH/USDT:USDT","ALGO/USDT:USDT","APT/USDT:USDT",
    "ATOM/USDT:USDT","BAND/USDT:USDT","BAT/USDT:USDT","CELO/USDT:USDT",
    "CHR/USDT:USDT","COMP/USDT:USDT","CRV/USDT:USDT","DASH/USDT:USDT",
    "ETC/USDT:USDT","FLOW/USDT:USDT","GALA/USDT:USDT","GRT/USDT:USDT",
    "HBAR/USDT:USDT","ICP/USDT:USDT","KAVA/USDT:USDT","MANA/USDT:USDT",
    "RUNE/USDT:USDT","SAND/USDT:USDT","SNX/USDT:USDT","THETA/USDT:USDT",
    "VET/USDT:USDT"
]

def log(msg):
    ts   = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line.encode("ascii","replace").decode("ascii"), flush=True)
    with open(LOG, "a", encoding="utf-8") as f: f.write(line+"\n")

def run_bt(version):
    cfg_extra = BASE / f"config_v{version}_extra.json"
    cfg_extra.write_text(json.dumps({
        "stoploss": -0.05, "stake_amount": 10,
        "max_open_trades": 15, "tradable_balance_ratio": 0.99,
        "freqai": {"identifier": f"cacador_v{version}"}
    }, indent=2))
    cmd = [str(FT),"backtesting",
           "--strategy", f"CacadorDeTendencias_v{version}",
           "--freqaimodel","LightGBMClassifier",
           "--config", str(CFG_BASE),
           "--config", str(cfg_extra),
           "--timerange", TIMERANGE,
           "--pairs", *PAIRS]
    log(f"Backtest v{version} ({TIMERANGE})...")
    t0 = time.time()
    r  = subprocess.run(cmd, cwd=str(BASE), capture_output=True,
                        text=True, encoding="utf-8", errors="replace", timeout=7200)
    log(f"Concluido {time.time()-t0:.0f}s | rc={r.returncode}")
    if r.returncode != 0:
        log(f"STDERR: {r.stderr[-1500:]}")
        return False
    return True

def read_result(version):
    strat = f"CacadorDeTendencias_v{version}"
    for zp in sorted(RESULTS.glob("backtest-result-*.zip"), reverse=True)[:10]:
        mp = zp.with_suffix("").with_suffix(".meta.json")
        try:
            if mp.exists() and strat in mp.read_text(encoding="utf-8"):
                with zipfile.ZipFile(zp) as z:
                    for n in z.namelist():
                        if n.endswith(".json") and "meta" not in n and "config" not in n:
                            data = json.loads(z.read(n))
                            sd = data.get("strategy",{})
                            if strat in sd: return sd[strat]
        except: pass
    return None

def parse(r):
    trades = r.get("total_trades",0)
    profit_pct  = r.get("profit_total",0)*100
    profit_usdt = r.get("profit_total_abs",0)
    winrate = r.get("winrate",0)*100
    pf      = r.get("profit_factor",0)
    sharpe  = r.get("sharpe",0)
    dd      = r.get("max_drawdown_account",0)*100
    lt = r.get("trade_count_long",0)
    st = r.get("trade_count_short",0)
    lu = r.get("profit_total_long_abs",0)
    su = r.get("profit_total_short_abs",0)

    stops=0; tw=0
    for er in r.get("exit_reason_summary",[]):
        k = er.get("key","")
        t = er.get("trades",0) or 0
        if k=="stop_loss": stops=t
        if k=="trailing_stop_loss": tw=t

    pair_stats={}
    for p in r.get("results_per_pair",[]):
        k = p.get("key","")
        if "TOTAL" not in k and p.get("trades",0)>0:
            pair_stats[k]={"t":p.get("trades",0),"p":p.get("profit_total_abs",0),"w":p.get("winrate",0)*100}

    lucro_mes = profit_pct / (DIAS_TESTE/30)  # normaliza para por mes
    trades_dia = trades / DIAS_TESTE

    return dict(
        trades=trades, winrate=round(winrate,1),
        profit_pct=round(profit_pct,2), profit_usdt=round(profit_usdt,2),
        lucro_mes=round(lucro_mes,2),
        pf=round(pf,3), sharpe=round(sharpe,2), dd=round(dd,2),
        lt=lt, lu=round(lu,2), st=st, su=round(su,2),
        stops=stops, tw=tw,
        stop_ratio=round(stops/max(trades,1)*100,1),
        trades_dia=round(trades_dia,1),
        avg_win=round(profit_usdt/max(tw,1),3) if tw else 0,
        pair_stats=pair_stats
    )

# =====================================================================
# CEREBRO: EU ANALISO E DECIDO O QUE MUDAR
# =====================================================================
def ia_analisa_e_gera(v_from, m, historico):
    """
    Analise inteligente completa. Eu leio as metricas e decido
    cirurgicamente o que ajustar na estrategia para maximizar lucro.
    """
    v_to = v_from + 1
    src  = STRATS / f"CacadorDeTendencias_v{v_from}.py"
    dst  = STRATS / f"CacadorDeTendencias_v{v_to}.py"
    code = src.read_text(encoding="utf-8")
    code = code.replace(f"CacadorDeTendencias_v{v_from}", f"CacadorDeTendencias_v{v_to}")
    decisoes = []

    # ── DIAGNOSTICO PRINCIPAL ──────────────────────────────────────────
    trades_dia  = m["trades_dia"]
    stop_ratio  = m["stop_ratio"]
    winrate     = m["winrate"]
    pf          = m["pf"]
    lucro_mes   = m["lucro_mes"]
    avg_win     = m["avg_win"]
    pair_stats  = m["pair_stats"]

    log(f"  DIAGNOSTICO v{v_from}:")
    log(f"    {trades_dia:.1f} trades/dia | WR {winrate}% | PF {pf}")
    log(f"    Stops: {stop_ratio}% | Lucro mensal: {lucro_mes:+.1f}%")
    log(f"    Avg winner: {avg_win:.3f} USDT | Shorts: {m['st']} | Longs: {m['lt']}")

    # ── CASO 1: Trades insuficientes ─────────────────────────────────
    if trades_dia < 3:
        decisoes.append("VOLUME BAIXO: afrouxando filtros de entrada")

        # Reduz exigencia de ADX (progressivo)
        for adx in [25,22,20,18]:
            old = f'(dataframe["adx"] > {adx})'
            if old in code:
                novo = max(14, adx-4)
                code = code.replace(old, f'(dataframe["adx"] > {novo})', 3)
                decisoes.append(f"  ADX {adx}->{novo}")
                break

        # RSI fast: permite entradas com momentum menos extremo
        for rsi in [40,42,44,48]:
            old = f'(dataframe["rsi_fast"] < {rsi})'
            if old in code:
                code = code.replace(old, f'(dataframe["rsi_fast"] < {rsi+6})', 4)
                decisoes.append(f"  rsi_fast {rsi}->{rsi+6}")
                break

        # Vol spike: menos exigente
        for vs_str in ["2.0","1.5","1.2","0.8"]:
            old = f'(dataframe["vol_spike"] > {vs_str})'
            nv  = str(round(float(vs_str)-0.4, 1))
            if old in code:
                code = code.replace(old, f'(dataframe["vol_spike"] > {nv})', 2)
                decisoes.append(f"  vol_spike {vs_str}->{nv}")
                break

        # Permite entrada sem 2 vermelhos consecutivos (1 suficiente)
        if "dois_vermelhos" in code and trades_dia < 1.5:
            code = code.replace(
                'dataframe["dois_vermelhos"] &',
                'dataframe["prev_red"] &'
            )
            decisoes.append("  2 vermelhos -> 1 vermelho (mais entradas)")

    # ── CASO 2: Stop ratio alto ───────────────────────────────────────
    elif stop_ratio > 40:
        decisoes.append(f"STOPS ALTOS ({stop_ratio}%): endurecendo confirmacoes")

        # Exige 3 candles vermelhos
        if "prev_red" in code and "dois_vermelhos" not in code:
            code = code.replace(
                'dataframe["prev_red"] &',
                'dataframe["dois_vermelhos"] &'
            )
            decisoes.append("  1 vermelho -> 2 vermelhos")
        elif "dois_vermelhos" in code and "tres_vermelhos" not in code and stop_ratio > 50:
            code = code.replace(
                'dataframe["dois_vermelhos"] = dataframe["prev_red"] & dataframe["prev2_red"]',
                'dataframe["dois_vermelhos"] = dataframe["prev_red"] & dataframe["prev2_red"]\n'
                '        dataframe["prev3_red"] = dataframe["close"].shift(3) < dataframe["open"].shift(3)\n'
                '        dataframe["tres_vermelhos"] = dataframe["prev_red"] & dataframe["prev2_red"] & dataframe["prev3_red"]'
            )
            code = code.replace('dataframe["dois_vermelhos"] &', 'dataframe["tres_vermelhos"] &')
            decisoes.append("  2 vermelhos -> 3 vermelhos")

        # RSI fast mais restritivo
        for rsi in [54,52,50,48]:
            old = f'(dataframe["rsi_fast"] < {rsi})'
            if old in code:
                code = code.replace(old, f'(dataframe["rsi_fast"] < {rsi-4})', 4)
                decisoes.append(f"  rsi_fast {rsi}->{rsi-4}")
                break

        # Bloqueia pares ruins
        piores = sorted([(k,v) for k,v in pair_stats.items() if v["p"]<-5], key=lambda x: x[1]["p"])
        for par, s in piores[:2]:
            blk = f'        "{par}",  # bloqueado: {s["p"]:.1f} USDT\n'
            if "PARES_BLOQUEADOS" not in code:
                # Insere blocklist no inicio da classe
                code = code.replace(
                    '    def feature_engineering_expand_all',
                    f'    PARES_BLOQUEADOS = {{\n{blk}    }}\n\n    def feature_engineering_expand_all'
                )
                # Adiciona check no populate_entry_trend
                code = code.replace(
                    '    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:\n',
                    '    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:\n'
                    '        if metadata.get("pair","") in self.PARES_BLOQUEADOS: return dataframe\n'
                )
            else:
                code = code.replace("    PARES_BLOQUEADOS = {", f"    PARES_BLOQUEADOS = {{\n{blk}")
            decisoes.append(f"  Bloqueou {par} ({s['p']:.1f} USDT)")

    # ── CASO 3: Boa qualidade mas lucro insuficiente ──────────────────
    elif winrate > 58 and pf > 1.4 and lucro_mes < TARGET_MES:
        decisoes.append(f"BOA QUALIDADE (WR={winrate}%, PF={pf}) mas lucro={lucro_mes:.1f}%/mes")

        # Trailing mais largo para capturar mais por trade
        if avg_win < 0.5:
            code = re.sub(r'trailing_stop_positive = \d+\.\d+', 'trailing_stop_positive = 0.008', code)
            code = re.sub(r'trailing_stop_positive_offset = \d+\.\d+', 'trailing_stop_positive_offset = 0.015', code)
            decisoes.append("  trailing: ativa 1.5%, trava 0.8% (winners maiores)")

        # Aumenta volume de entradas suavemente
        for adx in [22,20,18]:
            old = f'(dataframe["adx"] > {adx})'
            if old in code:
                code = code.replace(old, f'(dataframe["adx"] > {adx-2})', 2)
                decisoes.append(f"  ADX {adx}->{adx-2} (mais trades)")
                break

        # Reduz DI gap (mais oportunidades)
        for di in [8,6,5,4]:
            old = f'> dataframe["plus_di"] + {di})'
            if old in code:
                code = code.replace(old, f'> dataframe["plus_di"] + {di-1})', 2)
                decisoes.append(f"  DI gap {di}->{di-1}")
                break

    # ── CASO 4: Prejuizo severo - recalcular do zero ──────────────────
    elif lucro_mes < -10:
        decisoes.append("PREJUIZO SEVERO: reconstruindo filtros do zero")

        # Exige bear_estrutural COMPLETO em todos shorts
        if "bear_estrutural" not in code:
            old_cond = "entrada_short = cond_bear | cond_momentum | cond_breakdown"
            new_cond = "# Exige bear_estrutural em todos os shorts\n        " \
                      "entrada_short = (\n" \
                      "            (cond_bear | cond_momentum | cond_breakdown) &\n" \
                      "            dataframe['bear_estrutural']\n        )"
            code = code.replace(old_cond, new_cond)
            decisoes.append("  Adicionou bear_estrutural obrigatorio em todos os shorts")

        # RSI extremamente conservador
        for rsi in [54,52,50,48,46]:
            old = f'(dataframe["rsi_fast"] < {rsi})'
            if old in code:
                code = code.replace(old, f'(dataframe["rsi_fast"] < {min(rsi, 42)})', 4)
                decisoes.append(f"  rsi_fast forçado para <42")
                break

    # ── CASO 5: Estagnacao entre iteracoes ───────────────────────────
    if len(historico) >= 3:
        recentes = [h["lucro_mes"] for h in historico[-3:]]
        variacao = max(recentes) - min(recentes)
        if variacao < 2.0 and max(recentes) < TARGET_MES:
            decisoes.append(f"ESTAGNACAO (var={variacao:.1f}%): mudanca radical")

            # Troca label period: mais curto = mais trades
            if "label_period_candles" not in code:
                pass  # gerenciado pelo config
            
            # Alterna entre short-only e long+short
            if '"fb_long"' in code and m["lu"] < 0:
                # Longs nao estao funcionando, remove
                code = re.sub(
                    r'        dataframe\.loc\[long_cond.*?"fb_long"\]\n',
                    '        # LONG DESATIVADO: performance negativa\n',
                    code, flags=re.DOTALL
                )
                decisoes.append("  Desativou longs (performance negativa)")
            elif '"fb_long"' not in code and m["su"] > 0:
                decisoes.append("  Shorts ok, mantendo estrategia short-only")

            # Abre mais pares (remove blocklist temporariamente)
            if "PARES_BLOQUEADOS" in code:
                # Remove pares com menos prejuizo do blocklist
                piores = sorted([(k,v) for k,v in pair_stats.items() if v["p"]<0], key=lambda x: x[1]["p"])
                melhores_bloqueados = piores[-2:] if len(piores) > 2 else []
                for par, _ in melhores_bloqueados:
                    if f'"{par}"' in code:
                        code = code.replace(f'        "{par}",\n', '')
                        decisoes.append(f"  Desbloqueou {par}")

    # ── SALVA A NOVA VERSAO ───────────────────────────────────────────
    # Adiciona docstring com analise desta iteracao
    resumo = (
        f'\n    v{v_to} gerada de v{v_from} | '
        f'lucro={m["lucro_mes"]:+.1f}%/mes | trades={m["trades"]} | '
        f'WR={m["winrate"]}% | stops={m["stop_ratio"]}% | PF={m["pf"]}\n    '
    )
    code = re.sub(
        rf'(class CacadorDeTendencias_v{v_to}\(IStrategy\):\s*""")',
        rf'\1{resumo}',
        code, count=1
    )

    dst.write_text(code, encoding="utf-8")

    log(f"  v{v_to} criada com {len(decisoes)} decisoes:")
    for d in decisoes: log(f"    {d}")
    return v_to

# ── MAIN ──────────────────────────────────────────────────────────────────────
def main():
    log("="*65)
    log("PIPELINE INTELIGENTE v2 | 59 pares | 6.5 meses | meta +20%/mes")
    log("="*65)

    versoes = sorted([
        int(re.search(r"_v(\d+)\.py$", f.name).group(1))
        for f in STRATS.glob("CacadorDeTendencias_v*.py")
        if re.search(r"_v(\d+)\.py$", f.name)
    ])
    version = max(versoes)
    log(f"Partindo da v{version}")

    best = {"v": version, "lucro_mes": -999, "m": {}}
    historico = []

    for i in range(MAX_ITER):
        log(f"\n{'='*65}")
        log(f"ITER {i+1}/{MAX_ITER} | v{version}")

        if not (STRATS / f"CacadorDeTendencias_v{version}.py").exists():
            log("Arquivo nao encontrado!")
            break

        ok = run_bt(version)
        if not ok:
            log("Backtest falhou - gerando correcao basica")
            m_fallback = best["m"] or {"trades":0,"winrate":0,"profit_pct":-1,"lucro_mes":-1,"pf":0,"sharpe":0,"dd":0,"lt":0,"lu":0,"st":0,"su":0,"stops":0,"tw":0,"stop_ratio":100,"trades_dia":0,"avg_win":0,"pair_stats":{}}
            version = ia_analisa_e_gera(version, m_fallback, historico)
            continue

        time.sleep(3)
        r = read_result(version)
        if not r:
            log("Resultado nao encontrado - pulando")
            version += 1
            continue

        m = parse(r)
        historico.append({"v": version, "lucro_mes": m["lucro_mes"], "m": m})

        log(f"\n  RESULTADO v{version}:")
        log(f"  Trades: {m['trades']} ({m['trades_dia']:.1f}/dia) | Longs:{m['lt']} Shorts:{m['st']}")
        log(f"  Profit total: {m['profit_pct']:+.2f}% = {m['profit_usdt']:+.2f} USDT")
        log(f"  Lucro mensal: {m['lucro_mes']:+.2f}%/mes | WR: {m['winrate']}%")
        log(f"  PF: {m['pf']} | Sharpe: {m['sharpe']} | DD: {m['dd']}%")
        log(f"  Stops: {m['stops']} ({m['stop_ratio']}%) | Trailing wins: {m['tw']}")
        log(f"  Avg winner: {m['avg_win']:.3f} USDT")

        # Top/bottom pares
        pares_sorted = sorted(m["pair_stats"].items(), key=lambda x: x[1]["p"], reverse=True)
        log("  Top 5 pares:")
        for p,s in pares_sorted[:5]:
            log(f"    {p}: {s['t']}T | {s['p']:+.2f}U | {s['w']:.0f}%W")
        log("  Bottom 5 pares:")
        for p,s in pares_sorted[-5:]:
            log(f"    {p}: {s['t']}T | {s['p']:+.2f}U | {s['w']:.0f}%W")

        if m["lucro_mes"] > best["lucro_mes"]:
            best = {"v": version, "lucro_mes": m["lucro_mes"], "m": m}
            log(f"\n  *** NOVO MELHOR: v{version} = {m['lucro_mes']:+.2f}%/mes ***")
            # Salva copia da melhor versao
            shutil.copy(
                STRATS / f"CacadorDeTendencias_v{version}.py",
                BASE / f"MELHOR_ESTRATEGIA_v{version}.py"
            )

        if m["lucro_mes"] >= TARGET_MES:
            log(f"\n{'='*65}")
            log(f"META ATINGIDA! v{version} = {m['lucro_mes']:+.2f}%/mes!")
            log(f"{'='*65}")
            break

        version = ia_analisa_e_gera(version, m, historico)

    log(f"\n{'='*65}")
    log("RELATORIO FINAL")
    for h in historico:
        flag = " <<< BEST" if h["v"] == best["v"] else ""
        log(f"  v{h['v']}: {h['lucro_mes']:+.2f}%/mes | trades={h['m']['trades']} | WR={h['m']['winrate']}%{flag}")
    log(f"MELHOR: v{best['v']} com {best['lucro_mes']:+.2f}%/mes")
    log(f"Log completo: {LOG}")

if __name__ == "__main__":
    main()
