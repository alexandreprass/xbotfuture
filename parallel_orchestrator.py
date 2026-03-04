"""
parallel_orchestrator.py  —  v2
Testa N estrategias em paralelo usando --strategy-list do freqtrade.

ARQUITETURA:
  - Agrupa as estrategias em lotes de STRATS_PER_BATCH (default 10)
  - Roda WORKERS lotes simultaneamente (3 processos em paralelo)
  - Cada processo freqtrade testa 10 estrategias de uma vez, compartilhando
    dados e cache FreqAI (muito mais eficiente que 1 estrategia por processo)
  - Resultado: 30 estrategias por rodada vs 3 antes (10x mais rapido)

USO:
  python parallel_orchestrator.py                  # 3 workers, 10 por batch
  python parallel_orchestrator.py --workers 2      # 2 workers (mais conservador)
  python parallel_orchestrator.py --batch 50       # 50 estrategias por lote de geracao
  python parallel_orchestrator.py --strats 8       # 8 estrategias por batch freqtrade
"""

import subprocess
import json
import os
import re
import sys
import argparse
import glob as glob_mod
import zipfile
import threading
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

# ─── CONFIGURACOES ────────────────────────────────────────────────────────────
BASE_DIR          = r"C:\freqtrade-bot"
AGENTS_DIR        = os.path.join(BASE_DIR, "agentes")
TASKS_FILE        = os.path.join(AGENTS_DIR, "tasks.json")
RESULTS_FILE      = os.path.join(AGENTS_DIR, "results.json")
LOGS_DIR          = os.path.join(AGENTS_DIR, "logs")
VENV_FT           = os.path.join(BASE_DIR, ".venv", "Scripts", "freqtrade.exe")
VENV_PY           = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")
GENERATOR         = os.path.join(BASE_DIR, "adaptive_generator.py")
TIMERANGE         = "20250825-20260225"   # 6 meses
GOAL_PROFIT       = 20.0                  # % ao mes
GOAL_TRADES_PER_DAY = 24
BACKTEST_TIMEOUT  = 21600                 # 6 horas por batch (25 pares × 52 janelas = ~3.7h)

_file_lock = threading.Lock()
_log_lock  = threading.Lock()


def log(msg):
    with _log_lock:
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"[{ts}] {msg}", flush=True)


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ─── PARSEIA RESULTADO DO BACKTEST (suporta multiplas estrategias por ZIP) ────
def parse_strategy_from_zip(strategy: str, zpath: str) -> dict:
    """Extrai metricas de uma estrategia especifica dentro de um ZIP."""
    result = {
        "strategy":         strategy,
        "profit_pct":       None,
        "trades":           None,
        "win_rate":         None,
        "wins":             None,
        "losses":           None,
        "profit_factor":    None,
        "max_drawdown_pct": None,
        "trades_per_day":   None,
        "backtest_days":    None,
    }
    try:
        with zipfile.ZipFile(zpath, "r") as zf:
            json_names = [n for n in zf.namelist()
                          if n.endswith(".json") and "_config" not in n]
            if not json_names:
                return result
            data = json.loads(zf.read(json_names[0]))
            sd = data.get("strategy", {}).get(strategy)
            if not sd:
                return result
            result["trades"]           = sd.get("total_trades")
            result["wins"]             = sd.get("wins")
            result["losses"]           = sd.get("losses")
            result["win_rate"]         = sd.get("winrate")
            result["profit_factor"]    = sd.get("profit_factor")
            result["max_drawdown_pct"] = sd.get("max_drawdown_account")
            result["trades_per_day"]   = sd.get("trades_per_day")
            result["backtest_days"]    = sd.get("backtest_days")
            pct = sd.get("profit_total_pct")
            if pct is None:
                raw = sd.get("profit_total")
                if raw is not None:
                    pct = raw * 100.0
            result["profit_pct"] = pct
    except Exception:
        pass

    if result["win_rate"] is not None and result["win_rate"] <= 1.0:
        result["win_rate"] = result["win_rate"] * 100.0

    if result["profit_pct"] is not None:
        days = result.get("backtest_days") or 365
        result["profit_pct_monthly"] = result["profit_pct"] / (days / 30.0)
    else:
        result["profit_pct_monthly"] = None

    return result


def find_batch_zip(strategies: list, after_ts: float) -> str:
    """Encontra o ZIP criado apos after_ts que contem resultados do batch."""
    # Aguarda ate o ZIP aparecer (freqtrade 2026.2 grava no final)
    for _ in range(30):
        zips = sorted(
            glob_mod.glob(os.path.join(BASE_DIR, "user_data", "backtest_results", "*.zip")),
            key=os.path.getmtime, reverse=True
        )
        for zpath in zips:
            if os.path.getmtime(zpath) < after_ts:
                break  # ZIPs mais antigos, para
            try:
                with zipfile.ZipFile(zpath, "r") as zf:
                    json_names = [n for n in zf.namelist()
                                  if n.endswith(".json") and "_config" not in n]
                    if not json_names:
                        continue
                    data = json.loads(zf.read(json_names[0]))
                    strat_data = data.get("strategy", {})
                    # Verifica se este ZIP contem alguma estrategia do batch
                    if any(s in strat_data for s in strategies):
                        return zpath
            except Exception:
                continue
        time.sleep(2)
    return ""


# ─── RODA BATCH DE ESTRATEGIAS (--strategy-list) ──────────────────────────────
def run_batch(strategies: list, batch_id: int) -> list:
    """
    Roda um batch de estrategias com --strategy-list em um unico processo.
    Retorna lista de resultados para cada estrategia.
    """
    log(f"[batch{batch_id}] Iniciando {len(strategies)} estrategias: "
        f"{strategies[0]} ... {strategies[-1]}")
    log_file = os.path.join(LOGS_DIR, f"batch{batch_id}.log")

    cmd = [VENV_FT, "backtesting",
           "--strategy-list"] + strategies + [
           "--freqaimodel", "LightGBMClassifier",
           "--config", "config_adaptive.json",
           "--timerange", TIMERANGE,
           "--timeframe", "5m",
           "--export", "trades",
    ]

    ts_before = time.time()
    try:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run(
            cmd, cwd=BASE_DIR,
            capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            timeout=BACKTEST_TIMEOUT, env=env,
        )
        stdout = proc.stdout + "\n" + proc.stderr
        with open(log_file, "w", encoding="utf-8", errors="replace") as f:
            f.write(stdout)
    except subprocess.TimeoutExpired:
        log(f"[batch{batch_id}] TIMEOUT apos {BACKTEST_TIMEOUT//60} min")
        return [{"strategy": s, "batch_id": batch_id, "error": "timeout",
                 "profit_pct_monthly": None} for s in strategies]
    except Exception as e:
        log(f"[batch{batch_id}] ERRO: {e}")
        return [{"strategy": s, "batch_id": batch_id, "error": str(e),
                 "profit_pct_monthly": None} for s in strategies]

    # Encontrar o ZIP gerado por este batch
    zip_path = find_batch_zip(strategies, ts_before)
    if not zip_path:
        log(f"[batch{batch_id}] ZIP nao encontrado. Ver: {log_file}")
        return [{"strategy": s, "batch_id": batch_id, "error": "no_zip",
                 "profit_pct_monthly": None} for s in strategies]

    # Parsear cada estrategia do ZIP
    results = []
    for s in strategies:
        r = parse_strategy_from_zip(s, zip_path)
        r["batch_id"]  = batch_id
        r["timestamp"] = datetime.now().isoformat()
        p   = r.get("profit_pct_monthly")
        tpd = r.get("trades_per_day")
        wr  = r.get("win_rate")
        if p is not None:
            log(f"[batch{batch_id}] {s}: profit/mes={p:.1f}% | "
                f"t/dia={tpd:.1f} | wr={wr:.1f}%")
        else:
            log(f"[batch{batch_id}] {s}: sem resultado")
        results.append(r)

    return results


# ─── REGISTRA RESULTADOS ───────────────────────────────────────────────────────
def record_results(results: list) -> bool:
    with _file_lock:
        data = load_json(RESULTS_FILE)
        data["results"].extend(results)

        valid = [r for r in data["results"] if r.get("profit_pct_monthly") is not None]
        if valid:
            best = max(valid, key=lambda r: r["profit_pct_monthly"])
            data["meta"]["best_profit"]  = best["profit_pct_monthly"]
            data["meta"]["goal_achieved"] = (
                best["profit_pct_monthly"] >= GOAL_PROFIT and
                (best.get("trades_per_day") or 0) >= GOAL_TRADES_PER_DAY
            )
        save_json(RESULTS_FILE, data)
        return data["meta"].get("goal_achieved", False)


def mark_tasks_done(results: list):
    with _file_lock:
        tasks = load_json(TASKS_FILE)
        versoes_done = {r.get("strategy") for r in results}
        done, remaining = [], []
        for t in tasks["tasks"]:
            if t["strategy"] in versoes_done:
                t["status"] = "completed"
                t["result_summary"] = next(
                    ({"profit_monthly": r.get("profit_pct_monthly"),
                      "trades_per_day": r.get("trades_per_day"),
                      "win_rate": r.get("win_rate")}
                     for r in results if r.get("strategy") == t["strategy"]), {})
                done.append(t)
            else:
                remaining.append(t)
        tasks["tasks"] = remaining
        tasks["completed"].extend(done)
        save_json(TASKS_FILE, tasks)


# ─── GERA PROXIMO LOTE ────────────────────────────────────────────────────────
def generate_next_batch(count: int):
    log(f"Gerando {count} novas estrategias...")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    subprocess.run([VENV_PY, GENERATOR, "--count", str(count)],
                   cwd=BASE_DIR, env=env)
    log("Novas estrategias criadas.")


# ─── IMPRIME RANKING ──────────────────────────────────────────────────────────
def print_ranking():
    data = load_json(RESULTS_FILE)
    valid = [r for r in data["results"] if r.get("profit_pct_monthly") is not None]
    if not valid:
        log("Nenhum resultado ainda.")
        return
    valid.sort(key=lambda r: r["profit_pct_monthly"], reverse=True)
    log("=" * 70)
    log("RANKING (12 meses):")
    log(f"  {'Estrategia':<30} {'Profit/Mes':>12} {'T/dia':>7} {'WinRate':>9} {'PF':>6}")
    log("-" * 70)
    for r in valid[:15]:
        s   = r.get("strategy", "?")[-30:]
        p   = r.get("profit_pct_monthly", 0) or 0
        tpd = r.get("trades_per_day", 0) or 0
        wr  = r.get("win_rate", 0) or 0
        pf  = r.get("profit_factor", 0) or 0
        mk  = " *** META! ***" if p >= GOAL_PROFIT and tpd >= GOAL_TRADES_PER_DAY else ""
        log(f"  {s:<30} {p:>11.2f}% {tpd:>7.1f} {wr:>8.1f}% {pf:>6.2f}{mk}")
    log("=" * 70)
    best = valid[0]
    log(f"Melhor: {best['strategy']} -> {best.get('profit_pct_monthly',0):.2f}%/mes "
        f"| {best.get('trades_per_day',0):.1f} t/dia")


# ─── LOOP PRINCIPAL PARALELO ──────────────────────────────────────────────────
def main(gen_batch_size: int = 50, max_iterations: int = 999,
         workers: int = 3, strats_per_batch: int = 10):

    log("=" * 70)
    log("PARALLEL ORCHESTRATOR v2  —  strategy-list mode")
    log(f"Timerange: {TIMERANGE} (12 meses)")
    log(f"Meta: {GOAL_PROFIT}%/mes | {GOAL_TRADES_PER_DAY} trades/dia")
    log(f"Workers: {workers} | Estrategias/batch: {strats_per_batch} | "
        f"Total/rodada: {workers * strats_per_batch}")
    log("=" * 70)

    iteration = 0
    batch_counter = 0

    while iteration < max_iterations:
        with _file_lock:
            tasks = load_json(TASKS_FILE)
            pending = [t for t in tasks["tasks"] if t["status"] == "pending"]

        if not pending:
            log(f"Sem tasks pendentes. Gerando {gen_batch_size} estrategias...")
            generate_next_batch(gen_batch_size)
            with _file_lock:
                tasks = load_json(TASKS_FILE)
                pending = [t for t in tasks["tasks"] if t["status"] == "pending"]
            if not pending:
                log("ERRO: generator nao criou tasks. Abortando.")
                break

        # Dividir pendentes em batches de strats_per_batch
        strategy_batches = []
        for i in range(0, len(pending), strats_per_batch):
            chunk = [t["strategy"] for t in pending[i:i + strats_per_batch]]
            strategy_batches.append(chunk)

        log(f"\n── ITERACAO {iteration + 1} | {len(pending)} estrategias | "
            f"{len(strategy_batches)} batches | {workers} em paralelo ──")
        log(f"   -> Cada batch testa {strats_per_batch} estrategias de uma vez!")

        goal_achieved = False
        best_strategy = None

        # Roda batches em paralelo
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {}
            for batch_strats in strategy_batches:
                batch_counter += 1
                fut = executor.submit(run_batch, batch_strats, batch_counter)
                futures[fut] = batch_strats

            for future in as_completed(futures):
                batch_results = future.result()
                goal_achieved = record_results(batch_results)
                mark_tasks_done(batch_results)

                if goal_achieved:
                    best = max(
                        (r for r in batch_results if r.get("profit_pct_monthly")),
                        key=lambda r: r["profit_pct_monthly"],
                        default=None
                    )
                    if best:
                        best_strategy = best["strategy"]
                    for f in futures:
                        f.cancel()
                    break

        print_ranking()

        if goal_achieved:
            log(f"\n{'='*70}")
            log(f"  META ATINGIDA! -> {best_strategy}")
            log(f"{'='*70}")
            return best_strategy

        iteration += 1

    log(f"\nParalelo finalizado apos {iteration} iteracoes.")
    log("Meta NAO atingida. Ver agentes/results.json")
    print_ranking()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch",   type=int, default=50,
                        help="Estrategias geradas por lote (quando fila esgota)")
    parser.add_argument("--workers", type=int, default=3,
                        help="Processos freqtrade em paralelo")
    parser.add_argument("--strats",  type=int, default=10,
                        help="Estrategias por processo freqtrade (--strategy-list)")
    parser.add_argument("--max-iter",type=int, default=999,
                        help="Max iteracoes")
    args = parser.parse_args()

    main(gen_batch_size=args.batch, max_iterations=args.max_iter,
         workers=args.workers, strats_per_batch=args.strats)
