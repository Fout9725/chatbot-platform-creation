"""Бот Нейрофотосессия PRO — генерация и редактирование фото через AI-модели + AI-промтер
Рефакторинг: исправлены баги безопасности, добавлен upscale, inpainting, вариации, стили, галерея.
"""
import json
import os
import sys
import time
import traceback
from neuro_config import CORS, MODELS, SCHEMA
from db import (
    get_db, is_update_processed, mark_update_processed, get_user,
    remaining, set_original_photo, get_last_generation,
    create_media_group_hash
)
from tg import tg, send_msg, get_file_url, download_tg_file, download_url
from upload import upload_photo, compress_photo
from handlers import (
    is_admin, handle_message, handle_callback, no_balance_text,
    current_model_text, build_pricing_text,
    set_session, set_session_field, set_session_album,
    save_album_photo, get_album_photos,
    do_generate, run_generate_inline
)
from keyboards import (
    start_keyboard, model_keyboard, text_model_keyboard,
    img_model_keyboard, prompt_keyboard, buy_keyboard, ratio_keyboard
)


def ok(data=None):
    return {'statusCode': 200, 'headers': CORS, 'body': json.dumps(data or {'ok': True})}


def setup_bot_commands():
    tg('setMyCommands', {
        'commands': [
            {'command': 'start', 'description': '🚀 Запустить бота'},
            {'command': 'model', 'description': '🎨 Выбрать модель'},
            {'command': 'prompt', 'description': '✨ AI-генератор промптов'},
            {'command': 'balance', 'description': '💰 Мой баланс'},
            {'command': 'pricing', 'description': '💎 Тарифы'},
            {'command': 'buy', 'description': '💳 Пополнить баланс'},
            {'command': 'gallery', 'description': '🖼 Галерея работ'},
            {'command': 'admin', 'description': '👑 Админ-панель'},
            {'command': 'admin_password', 'description': '🔑 Просмотр/смена пароля админа'},
            {'command': 'help', 'description': '📖 Инструкция'},
        ]
    })


def handler(event, context):
    if event.get('httpMethod') == 'OPTIONS':
        return {'statusCode': 200, 'headers': CORS, 'body': ''}

    if event.get('httpMethod') == 'GET':
        qs = event.get('queryStringParameters') or {}
        if qs.get('setup') == 'menu':
            setup_bot_commands()
            return ok({'status': 'ok', 'commands_set': True})
        return ok({'status': 'ok', 'bot': 'neurophoto-pro', 'models': list(MODELS.keys())})

    body = json.loads(event.get('body', '{}'))

    if body.get('_internal') == 'generate':
        chat_id = body['chat_id']
        tid = body['tid']
        prompt = body['prompt']
        model_key = body['model_key']
        cdn_urls = body.get('cdn_urls', [])
        conn = get_db()
        try:
            run_generate_inline(conn, chat_id, tid, prompt, model_key,
                                photo_cdn_urls=cdn_urls if cdn_urls else None)
        finally:
            conn.close()
        return ok()

    update_id = body.get('update_id')

    try:
        conn = get_db()
    except Exception as e:
        print(f"[NEURO] get_db() failed: {e}", flush=True)
        try:
            chat_id = body.get('message', {}).get('chat', {}).get('id')
            print(f"[NEURO] get_db failed, chat_id={chat_id}", flush=True)
            if chat_id:
                send_msg(chat_id, '⚠️ Бот временно недоступен. Попробуйте через минуту.')
        except Exception as e2:
            print(f"[NEURO] send_msg after db fail also failed: {e2}", flush=True)
        return ok({'ok': True, 'error': str(e)})

    print(f"[NEURO] processing update {body.get('update_id')} from chat {body.get('message', {}).get('chat', {}).get('id')}", flush=True)
    try:
        callback = body.get('callback_query')
        if callback:
            callback_id = callback.get('id')
            if callback_id:
                is_numeric = str(callback_id).lstrip('-').isdigit()
                if is_numeric:
                    if is_update_processed(conn, callback_id):
                        return ok()
                    mark_update_processed(conn, callback_id)
                else:
                    # VK event_id is UUID — dedup via DB (persists across restarts)
                    if is_update_processed(conn, callback_id):
                        return ok()
                    mark_update_processed(conn, callback_id)
            return handle_callback(callback)

        message = body.get('message')
        if not message:
            return ok()
        if message.get('_is_bot_reply'):
            return ok()

        chat_id = message['chat']['id']
        tid = message['from']['id']
        uname = message['from'].get('username', '')
        fname = message['from'].get('first_name', 'User')
        text = message.get('text', '').strip()

        if update_id and str(update_id).lstrip('-').isdigit():
            if is_update_processed(conn, update_id):
                return ok()
            mark_update_processed(conn, update_id)

        media_group_id = message.get('media_group_id')
        if media_group_id:
            photos = message.get('photo', [])
            if photos:
                largest = max(photos, key=lambda p: p.get('file_size', 0))
                photo_data = download_tg_file(largest['file_id'])
                if not photo_data:
                    url = largest.get('_photo_url', '')
                    if url:
                        photo_data = download_url(url)
                if photo_data:
                    fname_s3 = f'album_{tid}_{media_group_id}_{int(time.time())}_{len(photos)}.jpg'
                    cdn_url = upload_photo(photo_data, fname_s3)
                    existing = get_album_photos(conn, tid, media_group_id)
                    if cdn_url:
                        save_album_photo(conn, tid, media_group_id, cdn_url, len(existing))

            # Dedup using stable MD5-based hash
            mg_hash = -create_media_group_hash(media_group_id)
            cur = conn.cursor()
            cur.execute(
                f"SELECT 1 FROM {SCHEMA}.neurophoto_processed_updates WHERE update_id = %s::text",
                (mg_hash,)
            )
            already_replied = cur.fetchone() is not None
            cur.close()
            if not already_replied:
                cur2 = conn.cursor()
                cur2.execute(
                    f"INSERT INTO {SCHEMA}.neurophoto_processed_updates (update_id) VALUES (%s::text) ON CONFLICT DO NOTHING",
                    (mg_hash,)
                )
                cur2.close()
                caption = message.get('caption', '').strip()
                set_session_album(conn, tid, 'album_choose_model', media_group_id)
                if caption:
                    set_session_field(conn, tid, 'session_photo_url', caption[:500])
                    send_msg(chat_id,
                        f'📸 <b>Получено несколько фото!</b>\n'
                        f'✍️ Промпт: <i>{caption[:150]}</i>\n\n'
                        f'🤖 Выберите нейросеть для обработки:',
                        reply_markup=img_model_keyboard(multi_only=True))
                else:
                    send_msg(chat_id,
                        '📸 <b>Получено несколько фото!</b>\n\n'
                        '🤖 Выберите нейросеть для обработки:',
                        reply_markup=img_model_keyboard(multi_only=True))
            return ok()

        user = get_user(conn, tid, uname, fname)

        # ---- COMMANDS ----
        if text == '/start':
            set_session(conn, tid, None)
            last_gen = get_last_generation(conn, tid)
            result = send_msg(chat_id,
                f'👋 Привет, <b>{fname}</b>!\n\n'
                f'Я — <b>Нейрофотосессия PRO</b>, твой AI-ассистент для работы с изображениями.\n\n'
                f'🎨 <b>Что я умею:</b>\n'
                f'• Генерировать картинки по текстовому описанию\n'
                f'• Редактировать и стилизовать загруженные фото\n'
                f'• Объединять несколько фото в одну картинку\n'
                f'• Увеличивать разрешение (Upscale)\n'
                f'• Inpainting — замена областей на фото\n'
                f'• Создавать вариации изображений\n'
                f'• Стили-пресеты (аниме, акварель, киберпанк и др.)\n\n'
                f'🚀 <b>Как начать:</b>\n'
                f'✍️ Напишите текст — я предложу нейросети для генерации\n'
                f'📸 Отправьте фото — я предложу нейросети для редактирования\n\n'
                f'💎 Доступно генераций: <b>{remaining(user)}</b>',
                reply_markup=start_keyboard(has_last_result=bool(get_last_generation(conn, tid)),
                                            show_admin=is_admin(tid)))
            print(f"[NEURO] /start send_msg result: ok={result.get('ok') if isinstance(result, dict) else result}", flush=True)
            return ok()

        if text == '/help':
            send_msg(chat_id,
                '📖 <b>Как пользоваться:</b>\n\n'
                '1️⃣ Отправьте фото → бот спросит, что изменить\n'
                '2️⃣ Напишите описание → бот отредактирует\n'
                '3️⃣ Или просто текст → создам картинку с нуля\n\n'
                '<b>Команды:</b>\n'
                '/start — главное меню\n'
                '/model — выбрать AI модель\n'
                '/prompt — AI составит промпт\n'
                '/balance — проверить баланс\n'
                '/gallery — галерея работ',
                reply_markup=start_keyboard(show_admin=is_admin(tid)))
            return ok()

        if text == '/admin':
            if not is_admin(tid):
                send_msg(chat_id, '⛔ Команда доступна только администратору.')
                return ok()
            return handle_callback({
                'id': 'admin_panel',
                'from': {'id': tid, 'username': uname, 'first_name': fname},
                'message': {'chat': {'id': chat_id}, 'message_id': 0, 'text': ''},
                'data': 'admin_panel'
            })

        if text == '/admin_password':
            if not is_admin(tid):
                send_msg(chat_id, '⛔ Команда доступна только администратору.')
                return ok()
            from db import get_admin_password_plain
            pwd = get_admin_password_plain(conn)
            send_msg(chat_id,
                f'🔑 <b>Текущий пароль администратора:</b>\n\n'
                f'<code>{pwd}</code>\n\n'
                f'Чтобы сменить, отправьте:\n'
                f'<code>/admin_password НОВЫЙ_ПАРОЛЬ</code>',
                reply_markup={'inline_keyboard': [
                    [{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}],
                    [{'text': '🏠 Главное меню', 'callback_data': 'go_start'}],
                ]})
            return ok()

        if text and text.startswith('/admin_password '):
            if not is_admin(tid):
                send_msg(chat_id, '⛔ Команда доступна только администратору.')
                return ok()
            from db import set_admin_password
            new_pwd = text.split(' ', 1)[1].strip()
            if len(new_pwd) < 4:
                send_msg(chat_id, '⚠️ Пароль должен быть минимум 4 символа.')
                return ok()
            set_admin_password(conn, new_pwd)
            send_msg(chat_id,
                '✅ <b>Пароль администратора изменён!</b>\n\n'
                f'Новый пароль: <code>{new_pwd}</code>\n\n'
                'Запомните его или сохраните в надёжном месте.',
                reply_markup={'inline_keyboard': [
                    [{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}],
                    [{'text': '🏠 Главное меню', 'callback_data': 'go_start'}],
                ]})
            return ok()

        if text == '/model':
            model_name = current_model_text(user['model'])
            kb = model_keyboard()
            kb['inline_keyboard'].append([{'text': '🏠 Назад', 'callback_data': 'go_start'}])
            send_msg(chat_id,
                f'🤖 Текущая модель: {model_name}\n\nВыберите модель:',
                reply_markup=kb)
            return ok()

        if text == '/prompt':
            send_msg(chat_id,
                '✨ <b>AI-промтер</b>\n\n'
                'AI составит оптимальный промпт для выбранной модели.\n\n'
                'Выберите модель:',
                reply_markup=prompt_keyboard())
            return ok()

        if text == '/balance':
            model_name = current_model_text(user['model'])
            send_msg(chat_id,
                f'💎 <b>Баланс:</b>\n'
                f'Бесплатных: {user["free"]}\n'
                f'Оплаченных: {user["paid"]}\n'
                f'Использовано: {user["used"]}\n'
                f'<b>Осталось: {remaining(user)}</b>\n\n'
                f'🤖 Модель: {model_name}',
                reply_markup={'inline_keyboard': [
                    [{'text': '💳 Пополнить баланс', 'callback_data': 'show_buy'}],
                    [{'text': '🏠 Главное меню', 'callback_data': 'go_start'}]
                ]})
            return ok()

        if text in ('/pricing', '/tariff'):
            pricing_text = build_pricing_text()
            send_msg(chat_id, pricing_text, reply_markup=start_keyboard(show_admin=is_admin(tid)))
            return ok()

        if text in ('/buy', '/pay'):
            send_msg(chat_id,
                f'💳 <b>Пополнить баланс</b>\n\n'
                f'💎 Текущий баланс: <b>{remaining(user)}</b> генераций\n\n'
                f'Выберите пакет:',
                reply_markup=buy_keyboard())
            return ok()

        if text == '/gallery':
            return handle_callback({
                'id': 'gallery',
                'from': {'id': tid, 'username': uname, 'first_name': fname},
                'message': {'chat': {'id': chat_id}, 'message_id': 0, 'text': ''},
                'data': 'show_gallery'
            })

        # ---- PHOTO RECEIVED ----
        photos = message.get('photo', [])
        if photos:
            if remaining(user) <= 0:
                send_msg(chat_id, no_balance_text(user), reply_markup=buy_keyboard())
                return ok()

            caption = message.get('caption', '').strip()

            if len(photos) > 1:
                # Multiple photos — use album flow
                media_group_id = f'vk_album_{message.get("message_id", int(time.time() * 1000))}'
                uploaded_urls = []
                for p in photos:
                    photo_url = get_file_url(p.get('file_id', ''))
                    if not photo_url:
                        photo_url = p.get('_photo_url', '')
                    if photo_url:
                        photo_data = download_url(photo_url)
                        if photo_data:
                            compressed = compress_photo(photo_data)
                            fname = f'album_{tid}_{media_group_id}_{int(time.time())}_{len(uploaded_urls)}.jpg'
                            cdn = upload_photo(compressed, fname)
                            if cdn:
                                uploaded_urls.append(cdn)
                                save_album_photo(conn, tid, media_group_id, cdn, len(uploaded_urls) - 1)
                if len(uploaded_urls) < 2:
                    send_msg(chat_id, '❌ Не удалось загрузить фото на сервер.')
                    return ok()
                set_original_photo(conn, tid, uploaded_urls[0])
                if caption:
                    set_session_field(conn, tid, 'session_photo_url', caption[:500])
                set_session_album(conn, tid, 'album_choose_model', media_group_id)
                msg = f'📸 <b>Получено {len(uploaded_urls)} фото!</b>\n'
                if caption:
                    msg += f'✍️ Промпт: <i>{caption[:150]}</i>\n\n'
                else:
                    msg += '\n'
                msg += '🤖 Выберите нейросеть:'
                send_msg(chat_id, msg, reply_markup=img_model_keyboard())
                return ok()

            # Single photo
            largest = max(photos, key=lambda p: p.get('file_size', 0))
            photo_url = get_file_url(largest['file_id'])
            if not photo_url:
                photo_url = largest.get('_photo_url', '')
            if not photo_url:
                send_msg(chat_id, '❌ Не удалось получить фото.')
                return ok()

            set_original_photo(conn, tid, photo_url)

            if caption:
                set_session_field(conn, tid, 'session_photo_url', caption[:500])
                set_session(conn, tid, 'caption_choose_model', photo_url)
                send_msg(chat_id,
                    f'📸 <b>Фото получено!</b>\n'
                    f'✍️ Промпт: <i>{caption[:150]}</i>\n\n'
                    f'🤖 Выберите нейросеть для редактирования:',
                    reply_markup=img_model_keyboard())
            else:
                set_session(conn, tid, 'waiting_prompt', photo_url)
                send_msg(chat_id,
                    '📸 <b>Фото получено!</b>\n\n'
                    '🤖 Выберите нейросеть для редактирования:',
                    reply_markup=img_model_keyboard())
            return ok()

        # ---- TEXT MESSAGE ----
        if text and not text.startswith('/'):
            handle_message(conn, chat_id, tid, uname, fname, text, message)
            return ok()

        return ok()

    except Exception as e:
        import traceback as _tb
        _tb.print_exc(file=sys.stdout)
        try:
            cb_chat_id = body.get('callback_query', {}).get('message', {}).get('chat', {}).get('id') or body.get('message', {}).get('chat', {}).get('id')
            if cb_chat_id:
                send_msg(cb_chat_id, '⚠️ Произошла ошибка. Попробуйте ещё раз через минуту.')
        except Exception:
            pass
        return ok({'ok': True, 'error': str(e)})
    finally:
        conn.close()
