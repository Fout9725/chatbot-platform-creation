#!/usr/bin/env python3
"""Циклический запуск poll-cron-trigger/index.py handler с паузой."""
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

# Добавляем директорию скрипта и shared в путь
_SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(_SCRIPT_DIR))
sys.path.insert(0, str(_SCRIPT_DIR.parent / "shared"))

from dotenv import load_dotenv
load_dotenv(str(_SCRIPT_DIR.parent.parent / '.env'))

spec = importlib.util.spec_from_file_location("handler", str(_SCRIPT_DIR / "index.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

SLEEP_SECONDS = int(os.environ.get("CRON_INTERVAL", "60"))

class Ctx:
    function_name = "local-cron"
    function_version = "1.0"
    request_id = ""

def run_once():
    event = {
        "httpMethod": "POST",
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"kind": "all"}),
        "isBase64Encoded": False,
    }
    try:
        result = mod.handler(event, Ctx)
        print(f"[{time.ctime()}] OK: {json.dumps(result.get('body', ''))[:200]}")
    except Exception as e:
        print(f"[{time.ctime()}] ERROR: {e}")

if __name__ == "__main__":
    print(f"[cron] Starting poll-cron-trigger loop (interval={SLEEP_SECONDS}s)")
    while True:
        try:
            run_once()
        except Exception as e:
            print(f"[cron] Fatal in run_once: {e}")
        print(f"[cron] Sleeping {SLEEP_SECONDS}s...")
        time.sleep(SLEEP_SECONDS)
