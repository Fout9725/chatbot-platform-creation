"""Single polling loop for all Telegram bots. Avoids 409 conflicts."""
import json, os, sys, time, urllib.request, ssl, logging
import importlib.util
from pathlib import Path

env_path = Path(r'D:\WebApps\chatbot-platform\.env')
if env_path.exists():
    with open(env_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip())

PROXY = os.environ.get('TG_PROXY_URL', 'https://intellect-pro.online/tg-proxy')
ctx = ssl.create_default_context()
_UA = 'Mozilla/5.0'

ALL_BOTS = [
    ('neurophoto-bot', os.environ.get('NEUROPHOTO_BOT_TOKEN')),
    ('qualifier-bot', os.environ.get('QUALIFIER_BOT_TOKEN')),
    ('expert-unpacker-bot', os.environ.get('EXPERT_BOT_TOKEN')),
    ('procurement-bot', os.environ.get('TELEGRAM_BOT_TOKEN_PROCUREMENT')),
]

# Validate tokens
valid_bots = [(name, token) for name, token in ALL_BOTS if token]
if not valid_bots:
    print('No bot tokens configured')
    sys.exit(1)

log = logging.getLogger('all-bots')
log.setLevel(logging.INFO)
fh = logging.FileHandler(r'D:\WebApps\chatbot-platform\all_bots_poll.log', encoding='utf-8')
fh.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
log.addHandler(fh)
log.info(f'Starting poll for {len(valid_bots)} bots: {[n for n,t in valid_bots]}')
log.info(f'Proxy: {PROXY}')

# Delete webhooks for all bots
for bot_name, token in valid_bots:
    try:
        req = urllib.request.Request(f'{PROXY}/bot{token}/deleteWebhook', data=b'', headers={'User-Agent': _UA})
        urllib.request.urlopen(req, timeout=10, context=ctx)
        log.info(f'{bot_name}: webhook deleted')
    except Exception as e:
        log.error(f'{bot_name}: deleteWebhook failed: {e}')

# Load handler for each bot
def load_handler(bot_name):
    module_path = Path(r'D:\WebApps\chatbot-platform\backend') / bot_name / 'index.py'
    if not module_path.exists():
        return None
    spec = importlib.util.spec_from_file_location(bot_name, str(module_path))
    mod = importlib.util.module_from_spec(spec)
    mod_dir = str(module_path.parent)
    sys.path.insert(0, mod_dir)
    sys.path.insert(0, r'D:\WebApps\chatbot-platform\backend\shared')
    # Clear cached submodules from previous bot loads
    for dup in ('tg', 'db', 'handlers', 'neuro_config', 'exp_config', 'qual_config', 'ai', 'config', 'poll_bot', 'upload'):
        sys.modules.pop(dup, None)
    spec.loader.exec_module(mod)
    return mod.handler

handlers = {}
for bot_name, token in valid_bots:
    h = load_handler(bot_name)
    if h:
        handlers[bot_name] = h
        log.info(f'{bot_name}: handler loaded')

if not handlers:
    log.critical('No handlers loaded')
    sys.exit(1)

class Ctx:
    function_name = 'poll'
    request_id = 'poll'

last_ids = {name: 0 for name in handlers}

log.info('=== Polling started ===')
while True:
    for bot_name, token in valid_bots:
        if bot_name not in handlers:
            continue
        try:
            params = {'timeout': 2, 'allowed_updates': ['message', 'callback_query']}
            lid = last_ids[bot_name]
            if lid:
                params['offset'] = lid + 1
            data = json.dumps(params).encode('utf-8')
            req = urllib.request.Request(f'{PROXY}/bot{token}/getUpdates', data=data,
                headers={'Content-Type': 'application/json', 'User-Agent': _UA})
            with urllib.request.urlopen(req, timeout=30, context=ctx) as r:
                result = json.loads(r.read())
            if not result.get('ok'):
                log.error(f'{bot_name}: getUpdates not ok: {result}')
                time.sleep(1)
                continue
            for upd in result.get('result', []):
                uid = upd.get('update_id', 0)
                if uid <= lid:
                    continue
                last_ids[bot_name] = uid
                event = {
                    'httpMethod': 'POST', 'body': json.dumps(upd),
                    'queryStringParameters': {}, 'headers': {'Content-Type': 'application/json'},
                    'isBase64Encoded': False,
                    'requestContext': {'identity': {'sourceIp': '127.0.0.1'}}
                }
                try:
                    res = handlers[bot_name](event, Ctx())
                    log.info(f'{bot_name} update {uid}: status={res.get("statusCode", 200)}')
                except Exception as e:
                    log.error(f'{bot_name} update {uid}: {e}')
        except urllib.error.HTTPError as e:
            if e.code == 409:
                log.error(f'{bot_name}: 409 Conflict (another poller active)')
            else:
                log.error(f'{bot_name}: HTTP {e.code}')
        except Exception as e:
            log.error(f'{bot_name}: poll error: {e}')
    time.sleep(0.5)
