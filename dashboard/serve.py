"""Local HTTP server and lightweight control API for the HFTBrain Dashboard."""
import http.server
import json
import os
import socket
import subprocess
import sys
import time
from urllib.parse import parse_qs, urlparse

PORT = 8080
DIRECTORY = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(DIRECTORY)
FREQTRADE_EXE = os.path.join(PROJECT_ROOT, ".venv", "Scripts", "freqtrade.exe")
STARTUP_GUARD_SECONDS = 45
STARTING_UNTIL: dict[str, float] = {}

STRATEGY_MAP = {
    "prod_01": {"name": "PROD_01_V3", "config": "configs\\config_prod_01.json", "strategy": "HFTBrain_PROD_01_V3", "log": "logs\\prod_01.log", "port": 8081},
    "prod_02": {"name": "PROD_02_V2", "config": "configs\\config_prod_02.json", "strategy": "HFTBrain_PROD_02_V2", "log": "logs\\prod_02.log", "port": 8082},
    "prod_03": {"name": "PROD_03_T2", "config": "configs\\config_prod_03.json", "strategy": "HFTBrain_PROD_03_T2", "log": "logs\\prod_03.log", "port": 8083},
    "prod_04": {"name": "PROD_04_V1", "config": "configs\\config_prod_04.json", "strategy": "HFTBrain_PROD_04_V1", "log": "logs\\prod_04.log", "port": 8084},
    "prod_05": {"name": "PROD_05_R1", "config": "configs\\config_prod_05.json", "strategy": "HFTBrain_PROD_05_R1", "log": "logs\\prod_05.log", "port": 8085},
    "prod_06": {"name": "PROD_06_M3", "config": "configs\\config_prod_06.json", "strategy": "HFTBrain_PROD_06_M3", "log": "logs\\prod_06.log", "port": 8086},
    "prod_07": {"name": "PROD_07_S3", "config": "configs\\config_prod_07.json", "strategy": "HFTBrain_PROD_07_S3", "log": "logs\\prod_07.log", "port": 8087},
    "prod_08": {"name": "PROD_08_U1", "config": "configs\\config_prod_08.json", "strategy": "HFTBrain_PROD_08_U1", "log": "logs\\prod_08.log", "port": 8088},
    "prod_09": {"name": "PROD_09_Q1", "config": "configs\\config_prod_09.json", "strategy": "HFTBrain_PROD_09_Q1", "log": "logs\\prod_09.log", "port": 8089},
    "prod_10": {"name": "PROD_10_M1", "config": "configs\\config_prod_10.json", "strategy": "HFTBrain_PROD_10_M1", "log": "logs\\prod_10.log", "port": 8090},
}


def is_port_listening(port: int) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.4)
    try:
        return sock.connect_ex(("127.0.0.1", port)) == 0
    finally:
        sock.close()


def clear_strategy_state(config_path: str, log_path: str) -> tuple[bool, str]:
    removed_items = []

    if os.path.isfile(log_path):
        try:
            os.remove(log_path)
            removed_items.append("log")
        except OSError as exc:
            return False, f"Falha ao limpar log antigo: {exc}"

    try:
        with open(config_path, encoding="utf-8") as f:
            config_data = json.load(f)
    except OSError as exc:
        return False, f"Falha ao abrir config para limpeza: {exc}"
    except json.JSONDecodeError as exc:
        return False, f"Config invalida para limpeza: {exc}"

    db_url = config_data.get("db_url", "")
    if isinstance(db_url, str) and db_url.startswith("sqlite:///"):
        db_rel = db_url[len("sqlite:///"):].replace("/", os.sep)
        db_path = os.path.join(PROJECT_ROOT, db_rel)
        if os.path.isfile(db_path):
            try:
                os.remove(db_path)
                removed_items.append("db")
            except OSError as exc:
                return False, f"Falha ao limpar banco antigo: {exc}"

    if not removed_items:
        return True, "Nada para limpar (sem log/db anteriores)."
    return True, "Limpeza concluida: " + ", ".join(removed_items) + "."


def start_strategy(strategy_id: str, clean_start: bool = False) -> tuple[bool, str]:
    cfg = STRATEGY_MAP.get(strategy_id)
    if not cfg:
        return False, f"Estrategia invalida: {strategy_id}"

    if is_port_listening(cfg["port"]):
        STARTING_UNTIL.pop(strategy_id, None)
        return True, f"{cfg['name']} ja esta rodando (porta {cfg['port']})."

    now = time.monotonic()
    until = STARTING_UNTIL.get(strategy_id, 0.0)
    if now < until:
        remaining = int(until - now)
        return True, f"{cfg['name']} ainda esta iniciando ({remaining}s)."

    os.makedirs(os.path.join(PROJECT_ROOT, "logs"), exist_ok=True)
    os.makedirs(os.path.join(PROJECT_ROOT, "user_data", "dbs"), exist_ok=True)

    config_path = os.path.join(PROJECT_ROOT, cfg["config"])
    log_path = os.path.join(PROJECT_ROOT, cfg["log"])

    if not os.path.isfile(FREQTRADE_EXE):
        return False, f"Executavel nao encontrado: {FREQTRADE_EXE}"
    if not os.path.isfile(config_path):
        return False, f"Config nao encontrada: {config_path}"

    clean_msg = ""
    if clean_start:
        cleaned, clean_msg = clear_strategy_state(config_path, log_path)
        if not cleaned:
            return False, clean_msg

    cmd = [
        FREQTRADE_EXE,
        "trade",
        "--config",
        config_path,
        "--strategy",
        cfg["strategy"],
        "--freqaimodel",
        "LightGBMRegressor",
        "--logfile",
        log_path,
    ]

    try:
        proc = subprocess.Popen(
            cmd,
            cwd=PROJECT_ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    except FileNotFoundError as exc:
        return False, f"Falha ao iniciar processo: {exc}"
    if proc.poll() is not None:
        return False, f"Falha ao iniciar {cfg['name']} (processo finalizou imediatamente)."

    STARTING_UNTIL[strategy_id] = time.monotonic() + STARTUP_GUARD_SECONDS
    if clean_start:
        return True, f"{clean_msg} Iniciando {cfg['name']} na porta {cfg['port']}."
    return True, f"Iniciando {cfg['name']} na porta {cfg['port']}."


def stop_strategy(strategy_id: str) -> tuple[bool, str]:
    cfg = STRATEGY_MAP.get(strategy_id)
    if not cfg:
        return False, f"Estrategia invalida: {strategy_id}"

    check_cmd = f"netstat -aon | findstr :{cfg['port']} | findstr LISTENING"
    result = subprocess.run(check_cmd, shell=True, cwd=PROJECT_ROOT, capture_output=True, text=True)
    pids = set()

    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 5:
            pids.add(parts[4])

    if not pids:
        return True, f"{cfg['name']} ja estava parada."

    for pid in pids:
        subprocess.run(f"taskkill /F /PID {pid}", shell=True, cwd=PROJECT_ROOT, capture_output=True, text=True)

    STARTING_UNTIL.pop(strategy_id, None)
    return True, f"{cfg['name']} parada."


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def _send_json(self, code: int, payload: dict):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if not path.startswith("/api/control/"):
            self._send_json(404, {"ok": False, "message": "Rota invalida."})
            return

        parts = path.strip("/").split("/")
        if len(parts) != 4:
            self._send_json(404, {"ok": False, "message": "Rota invalida."})
            return

        _, _, action, strategy_id = parts

        if action == "start":
            query = parse_qs(parsed.query)
            clean_start = query.get("clean", ["0"])[0] in ("1", "true", "yes", "on")
            ok, message = start_strategy(strategy_id, clean_start=clean_start)
            self._send_json(200 if ok else 400, {"ok": ok, "message": message})
            return

        if action == "stop":
            ok, message = stop_strategy(strategy_id)
            self._send_json(200 if ok else 400, {"ok": ok, "message": message})
            return

        self._send_json(404, {"ok": False, "message": "Acao invalida."})


if __name__ == "__main__":
    print("HFTBrain Dashboard Server")
    print(f"Serving on http://localhost:{PORT}")
    print(f"Directory: {DIRECTORY}")
    print("Press Ctrl+C to stop")
    server = http.server.HTTPServer(("127.0.0.1", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
        sys.exit(0)
