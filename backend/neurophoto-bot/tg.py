"""Telegram API wrapper with multi-platform support."""
import json
import time
import urllib.request
from neuro_config import BOT_TOKEN
from tg_proxy import TG_PROXY
from bot_helpers import BotAPI

_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'

_api = BotAPI(BOT_TOKEN)
tg = _api.call
send_msg = _api.send_msg
answer_cb = _api.answer_cb
edit_msg = _api.edit_msg
chat_action = _api.chat_action


def send_photo_url(chat_id, photo_url, caption='', reply_markup=None):
    d = {'chat_id': chat_id, 'photo': photo_url}
    if caption:
        d['caption'] = caption
        d['parse_mode'] = 'HTML'
    if reply_markup:
        d['reply_markup'] = reply_markup
    return tg('sendPhoto', d)


def send_photo_bytes(chat_id, img_bytes, caption='', reply_markup=None):
    return _api.send_photo(chat_id, img_bytes, caption=caption, reply_markup=reply_markup)


def download_tg_file(file_id):
    r = tg('getFile', {'file_id': file_id})
    if not r.get('ok'):
        return None
    fp = r['result']['file_path']
    url = f'{TG_PROXY}/file/bot{BOT_TOKEN}/{fp}'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': _UA})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.read()
    except Exception:
        return None


def download_url(url):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': _UA})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.read()
    except Exception:
        return None


def get_file_url(file_id):
    r = tg('getFile', {'file_id': file_id})
    if not r.get('ok'):
        return None
    fp = r['result']['file_path']
    return f'{TG_PROXY}/file/bot{BOT_TOKEN}/{fp}'


def edit_reply_markup(chat_id, msg_id, reply_markup=None):
    d = {'chat_id': chat_id, 'message_id': msg_id}
    if reply_markup:
        d['reply_markup'] = reply_markup
    return tg('editMessageReplyMarkup', d)


def delete_msg(chat_id, msg_id):
    return tg('deleteMessage', {'chat_id': chat_id, 'message_id': msg_id})
