"""
Test Runner - Runs backtests for a batch of strategies assigned to an agent.
Reads delegation.json, runs assigned backtests, writes results back.
Used by sub-agents to execute their assigned work.
"""
import json
import os
import subprocess
import sys
import zipfile
import tempfile
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DELEGATION_FILE = os.path.join(os.path.dirname(__file__), "delegation.json")
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")
RESULTS_FILE = os.path.join(RESULTS_DIR, "test_results.md")

VENV_PYTHON = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")
FREQTRADE = os.path.join(BASE_DIR, ".venv", "Scripts", "freqtrade.exe")


def run_backtest(strategy_names: list, config_path: str, timerange: str) -> dict:
    """Run freqtrade backtest for a list of strategies using --strategy-list."""
    cmd = [
        FREQTRADE, "backtesting",
        "--config", config_path,
        "--strategy-list", *strategy_names,
        "--timerange", timerange,
        "--timeframe", "5m",
        "--enable-protections",
        "--freqaimodel", "LightGBMRegressor",
    ]

    print(f"[Runner] Executing: {' '.join(cmd[:6])}... ({len(strategy_names)} strategies)")

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=3600,
            cwd=BASE_DIR
        )
        stdout = result.stdout
        stderr = result.stderr

        if result.returncode != 0:
            print(f"[Runner] Error (rc={result.returncode}): {stderr[:500]}")
            return {"error": stderr[:500]}

        return parse_results(strategy_names)

    except subprocess.TimeoutExpired:
        print("[Runner] Timeout after 1 hour")
        return {"error": "timeout"}
    except Exception as e:
        print(f"[Runner] Exception: {e}")
        return {"error": str(e)}


def parse_results(strategy_names: list) -> dict:
    """Parse backtest results from the results directory."""
    results = {}
    results_dir = os.path.join(BASE_DIR, "user_data", "backtest_results")

    if not os.path.exists(results_dir):
        return {"error": "no results directory"}

    # Find the most recent result file
    result_files = sorted(
        [f for f in os.listdir(results_dir) if f.endswith(".json") or f.endswith(".zip")],
        key=lambda x: os.path.getmtime(os.path.join(results_dir, x)),
        reverse=True
    )

    if not result_files:
        return {"error": "no result files found"}

    latest = os.path.join(results_dir, result_files[0])

    try:
        if latest.endswith(".zip"):
            with zipfile.ZipFile(latest, "r") as zf:
                json_files = [n for n in zf.namelist() if n.endswith(".json")]
                if json_files:
                    with zf.open(json_files[0]) as jf:
                        data = json.load(jf)
                else:
                    return {"error": "no json in zip"}
        else:
            with open(latest, "r") as f:
                data = json.load(f)

        # Extract per-strategy results
        strategy_data = data.get("strategy", data.get("strategy_comparison", {}))
        if isinstance(strategy_data, dict):
            for sname in strategy_names:
                if sname in strategy_data:
                    sd = strategy_data[sname]
                    trades = sd.get("total_trades", sd.get("trades", 0))
                    profit = sd.get("profit_total", sd.get("profit_mean", 0))
                    profit_pct = profit * 100 if abs(profit) < 1 else profit
                    win_rate = sd.get("winning_trades", 0) / max(trades, 1) * 100
                    pf = sd.get("profit_factor", 0)
                    max_dd = sd.get("max_drawdown", sd.get("max_drawdown_abs", 0))
                    duration = sd.get("holding_avg", sd.get("trade_duration_avg", "N/A"))

                    results[sname] = {
                        "trades": trades,
                        "profit_pct": round(profit_pct, 2),
                        "win_rate": round(win_rate, 1),
                        "profit_factor": round(pf, 2) if pf else 0,
                        "max_drawdown": round(max_dd * 100 if abs(max_dd) < 1 else max_dd, 2),
                        "avg_duration": str(duration),
                    }
                else:
                    results[sname] = {"error": "not found in results"}

        # Also try flat structure
        if not results and "total_trades" in data:
            results[strategy_names[0]] = {
                "trades": data.get("total_trades", 0),
                "profit_pct": round(data.get("profit_total", 0) * 100, 2),
                "win_rate": round(data.get("winning_trades", 0) / max(data.get("total_trades", 1), 1) * 100, 1),
                "profit_factor": round(data.get("profit_factor", 0), 2),
                "max_drawdown": round(data.get("max_drawdown", 0) * 100, 2),
                "avg_duration": str(data.get("holding_avg", "N/A")),
            }

    except Exception as e:
        return {"error": f"parse error: {e}"}

    return results


def update_delegation(agent_id: int, results: dict):
    """Write results back to delegation file."""
    with open(DELEGATION_FILE, "r") as f:
        delegation = json.load(f)

    agent = delegation["agents"][str(agent_id)]
    agent["status"] = "completed"
    agent["results"] = results
    agent["completed_at"] = datetime.now().isoformat()

    with open(DELEGATION_FILE, "w") as f:
        json.dump(delegation, f, indent=2)


def append_results_md(results: dict, round_num: int):
    """Append results to test_results.md in real-time."""
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(RESULTS_FILE, "a") as f:
        for sname, data in results.items():
            if isinstance(data, dict) and "error" not in data:
                profit = data.get("profit_pct", 0)
                trades = data.get("trades", 0)
                wr = data.get("win_rate", 0)
                pf = data.get("profit_factor", 0)
                dd = data.get("max_drawdown", 0)
                emoji = "+" if profit > 0 else ""
                # Estimate monthly: backtest period / 30 days
                f.write(
                    f"{sname} = {emoji}{profit:.2f}% profit | "
                    f"{trades} trades | WR: {wr:.1f}% | PF: {pf:.2f} | "
                    f"DD: {dd:.2f}% | Round {round_num}\n"
                )
            elif isinstance(data, dict):
                f.write(f"{sname} = ERROR: {data.get('error', 'unknown')}\n")


def main():
    agent_id = int(sys.argv[1]) if len(sys.argv) > 1 else 1

    with open(DELEGATION_FILE, "r") as f:
        delegation = json.load(f)

    agent = delegation["agents"].get(str(agent_id))
    if not agent:
        print(f"[Runner] No tasks for agent {agent_id}")
        return

    if agent["status"] != "pending":
        print(f"[Runner] Agent {agent_id} status is {agent['status']}, skipping")
        return

    # Mark as running
    agent["status"] = "running"
    agent["started_at"] = datetime.now().isoformat()
    with open(DELEGATION_FILE, "w") as f:
        json.dump(delegation, f, indent=2)

    strategies = agent["strategies"]
    config = agent["config"]
    timerange = agent["timerange"]
    round_num = delegation.get("round", 1)

    print(f"[Runner] Agent {agent_id} testing {len(strategies)} strategies...")

    # Run backtest
    results = run_backtest(strategies, config, timerange)

    # Update delegation
    update_delegation(agent_id, results)

    # Append to results file
    append_results_md(results, round_num)

    print(f"[Runner] Agent {agent_id} completed. Results written.")
    for sname, data in results.items():
        if isinstance(data, dict) and "profit_pct" in data:
            print(f"  {sname}: {data['profit_pct']:.2f}% | {data['trades']} trades | WR: {data['win_rate']:.1f}%")


if __name__ == "__main__":
    main()


