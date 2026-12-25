import json
import sys
from exp_config import YOOKASSA_URL, RETURN_URL, PRICE_FIRST, PRICE_REPEAT


def create_payment(telegram_id, is_first):
    """Создаёт платеж через YooKassa. Возвращает (confirmation_url, error)."""
    if not YOOKASSA_URL and 'yookassa-payment' not in sys.modules:
        return None, 'YOOKASSA_PAYMENT_URL не настроен'

    amount = PRICE_FIRST if is_first else PRICE_REPEAT
    amount_str = f'{amount}.00'
    desc = 'Распаковка экспертности — AI-анализ' if is_first else 'Повторная распаковка экспертности'

    from platform_context import get_platform
    body = {
        'action': 'create',
        'amount': amount_str,
        'description': desc,
        'return_url': RETURN_URL,
        'metadata': {
            'type': 'expert_unpacker',
            'telegram_id': str(telegram_id),
            'platform': get_platform()
        }
    }

    try:
        mod = sys.modules.get('yookassa-payment')
        if mod is None:
            return None, 'Платёжный модуль не загружен'
        result = mod.create_payment(body)
        print(f"[PAYMENT] create_payment result statusCode={result.get('statusCode')}", flush=True)
        if result.get('statusCode') == 200:
            result_body = json.loads(result.get('body', '{}'))
            confirmation_url = result_body.get('confirmation_url')
            print(f"[PAYMENT] confirmation_url={confirmation_url}", flush=True)
            if not confirmation_url:
                return None, 'Платёжный сервис не вернул ссылку'
            return confirmation_url, None
        else:
            err = result.get('body', '{}')[:200]
            print(f"[PAYMENT] create_payment failed: statusCode={result.get('statusCode')} body={err[:100]}", flush=True)
            return None, f'Ошибка платежа: {err}'
    except Exception as e:
        return None, f'Ошибка соединения: {str(e)[:100]}'
