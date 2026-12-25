"""YooKassa payment handler for Neurophoto bot."""
import json
import sys
from neuro_config import PACKAGES
from platform_context import get_platform


def create_neurophoto_payment(telegram_id, package_key):
    pkg = PACKAGES.get(package_key)
    if not pkg:
        return None
    payload = {
        "action": "create",
        "amount": pkg['price'],
        "description": f"Нейрофотосессия PRO — {pkg['generations']} генераций",
        "return_url": "https://t.me/NeurPhotoSessionBot",
        "metadata": {
            "type": "neurophoto",
            "telegram_id": str(telegram_id),
            "generations": pkg['generations'],
            "package": package_key,
            "platform": get_platform()
        }
    }
    try:
        mod = sys.modules.get('yookassa-payment')
        if mod is None:
            print("[PAYMENT] yookassa-payment module not loaded", flush=True)
            return None
        result = mod.create_payment(payload)
        print(f"[PAYMENT] neurophoto create_payment statusCode={result.get('statusCode')}", flush=True)
        if result.get('statusCode') == 200:
            body = json.loads(result.get('body', '{}'))
            confirmation_url = body.get('confirmation_url')
            print(f"[PAYMENT] neurophoto confirmation_url={confirmation_url}", flush=True)
            return confirmation_url
        else:
            print(f"[PAYMENT] neurophoto create_payment failed: {result.get('body', '')[:200]}", flush=True)
            return None
    except Exception as e:
        print(f"[PAYMENT] neurophoto error: {e}", flush=True)
        return None
