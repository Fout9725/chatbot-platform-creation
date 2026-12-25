"""Minimal poll_bot recreation to debug hanging."""
import json, os, sys, time, urllib.request, ssl, logging

logging.basicConfig(level=logging.DEBUG, format='%(asctime)s [%(levelname)s] %(message)s')
log = logging.getLogger('poll-test')

token = os.environ.get('NEUROPHOTO_BOT_TOKEN')
if not token:
    raise RuntimeError('NEUROPHOTO_BOT_TOKEN env var required')
ctx = ssl.create_default_context()
TAG_PROXY = os.environ.get('TG_PROXY_URL', 'https://intellect-pro.online/tg-proxy')
_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
last_update_id = 0

def tg_api(method, data=None):
    url = f'{TAG_PROXY}/bot{token}/{method}'
    headers = {'User-Agent': _UA}
    if data:
        payload = json.dumps(data).encode('utf-8')
        headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(url, data=payload, headers=headers)
    else:
        req = urllib.request.Request(url, headers=headers)
    try:
        log.debug(f'Calling {method}...')
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            result = json.loads(resp.read().decode('utf-8'))
        log.debug(f'{method} OK')
        return result
    except Exception as e:
        log.error(f'{method}: {type(e).__name__}: {e}')
        return None

log.info('Testing getUpdates loop...')
for i in range(10):
    params = {'timeout': 0, 'allowed_updates': ['message', 'callback_query']}
    if last_update_id:
        params['offset'] = last_update_id + 1
    log.info(f'Iteration {i}: calling getUpdates...')
    result = tg_api('getUpdates', params)
    if not result or not result.get('ok'):
        log.warning(f'Iteration {i}: bad result: {result}')
        time.sleep(2)
        continue
    updates = result.get('result', [])
    log.info(f'Iteration {i}: got {len(updates)} updates')
    for update in updates:
        uid = update.get('update_id', 0)
        if uid > last_update_id:
            last_update_id = uid
    time.sleep(2)
log.info('Test complete')
