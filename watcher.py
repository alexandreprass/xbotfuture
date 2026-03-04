"""
watcher.py
Monitora o log do v44 e dispara o orchestrator quando terminar.
"""
import time
import subprocess
import os
import sys

BASE_DIR = r"C:\freqtrade-bot"
LOG_FILE = os.path.join(BASE_DIR, "agentes", "logs", "v44_treino.log")
VENV_PY  = os.path.join(BASE_DIR, ".venv", "Scripts", "python.exe")
ORCH     = os.path.join(BASE_DIR, "orchestrator.py")

DONE_SIGNALS = [
    "SUMMARY METRICS",
    "Result for strategy",
    "Backtesting report",
    "roi_or_stop_max_reached",
    "Backtesting finished",
    "backtesting run finished",
    "No trades made",
]

def log(msg):
    ts = time.strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)

def is_done(path):
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        for sig in DONE_SIGNALS:
            if sig in content:
                return True, sig
        # Check if freqtrade process is gone
        import subprocess as sp
        result = sp.run(["tasklist"], capture_output=True, text=True)
        if "freqtrade.exe" not in result.stdout:
            # Process ended - check log size stopped growing
            return True, "freqtrade process ended"
        return False, None
    except Exception as e:
        return False, str(e)

def check_freqtrade_running():
    try:
        import subprocess as sp
        result = sp.run(["tasklist"], capture_output=True, text=True)
        return "freqtrade.exe" in result.stdout
    except:
        return True

log("=" * 60)
log("WATCHER - Aguardando conclusao do treinamento v44...")
log("Quando terminar, orchestrator sera disparado automaticamente")
log("=" * 60)

last_size = 0
stall_count = 0
MAX_STALL = 20  # 20 x 30s = 10 min sem mudanca = assume que terminou

while True:
    # Verifica tamanho do log
    try:
        current_size = os.path.getsize(LOG_FILE)
    except:
        current_size = 0

    done, signal = is_done(LOG_FILE)

    if done:
        log(f"v44 CONCLUIDO! Sinal: '{signal}'")
        break

    # Verifica se log parou de crescer E freqtrade nao esta rodando
    if current_size == last_size:
        stall_count += 1
        if not check_freqtrade_running() and stall_count >= 2:
            log("freqtrade.exe nao encontrado - assumindo que terminou")
            break
        if stall_count >= MAX_STALL:
            log(f"Log nao cresceu por {MAX_STALL * 30}s - assumindo conclusao")
            break
        log(f"Aguardando... log={current_size/1024:.0f}KB | sem crescimento: {stall_count}x")
    else:
        stall_count = 0
        log(f"Treinando... log={current_size/1024:.0f}KB (+{(current_size-last_size)//1024}KB)")

    last_size = current_size
    time.sleep(30)

log("")
log("=" * 60)
log("Iniciando ORCHESTRATOR com v45-v54...")
log("=" * 60)

env = os.environ.copy()
env["PYTHONIOENCODING"] = "utf-8"

proc = subprocess.run(
    [VENV_PY, ORCH, "--batch", "10"],
    cwd=BASE_DIR,
    env=env,
)

log(f"Orchestrator encerrado. Codigo: {proc.returncode}")
