import json
import ssl
import urllib.request
import urllib.parse
from exp_config import BOT_TOKEN
from tg_proxy import TG_PROXY
from bot_helpers import BotAPI

_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
ctx = ssl.create_default_context()

_api = BotAPI(BOT_TOKEN)
send_msg = _api.send_msg
send_long_msg = _api.send_long_msg


def send_buttons(chat_id, text, buttons, parse_mode='HTML'):
    payload = {
        'chat_id': chat_id,
        'text': text,
        'parse_mode': parse_mode,
        'reply_markup': json.dumps({'inline_keyboard': buttons})
    }
    return _api.call('sendMessage', payload)


def send_video(chat_id, video, caption=None):
    payload = {'chat_id': chat_id, 'video': video}
    if caption:
        payload['caption'] = caption
        payload['parse_mode'] = 'HTML'
    return _api.call('sendVideo', payload, timeout=60)


def get_yandex_download_url(public_url):
    try:
        api_url = (
            'https://cloud-api.yandex.net/v1/disk/public/resources/download'
            f'?public_key={urllib.parse.quote(public_url, safe="")}'
        )
        req = urllib.request.Request(api_url, headers={'User-Agent': _UA})
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            data = json.loads(resp.read())
            return data.get('href')
    except Exception as e:
        print(f'[YANDEX] Failed to get download URL: {e}')
        return None
