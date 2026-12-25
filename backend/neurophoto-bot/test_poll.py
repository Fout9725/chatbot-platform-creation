import urllib.request, json, ssl, time, logging, os

logging.basicConfig(level=logging.INFO)
log = logging.getLogger('test')

token = os.environ.get('NEUROPHOTO_BOT_TOKEN')
if not token:
    raise RuntimeError('NEUROPHOTO_BOT_TOKEN env var required')
ctx = ssl.create_default_context()
proxy = os.environ.get('TG_PROXY_URL', 'https://intellect-pro.online/tg-proxy')
url = f'{proxy}/bot{token}/getUpdates'
data = json.dumps({'timeout': 0, 'allowed_updates': ['message', 'callback_query']}).encode()
headers = {'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'}

for i in range(5):
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        r = urllib.request.urlopen(req, timeout=15, context=ctx)
        body = json.loads(r.read())
        log.info(f'Attempt {i}: ok={body.get("ok")}, updates={len(body.get("result",[]))}')
    except Exception as e:
        log.error(f'Attempt {i}: {e}')
    time.sleep(2)

log.info('Test complete')
