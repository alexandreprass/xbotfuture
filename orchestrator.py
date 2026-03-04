"""
orchestrator.py
Loop de otimização automático do CacadorDeTendencias.

FLUXO:
  1. Lê agentes/tasks.json para saber quais estratégias testar
  2. Roda backtests SEQUENCIALMENTE (1 de cada vez, não trava o PC)
  3. Parseia resultado e escreve em agentes/results.json
  4. Se nenhuma atingiu a meta → gera mais 10 variações e repete
  5. Para quando alguma atingir 20%/mês OU atingir max_iterations

USO:
  python orchestrator.py                     # começa com tasks.json atual
  python orchestrator.py --batch 10          # gera e testa 10 de cada vez
  python orchestrator.py --max-iter 5        # para após 5 rodadas sem meta
"""

import subprocess
import json
import os
import re
import sys
import argparse
import glob as glob_mod
import zipfile
from datetime import datetime

# ─── CONFIGURAÇÕES ────────────────────────────────────────────────────────────
BASE_DIR       = r"C:\freqtrade-bot"
AGENTS_DIR     = os.path.join(BASE_DIR, "agentes")
TASKS_FILE     = os.path.join(AGENTS_DIR, "tasks.json")
RESULTS_FILE   = os.path.join(AGENTS_DIR, "results.json")
LOGS_DIR       = os.path.join(AGENTS_DIR, "logs")
VENV_FT        = os.path.join(BASE_DIR, ".venv", "Scripts", "freqtrade.exe")
VENV_PY        = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")
GENERATOR      = os.path.join(BASE_DIR, "strategy_generator.py")
TIMERANGE      = "20250825-20260225"
GOAL_PROFIT    = 20.0   # % ao mês
GOAL_TRADES    = 720    # 24/dia × 30 dias
BACKTEST_TIMEOUT = 7200 # 2 horas por backtest


def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}")


def load_json(path):
    with open(path, "r") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


# ─── PARSEIA SAÍDA DO BACKTEST ─────────────────────────────────────────────────
def parse_backtest_output(stdout: str, strategy: str) -> dict:
    """Extrai métricas do freqtrade backtest (2026.2+: resultados em ZIP)."""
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
        "raw_output":       stdout[-3000:] if len(stdout) > 3000 else stdout,
    }

    # Regex para freqtrade 2026.2 (usa │ Unicode como separador de tabela)
    # e formatos do SUMMARY METRICS
    sep = r"[\s│|]+"
    patterns = {
        "trades":           r"Total/Daily Avg Trades" + sep + r"(\d+)\s*/",
        "trades_per_day":   r"Total/Daily Avg Trades" + sep + r"\d+\s*/\s*([\d\.]+)",
        "profit_pct":       r"Total profit\s*%" + sep + r"([\-\d\.]+)%",
        "win_rate":         r"Win\s*Rate" + sep + r"([\d\.]+)%",
        "profit_factor":    r"Profit factor" + sep + r"([\d\.]+)",
        "max_drawdown_pct": r"Max(?:imum)?\s+Drawdown\s+\(" + sep + r"([\d\.]+)%",
    }
    # Fallback wins/losses da linha de strategy summary
    # ex: │ CacadorDeTendencias_v45 │ 2456 │ -0.62 │ ... │ 1247  0  1209  50.8 │ ...
    strat_summary = re.search(
        re.escape(strategy) + r".*?(\d+)\s+\d+\s+(\d+)\s+([\d\.]+)",
        stdout, re.IGNORECASE
    )
    if strat_summary:
        try:
            result["wins"]     = float(strat_summary.group(1))
            result["losses"]   = float(strat_summary.group(2))
            result["win_rate"] = float(strat_summary.group(3))
        except ValueError:
            pass

    for key, pattern in patterns.items():
        m = re.search(pattern, stdout, re.IGNORECASE)
        if m:
            try:
                result[key] = float(m.group(1))
            except ValueError:
                pass

    # Lê do arquivo ZIP de resultado (freqtrade 2026.2+ salva em ZIP, não JSON)
    zip_files = sorted(
        glob_mod.glob(os.path.join(BASE_DIR, "user_data", "backtest_results", "*.zip")),
        key=os.path.getmtime, reverse=True
    )
    if zip_files:
        try:
            with zipfile.ZipFile(zip_files[0], "r") as zf:
                json_names = [n for n in zf.namelist()
                              if n.endswith(".json") and "_config" not in n]
                if json_names:
                    data = json.loads(zf.read(json_names[0]))
                    strat_data = data.get("strategy", {}).get(strategy, {})
                    if strat_data:
                        result["trades"]     = strat_data.get("total_trades",   result["trades"])
                        result["wins"]       = strat_data.get("wins",           result["wins"])
                        result["losses"]     = strat_data.get("losses",         result["losses"])
                        result["win_rate"]   = strat_data.get("winrate",        result["win_rate"])
                        result["profit_factor"]    = strat_data.get("profit_factor",         result["profit_factor"])
                        result["max_drawdown_pct"] = strat_data.get("max_drawdown_account",  result["max_drawdown_pct"])
                        result["trades_per_day"]   = strat_data.get("trades_per_day",        result["trades_per_day"])
                        result["backtest_days"]    = strat_data.get("backtest_days",         result["backtest_days"])
                        # profit_total_pct é None com stake_amount=unlimited; usa profit_total
                        pct = strat_data.get("profit_total_pct")
                        if pct is None:
                            raw = strat_data.get("profit_total")
                            if raw is not None:
                                pct = raw * 100.0
                        result["profit_pct"] = pct
        except Exception as e:
            pass

    # Calcula profit mensal com base nos dias reais do backtest
    if result["profit_pct"] is not None:
        days = result.get("backtest_days") or 184  # default: ~6 meses
        months = days / 30.0
        result["profit_pct_monthly"] = result["profit_pct"] / months
    else:
        result["profit_pct_monthly"] = None

    # win_rate: converte de fração para % se necessário
    if result["win_rate"] is not None and result["win_rate"] <= 1.0:
        result["win_rate"] = result["win_rate"] * 100.0

    return result


# ─── RODA UM BACKTEST ──────────────────────────────────────────────────────────
def run_backtest(strategy: str, version: int) -> dict:
    log(f"Iniciando backtest: {strategy}")
    log_file = os.path.join(LOGS_DIR, f"v{version}.log")

    cmd = [
        VENV_FT, "backtesting",
        "--strategy", strategy,
        "--freqaimodel", "LightGBMClassifier",
        "--config", "config_orq.json",
        "--timerange", TIMERANGE,
        "--export", "trades",
        f"--export-filename=user_data/backtest_results/v{version}_resultado.json",
    ]

    try:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.run(
            cmd,
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=BACKTEST_TIMEOUT,
            env=env,
        )
        stdout = proc.stdout + "\n" + proc.stderr
        # Salva log completo
        with open(log_file, "w", encoding="utf-8", errors="replace") as f:
            f.write(stdout)
    except subprocess.TimeoutExpired:
        log(f"  TIMEOUT em {strategy} após {BACKTEST_TIMEOUT//60} min")
        return {"strategy": strategy, "error": "timeout", "profit_pct_monthly": None}
    except Exception as e:
        log(f"  ERRO ao rodar {strategy}: {e}")
        return {"strategy": strategy, "error": str(e), "profit_pct_monthly": None}

    result = parse_backtest_output(stdout, strategy)
    result["version"]    = version
    result["timestamp"]  = datetime.now().isoformat()

    # Log resumo
    p = result.get("profit_pct_monthly")
    t = result.get("trades")
    w = result.get("win_rate")
    log(f"  → Resultado: profit/mês={p:.1f}% | trades={t} | winrate={w}%" if all(x is not None for x in [p, t, w])
        else f"  → Não foi possível parsear resultado. Ver: {log_file}")

    return result


# ─── ATUALIZA RESULTS.JSON ─────────────────────────────────────────────────────
def record_result(result: dict):
    data = load_json(RESULTS_FILE)
    data["results"].append(result)

    # Atualiza melhor resultado
    valid = [r for r in data["results"] if r.get("profit_pct_monthly") is not None]
    if valid:
        best = max(valid, key=lambda r: r["profit_pct_monthly"])
        data["meta"]["best_version"] = best["version"]
        data["meta"]["best_profit"]  = best["profit_pct_monthly"]
        data["meta"]["goal_achieved"] = (
            best["profit_pct_monthly"] >= GOAL_PROFIT and
            (best.get("trades_per_day") or 0) >= 24
        )

    save_json(RESULTS_FILE, data)
    return data["meta"]["goal_achieved"]


# ─── ATUALIZA STATUS DA TASK ───────────────────────────────────────────────────
def mark_task_done(version: int, result: dict):
    tasks = load_json(TASKS_FILE)
    for t in tasks["tasks"]:
        if t["version"] == version:
            t["status"]     = "completed"
            t["result_summary"] = {
                "profit_monthly": result.get("profit_pct_monthly"),
                "trades":         result.get("trades"),
                "win_rate":       result.get("win_rate"),
            }
            tasks["completed"].append(t)
    tasks["tasks"] = [t for t in tasks["tasks"] if t["version"] != version]
    save_tasks_file(tasks)


def save_tasks_file(data):
    save_json(TASKS_FILE, data)


# ─── GERA PRÓXIMO LOTE ────────────────────────────────────────────────────────
def generate_next_batch(count=10):
    log(f"Gerando {count} novas estratégias...")
    cmd = [VENV_PY, GENERATOR, "--count", str(count)]
    subprocess.run(cmd, cwd=BASE_DIR)
    log("Novas estratégias criadas.")


# ─── IMPRIME RANKING ──────────────────────────────────────────────────────────
def print_ranking():
    data = load_json(RESULTS_FILE)
    results = [r for r in data["results"] if r.get("profit_pct_monthly") is not None]
    if not results:
        log("Nenhum resultado ainda.")
        return
    results.sort(key=lambda r: r["profit_pct_monthly"], reverse=True)
    log("=" * 60)
    log("RANKING DAS ESTRATÉGIAS TESTADAS:")
    log(f"{'Versão':<12} {'Profit/Mês':>12} {'T/dia':>6} {'WinRate':>9}")
    log("-" * 60)
    for r in results[:20]:
        v   = r.get("version", "?")
        p   = r.get("profit_pct_monthly", 0) or 0
        tpd = r.get("trades_per_day", 0) or 0
        wr  = r.get("win_rate", 0) or 0
        goal_marker = " ★ META!" if p >= GOAL_PROFIT and tpd >= 24 else ""
        log(f"  v{str(v):<10} {p:>11.1f}% {tpd:>6.1f} {wr:>8.1f}%{goal_marker}")
    log("=" * 60)
    best = results[0]
    log(f"Melhor: v{best['version']} -> {best.get('profit_pct_monthly', 0):.1f}%/mes | {best.get('trades_per_day',0):.1f} trades/dia")


# ─── LOOP PRINCIPAL ───────────────────────────────────────────────────────────
def main(batch_size=10, max_iterations=999):
    log("=" * 60)
    log("ORCHESTRATOR - Loop de Otimização Automático")
    log(f"Meta: {GOAL_PROFIT}%/mes | 24 trades/dia")
    log("=" * 60)

    iteration = 0

    while iteration < max_iterations:
        tasks  = load_json(TASKS_FILE)
        pending = [t for t in tasks["tasks"] if t["status"] == "pending"]

        if not pending:
            log(f"Nenhuma task pendente. Gerando lote {iteration + 1}...")
            generate_next_batch(batch_size)
            tasks   = load_json(TASKS_FILE)
            pending = [t for t in tasks["tasks"] if t["status"] == "pending"]
            if not pending:
                log("Erro: generator não criou tasks. Abortando.")
                break

        log(f"\n── ITERAÇÃO {iteration + 1} | {len(pending)} estratégias para testar ──")
        goal_achieved = False

        for task in pending:
            version  = task["version"]
            strategy = task["strategy"]

            result = run_backtest(strategy, version)
            goal_achieved = record_result(result)
            mark_task_done(version, result)

            if goal_achieved:
                log(f"\n{'='*60}")
                log(f"  META ATINGIDA! → {strategy}")
                log(f"  Profit: {result.get('profit_pct_monthly', 0):.1f}%/mês")
                log(f"  Trades: {result.get('trades')}")
                log(f"  WinRate: {result.get('win_rate')}%")
                log(f"{'='*60}")
                print_ranking()
                return strategy

        print_ranking()
        iteration += 1

        if goal_achieved:
            break

    log(f"\nOrchestrator finalizado após {iteration} iterações.")
    log("Meta NÃO atingida. Revise os resultados em agentes/results.json")
    print_ranking()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch",    type=int, default=10,  help="Estratégias por lote")
    parser.add_argument("--max-iter", type=int, default=999, help="Máximo de iterações")
    args = parser.parse_args()

    main(batch_size=args.batch, max_iterations=args.max_iter)
