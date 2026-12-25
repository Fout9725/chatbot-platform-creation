"""Normalize MAX Bot API webhook updates to Telegram-like format.

MAX API sends Update objects via webhook (POST /subscriptions):
{
    "update_type": "message_created",
    "timestamp": 1737500130100,
    "chat_id": 12345,
    "user": {
        "user_id": 67890,
        "first_name": "Иван",
        "last_name": "Иванов",
        "username": "ivanov",
        "is_bot": false
    },
    "message": {
        "sender": {...},
        "recipient": {...},
        "timestamp": 1737500130100,
        "body": {
            "text": "/start",
            "attachments": [...]
        }
    }
}

For callback:
{
    "update_type": "message_callback",
    "timestamp": 1737500130100,
    "chat_id": 12345,
    "user": {...},
    "message": {
        "body": {
            "attachments": [{"payload": {"callback_data": "..."}}]
        }
    }
}
"""
import json
import time


def normalize_max_update(raw_body: dict) -> dict:
    update_type = raw_body.get('update_type', '')
    chat_id = raw_body.get('chat_id', 0)
    user_data = raw_body.get('user', {}) or {}
    timestamp = raw_body.get('timestamp', int(time.time() * 1000))

    tid = user_data.get('user_id', chat_id)
    username = user_data.get('username', '') or ''
    first_name = user_data.get('first_name', '')
    last_name = user_data.get('last_name', '')
    if last_name:
        first_name = f'{first_name} {last_name}'.strip()

    if update_type == 'message_created' or update_type == 'message_edited':
        return _normalize_message(raw_body, chat_id, tid, username, first_name, timestamp)

    if update_type == 'message_callback':
        return _normalize_callback(raw_body, chat_id, tid, username, first_name)

    if update_type == 'bot_started':
        return _normalize_start(raw_body, chat_id, tid, username, first_name, timestamp)

    if update_type == 'confirmation' or raw_body.get('type') == 'confirmation':
        return {'update_id': 0, '_max_confirmation': True}

    return {'update_id': 0}


def _normalize_message(raw, chat_id, tid, username, first_name, timestamp):
    msg_obj = raw.get('message', {}) or {}
    body = msg_obj.get('body', {}) or {}
    text = body.get('text', '') or ''
    msg_id = msg_obj.get('id', int(time.time() * 1000) % 1000000)

    ts_sec = timestamp // 1000 if timestamp > 10**10 else timestamp

    tg_msg = {
        'message_id': msg_id,
        'chat': {'id': chat_id, 'type': 'private'},
        'from': {'id': tid, 'is_bot': False, 'first_name': first_name, 'username': username},
        'date': ts_sec,
    }
    if text:
        tg_msg['text'] = text

    attachments = body.get('attachments', []) or []
    for at in attachments:
        at_type = at.get('type', '')
        payload = at.get('payload', {}) or {}
        if at_type == 'contact':
            tg_msg['_contact'] = payload
            tg_msg['contact'] = {'phone_number': payload.get('vcf_info', ''), 'first_name': first_name}
        elif at_type == 'location':
            tg_msg['location'] = payload
        elif at_type == 'image':
            tg_msg['photo'] = [{'file_id': payload.get('token', payload.get('url', '')), 'file_size': 0}]

    update_id = msg_id

    if raw.get('update_type') == 'message_edited':
        tg_msg['_edited'] = True

    return {'update_id': update_id, 'message': tg_msg}


def _normalize_callback(raw, chat_id, tid, username, first_name):
    msg_obj = raw.get('message', {}) or {}
    body = msg_obj.get('body', {}) or {}
    attachments = body.get('attachments', []) or []

    cb_data = ''
    query_id = str(raw.get('query_id', raw.get('timestamp', int(time.time() * 1000))))
    for at in attachments:
        if at.get('type') == 'inline_keyboard':
            continue
        payload = at.get('payload', {}) or {}
        cb_data = payload.get('callback_data', payload.get('text', ''))
        query_id = payload.get('query_id', query_id)

    msg_id = msg_obj.get('id', 0)

    return {
        'update_id': int(time.time() * 1000),
        'callback_query': {
            'id': str(query_id),
            'from': {'id': tid, 'username': username, 'first_name': first_name},
            'message': {
                'chat': {'id': chat_id, 'type': 'private'},
                'message_id': msg_id,
                'text': body.get('text', ''),
            },
            'data': str(cb_data),
        },
    }


def _normalize_start(raw, chat_id, tid, username, first_name, timestamp):
    ts_sec = timestamp // 1000 if timestamp > 10**10 else timestamp
    msg_id = int(time.time() * 1000) % 1000000
    return {
        'update_id': msg_id,
        'message': {
            'message_id': msg_id,
            'chat': {'id': chat_id, 'type': 'private'},
            'from': {'id': tid, 'is_bot': False, 'first_name': first_name, 'username': username},
            'date': ts_sec,
            'text': '/start',
        },
    }
