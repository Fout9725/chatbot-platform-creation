"""Platform context management for multi-platform bot support.

Uses thread-local storage to maintain the current platform context
during webhook request processing. This allows bot handlers to use
the same code for Telegram, MAX, and VK without modification.
"""
import os
import sys
import threading
import json
import traceback
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path

_local = threading.local()


def set_platform(platform, bot_token, platform_data=None):
    _local.platform = platform
    _local.bot_token = bot_token
    _local.platform_data = platform_data or {}
    if platform == 'vk':
        _local.vk_group_id = (platform_data or {}).get('group_id')
        _local.vk_confirmation_code = (platform_data or {}).get('confirmation_code')


def get_platform():
    return getattr(_local, 'platform', 'telegram')


def get_bot_token():
    return getattr(_local, 'bot_token', None)


def get_platform_data():
    return getattr(_local, 'platform_data', {})


def clear_platform():
    _local.platform = 'telegram'
    _local.bot_token = None
    _local.platform_data = {}
    _local.vk_group_id = None
    _local.vk_cb_preacked = False
    _local.vk_confirmation_code = None
    _local.vk_cb_event_id = None
    _local.vk_cb_user_id = None
    _local.vk_cb_peer_id = None


def get_tg_proxy():
    return os.environ.get('TG_PROXY_URL', 'https://intellect-pro.online/tg-proxy')


def get_max_api_base():
    return os.environ.get('MAX_API_BASE', 'https://platform-api2.max.ru')


def _vk_html_to_text(html_text):
    import re
    text = re.sub(r'<b>(.*?)</b>', r'*\1*', html_text)
    text = re.sub(r'<i>(.*?)</i>', r'_\1_', html_text)
    text = re.sub(r'<code>(.*?)</code>', r'`\1`', html_text)
    text = re.sub(r'<a\s+href="(.*?)">(.*?)</a>', r'\2 (\1)', text)
    text = re.sub(r'<[^>]+>', '', text)
    return text


_MAX_METHOD_MAP = {
    'sendMessage': 'messages',
    'sendPhoto': 'messages',
    'editMessageText': 'messages',
    'editMessageReplyMarkup': 'messages',
    'sendChatAction': 'chats/{chat_id}/actions',
    'answerCallbackQuery': 'answers',
    'getFile': 'file/info',
    'upload': 'uploads',
    'me': 'me',
}


class PlatformRouter:
    def __init__(self, tg_token):
        self._tg_token = tg_token

    @property
    def platform(self):
        return get_platform()

    @property
    def token(self):
        plat = self.platform
        if plat == 'telegram':
            return self._tg_token
        return get_bot_token() or self._tg_token

    def call_api(self, method, data=None, files=None, timeout=30):
        plat = self.platform
        if plat == 'telegram':
            return self._call_tg(method, data, files, timeout)
        if plat == 'max':
            return self._call_max(method, data, timeout)
        if plat == 'vk':
            return self._call_vk(method, data, timeout)
        return self._call_tg(method, data, files, timeout)

    def _call_tg(self, method, data, files, timeout):
        proxy = get_tg_proxy()
        url = f'{proxy}/bot{self.token}/{method}'
        headers = {'User-Agent': 'Mozilla/5.0'}
        payload = None

        if files:
            boundary = f'----PlatformBoundary{id(data)}'
            body_parts = []
            if data:
                for k, v in data.items():
                    body_parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode('utf-8'))
            for field, (filename, filebytes, content_type) in files.items():
                body_parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\nContent-Type: {content_type}\r\n\r\n'.encode('utf-8'))
                body_parts.append(filebytes)
                body_parts.append(b'\r\n')
            body_parts.append(f'--{boundary}--\r\n'.encode('utf-8'))
            payload = b''.join(body_parts)
            headers['Content-Type'] = f'multipart/form-data; boundary={boundary}'
        elif data:
            payload = json.dumps(data).encode('utf-8')
            headers['Content-Type'] = 'application/json'

        req = urllib.request.Request(url, data=payload, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', errors='replace')
            err_msg = f'HTTP {e.code}: {body[:300]}'
            print(f"[TG-OUT] {method} HTTP error: {err_msg}", flush=True)
            return {'ok': False, 'error': err_msg}
        except Exception as e:
            print(f"[TG-OUT] {method} exception: {e}", flush=True)
            return {'ok': False, 'error': str(e)}

    def _call_max(self, method, data, timeout):
        base = get_max_api_base()
        max_method = _MAX_METHOD_MAP.get(method, method)
        url = f'{base}/{max_method}'
        headers = {
            'User-Agent': 'Mozilla/5.0',
            'Authorization': self.token,
            'Content-Type': 'application/json',
        }
        payload = json.dumps(data).encode('utf-8') if data else None
        req = urllib.request.Request(url, data=payload, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode('utf-8'))
                return {'ok': True, 'result': raw.get('message', raw)}
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', errors='replace')
            return {'ok': False, 'error': f'HTTP {e.code}: {body[:300]}'}
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    def _call_max_with_query(self, method, query_params, data, timeout):
        base = get_max_api_base()
        max_method = _MAX_METHOD_MAP.get(method, method)
        qs = urllib.parse.urlencode(query_params)
        url = f'{base}/{max_method}?{qs}'
        headers = {
            'User-Agent': 'Mozilla/5.0',
            'Authorization': self.token,
            'Content-Type': 'application/json',
        }
        payload = json.dumps(data).encode('utf-8') if data else None
        req = urllib.request.Request(url, data=payload, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode('utf-8'))
                return {'ok': True, 'result': raw.get('message', raw)}
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', errors='replace')
            return {'ok': False, 'error': f'HTTP {e.code}: {body[:300]}'}
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    @staticmethod
    def _vk_convert_keyboard(reply_markup):
        if not reply_markup or 'inline_keyboard' not in reply_markup:
            return None
        # VK inline keyboard limits (empirically determined):
        #   rows=1: unlimited buttons
        #   rows=2: max 6 per row, 12 total
        #   rows=3: max 4 per row, 12 total
        #   rows=4: max 2 per row, 8 total
        #   rows=5: max 2 per row, 10 total
        #   rows=6: max 1 per row, 6 total
        vk_max_rows = 6
        _per_row_limits = {1: 20, 2: 6, 3: 4, 4: 2, 5: 2, 6: 1}

        rows = reply_markup['inline_keyboard']

        # Identify navigation rows (text starting with 🏠, ❌, 🚫
        # or matching Back/Cancel/Назад/Отмена)
        import re
        nav_pattern = re.compile(
            r'^[\U0001F3E0\u274C\uD83D\uDEAB]'
            r'|^(Back|Cancel|Назад|Отмена)$', re.IGNORECASE)
        nav_rows = []
        other_rows = []
        for row in rows:
            if row and nav_pattern.match(row[0].get('text', '')):
                nav_rows.append(row)
            else:
                other_rows.append(row)

        # Reserve rows for navigation, fill rest with other rows
        free_rows = vk_max_rows - len(nav_rows)
        if free_rows < 0:
            nav_rows = nav_rows[:vk_max_rows]
            other_rows = []
            free_rows = 0
        elif free_rows < len(other_rows):
            other_rows = other_rows[:free_rows]

        # Build rows, enforcing per-row limits based on final row count
        all_rows = other_rows + nav_rows
        final_count = len(all_rows)
        per_row_limit = _per_row_limits.get(final_count, 3)

        buttons = []
        for row in all_rows:
            row_btns = []
            for btn in row[:per_row_limit]:
                label = btn.get('text', '')[:40]
                action = {'type': 'callback', 'label': label}
                if btn.get('url'):
                    action['type'] = 'open_link'
                    action['link'] = btn['url']
                else:
                    action['payload'] = json.dumps({'data': btn.get('callback_data', '')}, ensure_ascii=False)
                row_btns.append({'action': action})
            if row_btns:
                buttons.append(row_btns)

        if not buttons:
            return None

        vk_keyboard = {'inline': True, 'buttons': buttons}
        return json.dumps(vk_keyboard, ensure_ascii=False)

    def _call_vk(self, method, data, timeout):
        vk_data = (data or {}).copy()
        orig_method = method

        # Translate Telegram method names to VK
        tg2vk = {
            'sendMessage': 'messages.send',
            'sendPhoto': 'messages.send',
            'editMessageText': 'messages.edit',
            'editMessageCaption': 'messages.edit',
            'editMessageReplyMarkup': 'messages.edit',
            'answerCallbackQuery': 'messages.sendMessageEventAnswer',
            'sendChatAction': 'messages.setActivity',
            'deleteMessage': 'messages.delete',
        }
        if method in tg2vk:
            method = tg2vk[method]
        elif not method.startswith('messages.'):
            # Method not supported on VK platform (e.g. sendVideo)
            return {'ok': False, 'error': f'{orig_method} not supported on VK'}

        if method == 'messages.edit':
            # Convert Telegram chat_id → VK peer_id
            if 'chat_id' in vk_data and 'peer_id' not in vk_data:
                vk_data['peer_id'] = vk_data.pop('chat_id')
            # Convert message_id → conversation_message_id for VK
            if 'message_id' in vk_data and 'conversation_message_id' not in vk_data:
                vk_data['conversation_message_id'] = vk_data.pop('message_id')
            # Convert reply_markup → keyboard
            if 'reply_markup' in vk_data and 'keyboard' not in vk_data:
                vk_data['keyboard'] = vk_data.pop('reply_markup')

        # Convert chat_id → peer_id for messages.send and messages.delete
        if method in ('messages.send', 'messages.delete'):
            if 'chat_id' in vk_data and 'peer_id' not in vk_data:
                vk_data['peer_id'] = vk_data.pop('chat_id')
            if 'chat_id' in vk_data:
                del vk_data['chat_id']

        # Convert message_id → message_ids (comma-separated) for messages.delete
        if method == 'messages.delete':
            if 'message_id' in vk_data and 'message_ids' not in vk_data:
                vk_data['message_ids'] = str(vk_data.pop('message_id'))
            if 'message_id' in vk_data:
                del vk_data['message_id']

        # Convert keyboard if present (support both 'keyboard' and 'reply_markup' keys)
        keyboard_raw = vk_data.pop('keyboard', None)
        if keyboard_raw is None:
            keyboard_raw = vk_data.pop('reply_markup', None)
        if keyboard_raw:
            # Accept both dict and JSON string
            if isinstance(keyboard_raw, str):
                try:
                    keyboard_raw = json.loads(keyboard_raw)
                except (json.JSONDecodeError, ValueError):
                    keyboard_raw = None
            if keyboard_raw:
                vk_keyboard = self._vk_convert_keyboard(keyboard_raw)
                if vk_keyboard:
                    vk_data['keyboard'] = vk_keyboard

        # VK API uses 'message', not 'text' or 'caption' (Telegram convention)
        if 'text' in vk_data and 'message' not in vk_data:
            vk_data['message'] = vk_data.pop('text')
        if 'caption' in vk_data and 'message' not in vk_data:
            vk_data['message'] = vk_data.pop('caption')

        # Strip HTML tags for VK (VK doesn't support HTML formatting)
        if 'message' in vk_data:
            vk_data['message'] = _vk_html_to_text(vk_data['message'])

        # Handle photo URL for VK (download + upload to VK servers)
        photo_url = vk_data.pop('photo', None)
        if photo_url and method == 'messages.send':
            print(f"[VK-API] uploading photo from {photo_url[:80]}", flush=True)
            peer_id = vk_data.get('peer_id') or vk_data.get('chat_id')
            photo_bytes = None
            # Try local cache first (images saved during generation)
            try:
                import hashlib
                script_dir = Path(__file__).parent.parent.parent
                cache_dir = script_dir / 'static' / 'neurophoto'
                cache_map_path = cache_dir / '_cache_map.json'
                if cache_map_path.is_file():
                    mapping = json.loads(cache_map_path.read_text())
                    url_hash = hashlib.md5(photo_url.encode()).hexdigest()
                    local_name = mapping.get(url_hash)
                    if local_name:
                        local_path = cache_dir / local_name
                        if local_path.is_file():
                            photo_bytes = local_path.read_bytes()
                            print(f"[VK-API] loaded from cache: {local_path.name} ({len(photo_bytes)} bytes)", flush=True)
            except Exception:
                pass
            if photo_bytes is None:
                try:
                    req = urllib.request.Request(photo_url, headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req, timeout=30) as resp:
                        photo_bytes = resp.read()
                    print(f"[VK-API] downloaded {len(photo_bytes)} bytes", flush=True)
                except Exception as e:
                    print(f"[VK-API] photo download failed: {e}", flush=True)
            if photo_bytes and peer_id:
                try:
                    upload_server = self._call_vk_photo_upload_server(peer_id)
                    if upload_server.get('ok'):
                        upload_url = upload_server['result'].get('upload_url', '')
                        if upload_url:
                            uploaded = self._vk_do_upload(upload_url, photo_bytes, 'photo.jpg')
                            if uploaded.get('ok'):
                                saved = self._vk_save_photo(uploaded['result'])
                                if saved.get('ok'):
                                    vk_data['attachment'] = saved['result']
                                    print(f"[VK-API] photo uploaded, attachment={saved['result']}", flush=True)
                except Exception as e:
                    print(f"[VK-API] photo upload to VK failed: {e}", flush=True)
            if not vk_data.get('attachment') and photo_bytes is None:
                # No photo available — skip, message text only (no URL fallback)
                pass

        # Strip Telegram-specific fields that VK doesn't understand
        for tg_field in ('parse_mode', 'caption', 'reply_markup',):
            vk_data.pop(tg_field, None)

        # VK requires random_id for messages.send (idempotency key)
        if method == 'messages.send' and 'random_id' not in vk_data:
            import random
            vk_data['random_id'] = random.randint(1, 2**31)

        vk_data['access_token'] = self.token
        vk_data['v'] = vk_data.get('v', '5.199')

        api_url = f'https://api.vk.com/method/{method}'
        payload = urllib.parse.urlencode(vk_data).encode('utf-8') if vk_data else None

        headers = {
            'User-Agent': 'Mozilla/5.0',
            'Content-Type': 'application/x-www-form-urlencoded',
        }
        req = urllib.request.Request(api_url, data=payload, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode('utf-8'))
                if raw.get('error'):
                    err = raw['error'].get('error_msg', str(raw['error']))
                    print(f"[VK-API] {method} error: {err[:200]}", flush=True)
                    return {'ok': False, 'error': err}
                return {'ok': True, 'result': raw.get('response', raw)}
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', errors='replace')
            print(f"[VK-API] {method} HTTP {e.code}: {body[:200]}", flush=True)
            return {'ok': False, 'error': f'HTTP {e.code}: {body[:300]}'}
        except Exception as e:
            print(f"[VK-API] {method} exception: {e}", flush=True)
            return {'ok': False, 'error': str(e)}

    def send_message(self, chat_id, text, parse_mode='HTML', reply_markup=None, **kwargs):
        plat = self.platform
        if plat == 'telegram':
            d = {'chat_id': chat_id, 'text': text, 'parse_mode': parse_mode}
            if reply_markup:
                d['reply_markup'] = reply_markup
            d.update(kwargs)
            return self.call_api('sendMessage', d)
        if plat == 'max':
            body = {'text': text, 'format': 'html'}
            attachments = []
            if reply_markup and 'inline_keyboard' in reply_markup:
                buttons = []
                for row in reply_markup['inline_keyboard']:
                    row_btns = []
                    for btn in row:
                        cb_data = btn.get('callback_data', btn.get('text', ''))
                        row_btns.append({
                            'type': 'callback',
                            'text': btn.get('text', ''),
                            'payload': cb_data,
                        })
                    buttons.append(row_btns)
                if buttons:
                    attachments.append({
                        'type': 'inline_keyboard',
                        'payload': {'buttons': buttons},
                    })
            if attachments:
                body['attachments'] = attachments
            query = {}
            if isinstance(chat_id, int) and chat_id > 0:
                query['user_id'] = chat_id
            else:
                query['chat_id'] = chat_id
            return self._call_max_with_query('sendMessage', query, body, timeout=30)
        if plat == 'vk':
            peer_id = chat_id
            d = {'peer_id': peer_id, 'message': text, 'random_id': 0}
            if parse_mode == 'HTML':
                d['message'] = _vk_html_to_text(text)
            # Always append restart inline button for VK
            restart_row = [{"text": "🔄 Заново", "callback_data": "restart"}]
            if reply_markup and 'inline_keyboard' in reply_markup:
                reply_markup['inline_keyboard'].append(restart_row)
            else:
                reply_markup = {"inline_keyboard": [restart_row]}
            if reply_markup:
                d['keyboard'] = reply_markup
            d.update(kwargs)
            return self.call_api('messages.send', d)
        return self.call_api('sendMessage', {'chat_id': chat_id, 'text': text, 'parse_mode': parse_mode})

    def edit_message(self, chat_id, msg_id, text, reply_markup=None, parse_mode='HTML'):
        plat = self.platform
        if plat == 'telegram':
            d = {'chat_id': chat_id, 'message_id': msg_id, 'text': text, 'parse_mode': parse_mode}
            if reply_markup:
                d['reply_markup'] = reply_markup
            return self.call_api('editMessageText', d)
        if plat == 'max':
            body = {'text': text, 'format': 'html'}
            if reply_markup and 'inline_keyboard' in reply_markup:
                buttons = []
                for row in reply_markup['inline_keyboard']:
                    row_btns = []
                    for btn in row:
                        cb_data = btn.get('callback_data', btn.get('text', ''))
                        row_btns.append({
                            'type': 'callback',
                            'text': btn.get('text', ''),
                            'payload': cb_data,
                        })
                    buttons.append(row_btns)
                if buttons:
                    body['attachments'] = [{
                        'type': 'inline_keyboard',
                        'payload': {'buttons': buttons},
                    }]
            return self._call_max_with_query('editMessageText', {'message_id': msg_id}, body, timeout=30)
        if plat == 'vk':
            d = {'peer_id': chat_id, 'conversation_message_id': msg_id, 'message': _vk_html_to_text(text)}
            if reply_markup and 'inline_keyboard' in reply_markup:
                d['keyboard'] = reply_markup
            return self.call_api('messages.edit', d)
        return {'ok': False, 'error': f'edit_message not supported on {plat}'}

    def answer_callback(self, cb_id, text=None, alert=False):
        plat = self.platform
        if plat == 'telegram':
            d = {'callback_query_id': cb_id}
            if text:
                d['text'] = text
                d['show_alert'] = alert
            return self.call_api('answerCallbackQuery', d)
        if plat == 'max':
            d = {'query_id': cb_id}
            if text:
                d['text'] = text
            return self.call_api('answerCallbackQuery', d)
        if plat == 'vk':
            # VK API sendMessageEventAnswer returns "invalid event_id" for all
            # events when using a group token (current limitation). Skip entirely.
            return {'ok': True, 'description': 'vk answer skipped (api limitation)'}
        return {'ok': False, 'error': f'answer_callback not supported on {plat}'}

    def send_chat_action(self, chat_id, action='typing'):
        plat = self.platform
        if plat == 'telegram':
            return self.call_api('sendChatAction', {'chat_id': chat_id, 'action': action})
        return {'ok': False, 'error': f'send_chat_action not supported on {plat}'}

    def send_photo(self, chat_id, photo_bytes, caption='', reply_markup=None, filename='photo.png'):
        plat = self.platform
        if plat == 'telegram':
            return self._send_tg_photo(chat_id, photo_bytes, caption, reply_markup, filename)
        if plat == 'max':
            return self._send_max_photo(chat_id, photo_bytes, caption, reply_markup, filename)
        if plat == 'vk':
            return self._send_vk_photo(chat_id, photo_bytes, caption, reply_markup, filename)
        return {'ok': False, 'error': f'send_photo not supported on {plat}'}

    def _send_tg_photo(self, chat_id, photo_bytes, caption, reply_markup, filename):
        boundary = f'----PlatformBoundary{id(photo_bytes)}'
        enc = 'utf-8'
        if caption:
            caption = caption.encode(enc, errors='replace').decode(enc)
        body = b''
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'.encode(enc)
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="{filename}"\r\nContent-Type: image/png\r\n\r\n'.encode(enc)
        body += photo_bytes
        body += b'\r\n'
        if caption:
            body += f'--{boundary}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n{caption}\r\n'.encode(enc)
            body += f'--{boundary}\r\nContent-Disposition: form-data; name="parse_mode"\r\n\r\nHTML\r\n'.encode(enc)
        if reply_markup:
            body += f'--{boundary}\r\nContent-Disposition: form-data; name="reply_markup"\r\n\r\n{json.dumps(reply_markup, ensure_ascii=False)}\r\n'.encode(enc)
        body += f'--{boundary}--\r\n'.encode(enc)

        proxy = get_tg_proxy()
        hdrs = {'User-Agent': 'Mozilla/5.0', 'Content-Type': f'multipart/form-data; boundary={boundary}'}
        url = f'{proxy}/bot{self.token}/sendPhoto'
        req = urllib.request.Request(url, data=body, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode(enc))
        except Exception as e:
            return {'ok': False, 'error': str(e)}

    def _send_max_photo(self, chat_id, photo_bytes, caption, reply_markup, filename):
        base = get_max_api_base()
        headers = {
            'User-Agent': 'Mozilla/5.0',
            'Authorization': self.token,
        }
        boundary = f'----MaxUpload{id(photo_bytes)}'
        body = b''
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: image/png\r\n\r\n'.encode('utf-8')
        body += photo_bytes
        body += f'\r\n--{boundary}--\r\n'.encode('utf-8')
        headers['Content-Type'] = f'multipart/form-data; boundary={boundary}'
        try:
            req = urllib.request.Request(f'{base}/uploads', data=body, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as resp:
                upload_result = json.loads(resp.read().decode('utf-8'))
        except Exception as e:
            return {'ok': False, 'error': f'upload failed: {e}'}

        token = upload_result.get('token', '')
        if not token:
            return {'ok': False, 'error': 'no token from upload'}

        msg_body = {'text': caption or '', 'format': 'html' if caption else None}
        msg_body['attachments'] = [{'type': 'image', 'payload': {'token': token}}]

        if reply_markup and 'inline_keyboard' in reply_markup:
            buttons = []
            for row in reply_markup['inline_keyboard']:
                row_btns = []
                for btn in row:
                    cb_data = btn.get('callback_data', btn.get('text', ''))
                    row_btns.append({'type': 'callback', 'text': btn.get('text', ''), 'payload': cb_data})
                buttons.append(row_btns)
            if buttons:
                msg_body['attachments'].append({
                    'type': 'inline_keyboard',
                    'payload': {'buttons': buttons},
                })

        query = {}
        if isinstance(chat_id, int) and chat_id > 0:
            query['user_id'] = chat_id
        else:
            query['chat_id'] = chat_id
        return self._call_max_with_query('sendPhoto', query, msg_body, timeout=60)

    def _send_vk_photo(self, chat_id, photo_bytes, caption, reply_markup, filename):
        result = self._vk_photo_pipeline(chat_id, photo_bytes, caption, reply_markup, filename)
        if result.get('ok'):
            return result
        # Retry once
        print(f"[VK-API] photo send failed, retrying once... error={result.get('error', '?')[:100]}", flush=True)
        import time as _time
        _time.sleep(1)
        result2 = self._vk_photo_pipeline(chat_id, photo_bytes, caption, reply_markup, filename)
        if not result2.get('ok'):
            print(f"[VK-API] photo send retry also failed: {result2.get('error', '?')[:100]}", flush=True)
        return result2

    def _vk_photo_pipeline(self, chat_id, photo_bytes, caption, reply_markup, filename):
        upload_server = self._call_vk_photo_upload_server(chat_id)
        if not upload_server.get('ok'):
            return upload_server
        upload_url = upload_server['result'].get('upload_url', '')
        if not upload_url:
            return {'ok': False, 'error': 'no upload_url from VK'}
        uploaded = self._vk_do_upload(upload_url, photo_bytes, filename)
        if not uploaded.get('ok'):
            return uploaded
        saved = self._vk_save_photo(uploaded['result'])
        if not saved.get('ok'):
            return saved
        attachment = saved['result']
        import random
        d = {'peer_id': chat_id, 'message': caption or '', 'random_id': random.randint(1, 2**31), 'attachment': attachment}
        if reply_markup and 'inline_keyboard' in reply_markup:
            d['keyboard'] = reply_markup
        return self.call_api('messages.send', d)

    def _call_vk_photo_upload_server(self, chat_id):
        vk_data = {'access_token': self.token, 'v': '5.199', 'peer_id': chat_id}
        payload = urllib.parse.urlencode(vk_data).encode('utf-8')
        hdrs = {'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/x-www-form-urlencoded'}
        try:
            req = urllib.request.Request('https://api.vk.com/method/photos.getMessagesUploadServer', data=payload, headers=hdrs)
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = json.loads(resp.read().decode('utf-8'))
                if raw.get('error'):
                    err = raw['error'].get('error_msg', str(raw['error']))
                    print(f"[VK-API] getMessagesUploadServer error: {err[:200]}", flush=True)
                    return {'ok': False, 'error': err}
                upload_url = raw.get('response', {}).get('upload_url', '')
                print(f"[VK-API] getMessagesUploadServer OK, upload_url={upload_url[:60] if upload_url else 'EMPTY'}", flush=True)
                return {'ok': True, 'result': raw.get('response', {})}
        except Exception as e:
            print(f"[VK-API] getMessagesUploadServer exception: {e}", flush=True)
            return {'ok': False, 'error': f'get upload server failed: {e}'}

    def _vk_do_upload(self, upload_url, photo_bytes, filename):
        boundary = f'----VkPhoto{id(photo_bytes)}'
        body = b''
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="{filename}"\r\nContent-Type: image/png\r\n\r\n'.encode('utf-8')
        body += photo_bytes
        body += f'\r\n--{boundary}--\r\n'.encode('utf-8')
        hdrs = {'User-Agent': 'Mozilla/5.0', 'Content-Type': f'multipart/form-data; boundary={boundary}'}
        try:
            req = urllib.request.Request(upload_url, data=body, headers=hdrs)
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = json.loads(resp.read().decode('utf-8'))
                if 'photo' not in raw:
                    print(f"[VK-API] photo upload result missing 'photo': {str(raw)[:200]}", flush=True)
                return {'ok': True, 'result': raw}
        except Exception as e:
            print(f"[VK-API] photo upload failed: {e}", flush=True)
            return {'ok': False, 'error': f'vk upload failed: {e}'}

    def _vk_save_photo(self, upload_result):
        server = upload_result.get('server', '')
        photo = upload_result.get('photo', '')
        vhash = upload_result.get('hash', '')
        if not server or not photo or not vhash:
            print(f"[VK-API] savePhoto missing fields: server={bool(server)} photo={bool(photo)} hash={bool(vhash)}", flush=True)
            return {'ok': False, 'error': 'upload result missing server/photo/hash'}
        vk_data = {
            'access_token': self.token,
            'v': '5.199',
            'server': server,
            'photo': photo,
            'hash': vhash,
        }
        payload = urllib.parse.urlencode(vk_data).encode('utf-8')
        hdrs = {'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/x-www-form-urlencoded'}
        try:
            req = urllib.request.Request('https://api.vk.com/method/photos.saveMessagesPhoto', data=payload, headers=hdrs)
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = json.loads(resp.read().decode('utf-8'))
                if raw.get('error'):
                    err = raw['error'].get('error_msg', str(raw['error']))
                    print(f"[VK-API] saveMessagesPhoto error: {err[:200]}", flush=True)
                    return {'ok': False, 'error': err}
                items = raw.get('response', [])
                if not items:
                    print(f"[VK-API] saveMessagesPhoto returned empty response", flush=True)
                    return {'ok': False, 'error': 'no saved photo'}
                p = items[0]
                owner_id = p.get('owner_id', '')
                pid = p.get('id', '')
                access_key = p.get('access_key', '')
                attach = f'photo{owner_id}_{pid}'
                if access_key:
                    attach += f'_{access_key}'
                print(f"[VK-API] saveMessagesPhoto OK, attachment={attach}", flush=True)
                return {'ok': True, 'result': attach}
        except Exception as e:
            return {'ok': False, 'error': f'vk save photo failed: {e}'}
