"""
Generate 10 individual dry-run config JSON files for each production strategy.

Each config is derived from config_hft.json with:
  - Unique API port (8081-8090)
  - Own SQLite database file
  - Unique FreqAI identifier
  - API server enabled with CORS
  - dry_run=true
  - All 50 pairs preserved
  - Unique jwt_secret_key per instance

Output: configs/config_prod_XX.json  (01-10)
"""

import json
import hashlib
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
BASE_DIR = Path(r"C:\freqtrade-bot")
BASE_CONFIG = BASE_DIR / "config_hft.json"
OUTPUT_DIR = BASE_DIR / "configs"
DBS_DIR = BASE_DIR / "user_data" / "dbs"

STRATEGIES = [
    {"num": 1,  "name": "PROD_01_V3", "id": "prod_01_v3", "port": 8081},
    {"num": 2,  "name": "PROD_02_V2", "id": "prod_02_v2", "port": 8082},
    {"num": 3,  "name": "PROD_03_T2", "id": "prod_03_t2", "port": 8083},
    {"num": 4,  "name": "PROD_04_V1", "id": "prod_04_v1", "port": 8084},
    {"num": 5,  "name": "PROD_05_R1", "id": "prod_05_r1", "port": 8085},
    {"num": 6,  "name": "PROD_06_M3", "id": "prod_06_m3", "port": 8086},
    {"num": 7,  "name": "PROD_07_S3", "id": "prod_07_s3", "port": 8087},
    {"num": 8,  "name": "PROD_08_U1", "id": "prod_08_u1", "port": 8088},
    {"num": 9,  "name": "PROD_09_Q1", "id": "prod_09_q1", "port": 8089},
    {"num": 10, "name": "PROD_10_M1", "id": "prod_10_m1", "port": 8090},
]


def generate_jwt_secret(strategy_id: str) -> str:
    """Produce a deterministic but unique 64-char hex secret per strategy."""
    seed = f"freqtrade-prod-jwt-{strategy_id}-2026"
    return hashlib.sha256(seed.encode()).hexdigest()


def main() -> None:
    # -- Read base config ---------------------------------------------------
    if not BASE_CONFIG.exists():
        print(f"ERROR: Base config not found at {BASE_CONFIG}")
        sys.exit(1)

    with open(BASE_CONFIG, "r", encoding="utf-8") as f:
        base = json.load(f)

    # -- Create output directories ------------------------------------------
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DBS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Output directory : {OUTPUT_DIR}")
    print(f"Database directory: {DBS_DIR}")

    # -- Generate one config per strategy -----------------------------------
    for strat in STRATEGIES:
        num_str = f"{strat['num']:02d}"
        cfg = json.loads(json.dumps(base))  # deep copy

        # Ensure dry_run is on
        cfg["dry_run"] = True

        # Database
        cfg["db_url"] = f"sqlite:///user_data/dbs/prod_{num_str}.sqlite"

        # API server -- enabled with CORS
        cfg["api_server"] = {
            "enabled": True,
            "listen_ip_address": "127.0.0.1",
            "listen_port": strat["port"],
            "verbosity": "error",
            "enable_openapi": False,
            "jwt_secret_key": generate_jwt_secret(strat["id"]),
            "CORS_origins": ["http://localhost:8080", "http://127.0.0.1:8080"],
            "username": "freqtrader",
            "password": "freqtrader",
        }

        # FreqAI identifier
        cfg["freqai"]["identifier"] = strat["id"]

        # Strategy name (so freqtrade knows which class to load)
        cfg["strategy"] = strat["name"]

        # Write config
        out_path = OUTPUT_DIR / f"config_prod_{num_str}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)

        print(f"  [{num_str}] {strat['name']:16s}  port={strat['port']}  "
              f"id={strat['id']:14s}  -> {out_path.name}")

    print(f"\nDone. {len(STRATEGIES)} configs written to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
