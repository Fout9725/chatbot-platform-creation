import json
import threading
import urllib.request
from exp_config import (
    QUESTIONS, WELCOME_MESSAGE, WELCOME_VIDEO_YANDEX_URL,
    MAX_ANSWER_LENGTH, SELF_URL,
    PRICE_FIRST, PRICE_REPEAT
)
from tg import send_msg, send_long_msg, send_buttons, send_video, get_yandex_download_url
from db import (
    get_db, put_db, ensure_conn, get_or_create_user, reset_user,
    save_answer, update_step, get_answer, get_all_answers,
    mark_finished, set_generating, set_status
)
from ai import generate_unpacking
from payment import create_payment

_welcome_video_file_id = None


def send_welcome_video(chat_id):
    global _welcome_video_file_id

    if _welcome_video_file_id:
        result = send_video(chat_id, _welcome_video_file_id, WELCOME_MESSAGE)
        if result and result.get('ok'):
            return result
        _welcome_video_file_id = None

    download_url = get_yandex_download_url(WELCOME_VIDEO_YANDEX_URL)
    if not download_url:
        return None

    result = send_video(chat_id, download_url, WELCOME_MESSAGE)
    if result and result.get('ok'):
        video_obj = result.get('result', {}).get('video')
        if video_obj and video_obj.get('file_id'):
            _welcome_video_file_id = video_obj['file_id']
            print(f'[VIDEO] Cached file_id: {_welcome_video_file_id[:20]}...')

    return result


def handle_start(conn, chat_id, telegram_id, username, first_name):
    reset_user(conn, telegram_id, username, first_name)
    video_result = send_welcome_video(chat_id)
    if not video_result or not video_result.get('ok'):
        send_msg(chat_id, f'{WELCOME_MESSAGE}\n\n📌 Вопрос 1 из 17:\n\n{QUESTIONS[1]}')
    else:
        send_msg(chat_id, f'📌 Вопрос 1 из 17:\n\n{QUESTIONS[1]}')


def handle_answer(conn, chat_id, telegram_id, text, current_step):
    import time as _t
    _t0 = _t.time()
    if current_step < 1 or current_step > 17:
        send_msg(chat_id, 'Напишите /start чтобы начать распаковку экспертности.')
        return

    if len(text) > MAX_ANSWER_LENGTH:
        send_msg(chat_id, f'❌ Ответ слишком длинный (макс. {MAX_ANSWER_LENGTH} символов). Сократите.')
        return

    question_text = QUESTIONS[current_step]
    save_answer(conn, telegram_id, current_step, question_text, text)
    _t1 = _t.time()

    next_step = current_step + 1
    update_step(conn, telegram_id, next_step)
    _t2 = _t.time()

    if next_step <= 17:
        send_msg(chat_id, f'✅ Ответ сохранён!\n\n📌 Вопрос {next_step} из 17:\n\n{QUESTIONS[next_step]}')
    else:
        send_msg(
            chat_id,
            '🎯 Отлично! Все 17 вопросов пройдены!\n\n'
            'Напишите Готово — и я подготовлю вашу персональную распаковку экспертности.'
        )
    _t3 = _t.time()
    if _t3 - _t0 > 0.3:
        print(f"[EXPERT] answer q{current_step} save={_t1-_t0:.3f}s step={_t2-_t1:.3f}s send={_t3-_t2:.3f}s total={_t3-_t0:.3f}s", flush=True)


def handle_back(conn, chat_id, telegram_id, current_step):
    if current_step <= 1:
        send_msg(chat_id, 'Вы в самом начале. Нельзя вернуться назад.')
        return

    prev_step = current_step - 1
    update_step(conn, telegram_id, prev_step)

    saved = get_answer(conn, telegram_id, prev_step)
    answer_hint = ''
    if saved:
        answer_hint = f'\n\nВаш предыдущий ответ: {saved["answer"][:200]}'

    send_msg(
        chat_id,
        f'👈 Вернулись к вопросу {prev_step} из 17:\n\n{QUESTIONS[prev_step]}{answer_hint}'
    )


def handle_edit(conn, chat_id, telegram_id, current_step, parts):
    if len(parts) < 2 or not parts[1].isdigit():
        send_msg(chat_id, 'Пример: /edit 5 — изменить ответ на вопрос 5')
        return

    q_num = int(parts[1])
    if q_num < 1 or q_num > 17:
        send_msg(chat_id, 'Номер вопроса должен быть от 1 до 17.')
        return

    saved = get_answer(conn, telegram_id, q_num)
    answer_hint = ''
    if saved:
        answer_hint = f'\n\nВаш текущий ответ: {saved["answer"][:300]}'
        send_msg(
            chat_id,
            f'✏️ Вопрос {q_num}:\n\n{QUESTIONS[q_num]}{answer_hint}\n\n'
            f'Напишите новый ответ на этот вопрос:'
        )
        update_step(conn, telegram_id, q_num)
    else:
        send_msg(chat_id, f'❌ Вы ещё не отвечали на вопрос {q_num}.')
        update_step(conn, telegram_id, q_num)
        send_msg(chat_id, f'📌 Вопрос {q_num} из 17:\n\n{QUESTIONS[q_num]}')


def handle_progress(conn, chat_id, telegram_id):
    answers = get_all_answers(conn, telegram_id)
    answered = len(answers)
    send_msg(
        chat_id,
        f'📊 Прогресс: {answered} из 17 вопросов\n\n'
        f'Отвеченные вопросы:\n' +
        '\n'.join(f'• Вопрос {a[0]}: {a[2][:80]}...' for a in answers) +
        f'\n\nКоманды: /back — вернуться, /edit N — изменить ответ N, Готово — получить распаковку'
    )


def handle_done(conn, chat_id, telegram_id):
    answers = get_all_answers(conn, telegram_id)
    if len(answers) < 17:
        send_msg(
            chat_id,
            f'⚠️ Вы ответили только на {len(answers)} из 17 вопросов. '
            f'Пожалуйста, завершите все вопросы перед получением распаковки.'
        )
        return

    user = get_or_create_user(conn, telegram_id, '', '')
    current_status = user['status']
    generations_count = user['generations_count']
    payment_status = user['payment_status']

    if current_status == 'generating':
        send_msg(chat_id, '⏳ Генерация уже запущена. Пожалуйста, дождитесь результата.')
        return

    if current_status == 'finished':
        send_msg(chat_id, '✅ Ваша распаковка уже была сгенерирована. Чтобы пройти заново — напишите /start')
        return

    if payment_status != 'paid':
        is_first = (generations_count == 0)
        price = PRICE_FIRST if is_first else PRICE_REPEAT

        if is_first:
            price_text = f'💰 Стоимость первой распаковки: <b>{PRICE_FIRST} ₽</b>'
        else:
            price_text = f'💰 Стоимость повторной распаковки: <b>{PRICE_REPEAT} ₽</b>'

        payment_url, err = create_payment(telegram_id, is_first)
        if err or not payment_url:
            send_msg(chat_id, f'❌ Ошибка создания платежа: {err}\nПопробуйте позже — напишите Готово')
            return

        send_buttons(
            chat_id,
            f'{price_text}\n\n'
            f'Нажмите кнопку ниже для перехода к оплате.\n'
            f'После оплаты напишите Готово — и я сгенерирую распаковку.',
            [[{'text': f'💳 Оплатить {price} ₽', 'url': payment_url}]]
        )
        return

    set_generating(conn, telegram_id)
    send_msg(
        chat_id,
        '⏳ Генерирую вашу персональную распаковку экспертности... '
        'Это может занять 2-4 минуты. Я напишу, когда будет готово.'
    )

    def fire_async():
        payload = json.dumps({
            '_internal': 'generate',
            'chat_id': chat_id,
            'telegram_id': telegram_id
        }).encode('utf-8')
        try:
            req = urllib.request.Request(
                SELF_URL, data=payload,
                headers={'Content-Type': 'application/json'}
            )
            urllib.request.urlopen(req, timeout=300)
        except urllib.error.HTTPError:
            send_msg(chat_id, '❌ Ошибка при генерации распаковки. Попробуйте позже.')
        except urllib.error.URLError:
            send_msg(chat_id, '❌ Сервис генерации недоступен. Попробуйте через минуту.')
        except Exception:
            pass

    t = threading.Thread(target=fire_async)
    t.start()


def handle_generate(conn, chat_id, telegram_id):
    answers = get_all_answers(conn, telegram_id)
    answers_text = ''
    for q_num, q_text, answer in answers:
        answers_text += f'Вопрос {q_num}: {q_text}\nОтвет: {answer}\n\n'

    print(f'[GENERATE] Starting VseGPT call for {telegram_id}')
    result, err = generate_unpacking(answers_text)

    conn = ensure_conn(conn)

    if result:
        print(f'[GENERATE] Success for {telegram_id}, length={len(result)}')
        send_msg(chat_id, '✅ Ваша распаковка экспертности готова!\n\n' + '=' * 30)
        send_long_msg(chat_id, result)
        mark_finished(conn, telegram_id)
        send_msg(
            chat_id,
            '\n🎉 Распаковка завершена!\n\n'
            '• /start — пройти заново\n'
            '• /progress — посмотреть свои ответы'
        )
    else:
        print(f'[GENERATE] Failed for {telegram_id}: {err}')
        set_status(conn, telegram_id, 'new')
        send_msg(
            chat_id,
            f'❌ Не удалось получить ответ от нейросети.\n'
            f'Ошибка: {err}\n\n'
            f'Попробуйте позже — напишите Готово'
        )


def handle_message(update):
    import time as _t
    _t0 = _t.time()
    message = update.get('message')
    if not message:
        return

    chat_id = message['chat']['id']
    telegram_id = str(message['from']['id'])
    username = message['from'].get('username', '')
    first_name = message['from'].get('first_name', '')
    text = message.get('text', '').strip()

    if not text:
        return

    conn = None
    try:
        conn = get_db()
        conn = ensure_conn(conn)
        _t1 = _t.time()

        if text == '/done' or text.lower() == '/готово' or text.lower() == 'готово':
            handle_done(conn, chat_id, telegram_id)
        elif text.startswith('/start'):
            handle_start(conn, chat_id, telegram_id, username, first_name)
        elif text == '/back':
            user = get_or_create_user(conn, telegram_id, username, first_name)
            handle_back(conn, chat_id, telegram_id, user['question_step'])
        elif text == '/progress' or text == '/status':
            handle_progress(conn, chat_id, telegram_id)
        elif text.startswith('/edit'):
            user = get_or_create_user(conn, telegram_id, username, first_name)
            handle_edit(conn, chat_id, telegram_id, user['question_step'], text.split())
        else:
            user = get_or_create_user(conn, telegram_id, username, first_name)
            current_step = user['question_step']
            if current_step == 0:
                handle_start(conn, chat_id, telegram_id, username, first_name)
            elif current_step > 17:
                send_msg(
                    chat_id,
                    '✅ Вы уже ответили на все вопросы! '
                    'Напишите Готово для получения распаковки.'
                )
            else:
                handle_answer(conn, chat_id, telegram_id, text, current_step)
        _t2 = _t.time()
        if _t2 - _t0 > 0.3:
            print(f"[EXPERT] {text[:20]} db={_t1-_t0:.3f}s handle={_t2-_t1:.3f}s total={_t2-_t0:.3f}s", flush=True)
    finally:
        put_db(conn)
