#!/usr/bin/env python3
"""Циклический запуск geo-cron/index.py handler — опрос всех tenants по расписанию."""
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

_SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(_SCRIPT_DIR))
sys.path.insert(0, str(_SCRIPT_DIR.parent / "shared"))
sys.path.insert(0, str(_SCRIPT_DIR.parent / "geo-cron"))

from dotenv import load_dotenv
load_dotenv(str(_SCRIPT_DIR.parent.parent / '.env'))

spec = importlib.util.spec_from_file_location("cron_handler", str(_SCRIPT_DIR.parent / "geo-cron" / "index.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

SLEEP_SECONDS = int(os.environ.get("CRON_INTERVAL", "60"))

class Ctx:
    function_name = "local-cron"
    function_version = "1.0"
    request_id = ""

def run_once():
    cron_key = os.environ.get('GEO_CRON_KEY', '')
    event = {
        "httpMethod": "POST",
        "headers": {
            "Content-Type": "application/json",
            "X-Cron-Key": cron_key,
        },
        "body": json.dumps({"kind": "poll"}),
        "isBase64Encoded": False,
    }
    try:
        result = mod.handler(event, Ctx)
        body = result.get('body', '')
        if isinstance(body, str):
            body = body[:300]
        else:
            body = json.dumps(body)[:300]
        print(f"[{time.ctime()}] code={result.get('statusCode')} body={body}")
    except Exception as e:
        print(f"[{time.ctime()}] ERROR: {e}")

if __name__ == "__main__":
    print(f"[cron] Starting geo-cron loop (interval={SLEEP_SECONDS}s)")
    while True:
        try:
            run_once()
        except Exception as e:
            print(f"[cron] Fatal in run_once: {e}")
        print(f"[cron] Sleeping {SLEEP_SECONDS}s...")
        time.sleep(SLEEP_SECONDS)
