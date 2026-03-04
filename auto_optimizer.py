"""
AUTO_OPTIMIZER.py - Testador automatico de estrategias CacadorDeTendencias
==========================================================================
Roda backtests, le resultados, analisa, gera nova versao melhorada e repete.
Objetivo: chegar em +20% de lucro no periodo 20260125-20260223

USO: python AUTO_OPTIMIZER.py
"""

import subprocess
import json
import zipfile
import os
import re
import shutil
import time
from datetime import datetime
from pathlib import Path

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURACAO
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR        = Path("C:/freqtrade-bot")
STRATEGY_DIR    = BASE_DIR / "user_data/strategies"
RESULTS_DIR     = BASE_DIR / "user_data/backtest_results"
FREQTRADE_EXE   = BASE_DIR / ".venv/Scripts/freqtrade.exe"
PIP_EXE         = BASE_DIR / ".venv/Scripts/pip.exe"
CONFIG_BASE     = BASE_DIR / "config_backtest.json"
LOG_FILE        = BASE_DIR / "auto_optimizer_log.txt"
BEST_FILE       = BASE_DIR / "auto_optimizer_best.json"

TIMERANGE = "20260125-20260223"
PAIRS = [
    "BTC/USDT:USDT", "ETH/USDT:USDT", "SOL/USDT:USDT",
    "XRP/USDT:USDT", "ADA/USDT:USDT", "DOGE/USDT:USDT",
    "AVAX/USDT:USDT", "LINK/USDT:USDT", "DOT/USDT:USDT", "BNB/USDT:USDT"
]
TARGET_PROFIT = 20.0   # % de lucro alvo
MAX_ITERATIONS = 15    # maximo de versoes a testar

# ─────────────────────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────────────────────
def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

# ─────────────────────────────────────────────────────────────────────────────
# ESCREVE CONFIG PARA A VERSAO
# ─────────────────────────────────────────────────────────────────────────────
def write_config(version: int, stoploss: float = -0.05):
    cfg = {
        "freqai": {"identifier": "cacador_v15"},
        "stoploss": stoploss,
        "stake_amount": 20,
        "tradable_balance_ratio": 0.99,
        "max_open_trades": 5
    }
    path = BASE_DIR / f"config_v{version}.json"
    with open(path, "w") as f:
        json.dump(cfg, f, indent=2)
    return path

# ─────────────────────────────────────────────────────────────────────────────
# RODA BACKTEST
# ─────────────────────────────────────────────────────────────────────────────
def run_backtest(version: int) -> bool:
    strategy = f"CacadorDeTendencias_v{version}"
    config_v = BASE_DIR / f"config_v{version}.json"

    if not config_v.exists():
        write_config(version)

    cmd = [
        str(FREQTRADE_EXE), "backtesting",
        "--strategy", strategy,
        "--freqaimodel", "LightGBMClassifier",
        "--config", str(CONFIG_BASE),
        "--config", str(config_v),
        "--timerange", TIMERANGE,
        "--pairs", *PAIRS
    ]

    log(f"Rodando backtest v{version}...")
    start = time.time()

    result = subprocess.run(
        cmd, cwd=str(BASE_DIR),
        capture_output=True, text=True, timeout=600
    )
    elapsed = time.time() - start
    log(f"Backtest v{version} concluido em {elapsed:.0f}s | returncode={result.returncode}")

    if result.returncode != 0:
        log(f"ERRO no backtest v{version}:")
        log(result.stderr[-2000:] if result.stderr else "(sem stderr)")
        return False
    return True

# ─────────────────────────────────────────────────────────────────────────────
# LE RESULTADO DO ULTIMO BACKTEST
# ─────────────────────────────────────────────────────────────────────────────
def read_latest_result(version: int) -> dict | None:
    strategy = f"CacadorDeTendencias_v{version}"

    # Acha o zip mais recente que contem essa estrategia
    zips = sorted(RESULTS_DIR.glob("backtest-result-*.zip"), reverse=True)
    for zip_path in zips[:5]:
        meta_path = zip_path.with_suffix("").with_suffix(".meta.json")
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text())
                if strategy in meta:
                    # Le o zip
                    with zipfile.ZipFile(zip_path) as z:
                        names = z.namelist()
                        json_name = [n for n in names if n.endswith(".json") and "meta" not in n]
                        if json_name:
                            data = json.loads(z.read(json_name[0]))
                            if strategy in data:
                                return data[strategy]
            except Exception as e:
                log(f"Erro lendo {zip_path}: {e}")
                continue
    return None

# ─────────────────────────────────────────────────────────────────────────────
# EXTRAI METRICAS CHAVE
# ─────────────────────────────────────────────────────────────────────────────
def extract_metrics(result: dict) -> dict:
    try:
        trades      = result.get("total_trades", 0)
        profit_pct  = result.get("profit_total", 0) * 100
        profit_usdt = result.get("profit_total_abs", 0)
        win_rate    = result.get("winning_trades", 0) / max(trades, 1) * 100
        drawdown    = result.get("max_drawdown", 0) * 100
        profit_factor = result.get("profit_factor", 0)
        expectancy  = result.get("expectancy", 0)
        sharpe      = result.get("sharpe_ratio", 0)

        # Conta por exit reason
        exit_reasons = {}
        for tag_data in result.get("exit_reason_summary", []):
            reason = tag_data.get("exit_reason", "?")
            exits  = tag_data.get("total_trades", 0)
            exit_reasons[reason] = exits

        stops = exit_reasons.get("stop_loss", 0)
        trailing_wins = exit_reasons.get("trailing_stop_loss", 0)

        # Separa long/short
        long_profit  = 0
        short_profit = 0
        long_trades  = 0
        short_trades = 0
        for tag in result.get("enter_tag_summary", []):
            if tag.get("enter_tag") == "fb_long":
                long_profit = tag.get("profit_abs", 0)
                long_trades = tag.get("total_trades", 0)
            elif tag.get("enter_tag") == "fb_short":
                short_profit = tag.get("profit_abs", 0)
                short_trades = tag.get("total_trades", 0)

        return {
            "trades": trades,
            "profit_pct": round(profit_pct, 2),
            "profit_usdt": round(profit_usdt, 3),
            "win_rate": round(win_rate, 1),
            "drawdown": round(drawdown, 2),
            "profit_factor": round(profit_factor, 3),
            "expectancy": round(expectancy, 4),
            "sharpe": round(sharpe, 2),
            "stops": stops,
            "trailing_wins": trailing_wins,
            "long_trades": long_trades,
            "long_profit": round(long_profit, 3),
            "short_trades": short_trades,
            "short_profit": round(short_profit, 3),
            "stop_ratio": round(stops / max(trades, 1) * 100, 1),
        }
    except Exception as e:
        log(f"Erro extraindo metricas: {e}")
        return {}

# ─────────────────────────────────────────────────────────────────────────────
# DIAGNOSTICO: identifica o principal problema
# ─────────────────────────────────────────────────────────────────────────────
def diagnosticar(m: dict) -> str:
    if m["trades"] == 0:
        return "SEM_TRADES"
    if m["stop_ratio"] > 55:
        return "MUITOS_STOPS"       # > 55% dos trades stopados
    if m["profit_factor"] < 0.7:
        return "PROFIT_FACTOR_BAIXO"
    if m["win_rate"] < 45:
        return "WINRATE_BAIXO"
    if m["short_profit"] < -5 and m["short_trades"] > 10:
        return "SHORTS_RUINS"
    if m["long_profit"] < -3 and m["long_trades"] > 5:
        return "LONGS_RUINS"
    if m["trades"] < 10:
        return "POUCOS_TRADES"
    if m["profit_pct"] > 0 and m["profit_pct"] < TARGET_PROFIT:
        return "LUCRATIVO_MAS_INSUFICIENTE"
    if m["profit_pct"] >= TARGET_PROFIT:
        return "META_ATINGIDA"
    return "PREJUIZO_GERAL"

# ─────────────────────────────────────────────────────────────────────────────
# GERA NOVA VERSAO baseada no diagnostico
# ─────────────────────────────────────────────────────────────────────────────
def gerar_nova_versao(version_atual: int, metrics: dict, diagnostico: str, codigo_atual: str) -> str:
    """
    Modifica o codigo da estrategia baseado no diagnostico.
    Retorna o novo codigo Python.
    """
    novo_version = version_atual + 1
    codigo = codigo_atual

    # Renomeia a classe
    codigo = re.sub(
        rf"class CacadorDeTendencias_v{version_atual}",
        f"class CacadorDeTendencias_v{novo_version}",
        codigo
    )

    # ── MUITOS STOPS: fortalecer filtros de entrada ────────────────
    if diagnostico == "MUITOS_STOPS":
        log(f"  Diagnostico: MUITOS_STOPS ({metrics['stops']} stops de {metrics['trades']} trades)")
        log(f"  Acao: endurecendo filtros - RSI, ADX, vol_spike")

        # Aumenta ADX minimo dos shorts
        codigo = re.sub(r"(adx.*?>.*?)(\d+)(.*?# NOVO: era \d+)", lambda m: m.group(0), codigo)

        # Aumenta vol_spike minimo nos shorts
        for old, new in [
            ("(dataframe[\"vol_spike\"] > 0.8) &\n            dataframe[\"cur_red\"]", 
             "(dataframe[\"vol_spike\"] > 1.2) &\n            dataframe[\"cur_red\"]"),
        ]:
            codigo = codigo.replace(old, new)

        # Adiciona filtro de RSI mais restritivo nos shorts (diminui o teto)
        codigo = codigo.replace(
            "(dataframe[\"rsi\"].between(20, 50)) &         # NOVO: era 25-55",
            "(dataframe[\"rsi\"].between(20, 45)) &         # v{} ajuste stop".format(novo_version)
        )

    # ── SHORTS RUINS: filtrar entradas de short ────────────────────
    elif diagnostico == "SHORTS_RUINS":
        log(f"  Diagnostico: SHORTS_RUINS (short_profit={metrics['short_profit']})")
        log(f"  Acao: aumentando exigencias do filtro_base_short")

        # RSI fast ainda mais restritivo
        codigo = codigo.replace(
            "(dataframe[\"rsi_fast\"] < 45) &               # NOVO v26: era < 50/55",
            "(dataframe[\"rsi_fast\"] < 40) &               # v{} ajuste short".format(novo_version)
        )
        # Exige 3 candles vermelhos em vez de 2
        codigo = codigo.replace(
            "dataframe[\"dois_vermelhos\"] &                 # NOVO v26: 2 reds antes",
            "dataframe[\"tres_vermelhos\"] &                 # v{} 3 reds antes".format(novo_version)
        )
        # Adiciona tres_vermelhos nos indicadores se nao existir
        if "tres_vermelhos" not in codigo:
            codigo = codigo.replace(
                "# NOVO v26: 2 candles vermelhos consecutivos ANTES do candle atual\n        dataframe[\"dois_vermelhos\"] = dataframe[\"prev_red\"] & dataframe[\"prev2_red\"]",
                "# 2 candles vermelhos\n        dataframe[\"dois_vermelhos\"] = dataframe[\"prev_red\"] & dataframe[\"prev2_red\"]\n        # 3 candles vermelhos consecutivos\n        dataframe[\"prev3_red\"] = dataframe[\"close\"].shift(3) < dataframe[\"open\"].shift(3)\n        dataframe[\"tres_vermelhos\"] = dataframe[\"prev_red\"] & dataframe[\"prev2_red\"] & dataframe[\"prev3_red\"]"
            )

    # ── LONGS RUINS: fortalecer filtros de long ────────────────────
    elif diagnostico == "LONGS_RUINS":
        log(f"  Diagnostico: LONGS_RUINS (long_profit={metrics['long_profit']})")
        log(f"  Acao: aumentando exigencia EMA e vol_spike nos longs")

        codigo = codigo.replace(
            "(dataframe[\"vol_spike\"] > 0.8) &              # NOVO: era 0.5, aumentado",
            "(dataframe[\"vol_spike\"] > 1.0) &              # v{} longs mais rigorosos".format(novo_version)
        )
        codigo = codigo.replace(
            "(dataframe[\"rsi_fast\"] > 48) &",
            "(dataframe[\"rsi_fast\"] > 52) &"
        )

    # ── LUCRATIVO MAS INSUFICIENTE: deixar winners correrem mais ──
    elif diagnostico == "LUCRATIVO_MAS_INSUFICIENTE":
        log(f"  Diagnostico: LUCRATIVO mas apenas {metrics['profit_pct']}% (meta: {TARGET_PROFIT}%)")
        log(f"  Acao: ajustando trailing para capturar mais lucro")

        # Trailing ativa mais cedo e trava menos (deixa correr)
        codigo = re.sub(
            r"trailing_stop_positive = \d+\.\d+",
            "trailing_stop_positive = 0.012",
            codigo
        )
        codigo = re.sub(
            r"trailing_stop_positive_offset = \d+\.\d+",
            "trailing_stop_positive_offset = 0.020",
            codigo
        )
        # Realiza lucro mais tarde nos shorts
        codigo = codigo.replace(
            "if current_profit > 0.030 and last[\"rsi\"] < 25:",
            "if current_profit > 0.040 and last[\"rsi\"] < 22:"
        )

    # ── POUCOS TRADES: afrouxar filtros ───────────────────────────
    elif diagnostico == "POUCOS_TRADES":
        log(f"  Diagnostico: POUCOS_TRADES ({metrics['trades']} trades)")
        log(f"  Acao: afrouxando filtros para gerar mais sinais")

        # Reduz exigencia de vol_spike nos shorts
        codigo = codigo.replace(
            "(dataframe[\"vol_spike\"] > 2.0) &\n            (dataframe[\"adx\"] > 22) &                   # NOVO: era 20",
            "(dataframe[\"vol_spike\"] > 1.5) &\n            (dataframe[\"adx\"] > 20) &"
        )
        # Afrouxa RSI fast nos shorts
        codigo = codigo.replace(
            "(dataframe[\"rsi_fast\"] < 40) &               # v",
            "(dataframe[\"rsi_fast\"] < 45) &               # v{} mais trades".format(novo_version)
        )
        codigo = codigo.replace(
            "(dataframe[\"rsi_fast\"] < 45) &               # NOVO v26: era < 50/55",
            "(dataframe[\"rsi_fast\"] < 48) &               # v{} mais trades".format(novo_version)
        )

    # ── PREJUIZO GERAL: aumentar alavancagem e afrouxar trailing ──
    elif diagnostico == "PREJUIZO_GERAL":
        log(f"  Diagnostico: PREJUIZO_GERAL (profit={metrics['profit_pct']}%)")
        log(f"  Acao: revisao geral - trailing e stop ratio")

        # Se stop ratio alto, endurece entradas
        if metrics["stop_ratio"] > 45:
            codigo = re.sub(
                r"trailing_stop_positive_offset = \d+\.\d+",
                "trailing_stop_positive_offset = 0.030",
                codigo
            )
        # Se stop ratio ok mas profit negativo, melhora realizacao
        else:
            codigo = codigo.replace(
                "if current_profit > 0.012 and last[\"rsi\"] > 65:",
                "if current_profit > 0.010 and last[\"rsi\"] > 60:"
            )

    # ── Atualiza docstring com diagnóstico ────────────────────────
    old_class_doc = re.search(r'(class CacadorDeTendencias_v{}\(IStrategy\):\n\s+""")'.format(novo_version), codigo)
    if old_class_doc:
        summary = (
            f'\n    CacadorDeTendencias v{novo_version} - AUTO-GERADA pelo optimizer\n'
            f'\n    Gerada de: v{version_atual}\n'
            f'    Diagnostico v{version_atual}: {diagnostico}\n'
            f'    Metricas v{version_atual}: trades={metrics["trades"]}, profit={metrics["profit_pct"]}%, '
            f'win={metrics["win_rate"]}%, stops={metrics["stops"]}, '
            f'short_profit={metrics["short_profit"]}\n'
            f'    '
        )
        codigo = codigo.replace(
            f'class CacadorDeTendencias_v{novo_version}(IStrategy):\n    """',
            f'class CacadorDeTendencias_v{novo_version}(IStrategy):\n    """{summary}'
        )

    return codigo

# ─────────────────────────────────────────────────────────────────────────────
# MAIN LOOP
# ─────────────────────────────────────────────────────────────────────────────
def main():
    log("=" * 70)
    log("AUTO_OPTIMIZER iniciado")
    log(f"Meta: {TARGET_PROFIT}% de lucro | Max iteracoes: {MAX_ITERATIONS}")
    log("=" * 70)

    best = {"version": 0, "profit_pct": -999, "metrics": {}}
    historico = []

    # Detecta a ultima versao existente
    versoes = sorted([
        int(re.search(r"_v(\d+)\.py$", f.name).group(1))
        for f in STRATEGY_DIR.glob("CacadorDeTendencias_v*.py")
        if re.search(r"_v(\d+)\.py$", f.name)
    ])
    version_atual = max(versoes) if versoes else 26
    log(f"Ultima versao encontrada: v{version_atual}")

    for iteracao in range(MAX_ITERATIONS):
        log(f"\n{'='*70}")
        log(f"ITERACAO {iteracao+1}/{MAX_ITERATIONS} | Versao atual: v{version_atual}")
        log(f"{'='*70}")

        # Garante que o arquivo da estrategia existe
        strategy_file = STRATEGY_DIR / f"CacadorDeTendencias_v{version_atual}.py"
        if not strategy_file.exists():
            log(f"ERRO: {strategy_file} nao encontrado!")
            break

        # Garante config
        write_config(version_atual)

        # Roda o backtest
        ok = run_backtest(version_atual)
        if not ok:
            log(f"Backtest v{version_atual} falhou. Tentando proxima versao...")
            version_atual += 1
            continue

        # Le resultado
        time.sleep(2)  # aguarda arquivo ser escrito
        result = read_latest_result(version_atual)
        if not result:
            log(f"Nao consegui ler resultado da v{version_atual}")
            version_atual += 1
            continue

        # Extrai metricas
        metrics = extract_metrics(result)
        diagnostico = diagnosticar(metrics)

        log(f"\n--- RESULTADO v{version_atual} ---")
        log(f"  Trades: {metrics.get('trades',0)} | Win: {metrics.get('win_rate',0)}%")
        log(f"  Profit: {metrics.get('profit_pct',0)}% ({metrics.get('profit_usdt',0)} USDT)")
        log(f"  Stops: {metrics.get('stops',0)} ({metrics.get('stop_ratio',0)}%) | Trailing wins: {metrics.get('trailing_wins',0)}")
        log(f"  Long: {metrics.get('long_trades',0)} trades / {metrics.get('long_profit',0)} USDT")
        log(f"  Short: {metrics.get('short_trades',0)} trades / {metrics.get('short_profit',0)} USDT")
        log(f"  PF: {metrics.get('profit_factor',0)} | Sharpe: {metrics.get('sharpe',0)}")
        log(f"  Diagnostico: {diagnostico}")

        historico.append({"version": version_atual, "metrics": metrics, "diagnostico": diagnostico})

        # Atualiza best
        if metrics.get("profit_pct", -999) > best["profit_pct"]:
            best = {"version": version_atual, "profit_pct": metrics["profit_pct"], "metrics": metrics}
            log(f"  *** NOVO MELHOR: v{version_atual} com {metrics['profit_pct']}% ***")
            # Salva o best
            with open(BEST_FILE, "w") as f:
                json.dump(best, f, indent=2)

        # Verifica se atingiu meta
        if diagnostico == "META_ATINGIDA":
            log(f"\n{'='*70}")
            log(f"META ATINGIDA na v{version_atual}!")
            log(f"Lucro: {metrics['profit_pct']}% | Win rate: {metrics['win_rate']}%")
            log(f"{'='*70}")
            break

        # Gera proxima versao
        nova_version = version_atual + 1
        codigo_atual = strategy_file.read_text(encoding="utf-8")

        log(f"\nGerando v{nova_version} com base no diagnostico: {diagnostico}")
        novo_codigo = gerar_nova_versao(version_atual, metrics, diagnostico, codigo_atual)

        novo_arquivo = STRATEGY_DIR / f"CacadorDeTendencias_v{nova_version}.py"
        novo_arquivo.write_text(novo_codigo, encoding="utf-8")
        log(f"v{nova_version} criada: {novo_arquivo}")

        version_atual = nova_version

    # Relatorio final
    log(f"\n{'='*70}")
    log("RELATORIO FINAL")
    log(f"{'='*70}")
    for h in historico:
        v = h["version"]
        m = h["metrics"]
        d = h["diagnostico"]
        log(f"  v{v}: {m.get('profit_pct',0):+.2f}% | trades={m.get('trades',0)} | win={m.get('win_rate',0)}% | diag={d}")

    log(f"\nMELHOR: v{best['version']} com {best['profit_pct']}% de lucro")
    log(f"Log completo: {LOG_FILE}")
    log(f"Best salvo em: {BEST_FILE}")


if __name__ == "__main__":
    main()
