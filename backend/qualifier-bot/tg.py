"""Telegram API wrapper with multi-platform support for qualifier-bot."""
import os
from tg_proxy import TG_PROXY
from bot_helpers import BotAPI

BOT_TOKEN = os.environ.get('QUALIFIER_BOT_TOKEN', '')

_api = BotAPI(BOT_TOKEN)


def send_message(chat_id, text, reply_markup=None):
    return _api.send_msg(chat_id, text, reply_markup=reply_markup)


def send_message_inline(chat_id, text, buttons):
    from qual_config import REVERSE_CALLBACK_MAP
    keyboard = []
    for btn in buttons:
        if isinstance(btn, dict):
            keyboard.append([btn])
        else:
            cb_key = REVERSE_CALLBACK_MAP.get(btn, btn[:64])
            keyboard.append([{"text": btn, "callback_data": cb_key}])
    reply_markup = {"inline_keyboard": keyboard}
    return send_message(chat_id, text, reply_markup)


def send_message_contact_keyboard(chat_id, text):
    reply_markup = {
        "keyboard": [[{"text": "📱 Отправить контакт", "request_contact": True}]],
        "resize_keyboard": True,
        "one_time_keyboard": True,
    }
    return send_message(chat_id, text, reply_markup)


def remove_keyboard(chat_id, text):
    return send_message(chat_id, text, {"remove_keyboard": True})


def send_video(chat_id, video, caption=None, reply_markup=None):
    payload = {"chat_id": chat_id, "video": video}
    if caption:
        payload["caption"] = caption
        payload["parse_mode"] = "HTML"
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return _api.call('sendVideo', payload)


def answer_callback(callback_query_id):
    return _api.answer_cb(callback_query_id)
