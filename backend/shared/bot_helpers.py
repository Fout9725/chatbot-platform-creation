"""Shared Telegram Bot API helpers with multi-platform support. Initialize with bot token."""
import json
import urllib.request
import urllib.error
from tg_proxy import TG_PROXY
from platform_context import PlatformRouter

_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'


class BotAPI:
    def __init__(self, bot_token: str):
        self.token = bot_token
        self.base = f'{TG_PROXY}/bot{bot_token}'
        self._router = PlatformRouter(bot_token)

    def call(self, method: str, data: dict = None, timeout: int = 30):
        return self._router.call_api(method, data, timeout=timeout)

    def send_msg(self, chat_id, text, parse_mode='HTML', reply_markup=None):
        return self._router.send_message(chat_id, text, parse_mode=parse_mode, reply_markup=reply_markup)

    def answer_cb(self, cb_id, text=None, alert=False):
        return self._router.answer_callback(cb_id, text=text, alert=alert)

    def edit_msg(self, chat_id, msg_id, text, reply_markup=None, parse_mode='HTML'):
        return self._router.edit_message(chat_id, msg_id, text, reply_markup=reply_markup, parse_mode=parse_mode)

    def chat_action(self, chat_id, action='upload_photo'):
        return self._router.send_chat_action(chat_id, action=action)

    def send_photo(self, chat_id, photo_bytes, caption='', reply_markup=None, filename='photo.png'):
        return self._router.send_photo(chat_id, photo_bytes, caption, reply_markup, filename)

    def send_long_msg(self, chat_id, text, parse_mode=None):
        max_len = 4000
        if len(text) <= max_len:
            return self.send_msg(chat_id, text, parse_mode)
        parts = []
        while text:
            if len(text) <= max_len:
                parts.append(text)
                break
            split_pos = text.rfind('\n', 0, max_len)
            if split_pos == -1:
                split_pos = max_len
            parts.append(text[:split_pos])
            text = text[split_pos:].lstrip('\n')
        for part in parts:
            self.send_msg(chat_id, part, parse_mode)
