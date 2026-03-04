"""
Main Orchestrator - Coordinates 3 sub-agents testing strategies in parallel.
Manages the optimization loop until we hit 10%+ monthly profit target.

Workflow per round:
1. Generate 30 strategies (10 per agent)
2. Delegate to 3 agents via delegation.json
3. Run backtests in parallel (3 processes)
4. Collect results
5. Analyze: did we hit 10% monthly? If not, generate next round.
"""
import json
import os
import sys
import subprocess
import time
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, as_completed

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
DELEGATION_FILE = os.path.join(TESTS_DIR, "delegation.json")
RESULTS_DIR = os.path.join(TESTS_DIR, "results")
RESULTS_FILE = os.path.join(RESULTS_DIR, "test_results.md")
SUMMARY_FILE = os.path.join(RESULTS_DIR, "optimization_summary.md")

VENV_PYTHON = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")
FREQTRADE = os.path.join(BASE_DIR, ".venv", "Scripts", "freqtrade.exe")

# Config
CONFIG_PATH = os.path.join(BASE_DIR, "config_hft_fast.json")
TIMERANGE = "20251001-20260201"  # 4 months for faster iteration
STRATEGIES_PER_AGENT = 10
NUM_AGENTS = 3
TARGET_MONTHLY_PROFIT = 10.0  # 10% monthly target
MAX_ROUNDS = 20

sys.path.insert(0, TESTS_DIR)
from generator import generate_batch, create_delegation, sample_params


def run_agent_backtest(agent_id: int, strategies: list, config_path: str, timerange: str):
    """Run backtest for one agent's batch of strategies."""
    strategy_names = [s["name"] for s in strategies]

    cmd = [
        FREQTRADE, "backtesting",
        "--config", config_path,
        "--strategy-list", *strategy_names,
        "--timerange", timerange,
        "--timeframe", "5m",
        "--freqaimodel", "LightGBMRegressor",
    ]

    print(f"  [Agent {agent_id}] Starting backtest of {len(strategy_names)} strategies...")

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=7200,
            cwd=BASE_DIR
        )
        if result.returncode != 0:
            print(f"  [Agent {agent_id}] Error: {result.stderr[:300]}")
            return agent_id, {"error": result.stderr[:500]}

        # Parse results
        results = parse_backtest_output(result.stdout, strategy_names)
        print(f"  [Agent {agent_id}] Completed. Found results for {len(results)} strategies.")
        return agent_id, results

    except subprocess.TimeoutExpired:
        print(f"  [Agent {agent_id}] Timeout")
        return agent_id, {"error": "timeout"}
    except Exception as e:
        print(f"  [Agent {agent_id}] Exception: {e}")
        return agent_id, {"error": str(e)}


def parse_backtest_output(stdout: str, strategy_names: list) -> dict:
    """Parse backtest stdout for results."""
    results = {}

    for line in stdout.split("\n"):
        line = line.strip()
        for sname in strategy_names:
            if sname in line and "|" in line:
                parts = [p.strip() for p in line.split("|")]
                try:
                    # Typical format: | Strategy | Trades | Avg Profit | Tot Profit | ...
                    trades_str = parts[2] if len(parts) > 2 else "0"
                    trades = int("".join(c for c in trades_str if c.isdigit() or c == "-")) if trades_str else 0

                    profit_str = parts[4] if len(parts) > 4 else "0"
                    profit_pct = float("".join(c for c in profit_str if c.isdigit() or c in ".-")) if profit_str else 0

                    wr_str = parts[5] if len(parts) > 5 else "0"
                    wr = float("".join(c for c in wr_str if c.isdigit() or c in ".-")) if wr_str else 0

                    results[sname] = {
                        "trades": trades,
                        "profit_pct": profit_pct,
                        "win_rate": wr,
                        "raw_line": line,
                    }
                except (ValueError, IndexError):
                    results[sname] = {"raw_line": line, "trades": 0, "profit_pct": 0}

    # Also try JSON results
    import zipfile
    results_dir = os.path.join(BASE_DIR, "user_data", "backtest_results")
    if os.path.exists(results_dir):
        result_files = sorted(
            [f for f in os.listdir(results_dir)
             if (f.endswith(".json") or f.endswith(".zip")) and "meta" not in f],
            key=lambda x: os.path.getmtime(os.path.join(results_dir, x)),
            reverse=True
        )
        if result_files:
            latest = os.path.join(results_dir, result_files[0])
            try:
                if latest.endswith(".zip"):
                    with zipfile.ZipFile(latest, "r") as zf:
                        json_files = [n for n in zf.namelist() if n.endswith(".json")]
                        if json_files:
                            with zf.open(json_files[0]) as jf:
                                data = json.load(jf)
                else:
                    with open(latest, "r") as f:
                        data = json.load(f)

                sd = data.get("strategy", {})
                for sname in strategy_names:
                    if sname in sd:
                        s = sd[sname]
                        trades = s.get("total_trades", 0)
                        profit = s.get("profit_total", 0)
                        profit_pct = profit * 100 if abs(profit) < 10 else profit
                        winning = s.get("winning_trades", 0)
                        wr = winning / max(trades, 1) * 100
                        pf = s.get("profit_factor", 0)
                        dd = s.get("max_drawdown", 0)

                        results[sname] = {
                            "trades": trades,
                            "profit_pct": round(profit_pct, 2),
                            "win_rate": round(wr, 1),
                            "profit_factor": round(pf, 2) if pf else 0,
                            "max_drawdown": round(dd * 100 if abs(dd) < 1 else dd, 2),
                        }
            except Exception as e:
                print(f"  [Parser] JSON parse error: {e}")

    return results


def write_round_results(round_num: int, all_results: dict, all_params: dict):
    """Write results to test_results.md."""
    os.makedirs(RESULTS_DIR, exist_ok=True)

    with open(RESULTS_FILE, "a") as f:
        f.write(f"\n{'='*60}\n")
        f.write(f"ROUND {round_num} - {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"{'='*60}\n")

        sorted_results = sorted(
            all_results.items(),
            key=lambda x: x[1].get("profit_pct", -999) if isinstance(x[1], dict) else -999,
            reverse=True
        )

        for sname, data in sorted_results:
            if isinstance(data, dict) and "error" not in data:
                p = data.get("profit_pct", 0)
                t = data.get("trades", 0)
                wr = data.get("win_rate", 0)
                pf = data.get("profit_factor", 0)
                dd = data.get("max_drawdown", 0)
                sign = "+" if p > 0 else ""
                f.write(
                    f"{sname} = {sign}{p:.2f}% profit | "
                    f"{t} trades | WR: {wr:.1f}% | PF: {pf:.2f} | DD: {dd:.2f}%\n"
                )
            elif isinstance(data, dict):
                f.write(f"{sname} = ERROR: {data.get('error', 'unknown')[:100]}\n")

        f.write(f"\n")


def write_summary(round_num: int, best: dict, all_history: list):
    """Write optimization summary."""
    with open(SUMMARY_FILE, "w") as f:
        f.write(f"# Optimization Summary\n")
        f.write(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
        f.write(f"Total rounds: {round_num}\n")
        f.write(f"Total strategies tested: {len(all_history)}\n\n")

        if best:
            f.write(f"## Best Strategy So Far\n")
            f.write(f"- Name: {best['name']}\n")
            f.write(f"- Profit: {best['profit_pct']:.2f}%\n")
            f.write(f"- Trades: {best['trades']}\n")
            f.write(f"- Win Rate: {best.get('win_rate', 0):.1f}%\n")
            f.write(f"- Profit Factor: {best.get('profit_factor', 0):.2f}\n")
            f.write(f"- Max Drawdown: {best.get('max_drawdown', 0):.2f}%\n")

        f.write(f"\n## Target: 10%+ monthly profit\n")
        f.write(f"Status: {'ACHIEVED' if best and best.get('profit_pct', 0) >= TARGET_MONTHLY_PROFIT else 'IN PROGRESS'}\n")


def check_target_met(all_results: dict) -> tuple:
    """Check if any strategy meets our 10% monthly target."""
    best = None
    best_profit = -999

    for sname, data in all_results.items():
        if isinstance(data, dict) and "profit_pct" in data:
            p = data["profit_pct"]
            # Normalize to monthly (backtest is ~8 months, profit is total)
            monthly_est = p / 8.0  # rough monthly estimate
            if monthly_est > best_profit:
                best_profit = monthly_est
                best = {
                    "name": sname,
                    "profit_pct": p,
                    "monthly_est": monthly_est,
                    **data
                }

    target_met = best_profit >= TARGET_MONTHLY_PROFIT if best else False
    return target_met, best


def run_round(round_num: int, start_version: int) -> tuple:
    """Execute one round of testing with 3 parallel agents."""
    print(f"\n{'='*60}")
    print(f"ROUND {round_num} - Generating {NUM_AGENTS * STRATEGIES_PER_AGENT} strategies")
    print(f"{'='*60}")

    # Generate strategies for each agent
    all_strategies = {}
    all_params = {}
    for agent_id in range(1, NUM_AGENTS + 1):
        offset = (agent_id - 1) * STRATEGIES_PER_AGENT
        batch = generate_batch(start_version + offset, STRATEGIES_PER_AGENT)
        all_strategies[agent_id] = batch
        for s in batch:
            all_params[s["name"]] = s["params"]
        print(f"  Agent {agent_id}: {[s['name'] for s in batch]}")

    # Update delegation file
    delegation = {"round": round_num, "agents": {}}
    for agent_id, strategies in all_strategies.items():
        delegation["agents"][str(agent_id)] = {
            "status": "pending",
            "strategies": [s["name"] for s in strategies],
            "params": {s["name"]: s["params"] for s in strategies},
        }
    with open(DELEGATION_FILE, "w") as f:
        json.dump(delegation, f, indent=2)

    # Run backtests in parallel
    print(f"\nRunning backtests with {NUM_AGENTS} parallel agents...")
    all_results = {}

    with ProcessPoolExecutor(max_workers=NUM_AGENTS) as executor:
        futures = {}
        for agent_id, strategies in all_strategies.items():
            future = executor.submit(
                run_agent_backtest, agent_id, strategies, CONFIG_PATH, TIMERANGE
            )
            futures[future] = agent_id

        for future in as_completed(futures):
            agent_id = futures[future]
            try:
                aid, results = future.result()
                all_results.update(results)
                print(f"  Agent {agent_id} returned {len(results)} results")
            except Exception as e:
                print(f"  Agent {agent_id} failed: {e}")

    # Write results
    write_round_results(round_num, all_results, all_params)

    # Update delegation with results
    with open(DELEGATION_FILE, "r") as f:
        delegation = json.load(f)
    for agent_id_str, agent_data in delegation["agents"].items():
        agent_data["status"] = "completed"
        agent_results = {k: v for k, v in all_results.items() if k in agent_data["strategies"]}
        agent_data["results"] = agent_results
    with open(DELEGATION_FILE, "w") as f:
        json.dump(delegation, f, indent=2)

    return all_results, all_params


def main():
    os.makedirs(RESULTS_DIR, exist_ok=True)

    # Initialize results file
    if not os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE, "w") as f:
            f.write("# HFTBrain Strategy Optimization Results\n")
            f.write(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n")
            f.write(f"Target: {TARGET_MONTHLY_PROFIT}% monthly profit\n")
            f.write(f"Config: {CONFIG_PATH}\n\n")

    all_history = {}
    best_overall = None
    start_version = 1

    for round_num in range(1, MAX_ROUNDS + 1):
        results, params = run_round(round_num, start_version)
        all_history.update(results)

        # Check if target met
        target_met, best = check_target_met(all_history)
        if best and (not best_overall or best.get("profit_pct", 0) > best_overall.get("profit_pct", 0)):
            best_overall = best

        write_summary(round_num, best_overall, all_history)

        print(f"\n--- Round {round_num} Summary ---")
        if best_overall:
            print(f"Best so far: {best_overall['name']} = {best_overall['profit_pct']:.2f}% total ({best_overall.get('monthly_est', 0):.2f}%/month)")

        if target_met:
            print(f"\n*** TARGET MET! {best['name']} achieves {best['monthly_est']:.2f}%/month ***")
            break

        start_version += NUM_AGENTS * STRATEGIES_PER_AGENT
        print(f"Target not met. Starting round {round_num + 1}...")

    print(f"\n{'='*60}")
    print(f"Optimization complete after {round_num} rounds.")
    print(f"Results: {RESULTS_FILE}")
    print(f"Summary: {SUMMARY_FILE}")


if __name__ == "__main__":
    main()
