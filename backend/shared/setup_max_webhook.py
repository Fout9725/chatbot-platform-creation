"""Script to register a MAX webhook subscription.

Usage:
    python setup_max_webhook.py <bot_name> <webhook_url> [secret]

Bot names: neurophoto, expert, qualifier, procurement

MAX API: POST /subscriptions
  Authorization: <token>
  {
    "url": "https://intellect-pro.online/api/max-webhook/neurophoto",
    "update_types": ["message_created", "message_callback", "bot_started", "message_edited"],
    "secret": "optional_secret"
  }

To get a token:
    1. Go to https://business.max.ru/self → Чат-боты
    2. Create bot → Расширенные настройки → Настроить → copy token
    3. Add MAX_BOT_TOKEN to .env
"""
import json
import os
import sys
import urllib.request

API_BASE = 'https://platform-api2.max.ru'
TOKEN_ENV_VAR = 'NEUROPHOTO_MAX_TOKEN'


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        bot_name = input('Bot name (neurophoto/expert/qualifier): ').strip()
        webhook_url = input('Webhook URL: ').strip()
    else:
        bot_name = args[0]
        webhook_url = args[1]

    secret = args[2] if len(args) > 2 else ''

    env_var = f'{bot_name.upper()}_MAX_TOKEN'
    token = os.environ.get(env_var, '')

    if not token:
        token = input(f'MAX access token (env {env_var}): ').strip()

    if not token:
        print('Error: token required')
        sys.exit(1)

    body = {
        'url': webhook_url,
        'update_types': ['message_created', 'message_callback', 'bot_started'],
    }
    if secret:
        body['secret'] = secret

    headers = {
        'Authorization': token,
        'Content-Type': 'application/json',
    }

    req = urllib.request.Request(
        f'{API_BASE}/subscriptions',
        data=json.dumps(body).encode('utf-8'),
        headers=headers,
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            if result.get('success'):
                print(f'✓ Webhook registered: {webhook_url}')
                print(f'  Events: message_created, message_callback, bot_started')
            else:
                print(f'✗ Error: {result.get("message", "unknown")}')
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='replace')
        print(f'✗ HTTP {e.code}: {body[:300]}')
    except Exception as e:
        print(f'✗ Error: {e}')


def list_subscriptions():
    """Get current webhook subscriptions."""
    token = os.environ.get(TOKEN_ENV_VAR, '')
    if not token:
        print(f'Set {TOKEN_ENV_VAR} in .env')
        return

    headers = {'Authorization': token}
    req = urllib.request.Request(f'{API_BASE}/subscriptions', headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            print(json.dumps(result, indent=2, ensure_ascii=False))
    except Exception as e:
        print(f'Error: {e}')


def delete_subscription():
    """Delete webhook subscription."""
    token = os.environ.get(TOKEN_ENV_VAR, '')
    if not token:
        print(f'Set {TOKEN_ENV_VAR} in .env')
        return

    headers = {'Authorization': token, 'Content-Type': 'application/json'}
    req = urllib.request.Request(
        f'{API_BASE}/subscriptions',
        data=b'{}',
        headers=headers,
        method='DELETE',
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            print(f'Delete: {result}')
    except Exception as e:
        print(f'Error: {e}')


if __name__ == '__main__':
    if '--list' in sys.argv:
        list_subscriptions()
    elif '--delete' in sys.argv:
        delete_subscription()
    else:
        main()
