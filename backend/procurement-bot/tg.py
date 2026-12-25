"""Telegram API wrapper with multi-platform support for procurement-bot."""
import os
from tg_proxy import TG_PROXY
from bot_helpers import BotAPI

BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN_PROCUREMENT', '') or os.environ.get('PROCUREMENT_BOT_TOKEN', '')
_api = BotAPI(BOT_TOKEN)


def send_msg(chat_id, text, reply_markup=None):
    return _api.send_msg(chat_id, text, reply_markup=reply_markup)


def call(method, data=None, timeout=30):
    return _api.call(method, data, timeout=timeout)
