"""Minimal polling for neurophoto-bot - no imports beyond stdlib + handler"""
import json, os, sys, time, urllib.request, urllib.error, ssl, importlib.util, logging
from pathlib import Path

env_path = Path(r'D:\WebApps\chatbot-platform\.env')
if env_path.exists():
    with open(env_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip())

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
log = logging.getLogger('neurophoto-poll')
fh = logging.FileHandler(r'D:\WebApps\chatbot-platform\neurophoto-poll.log', encoding='utf-8')
fh.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
log.addHandler(fh)

BOT_TOKEN = os.environ.get('NEUROPHOTO_BOT_TOKEN')
if not BOT_TOKEN:
    log.critical('NEUROPHOTO_BOT_TOKEN not set')
    sys.exit(1)

PROXY = os.environ.get('TG_PROXY_URL', 'https://intellect-pro.online/tg-proxy')
ctx = ssl.create_default_context()
_UA = 'Mozilla/5.0'

def tg_api(method, data=None):
    url = f'{PROXY}/bot{BOT_TOKEN}/{method}'
    headers = {'User-Agent': _UA}
    if data:
        payload = json.dumps(data).encode('utf-8')
        headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(url, data=payload, headers=headers)
    else:
        req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            return json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        log.error(f'tg_api {method}: {e}')
        return None

def load_handler():
    spec = importlib.util.spec_from_file_location('neurophoto_bot', r'D:\WebApps\chatbot-platform\backend\neurophoto-bot\index.py')
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, r'D:\WebApps\chatbot-platform\backend\shared')
    sys.path.insert(0, r'D:\WebApps\chatbot-platform\backend\neurophoto-bot')
    spec.loader.exec_module(mod)
    return mod.handler

class SimpleContext:
    function_name = 'neurophoto-poll'
    function_version = '1.0'
    request_id = 'poll'
    def __init__(self, rid=None):
        self.request_id = rid or f'poll-{int(time.time())}'

log.info('Loading handler...')
handler = load_handler()
log.info('Handler loaded')

log.info(f'deleteWebhook: {tg_api("deleteWebhook", {"drop_pending_updates": True})}')

last_id = 0
log.info(f'Polling via {PROXY}')
while True:
    try:
        params = {'timeout': 2, 'allowed_updates': ['message', 'callback_query']}
        if last_id:
            params['offset'] = last_id + 1
        result = tg_api('getUpdates', params)
        if not result or not result.get('ok'):
            time.sleep(2)
            continue
        for upd in result.get('result', []):
            uid = upd.get('update_id', 0)
            if uid <= last_id:
                continue
            last_id = uid
            event = {
                'httpMethod': 'POST', 'body': json.dumps(upd),
                'queryStringParameters': {}, 'headers': {'Content-Type': 'application/json'},
                'isBase64Encoded': False,
                'requestContext': {'identity': {'sourceIp': '127.0.0.1'}}
            }
            try:
                res = handler(event, SimpleContext(rid=f'poll-{uid}'))
                log.info(f'Update {uid}: status={res.get("statusCode", 200)}')
            except Exception as e:
                log.error(f'Update {uid}: {e}')
    except Exception as e:
        log.error(f'Poll loop: {e}')
        time.sleep(4)
