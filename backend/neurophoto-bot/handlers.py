"""Message and callback handlers for Neurophoto bot."""
import json
import time
import os
import sys
import glob
import urllib.request
from pathlib import Path
from neuro_config import (
    MODELS, DEFAULT_MODEL, MODEL_PRICING, ASPECT_RATIOS, STYLE_PRESETS,
    PACKAGES, MAX_ALBUM_PHOTOS, SCHEMA
)
from tg import (
    tg, send_msg, send_photo_bytes, send_photo_url, download_tg_file,
    download_url, chat_action, answer_cb, edit_msg, edit_reply_markup,
    get_file_url, delete_msg
)
from db import (
    get_db, ensure_conn, get_user, set_session, save_album_photo,
    get_album_photos, get_user_media_group, set_model, record_gen,
    get_last_generation, remaining, consume_generation, set_session_field,
    set_original_photo, get_user_stats, get_users_list, get_user_by_ident,
    update_user_generations, get_generations_history,
    get_all_generations, create_media_group_hash, set_session_album
)
from upload import compress_photo, upload_photo, upload_temp_url
from ai import generate_image, openrouter_make_prompt, upscale_image, inpaint_image, generate_variation
from platform_context import set_platform, get_platform, get_bot_token, get_platform_data
from keyboards import (
    start_keyboard, model_keyboard, text_model_keyboard, img_model_keyboard,
    info_keyboard, prompt_keyboard, ratio_keyboard, buy_keyboard,
    after_gen_keyboard, style_presets_keyboard, upscale_keyboard,
    inpaint_keyboard, admin_keyboard, gallery_keyboard
)
from admin_handlers import is_admin, handle_admin_wait_uid, handle_admin_wait_amount, handle_admin_broadcast, handle_admin_wait_password
from gallery_handlers import handle_gallery
from payment_handlers import create_neurophoto_payment


def _mn(info):
    return f"{info.get('icon', '🤖')} {info['name']}"


def current_model_text(model_key):
    info = MODELS.get(model_key, MODELS[DEFAULT_MODEL])
    return _mn(info)


def build_pricing_text():
    lines = [
        '💰 <b>Тарифы и стоимость генераций</b>\n',
        '<b>📸 Редактирование фото (img2img):</b>',
    ]
    for key, info in MODELS.items():
        if info.get('mode') in ('img2img', 'both'):
            price = MODEL_PRICING.get(key, {})
            label = price.get('label', '—')
            lines.append(f'  • {_mn(info)} — <b>{label}</b>')
    lines.append('')
    lines.append('<b>✍️ Генерация по тексту (text2img):</b>')
    for key, info in MODELS.items():
        if info.get('mode') in ('text2img', 'both'):
            price = MODEL_PRICING.get(key, {})
            label = price.get('label', '—')
            lines.append(f'  • {_mn(info)} — <b>{label}</b>')
    lines.append('')
    lines.append('💡 <i>Стоимость за 1 генерацию.</i>')
    return '\n'.join(lines)


def no_balance_text(user):
    return (
        f'❌ <b>Генерации закончились!</b>\n\n'
        f'💎 Баланс: {remaining(user)} генераций\n\n'
        f'Пополните баланс, чтобы продолжить:'
    )


# ---- GENERATION ENGINE ----

def _bg_generate(chat_id, tid, prompt, model_key,
                  photo_bytes=None, extra_photos=None,
                  photo_cdn_urls=None, aspect_ratio=None,
                  style_preset=None, status_msg_id=None,
                  photo_url=None, _platform_ctx=None):
    """Background thread: generate image, send result, update DB, delete status."""
    if _platform_ctx:
        set_platform(_platform_ctx['platform'], _platform_ctx['bot_token'], _platform_ctx['platform_data'])
    model_info = MODELS.get(model_key, MODELS[DEFAULT_MODEL])
    conn = get_db()
    try:
        if photo_url and not photo_bytes:
            photo_bytes = download_url(photo_url)

        gen_photo = photo_bytes
        gen_extra = extra_photos
        vsegpt_cdn = None

        if photo_cdn_urls and model_info.get('provider') == 'gemini':
            all_bytes = []
            for url in photo_cdn_urls:
                data = download_url(url)
                if data:
                    all_bytes.append(compress_photo(data))
            if all_bytes:
                gen_photo = all_bytes[0]
                if len(all_bytes) > 1:
                    gen_extra = all_bytes[1:]
        elif photo_cdn_urls:
            vsegpt_cdn = photo_cdn_urls
        elif photo_bytes:
            compressed = compress_photo(photo_bytes)
            fname_tmp = f'tmp_{tid}_{int(time.time())}_0.jpg'
            cdn = upload_photo(compressed, fname_tmp)
            if cdn:
                vsegpt_cdn = [cdn]
                if extra_photos:
                    for i, ep in enumerate(extra_photos):
                        comp = compress_photo(ep)
                        fn = f'tmp_{tid}_{int(time.time())}_{i+1}.jpg'
                        vsegpt_cdn.append(upload_photo(comp, fn))
                gen_photo = None
                gen_extra = None
            else:
                gen_photo = compressed
                gen_extra = [compress_photo(ep) for ep in extra_photos] if extra_photos else None

        img_bytes_result, err = generate_image(
            model_key, prompt, gen_photo, extra_photos=gen_extra,
            cdn_urls=vsegpt_cdn, aspect_ratio=aspect_ratio,
            style_preset=style_preset
        )

        if err:
            send_msg(chat_id,
                f'❌ Ошибка генерации: {err}\n\n'
                f'Модель: {_mn(model_info)}\n'
                f'Попробуйте другой промпт или смените модель.')
            set_session(conn, tid, None)
            if status_msg_id:
                try:
                    delete_msg(chat_id, status_msg_id)
                except Exception:
                    pass
            return

        user = get_user(conn, tid, '', '')
        left = remaining(user)

        ratio_info = ASPECT_RATIOS.get(aspect_ratio, {})
        ratio_label = f' | {ratio_info.get("icon", "")} {ratio_info.get("label", "")}' if ratio_info else ''
        caption = (f'✨ Готово! Модель: {_mn(model_info)}{ratio_label}\n'
                   f'💎 Осталось: <b>{left}</b>')
        kb = after_gen_keyboard()

        res = send_photo_bytes(chat_id, img_bytes_result, caption, reply_markup=kb)
        if not res.get('ok'):
            from upload import get_local_url, _save_local_cache
            fname_fb = f'{tid}_{int(time.time())}_fb.png'
            _save_local_cache(img_bytes_result, fname_fb)
            cdn_fb = upload_photo(img_bytes_result, fname_fb)
            if cdn_fb:
                res2 = send_photo_url(chat_id, cdn_fb, caption, reply_markup=kb)
                if not res2.get('ok'):
                    local_url = get_local_url(fname_fb)
                    res2 = send_photo_url(chat_id, local_url, caption, reply_markup=kb)
            else:
                local_url = get_local_url(fname_fb)
                res2 = send_photo_url(chat_id, local_url, caption, reply_markup=kb)
                if not res2.get('ok'):
                    temp_url = upload_temp_url(img_bytes_result, fname_fb)
                    if temp_url:
                        res2 = send_photo_url(chat_id, temp_url, caption, reply_markup=kb)
                    else:
                        res2 = {'ok': False, 'error': 'Хостинг недоступен'}
            if not res2.get('ok'):
                send_msg(chat_id,
                    '❌ Картинка сгенерирована, но не удалось отправить.\n'
                    f'Причина: {res2.get("error", res.get("error", res.get("description", "неизвестно")))[:200]}')

        if status_msg_id:
            try:
                delete_msg(chat_id, status_msg_id)
            except Exception:
                pass

        cdn_url = ''
        try:
            fname_out = f'{tid}_{int(time.time())}.png'
            cdn_url = upload_photo(img_bytes_result, fname_out) or ''
        except Exception:
            pass

        is_paid = user.get('paid', 0) > 0
        record_gen(conn, tid, prompt, model_key, cdn_url, is_paid)
        set_session(conn, tid, 'after_gen', cdn_url or 'generated')
    except Exception as e:
        try:
            send_msg(chat_id, '❌ Произошла ошибка при генерации. Попробуйте ещё раз.')
            set_session(conn, tid, None)
        except Exception:
            pass
        if status_msg_id:
            try:
                delete_msg(chat_id, status_msg_id)
            except Exception:
                pass
    finally:
        conn.close()


def _bg_variation(chat_id, tid, model_key, photo_bytes, var_status_id, photo_url=None, _platform_ctx=None):
    """Background thread for variation generation."""
    if _platform_ctx:
        set_platform(_platform_ctx['platform'], _platform_ctx['bot_token'], _platform_ctx['platform_data'])
    conn = get_db()
    try:
        if photo_url and not photo_bytes:
            photo_bytes = download_url(photo_url)
        if not photo_bytes:
            send_msg(chat_id, '❌ Фото не загрузилось. Попробуйте ещё раз.')
            set_session(conn, tid, None)
            if var_status_id:
                try:
                    delete_msg(chat_id, var_status_id)
                except Exception:
                    pass
            return

        img_bytes, err = generate_variation(
            model_key,
            "Создай вариацию этого изображения, сохрани тот же объект и композицию, "
            "слегка измени цвета, освещение, стиль. Творческая интерпретация.",
            photo_bytes,
        )

        if err:
            send_msg(chat_id, f'❌ Ошибка: {err}')
            set_session(conn, tid, None)
            if var_status_id:
                try:
                    delete_msg(chat_id, var_status_id)
                except Exception:
                    pass
            return

        user_data = get_user(conn, tid, '', '')
        left = remaining(user_data)
        model_info = MODELS.get(model_key, MODELS[DEFAULT_MODEL])

        caption = f'🔄 Вариация! Модель: {_mn(model_info)}\n💎 Осталось: <b>{left}</b>'
        res = send_photo_bytes(chat_id, img_bytes, caption, reply_markup=after_gen_keyboard())
        if not res.get('ok'):
            cdn = upload_photo(img_bytes, f'var_{tid}_{int(time.time())}.png')
            if cdn:
                send_photo_url(chat_id, cdn, caption, reply_markup=after_gen_keyboard())

        if var_status_id:
            try:
                delete_msg(chat_id, var_status_id)
            except Exception:
                pass

        cdn_url = upload_photo(img_bytes, f'var_{tid}_{int(time.time())}.png') or ''
        is_paid = user_data.get('paid', 0) > 0
        record_gen(conn, tid, f'variation of {model_key}', model_key, cdn_url, is_paid)
        set_session(conn, tid, 'after_gen', cdn_url or 'generated')
    except Exception as e:
        try:
            send_msg(chat_id, '❌ Произошла ошибка при генерации вариации. Попробуйте ещё раз.')
            set_session(conn, tid, None)
        except Exception:
            pass
        if var_status_id:
            try:
                delete_msg(chat_id, var_status_id)
            except Exception:
                pass
    finally:
        conn.close()


def _bg_upscale(chat_id, tid, model_key, photo_bytes, upscale_status_id, photo_url=None, _platform_ctx=None):
    """Background thread for upscale."""
    if _platform_ctx:
        set_platform(_platform_ctx['platform'], _platform_ctx['bot_token'], _platform_ctx['platform_data'])
    conn = get_db()
    try:
        if photo_url and not photo_bytes:
            photo_bytes = download_url(photo_url)
        if not photo_bytes:
            send_msg(chat_id, '❌ Фото не загрузилось. Попробуйте ещё раз.')
            set_session(conn, tid, None)
            if upscale_status_id:
                try:
                    delete_msg(chat_id, upscale_status_id)
                except Exception:
                    pass
            return

        img_bytes, err = upscale_image(model_key, photo_bytes)
        if err:
            send_msg(chat_id, f'❌ Ошибка upscale: {err}')
            set_session(conn, tid, None)
            if upscale_status_id:
                try:
                    delete_msg(chat_id, upscale_status_id)
                except Exception:
                    pass
            return

        user_data = get_user(conn, tid, '', '')
        left = remaining(user_data)
        model_info = MODELS.get(model_key, MODELS[DEFAULT_MODEL])

        caption = f'🔍 Upscale готово! Модель: {_mn(model_info)}\n💎 Осталось: <b>{left}</b>'
        res = send_photo_bytes(chat_id, img_bytes, caption, reply_markup=after_gen_keyboard())
        if not res.get('ok'):
            cdn = upload_photo(img_bytes, f'upscale_{tid}_{int(time.time())}.png')
            if cdn:
                send_photo_url(chat_id, cdn, caption, reply_markup=after_gen_keyboard())

        if upscale_status_id:
            try:
                delete_msg(chat_id, upscale_status_id)
            except Exception:
                pass

        cdn_url = upload_photo(img_bytes, f'upscale_{tid}_{int(time.time())}.png') or ''
        is_paid = user_data.get('paid', 0) > 0
        record_gen(conn, tid, 'upscale', model_key, cdn_url, is_paid)
        set_session(conn, tid, 'after_gen', cdn_url or 'generated')
    except Exception as e:
        try:
            send_msg(chat_id, '❌ Произошла ошибка при upscale. Попробуйте ещё раз.')
            set_session(conn, tid, None)
        except Exception:
            pass
        if upscale_status_id:
            try:
                delete_msg(chat_id, upscale_status_id)
            except Exception:
                pass
    finally:
        conn.close()


def _bg_inpaint(chat_id, tid, model_key, photo_bytes, text, inpaint_status_id, photo_url=None, _platform_ctx=None):
    """Background thread for inpainting."""
    if _platform_ctx:
        set_platform(_platform_ctx['platform'], _platform_ctx['bot_token'], _platform_ctx['platform_data'])
    conn = get_db()
    try:
        if photo_url and not photo_bytes:
            photo_bytes = download_url(photo_url)
        if not photo_bytes:
            send_msg(chat_id, '❌ Фото не загрузилось. Попробуйте ещё раз.')
            set_session(conn, tid, None)
            if inpaint_status_id:
                try:
                    delete_msg(chat_id, inpaint_status_id)
                except Exception:
                    pass
            return

        img_bytes, err = inpaint_image(model_key, photo_bytes, text)
        if err:
            send_msg(chat_id, f'❌ Ошибка inpainting: {err}')
            set_session(conn, tid, None)
            if inpaint_status_id:
                try:
                    delete_msg(chat_id, inpaint_status_id)
                except Exception:
                    pass
            return

        user_data = get_user(conn, tid, '', '')
        left = remaining(user_data)
        model_info = MODELS.get(model_key, MODELS[DEFAULT_MODEL])

        caption = f'🖌 Inpainting готово! Модель: {_mn(model_info)}\n💎 Осталось: <b>{left}</b>'

        res = send_photo_bytes(chat_id, img_bytes, caption, reply_markup=after_gen_keyboard())
        if not res.get('ok'):
            cdn = upload_photo(img_bytes, f'inpaint_{tid}_{int(time.time())}.png')
            if cdn:
                send_photo_url(chat_id, cdn, caption, reply_markup=after_gen_keyboard())

        if inpaint_status_id:
            try:
                delete_msg(chat_id, inpaint_status_id)
            except Exception:
                pass

        cdn_url = upload_photo(img_bytes, f'inpaint_{tid}_{int(time.time())}.png') or ''
        is_paid = user_data.get('paid', 0) > 0
        record_gen(conn, tid, f'inpaint: {text[:200]}', model_key, cdn_url, is_paid)
        set_session(conn, tid, 'after_gen', cdn_url or 'generated')
    except Exception as e:
        try:
            send_msg(chat_id, '❌ Произошла ошибка при inpainting. Попробуйте ещё раз.')
            set_session(conn, tid, None)
        except Exception:
            pass
        if inpaint_status_id:
            try:
                delete_msg(chat_id, inpaint_status_id)
            except Exception:
                pass
    finally:
        conn.close()


def run_generate_inline(conn, chat_id, tid, prompt, model_key, photo_cdn_urls=None):
    """Wrapper called from index.py for inline TG generation. Looks up user and delegates to do_generate."""
    user = get_user(conn, tid, '', '')
    user['model'] = model_key
    do_generate(conn, chat_id, tid, user, prompt,
                photo_cdn_urls=photo_cdn_urls)
    return


def do_generate(conn, chat_id, tid, user, prompt,
                photo_bytes=None, extra_photos=None,
                photo_cdn_urls=None, skip_status_msg=False,
                aspect_ratio=None, style_preset=None,
                status_msg_id=None,
                photo_url=None):
    cur = conn.cursor()
    cur.execute(
        f"SELECT 1 FROM {SCHEMA}.neurophoto_users "
        f"WHERE telegram_id = %s AND session_state = 'generating' "
        f"AND session_updated_at > CURRENT_TIMESTAMP - INTERVAL '120 seconds'",
        (tid,)
    )
    still_generating = cur.fetchone() is not None
    cur.close()
    if still_generating:
        send_msg(chat_id, '⏳ Предыдущая генерация ещё выполняется. Дождитесь результата.')
        return

    set_session(conn, tid, 'generating')

    model_key = user.get('model', DEFAULT_MODEL)
    model_info = MODELS.get(model_key, MODELS[DEFAULT_MODEL])

    chat_action(chat_id, 'upload_photo')

    if not skip_status_msg:
        photo_count = 1 + (len(extra_photos) if extra_photos else 0) if photo_bytes else 0
        if photo_cdn_urls:
            status_resp = send_msg(chat_id, f'🎨 Генерирую из {len(photo_cdn_urls)} фото через {_mn(model_info)}...\nОбычно 15-60 секунд.')
        elif photo_count > 1:
            status_resp = send_msg(chat_id, f'🎨 Генерирую из {photo_count} фото через {_mn(model_info)}...\nОбычно 15-60 секунд.')
        else:
            status_resp = send_msg(chat_id, f'🎨 Генерирую через {_mn(model_info)}...\nОбычно 15-60 секунд.')
        if status_resp and status_resp.get('ok'):
            result = status_resp.get('result')
            if isinstance(result, dict):
                status_msg_id = result.get('message_id') or result.get('result', {}).get('message_id')
            elif isinstance(result, (int, str)):
                status_msg_id = int(result)

    # Start generation in background thread so VK callback returns immediately
    import threading
    _platform_ctx = {
        'platform': get_platform(),
        'bot_token': get_bot_token(),
        'platform_data': get_platform_data(),
    }
    t = threading.Thread(target=_bg_generate,
                         args=(chat_id, tid, prompt, model_key),
                         kwargs={
                             'photo_bytes': photo_bytes,
                             'extra_photos': extra_photos,
                             'photo_cdn_urls': photo_cdn_urls,
                             'aspect_ratio': aspect_ratio,
                             'style_preset': style_preset,
                             'status_msg_id': status_msg_id,
                             'photo_url': photo_url,
                             '_platform_ctx': _platform_ctx,
                         },
                         daemon=True)
    t.start()


# ---- MESSAGE HANDLER ----

def handle_message(conn, chat_id, tid, uname, fname, text, message):
    user = get_user(conn, tid, uname, fname)

    if not text:
        return

    state = user.get('state') or ''

    # ---- ADMIN: wait for password ----
    if is_admin(tid) and state == 'admin_wait_password':
        return handle_admin_wait_password(conn, chat_id, tid, text)

    # ---- ADMIN: wait for user ID (grant/revoke) ----
    if is_admin(tid) and state.startswith('admin_wait_uid_'):
        return handle_admin_wait_uid(conn, chat_id, tid, text, state)

    # ---- ADMIN: wait for amount ----
    if is_admin(tid) and state.startswith('admin_wait_amount_'):
        return handle_admin_wait_amount(conn, chat_id, tid, text, state, user)

    # ---- ADMIN: wait for broadcast text ----
    if is_admin(tid) and state == 'admin_wait_broadcast':
        return handle_admin_broadcast(conn, chat_id, tid, text)

    # ---- AI prompter ----
    if state.startswith('prompt_wait:'):
        return handle_prompt_wait(conn, chat_id, tid, text, state)

    # ---- Waiting for inpainting prompt ----
    if state.startswith('inpaint_wait:'):
        return handle_inpaint_wait(conn, chat_id, tid, user, text, state)

    # ---- Balance check ----
    if remaining(user) <= 0:
        send_msg(chat_id, no_balance_text(user), reply_markup=buy_keyboard())
        return

    # ---- Album prompt waiting ----
    if state == 'waiting_album_prompt':
        return handle_album_prompt(conn, chat_id, tid, text)

    # ---- Already chose model, waiting for prompt ----
    if state == 'waiting_prompt' and user.get('photo'):
        set_session_field(conn, tid, 'session_media_group', text)
        set_session(conn, tid, 'choose_ratio_img', user['photo'])
        send_msg(chat_id, '📐 Выберите соотношение сторон:', reply_markup=ratio_keyboard())
        return

    if state == 'chosen_img_model' and user.get('photo'):
        set_session_field(conn, tid, 'session_media_group', text)
        set_session(conn, tid, 'choose_ratio_img', user['photo'])
        send_msg(chat_id, '📐 Выберите соотношение сторон:', reply_markup=ratio_keyboard())
        return

    if state == 'choosing_text_model':
        send_msg(chat_id, '👆 Сначала выберите нейросеть из списка выше.')
        return

    # ---- Default: start text-to-image flow ----
    set_session(conn, tid, 'choosing_text_model')
    set_session_field(conn, tid, 'session_photo_url', text)
    send_msg(chat_id,
        f'✍️ <b>Генерация по тексту</b>\n\n'
        f'Ваш запрос: <i>{text[:200]}</i>\n\n'
        f'🤖 Выберите нейросеть для генерации:',
        reply_markup=text_model_keyboard())
    return


def handle_album_prompt(conn, chat_id, tid, text):
    mg = get_user_media_group(conn, tid)
    if not mg:
        send_msg(chat_id, '❌ Фото не найдены. Отправьте альбом заново.')
        set_session(conn, tid, None)
        return
    cdn_urls = get_album_photos(conn, tid, mg)
    if len(cdn_urls) < 2:
        send_msg(chat_id, '❌ Фото не найдены. Отправьте альбом заново.')
        set_session(conn, tid, None)
        return
    set_session_field(conn, tid, 'session_photo_url', text)
    set_session_album(conn, tid, 'choose_ratio_album', mg)
    send_msg(chat_id, '📐 Выберите соотношение сторон:', reply_markup=ratio_keyboard())
    return


def handle_prompt_wait(conn, chat_id, tid, text, state):
    model_key = state.split(':', 1)[1]
    model_info = MODELS.get(model_key, MODELS[DEFAULT_MODEL])

    chat_action(chat_id, 'typing')
    send_msg(chat_id, '🧠 AI составляет промпт...')

    generated, err = openrouter_make_prompt(model_key, text)
    set_session(conn, tid, None)

    if err:
        send_msg(chat_id, f'❌ {err}')
    else:
        send_msg(chat_id,
            f'✨ <b>Промпт для {_mn(model_info)}:</b>\n\n'
            f'<code>{generated}</code>\n\n'
            f'📋 Скопируйте и отправьте мне — я сгенерирую картинку!\n'
            f'Промпт на русском языке, готов к использованию.',
            reply_markup={'inline_keyboard': [
                [{'text': '🔄 Другой промпт', 'callback_data': f'promptfor:{model_key}'}],
                [{'text': '✨ Другая модель', 'callback_data': 'show_prompt'}],
                [{'text': '🏠 Главное меню', 'callback_data': 'go_start'}]
            ]}
        )
    return


def handle_inpaint_wait(conn, chat_id, tid, user, text, state):
    model_key = state.split(':', 1)[1]
    photo_url = user.get('photo', '')
    if not photo_url:
        send_msg(chat_id, '❌ Фото не найдено. Отправьте фото заново.')
        set_session(conn, tid, None)
        return

    chat_action(chat_id, 'upload_photo')
    status_resp = send_msg(chat_id, '🖌 Выполняю inpainting...')
    inpaint_status_id = None
    if status_resp and status_resp.get('ok'):
        r = status_resp.get('result')
        if isinstance(r, dict):
            inpaint_status_id = r.get('message_id')
        elif isinstance(r, (int, str)):
            inpaint_status_id = int(r)

    import threading
    _platform_ctx = {
        'platform': get_platform(),
        'bot_token': get_bot_token(),
        'platform_data': get_platform_data(),
    }
    t = threading.Thread(target=_bg_inpaint,
                         args=(chat_id, tid, model_key, None, text, inpaint_status_id),
                         kwargs={'photo_url': photo_url, '_platform_ctx': _platform_ctx},
                         daemon=True)
    t.start()


# ---- CALLBACK HANDLER ----

def handle_callback(callback):
    cb_data = callback.get('data', '')
    cb_id = callback['id']
    chat_id = callback['message']['chat']['id']
    msg_id = callback['message']['message_id']
    tid = callback['from']['id']

    try:
        return _handle_callback_inner(callback, cb_data, cb_id, chat_id, msg_id, tid)
    except Exception as e:
        print(f"[CB-ERR] data={cb_data[:60]} tid={tid} err={e}", flush=True)
        import traceback
        traceback.print_exc(file=sys.stdout)
        try:
            send_msg(chat_id, '⚠️ Произошла ошибка. Попробуйте ещё раз.')
        except Exception:
            pass
        return {'statusCode': 200, 'body': '{}'}


def _handle_callback_inner(callback, cb_data, cb_id, chat_id, msg_id, tid):
    # ---- BACK TO MAIN MENU ----
    if cb_data == 'go_start':
        answer_cb(cb_id)
        conn = get_db()
        try:
            uname = callback['from'].get('username', '')
            fname = callback['from'].get('first_name', 'User')
            user = get_user(conn, tid, uname, fname)
            set_session(conn, tid, None)
            last_gen = get_last_generation(conn, tid)
            menu_text = (
                f'👋 <b>Главное меню</b>\n\n'
                f'✍️ Напишите текст — предложу нейросети для генерации\n'
                f'📸 Отправьте фото — предложу нейросети для редактирования\n\n'
                f'💎 Генераций: <b>{remaining(user)}</b>'
            )
            kb = start_keyboard(has_last_result=bool(last_gen), show_admin=is_admin(tid))
            is_photo_msg = bool(callback.get('message', {}).get('photo'))
            if is_photo_msg:
                edit_reply_markup(chat_id, msg_id, {'inline_keyboard': []})
                send_msg(chat_id, menu_text, reply_markup=kb)
            else:
                edit_msg(chat_id, msg_id, menu_text, reply_markup=kb)
        finally:
            conn.close()
        return {'statusCode': 200, 'body': '{}'}

    # ---- MODELS LIST ----
    if cb_data == 'show_models':
        answer_cb(cb_id)
        kb = model_keyboard()
        kb['inline_keyboard'].append([{'text': '🏠 Назад', 'callback_data': 'go_start'}])
        edit_msg(chat_id, msg_id, '🤖 <b>Все модели:</b>', reply_markup=kb)
        return {'statusCode': 200, 'body': '{}'}

    if cb_data == 'show_img_models':
        answer_cb(cb_id)
        kb = img_model_keyboard()
        edit_msg(chat_id, msg_id, '🤖 <b>Выберите модель для редактирования фото:</b>', reply_markup=kb)
        return {'statusCode': 200, 'body': '{}'}

    if cb_data == 'show_text_models':
        answer_cb(cb_id)
        kb = text_model_keyboard()
        edit_msg(chat_id, msg_id, '🤖 <b>Выберите модель для генерации по тексту:</b>', reply_markup=kb)
        return {'statusCode': 200, 'body': '{}'}

    # ---- INFO / INSTRUCTIONS ----
    if cb_data == 'show_info':
        answer_cb(cb_id)
        edit_msg(chat_id, msg_id,
            '📖 <b>Инструкция по моделям</b>\n\nВыберите модель, чтобы узнать подробности:',
            reply_markup=info_keyboard())
        return {'statusCode': 200, 'body': '{}'}

    if cb_data == 'show_prompt':
        answer_cb(cb_id)
        edit_msg(chat_id, msg_id,
            '✨ <b>AI-промтер</b>\n\n'
            'AI составит оптимальный промпт для выбранной нейросети.\n\n'
            'Выберите модель:',
            reply_markup=prompt_keyboard())
        return {'statusCode': 200, 'body': '{}'}

    # ---- VK PAGINATION (not for gallery, handled below) ----
    if not cb_data.startswith('gallery_page:') and (cb_data.endswith('_page:0') or cb_data.endswith('_page:1')):
        prefix = cb_data.rsplit('_page:', 1)[0]
        page = int(cb_data.split('_page:')[1])
        answer_cb(cb_id)
        if prefix == 'info':
            edit_msg(chat_id, msg_id,
                '📖 <b>Инструкция по моделям</b>\n\nВыберите модель, чтобы узнать подробности:',
                reply_markup=info_keyboard(page=page))
        elif prefix == 'model':
            edit_msg(chat_id, msg_id, '🤖 <b>Выберите модель:</b>',
                reply_markup=model_keyboard(page=page))
        elif prefix == 'promptfor':
            edit_msg(chat_id, msg_id,
                '✨ <b>AI-промтер</b>\n\n'
                'AI составит оптимальный промпт для выбранной нейросети.\n\n'
                'Выберите модель:',
                reply_markup=prompt_keyboard(page=page))
        return {'statusCode': 200, 'body': '{}'}

    if cb_data == 'show_pricing':
        answer_cb(cb_id)
        edit_msg(chat_id, msg_id, build_pricing_text(),
            reply_markup=start_keyboard(show_admin=is_admin(tid)))
        return {'statusCode': 200, 'body': '{}'}

    # ---- STYLES ----
    if cb_data == 'show_styles':
        answer_cb(cb_id)
        edit_msg(chat_id, msg_id,
            '💎 <b>Стили для генерации</b>\n\n'
            'Выберите стиль для применения к вашей генерации.\n\n'
            '<i>Стиль будет добавлен к вашему промпту автоматически.</i>',
            reply_markup=style_presets_keyboard())
        return {'statusCode': 200, 'body': '{}'}

    if cb_data.startswith('style:'):
        style_key = cb_data.split(':', 1)[1]
        preset = STYLE_PRESETS.get(style_key)
        if not preset:
            answer_cb(cb_id, 'Неизвестный стиль')
            return {'statusCode': 200, 'body': '{}'}
        answer_cb(cb_id, f'Выбран стиль: {preset["name"]}')
        # Store style in session
        conn = get_db()
        try:
            uname = callback['from'].get('username', '')
            fname = callback['from'].get('first_name', 'User')
            user = get_user(conn, tid, uname, fname)
            # Save the style and ask for text/photo
            set_session(conn, tid, f'choosing_text_model_with_style:{style_key}')
            edit_msg(chat_id, msg_id,
                f'💎 <b>Стиль: {preset["icon"]} {preset["name"]}</b>\n\n'
                f'Напишите, что хотите увидеть в этом стиле.\n\n'
                f'<i>{preset["ru_prompt"]}</i>',
                reply_markup={'inline_keyboard': [
                    [{'text': '🏠 Отмена', 'callback_data': 'go_start'}]
                ]})
        finally:
            conn.close()
        return {'statusCode': 200, 'body': '{}'}

    # ---- GALLERY ----
    if cb_data == 'show_gallery':
        return handle_gallery(conn_arg=None, chat_id=chat_id, msg_id=msg_id, cb_id=cb_id, tid=tid, page=0)

    if cb_data.startswith('gallery_page:'):
        page = int(cb_data.split(':', 1)[1])
        return handle_gallery(conn_arg=None, chat_id=chat_id, msg_id=msg_id, cb_id=cb_id, tid=tid, page=page)

    # ---- BUY / PAYMENT ----
    if cb_data == 'show_buy':
        answer_cb(cb_id)
        conn = get_db()
        try:
            uname = callback['from'].get('username', '')
            fname = callback['from'].get('first_name', 'User')
            user = get_user(conn, tid, uname, fname)
            buy_text = (
                f'💳 <b>Пополнить баланс</b>\n\n'
                f'💎 Текущий баланс: <b>{remaining(user)}</b> генераций\n\n'
                f'Выберите пакет:'
            )
            edit_msg(chat_id, msg_id, buy_text, reply_markup=buy_keyboard())
        finally:
            conn.close()
        return {'statusCode': 200, 'body': '{}'}

    if cb_data.startswith('buy:'):
        package_key = cb_data.split(':', 1)[1]
        pkg = PACKAGES.get(package_key)
        if not pkg:
            answer_cb(cb_id, 'Неизвестный пакет')
            return {'statusCode': 200, 'body': '{}'}

        answer_cb(cb_id, 'Создаю ссылку на оплату...')
        payment_url = create_neurophoto_payment(tid, package_key)
        if payment_url:
            edit_msg(chat_id, msg_id,
                f'💳 <b>Оплата: {pkg["label"]}</b>\n\n'
                f'Нажмите кнопку ниже для перехода к оплате.\n'
                f'После оплаты генерации будут начислены автоматически.',
                reply_markup={'inline_keyboard': [
                    [{'text': f'💳 Оплатить {pkg["price"]} ₽', 'url': payment_url}],
                    [{'text': '◀️ Другой пакет', 'callback_data': 'show_buy'}],
                    [{'text': '🏠 Главное меню', 'callback_data': 'go_start'}]
                ]})
        else:
            send_msg(chat_id, '❌ Ошибка создания платежа. Попробуйте ещё раз.',
                     reply_markup=buy_keyboard())
        return {'statusCode': 200, 'body': '{}'}

    # ---- INFO (model details) ----
    if cb_data.startswith('info:'):
        model_key = cb_data.split(':', 1)[1]
        answer_cb(cb_id)
        model_info = MODELS.get(model_key)
        if model_info:
            style_names = ', '.join(model_info.get('style_presets', [])) or '—'
            instruction = (
                f'🤖 <b>{_mn(model_info)}</b>\n\n'
                f'<b>Тип:</b> {"Редактирование фото" if model_info["mode"] == "img2img" else "Генерация по тексту"}\n'
                f'<b>Описание:</b> {model_info["desc"]}\n\n'
                f'<b>Стили:</b> {style_names}\n\n'
                f'<b>Советы по промпту:</b>\n{model_info.get("prompt_tips", "Нет советов")}'
            )
        else:
            instruction = 'Информация недоступна.'
        edit_msg(chat_id, msg_id, instruction,
            reply_markup={'inline_keyboard': [
                [{'text': '📖 Другие модели', 'callback_data': 'show_info'}],
                [{'text': '🏠 Главное меню', 'callback_data': 'go_start'}]
            ]})
        return {'statusCode': 200, 'body': '{}'}

    # ---- PROMPT (AI prompter) ----
    if cb_data.startswith('promptfor:'):
        model_key = cb_data.split(':', 1)[1]
        answer_cb(cb_id)
        model_info = MODELS.get(model_key, MODELS[DEFAULT_MODEL])

        conn = get_db()
        try:
            set_session(conn, tid, f'prompt_wait:{model_key}')
        finally:
            conn.close()

        edit_msg(chat_id, msg_id,
            f'✨ <b>AI-промтер для {_mn(model_info)}</b>\n\n'
            f'Опишите своими словами, какую картинку хотите.\n'
            f'<b>Промпт будет составлен на русском языке.</b>\n\n'
            f'<i>Примеры:\n'
            f'• Кот в костюме космонавта\n'
            f'• Девушка на фоне осеннего парка\n'
            f'• Закат над горами в стиле масляной живописи</i>\n\n'
            f'✏️ Напишите описание:',
            reply_markup={'inline_keyboard': [
                [{'text': '🏠 Отмена', 'callback_data': 'go_start'}]
            ]})
        return {'statusCode': 200, 'body': '{}'}

    # ---- MODEL SELECTION ----
    if cb_data.startswith('model:'):
        return handle_model_selection(callback, cb_data, cb_id, chat_id, msg_id, tid)

    # ---- AFTER GENERATION ACTIONS ----
    if cb_data == 'last_result':
        return handle_last_result(callback, cb_id, chat_id, msg_id, tid)

    if cb_data == 'after_edit':
        return handle_after_edit(callback, cb_id, chat_id, tid)

    if cb_data == 'after_redesign':
        return handle_after_redesign(callback, cb_id, chat_id, tid)

    if cb_data == 'after_variations':
        return handle_after_variations(callback, cb_id, chat_id, tid)

    if cb_data == 'after_upscale':
        answer_cb(cb_id)
        edit_msg(chat_id, msg_id, '🔍 <b>Upscale изображения</b>\n\nВыберите модель для увеличения разрешения:',
                 reply_markup=upscale_keyboard())
        return {'statusCode': 200, 'body': '{}'}

    # ---- UPSCALE ----
    if cb_data.startswith('upscale:'):
        model_key = cb_data.split(':', 1)[1]
        answer_cb(cb_id, 'Выполняю upscale...')
        conn = get_db()
        try:
            uname = callback['from'].get('username', '')
            fname = callback['from'].get('first_name', 'User')
            user = get_user(conn, tid, uname, fname)
            photo_url = user.get('photo', '')
            if not photo_url:
                send_msg(chat_id, '❌ Фото не найдено.')
                return {'statusCode': 200, 'body': '{}'}

            status_resp = send_msg(chat_id, '🔍 Увеличиваю разрешение...')
            upscale_status_id = None
            if status_resp and status_resp.get('ok'):
                r = status_resp.get('result')
                if isinstance(r, dict):
                    upscale_status_id = r.get('message_id')
                elif isinstance(r, (int, str)):
                    upscale_status_id = int(r)

            import threading
            _platform_ctx = {
                'platform': get_platform(),
                'bot_token': get_bot_token(),
                'platform_data': get_platform_data(),
            }
            t = threading.Thread(target=_bg_upscale,
                                 args=(chat_id, tid, model_key, None, upscale_status_id),
                                 kwargs={'photo_url': photo_url, '_platform_ctx': _platform_ctx},
                                 daemon=True)
            t.start()
        finally:
            conn.close()
        return {'statusCode': 200, 'body': '{}'}

    # ---- INPAINT ----
    if cb_data.startswith('inpaint:'):
        model_key = cb_data.split(':', 1)[1]
        answer_cb(cb_id)
        conn = get_db()
        try:
            set_session(conn, tid, f'inpaint_wait:{model_key}')
        finally:
            conn.close()
        send_msg(chat_id,
            f'🖌 <b>Inpainting</b>\n\n'
            f'Опишите, какую область и как нужно изменить на фото.\n\n'
            f'<i>Например: "замени фон на пляж", "убери человека слева", "добавь дерево справа"</i>',
            reply_markup={'inline_keyboard': [
                [{'text': '🏠 Отмена', 'callback_data': 'go_start'}]
            ]})
        return {'statusCode': 200, 'body': '{}'}

    # ---- RATIO SELECTION ----
    if cb_data.startswith('ratio:'):
        return handle_ratio_selection(callback, cb_data, cb_id, chat_id, msg_id, tid)

    # ---- ADMIN panel helper ----
    def _show_admin_panel(conn, chat_id):
        from platform_context import get_platform
        plat_name = 'VK' if get_platform() == 'vk' else 'Telegram'
        stats = get_user_stats(conn)
        send_msg(chat_id,
            '👑 <b>Админ-панель</b>\n\n'
            f'📱 Платформа: <b>{plat_name}</b>\n'
            f'👤 Пользователей: <b>{stats["users"]}</b>\n'
            f'🖼 Всего генераций: <b>{stats["generations"]}</b>\n\n'
            'Что умеет админка:\n'
            '• 📊 Статистика — общая активность\n'
            '• 👥 Список — последние 20 пользователей\n'
            '• ➕ Выдать генерации — ввести ID/username и число\n'
            '• ➖ Списать генерации — вернуть/отнять у пользователя\n'
            '• 📢 Рассылка — отправить сообщение всем\n\n'
            'Выберите действие:',
            reply_markup=admin_keyboard())

    # ---- ADMIN ----
    if cb_data == 'admin_panel':
        if not is_admin(tid):
            answer_cb(cb_id, '⛔ Доступ только для администратора', alert=True)
            return {'statusCode': 200, 'body': '{}'}
        answer_cb(cb_id)
        conn = get_db()
        try:
            user = get_user(conn, tid, '', '')
            state = user.get('state') or ''
            if state.startswith('admin_verified_'):
                try:
                    ts = int(state.split('_', 2)[2])
                    if time.time() - ts < 1800:
                        _show_admin_panel(conn, chat_id)
                        return {'statusCode': 200, 'body': '{}'}
                except (IndexError, ValueError):
                    pass
            set_session(conn, tid, 'admin_wait_password')
            send_msg(chat_id,
                '🔑 <b>Введите пароль администратора:</b>',
                reply_markup={'inline_keyboard': [
                    [{'text': '❌ Отмена', 'callback_data': 'admin_cancel'}],
                ]})
        finally:
            conn.close()
        return {'statusCode': 200, 'body': '{}'}

    if cb_data == 'admin_stats':
        if not is_admin(tid):
            answer_cb(cb_id, '⛔ Доступ только для администратора', alert=True)
            return {'statusCode': 200, 'body': '{}'}
        answer_cb(cb_id)
        conn = get_db()
        try:
            stats = get_user_stats(conn)
            text = (
                '📊 <b>Статистика бота</b>\n\n'
                f'👤 Всего пользователей: <b>{stats["users"]}</b>\n'
                f'🆕 За 7 дней: <b>{stats["new_week"]}</b>\n'
                f'🖼 Всего генераций: <b>{stats["generations"]}</b>\n'
                f'⚡ За 24 часа: <b>{stats["gens_day"]}</b>'
            )
        finally:
            conn.close()
        send_msg(chat_id, text,
            reply_markup={'inline_keyboard': [
                [{'text': '⬅️ Назад', 'callback_data': 'admin_panel'}],
            ]})
        return {'statusCode': 200, 'body': '{}'}

    if cb_data == 'admin_users':
        if not is_admin(tid):
            answer_cb(cb_id, '⛔ Доступ только для администратора', alert=True)
            return {'statusCode': 200, 'body': '{}'}
        answer_cb(cb_id)
        conn = get_db()
        try:
            rows = get_users_list(conn)
        finally:
            conn.close()
        if not rows:
            text = '👥 <b>Пользователи</b>\n\nСписок пуст.'
        else:
            lines = ['👥 <b>Последние 20 пользователей</b>\n']
            for r in rows:
                u_tid, u_uname, u_fname, u_left, u_created = r
                handle = f'@{u_uname}' if u_uname else f'id{u_tid}'
                name = u_fname if u_fname else 'без имени'
                lines.append(f'• {name} ({handle}) — 💎 {u_left}')
            text = '\n'.join(lines)
        send_msg(chat_id, text,
            reply_markup={'inline_keyboard': [
                [{'text': '⬅️ Назад', 'callback_data': 'admin_panel'}],
            ]})
        return {'statusCode': 200, 'body': '{}'}

    if cb_data in ('admin_grant', 'admin_revoke'):
        if not is_admin(tid):
            answer_cb(cb_id, '⛔ Доступ только для администратора', alert=True)
            return {'statusCode': 200, 'body': '{}'}
        answer_cb(cb_id)
        action = 'grant' if cb_data == 'admin_grant' else 'revoke'
        title = '➕ Выдача генераций' if action == 'grant' else '➖ Списание генераций'
        conn = get_db()
        try:
            set_session(conn, tid, f'admin_wait_uid_{action}')
        finally:
            conn.close()
        from platform_context import get_platform
        is_vk = get_platform() == 'vk'
        if is_vk:
            plat_hint = 'VK ID (цифры из ссылки vk.com/idXXXXX)'
            extra = (
                'Как узнать VK ID пользователя:\n'
                '• Откройте vk.com/idXXXXX — число XXXXX и есть VK ID\n'
                '• Или нажмите "Поделиться" → "Скопировать ссылку" — '
                'число после vk.com/ в ссылке\n'
                '• В диалоге с ботом пользователь указан как "idXXXXX"\n\n'
                '💡 <b>Важно:</b> выдавать генерации можно ТОЛЬКО VK-пользователям.\n'
                'Telegram-пользователи в админке VK не видны и не обслуживаются.'
            )
        else:
            plat_hint = 'Telegram ID'
            extra = (
                'Как узнать Telegram ID:\n'
                '• @userinfobot — отправьте ему любое сообщение\n'
                '• В боте команда /whoami (если реализована)\n'
                '• ID виден в списке пользователей (админ-панель → Список)\n\n'
                '💡 <b>Важно:</b> проверьте баланс пользователя до выдачи.'
            )
        send_msg(chat_id,
            f'{title}\n\n'
            f'Отправьте <b>{plat_hint}</b> или <b>@username</b> одним сообщением.\n\n'
            f'{extra}\n\n'
            f'<i>Пример: <code>123456789</code> или <code>@username</code></i>',
            reply_markup={'inline_keyboard': [
                [{'text': '❌ Отмена', 'callback_data': 'admin_cancel'}],
            ]})
        return {'statusCode': 200, 'body': '{}'}

    if cb_data == 'admin_broadcast':
        if not is_admin(tid):
            answer_cb(cb_id, '⛔ Доступ только для администратора', alert=True)
            return {'statusCode': 200, 'body': '{}'}
        answer_cb(cb_id)
        conn = get_db()
        try:
            set_session(conn, tid, 'admin_wait_broadcast')
        finally:
            conn.close()
        send_msg(chat_id,
            '📢 <b>Рассылка всем пользователям</b>\n\n'
            'Отправьте текст сообщения, которое получат все пользователи бота.\n\n'
            'Поддерживается HTML: <b>жирный</b>, <i>курсив</i>, <code>код</code>, '
            '<a href="https://example.com">ссылки</a>.',
            reply_markup={'inline_keyboard': [
                [{'text': '❌ Отмена', 'callback_data': 'admin_cancel'}],
            ]})
        return {'statusCode': 200, 'body': '{}'}

    if cb_data == 'admin_cancel':
        if not is_admin(tid):
            answer_cb(cb_id)
            return {'statusCode': 200, 'body': '{}'}
        answer_cb(cb_id, 'Отменено')
        conn = get_db()
        try:
            set_session(conn, tid, None)
        finally:
            conn.close()
        send_msg(chat_id, '❌ Действие отменено.',
            reply_markup={'inline_keyboard': [
                [{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}],
                [{'text': '🏠 На главную', 'callback_data': 'go_start'}],
            ]})
        return {'statusCode': 200, 'body': '{}'}

    if cb_data == 'admin_broadcast_confirm':
        if not is_admin(tid):
            answer_cb(cb_id, '⛔ Доступ только для администратора', alert=True)
            return {'statusCode': 200, 'body': '{}'}
        answer_cb(cb_id, '🚀 Запуск рассылки...')
        from platform_context import get_platform
        is_vk = get_platform() == 'vk'
        conn = get_db()
        broadcast_text = None
        recipient_ids = []
        try:
            cur = conn.cursor()
            try:
                id_col = 'vk_user_id' if is_vk else 'telegram_id'
                table = 'neurophoto_vk_users' if is_vk else 'neurophoto_users'
                cur.execute(
                    f"SELECT session_photo_url FROM {SCHEMA}.{table} WHERE {id_col} = %s",
                    (tid,)
                )
                row = cur.fetchone()
                if row:
                    broadcast_text = row[0]
                cur.execute(f"SELECT {id_col} FROM {SCHEMA}.{table}")
                recipient_ids = [r[0] for r in cur.fetchall()]
            finally:
                cur.close()
            set_session(conn, tid, None)
        finally:
            conn.close()

        if not broadcast_text:
            send_msg(chat_id, '⚠️ Текст рассылки не найден.',
                reply_markup={'inline_keyboard': [
                    [{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}],
                ]})
            return {'statusCode': 200, 'body': '{}'}

        sent = 0
        failed = 0
        for uid in recipient_ids:
            try:
                res = tg('sendMessage', {
                    'chat_id': uid,
                    'text': broadcast_text,
                    'parse_mode': 'HTML',
                    'disable_web_page_preview': False,
                })
                if res.get('ok'):
                    sent += 1
                else:
                    failed += 1
            except Exception:
                failed += 1

        send_msg(chat_id,
            f'✅ <b>Рассылка завершена</b>\n\n'
            f'📨 Доставлено: <b>{sent}</b>\n'
            f'⚠️ Не доставлено: <b>{failed}</b>\n'
            f'👥 Всего получателей: <b>{len(recipient_ids)}</b>',
            reply_markup={'inline_keyboard': [
                [{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}],
                [{'text': '🏠 На главную', 'callback_data': 'go_start'}],
            ]})
        return {'statusCode': 200, 'body': '{}'}

    return {'statusCode': 200, 'body': '{}'}


# ---- MODEL SELECTION HANDLER ----

def handle_model_selection(callback, cb_data, cb_id, chat_id, msg_id, tid):
    model_key = cb_data.split(':', 1)[1]
    if model_key not in MODELS:
        answer_cb(cb_id, 'Неизвестная модель')
        return {'statusCode': 200, 'body': '{}'}

    conn = get_db()
    try:
        uname = callback['from'].get('username', '')
        fname = callback['from'].get('first_name', 'User')
        user = get_user(conn, tid, uname, fname)
        set_model(conn, tid, model_key)

        state = user.get('state', '') or ''
        saved_prompt = user.get('photo', '')

        if state == 'album_choose_model':
            return handle_album_model_selected(conn, callback, cb_id, chat_id, msg_id, tid, model_key, user)

        if state == 'caption_choose_model' and saved_prompt:
            saved_caption = user.get('media_group', '') or ''
            if saved_caption:
                set_session(conn, tid, 'choose_ratio_img', saved_prompt)
                answer_cb(cb_id, f'Выбрана: {_mn(MODELS[model_key])}')
                edit_msg(chat_id, msg_id,
                    f'🤖 Модель: <b>{_mn(MODELS[model_key])}</b>\n\n📐 Выберите соотношение сторон:',
                    reply_markup=ratio_keyboard())
            else:
                set_session(conn, tid, 'chosen_img_model', saved_prompt)
                answer_cb(cb_id, f'Выбрана: {_mn(MODELS[model_key])}')
                edit_msg(chat_id, msg_id,
                    f'✅ Модель: <b>{_mn(MODELS[model_key])}</b>\n\nТеперь напишите, что изменить на фото.',
                    reply_markup={'inline_keyboard': [[{'text': '🏠 Отмена', 'callback_data': 'go_start'}]]})
            return {'statusCode': 200, 'body': '{}'}

        if state == 'choosing_text_model' and saved_prompt:
            set_session(conn, tid, 'choose_ratio_text', saved_prompt)
            answer_cb(cb_id, f'Выбрана: {_mn(MODELS[model_key])}')
            edit_msg(chat_id, msg_id,
                f'🤖 Модель: <b>{_mn(MODELS[model_key])}</b>\n\n📐 Выберите соотношение сторон:',
                reply_markup=ratio_keyboard())
            return {'statusCode': 200, 'body': '{}'}

        # Check for style-prefixed state
        if state.startswith('choosing_text_model_with_style:'):
            style_key = state.split(':', 1)[1]
            set_session_field(conn, tid, 'session_photo_url', saved_prompt)
            set_session(conn, tid, f'choose_ratio_text_with_style:{style_key}', saved_prompt)
            answer_cb(cb_id, f'Выбрана: {_mn(MODELS[model_key])}')
            edit_msg(chat_id, msg_id,
                f'🤖 Модель: <b>{_mn(MODELS[model_key])}</b>\n\n📐 Выберите соотношение сторон:',
                reply_markup=ratio_keyboard())
            return {'statusCode': 200, 'body': '{}'}

        if state in ('waiting_prompt', 'chosen_img_model') and saved_prompt:
            set_session(conn, tid, 'chosen_img_model', saved_prompt)
            set_model(conn, tid, model_key)
            answer_cb(cb_id, f'Выбрана: {_mn(MODELS[model_key])}')
            edit_msg(chat_id, msg_id,
                f'✅ Модель: <b>{_mn(MODELS[model_key])}</b>\n\nТеперь напишите, что изменить на фото.',
                reply_markup={'inline_keyboard': [[{'text': '🏠 Отмена', 'callback_data': 'go_start'}]]})
            return {'statusCode': 200, 'body': '{}'}

        # Default
        answer_cb(cb_id, f'Выбрана: {_mn(MODELS[model_key])}')
        edit_msg(chat_id, msg_id,
            f'✅ Модель: {_mn(MODELS[model_key])}\n'
            f'<i>{MODELS[model_key]["desc"]}</i>\n\n'
            f'Отправьте фото или текст для генерации!',
            reply_markup={'inline_keyboard': [[{'text': '🏠 Главное меню', 'callback_data': 'go_start'}]]})
    finally:
        conn.close()
    return {'statusCode': 200, 'body': '{}'}


def handle_album_model_selected(conn, callback, cb_id, chat_id, msg_id, tid, model_key, user):
    mg = user.get('media_group', '')
    saved_caption = user.get('photo', '')
    set_model(conn, tid, model_key)

    if saved_caption and mg:
        set_session_album(conn, tid, 'choose_ratio_album', mg)
        set_session_field(conn, tid, 'session_photo_url', saved_caption)
        answer_cb(cb_id, f'Выбрана: {_mn(MODELS[model_key])}')
        edit_msg(chat_id, msg_id,
            f'🤖 Модель: <b>{_mn(MODELS[model_key])}</b>\n\n📐 Выберите соотношение сторон:',
            reply_markup=ratio_keyboard())
    else:
        set_session_album(conn, tid, 'waiting_album_prompt', mg)
        answer_cb(cb_id, f'Выбрана: {_mn(MODELS[model_key])}')
        edit_msg(chat_id, msg_id,
            f'✅ Модель: <b>{_mn(MODELS[model_key])}</b>\n\n'
            f'✍️ Напишите, что сделать с этими фотографиями.',
            reply_markup={'inline_keyboard': [[{'text': '🏠 Отмена', 'callback_data': 'go_start'}]]})
    return {'statusCode': 200, 'body': '{}'}


# ---- RATIO SELECTION HANDLER ----

def handle_ratio_selection(callback, cb_data, cb_id, chat_id, msg_id, tid):
    ratio_key = cb_data.split(':', 1)[1]
    if ratio_key not in ASPECT_RATIOS:
        answer_cb(cb_id, 'Неизвестный размер')
        return {'statusCode': 200, 'body': '{}'}

    ratio_info = ASPECT_RATIOS[ratio_key]
    answer_cb(cb_id, f'{ratio_info["icon"]} {ratio_info["label"]}')

    conn = get_db()
    try:
        uname = callback['from'].get('username', '')
        fname = callback['from'].get('first_name', 'User')
        user = get_user(conn, tid, uname, fname)
        state = user.get('state', '') or ''

        # Extract style preset from state if present
        style_preset = None
        if state.startswith('choose_ratio_text_with_style:'):
            style_preset = state.split(':', 1)[1]

        if state in ('choose_ratio_text',) or state.startswith('choose_ratio_text_with_style:'):
            saved_prompt = user.get('photo', '')
            if not saved_prompt:
                send_msg(chat_id, '❌ Промпт не найден. Начните заново.')
                set_session(conn, tid, None)
                return {'statusCode': 200, 'body': '{}'}

            model_info = MODELS.get(user['model'], MODELS[DEFAULT_MODEL])
            edit_msg(chat_id, msg_id,
                f'🎨 Генерирую через {_mn(model_info)}...\nОбычно 15-60 секунд.')

            do_generate(conn, chat_id, tid, user, saved_prompt,
                       skip_status_msg=True, aspect_ratio=ratio_key,
                       style_preset=style_preset,
                       status_msg_id=msg_id)

        elif state == 'choose_ratio_img':
            photo_url = user.get('photo', '')
            saved_caption = user.get('media_group', '') or ''
            if not photo_url or not saved_caption:
                send_msg(chat_id, '❌ Данные устарели. Отправьте фото заново.')
                set_session(conn, tid, None)
                return {'statusCode': 200, 'body': '{}'}

            model_info = MODELS.get(user['model'], MODELS[DEFAULT_MODEL])
            edit_msg(chat_id, msg_id,
                f'🎨 Генерирую через {_mn(model_info)}...\nОбычно 15-60 секунд.')

            do_generate(conn, chat_id, tid, user, saved_caption,
                       photo_url=photo_url, skip_status_msg=True,
                       aspect_ratio=ratio_key,
                       status_msg_id=msg_id)

        elif state == 'choose_ratio_album':
            mg = get_user_media_group(conn, tid)
            saved_caption = user.get('photo', '')
            if not mg or not saved_caption:
                send_msg(chat_id, '❌ Данные устарели. Отправьте фото заново.')
                set_session(conn, tid, None)
                return {'statusCode': 200, 'body': '{}'}

            cdn_urls = get_album_photos(conn, tid, mg)
            if len(cdn_urls) < 2:
                send_msg(chat_id, '❌ Фото не найдены. Отправьте альбом заново.')
                set_session(conn, tid, None)
                return {'statusCode': 200, 'body': '{}'}

            model_info = MODELS.get(user['model'], MODELS[DEFAULT_MODEL])
            edit_msg(chat_id, msg_id,
                f'🎨 Генерирую через {_mn(model_info)}...\nОбычно 15-60 секунд.')

            do_generate(conn, chat_id, tid, user, saved_caption,
                       photo_cdn_urls=cdn_urls, skip_status_msg=True,
                       aspect_ratio=ratio_key,
                       status_msg_id=msg_id)

        else:
            set_session(conn, tid, None)
            edit_msg(chat_id, msg_id,
                '❌ Сессия устарела. Начните заново.',
                reply_markup=start_keyboard(show_admin=is_admin(tid)))
    finally:
        conn.close()
    return {'statusCode': 200, 'body': '{}'}


# ---- AFTER GENERATION HANDLERS ----

def handle_last_result(callback, cb_id, chat_id, msg_id, tid):
    answer_cb(cb_id)
    conn = get_db()
    try:
        uname = callback['from'].get('username', '')
        fname = callback['from'].get('first_name', 'User')
        user = get_user(conn, tid, uname, fname)
        last_gen = get_last_generation(conn, tid)
        model_info = MODELS.get(last_gen['model'], {}) if last_gen else {}
        model_name = model_info.get('name', (last_gen or {}).get('model', ''))
        caption = f'🖼 <b>Последний результат</b>\nМодель: {model_name}\n💎 Генераций: <b>{remaining(user)}</b>'
        if last_gen and last_gen['url']:
            set_session(conn, tid, 'after_gen', last_gen['url'])
            res = send_photo_url(chat_id, last_gen['url'], caption, reply_markup=after_gen_keyboard())
            if not res.get('ok'):
                # Try local cache for VK
                local_data = _load_local_image(tid)
                if local_data:
                    res2 = send_photo_bytes(chat_id, local_data, caption, reply_markup=after_gen_keyboard())
                    if res2.get('ok'):
                        print(f"[VK] sent last result from local cache for tid={tid}", flush=True)
                        return {'statusCode': 200, 'body': '{}'}
                send_msg(chat_id, '❌ Не удалось загрузить последний результат.',
                    reply_markup=start_keyboard(show_admin=is_admin(tid)))
        elif last_gen and not last_gen['url']:
            # No CDN URL — try local cache (VK upload may have failed)
            local_data = _load_local_image(tid)
            if local_data:
                res = send_photo_bytes(chat_id, local_data, caption, reply_markup=after_gen_keyboard())
                if res.get('ok'):
                    print(f"[VK] sent last result from local cache for tid={tid}", flush=True)
                    return {'statusCode': 200, 'body': '{}'}
            send_msg(chat_id, '❌ Не удалось загрузить последний результат. Сгенерируйте новое изображение.',
                reply_markup=start_keyboard(show_admin=is_admin(tid)))
        else:
            send_msg(chat_id, 'У вас пока нет сгенерированных изображений.',
                reply_markup=start_keyboard(show_admin=is_admin(tid)))
    finally:
        conn.close()
    return {'statusCode': 200, 'body': '{}'}


def _load_local_image(tid):
    """Try to find a locally cached image for the given user tid."""
    try:
        cache_dir = Path(__file__).parent.parent.parent / 'static' / 'neurophoto'
        if not cache_dir.is_dir():
            return None
        patterns = [f'{tid}_*', f'inpaint_{tid}_*', f'upscale_{tid}_*', f'var_{tid}_*']
        best_file = None
        best_time = 0
        for pat in patterns:
            for f in sorted(glob.glob(str(cache_dir / pat)), key=os.path.getmtime, reverse=True):
                mtime = os.path.getmtime(f)
                if mtime > best_time:
                    best_time = mtime
                    best_file = f
        if best_file:
            with open(best_file, 'rb') as f:
                return f.read()
    except Exception as e:
        print(f"[VK] _load_local_image error: {e}", flush=True)
    return None


def handle_after_edit(callback, cb_id, chat_id, tid):
    answer_cb(cb_id)
    conn = get_db()
    try:
        uname = callback['from'].get('username', '')
        fname = callback['from'].get('first_name', 'User')
        user = get_user(conn, tid, uname, fname)
        photo_url = user.get('photo')
        if photo_url and user.get('state') == 'after_gen':
            current_model = user.get('model', DEFAULT_MODEL)
            model_info = MODELS.get(current_model, MODELS[DEFAULT_MODEL])
            if model_info.get('mode') == 'text2img':
                set_model(conn, tid, DEFAULT_MODEL)
            set_session(conn, tid, 'chosen_img_model', photo_url)
            send_msg(chat_id,
                '✏️ <b>Редактирование</b>\n\n'
                'Напишите, что изменить на этой картинке.',
                reply_markup={'inline_keyboard': [
                    [{'text': '🤖 Сменить модель', 'callback_data': 'show_img_models'}],
                    [{'text': '🏠 Отмена', 'callback_data': 'go_start'}]
                ]})
        else:
            send_msg(chat_id, '📸 Отправьте фото, которое хотите отредактировать.',
                reply_markup={'inline_keyboard': [
                    [{'text': '🏠 На главную', 'callback_data': 'go_start'}]
                ]})
    finally:
        conn.close()
    return {'statusCode': 200, 'body': '{}'}


def handle_after_redesign(callback, cb_id, chat_id, tid):
    answer_cb(cb_id)
    conn = get_db()
    try:
        uname = callback['from'].get('username', '')
        fname = callback['from'].get('first_name', 'User')
        user = get_user(conn, tid, uname, fname)
        original_url = user.get('original_photo') or user.get('photo')
        if original_url and user.get('state') == 'after_gen':
            current_model = user.get('model', DEFAULT_MODEL)
            model_info = MODELS.get(current_model, MODELS[DEFAULT_MODEL])
            if model_info.get('mode') == 'text2img':
                set_model(conn, tid, DEFAULT_MODEL)
            set_session(conn, tid, 'chosen_img_model', original_url)
            send_msg(chat_id,
                '🎨 <b>Сменить дизайн</b>\n\n'
                'Опишите новый стиль для вашего исходного фото.',
                reply_markup={'inline_keyboard': [
                    [{'text': '🤖 Сменить модель', 'callback_data': 'show_img_models'}],
                    [{'text': '🏠 Отмена', 'callback_data': 'go_start'}]
                ]})
        else:
            send_msg(chat_id, '📸 Отправьте фото для смены дизайна.',
                reply_markup={'inline_keyboard': [
                    [{'text': '🏠 На главную', 'callback_data': 'go_start'}]
                ]})
    finally:
        conn.close()
    return {'statusCode': 200, 'body': '{}'}


def handle_after_variations(callback, cb_id, chat_id, tid):
    answer_cb(cb_id)
    conn = get_db()
    try:
        uname = callback['from'].get('username', '')
        fname = callback['from'].get('first_name', 'User')
        user = get_user(conn, tid, uname, fname)
        photo_url = user.get('photo')
        if photo_url and user.get('state') == 'after_gen':
            model_key = user.get('model', DEFAULT_MODEL)
            set_session(conn, tid, 'generating')

            status_resp = send_msg(chat_id, '🔄 Генерирую вариации...')
            var_status_id = None
            if status_resp and status_resp.get('ok'):
                r = status_resp.get('result')
                if isinstance(r, dict):
                    var_status_id = r.get('message_id')
                elif isinstance(r, (int, str)):
                    var_status_id = int(r)

            import threading
            _platform_ctx = {
                'platform': get_platform(),
                'bot_token': get_bot_token(),
                'platform_data': get_platform_data(),
            }
            t = threading.Thread(target=_bg_variation,
                                 args=(chat_id, tid, model_key, None, var_status_id),
                                 kwargs={'photo_url': photo_url, '_platform_ctx': _platform_ctx},
                                 daemon=True)
            t.start()
        else:
            send_msg(chat_id, '📸 Сначала сгенерируйте изображение.')
    finally:
        conn.close()
    return {'statusCode': 200, 'body': '{}'}
