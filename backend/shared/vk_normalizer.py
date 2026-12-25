"""Normalize VK Callback API updates to Telegram-like format.

VK Callback API format:
{
    "type": "message_new",
    "object": {
        "message": {
            "from_id": 123,
            "peer_id": 123,
            "text": "/start",
            "id": 456,
            "date": 1234567890,
        },
        "client_info": {...}
    },
    "group_id": 789,
    "secret": "..."
}

This transforms it into Telegram-like format for bot handlers.
"""
import json
import time


def normalize_vk_update(raw_body: dict, confirmation_code: str = '') -> dict:
    event_type = raw_body.get('type', '')

    if event_type == 'confirmation':
        return {
            'update_id': 0,
            '_vk_confirmation': True,
            '_vk_confirmation_code': confirmation_code,
        }

    obj = raw_body.get('object', {})

    if event_type == 'message_new' or event_type == 'message_reply' or event_type == 'message_edit':
        return _normalize_vk_message(obj, event_type)

    if event_type == 'message_event':
        return _normalize_vk_callback(obj)

    return {'update_id': 0}


def _normalize_vk_message(obj, event_type):
    msg = obj.get('message', obj)

    from_id = msg.get('from_id', 0)
    peer_id = msg.get('peer_id', from_id)
    msg_id = msg.get('id', int(time.time() * 1000) % 1000000)
    text = msg.get('text', '') or ''
    timestamp = msg.get('date', int(time.time()))
    payload = msg.get('payload', '')

    username = ''
    first_name = _get_vk_user_name(from_id)

    tg_msg = {
        'message_id': msg_id,
        'chat': {'id': peer_id, 'type': 'private'},
        'from': {'id': from_id, 'is_bot': False, 'first_name': first_name, 'username': username},
        'date': timestamp,
    }

    if text:
        tg_msg['text'] = text

    attachments = msg.get('attachments', [])
    if attachments:
        photo_attachments = [a for a in attachments if a.get('type') == 'photo']
        if photo_attachments:
            photo_list = []
            for a in photo_attachments:
                p = a.get('photo', {})
                item = {'file_id': str(p.get('id', '')), 'file_size': 0}
                sizes = p.get('sizes', [])
                if sizes:
                    largest = max(sizes, key=lambda s: s.get('width', 0) * s.get('height', 0))
                    item['_photo_url'] = largest.get('url', '')
                photo_list.append(item)
            tg_msg['photo'] = photo_list

    if payload:
        try:
            parsed = json.loads(payload) if isinstance(payload, str) else payload
            tg_msg['_vk_payload'] = parsed
        except (json.JSONDecodeError, TypeError):
            pass

    if event_type == 'message_reply':
        if msg.get('conversation_message_id'):
            tg_msg['_is_bot_reply'] = True

    update_id = msg.get('id', int(time.time() * 1000))

    return {
        'update_id': update_id,
        'message': tg_msg,
    }


def _normalize_vk_callback(obj):
    event_id = obj.get('event_id', f'vk_cb_{int(time.time() * 1000)}')
    user_id = obj.get('user_id', 0)
    peer_id = obj.get('peer_id', user_id)
    payload_raw = obj.get('payload', '{}')
    try:
        cb_data = json.loads(payload_raw) if isinstance(payload_raw, str) else payload_raw
        if isinstance(cb_data, dict):
            cb_data = cb_data.get('callback_data', cb_data.get('data', json.dumps(cb_data)))
    except (json.JSONDecodeError, TypeError):
        cb_data = str(payload_raw)

    user_name = _get_vk_user_name(user_id)

    return {
        'update_id': int(time.time() * 1000),
        'callback_query': {
            'id': str(event_id),
            'from': {'id': user_id, 'username': '', 'first_name': user_name},
            'message': {
                'chat': {'id': peer_id, 'type': 'private'},
                'message_id': obj.get('conversation_message_id', 0),
                'text': '',
            },
            'data': str(cb_data),
        },
    }


_VK_USER_CACHE = {}


def _get_vk_user_name(user_id):
    cached = _VK_USER_CACHE.get(user_id)
    if cached:
        return cached
    return f'User{user_id}'
