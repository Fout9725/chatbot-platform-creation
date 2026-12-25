"""Telegram бот-квалификатор для предпринимателей. Задаёт вопросы, подбирает решения по автоматизации и собирает заявки на консультацию."""

import json
import os
import logging
import psycopg2
import requests
from datetime import datetime

from qual_config import (
    WELCOME_TEXT, EXAMPLES_TEXT,
    QUESTION_1_TEXT, QUESTION_1_OPTIONS,
    QUESTION_2_TEXT, QUESTION_2_OPTIONS,
    QUESTION_3_TEXT, QUESTION_3_OPTIONS,
    QUESTION_4_TEXT, QUESTION_4_OPTIONS,
    CONSULTATION_TEXT, ASK_NAME_TEXT, ASK_CONTACT_TEXT,
    ASK_FORMAT_TEXT, FORMAT_OPTIONS,
    ASK_TIME_TEXT, TIME_OPTIONS,
    LEAD_SENT_TEXT, CHANNEL_LINK,
    HELP_TEXT, ABOUT_TEXT, BUTTON_INCORRECT_TEXT,
    FREE_TEXT_RESPONSES, SOLUTIONS, CASES, OBJECTIONS,
    CALLBACK_MAP, REVERSE_CALLBACK_MAP,
    WELCOME_VIDEO_YANDEX_PUBLIC_URL,
)
from tg import (
    send_message, send_message_inline, send_message_contact_keyboard,
    remove_keyboard, send_video, answer_callback,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ.get("QUALIFIER_BOT_TOKEN", "")
ADMIN_CHAT_ID = os.environ.get("QUALIFIER_ADMIN_CHAT_ID", "")
NOTIFY_CHAT_ID = os.environ.get("QUALIFIER_NOTIFY_CHAT_ID", "")
DATABASE_URL = os.environ.get("DATABASE_URL", "")
DB_SCHEMA = os.environ.get("MAIN_DB_SCHEMA", "public")
VSEGPT_API_KEY = os.environ.get("VSEGPT_API_KEY", "")


def _qual_tbl(name):
    """Return qualified table name based on current platform."""
    from platform_context import get_platform
    prefix = "qualifier_vk_" if get_platform() == "vk" else "qualifier_"
    return f"{DB_SCHEMA}.{prefix}{name}"


def _qual_id_col():
    """Return user ID column name based on current platform."""
    from platform_context import get_platform
    return "vk_user_id" if get_platform() == "vk" else "user_id"

# Кэш file_id приветственного видео (чтобы не скачивать каждый раз)
_welcome_video_file_id = None


def get_yandex_download_url(public_url):
    """Получить прямую ссылку на скачивание с Яндекс.Диска по публичной ссылке."""
    try:
        api_url = f"https://cloud-api.yandex.net/v1/disk/public/resources/download?public_key={public_url}"
        resp = requests.get(api_url, timeout=10)
        data = resp.json()
        return data.get("href")
    except Exception as e:
        logger.error(f"[YANDEX] Failed to get download URL: {e}")
        return None


def send_welcome_video(chat_id, caption=None, buttons=None):
    """Отправить приветственное видео с Яндекс.Диска. Кэширует file_id после первой отправки."""
    global _welcome_video_file_id

    reply_markup = None
    if buttons:
        keyboard = []
        for btn in buttons:
            if isinstance(btn, dict):
                keyboard.append([btn])
            else:
                cb_key = REVERSE_CALLBACK_MAP.get(btn, btn[:64])
                keyboard.append([{"text": btn, "callback_data": cb_key}])
        reply_markup = {"inline_keyboard": keyboard}

    # Если уже есть закэшированный file_id — используем его
    if _welcome_video_file_id:
        logger.info(f"[VIDEO] Sending with cached file_id: {_welcome_video_file_id[:20]}...")
        result = send_video(chat_id, _welcome_video_file_id, caption, reply_markup)
        if result.get("ok"):
            return result
        else:
            logger.warning(f"[VIDEO] Cached file_id failed, re-downloading: {result}")
            _welcome_video_file_id = None

    # Получаем прямую ссылку с Яндекс.Диска
    download_url = get_yandex_download_url(WELCOME_VIDEO_YANDEX_PUBLIC_URL)
    if not download_url:
        logger.error("[VIDEO] Could not get download URL from Yandex Disk")
        return None

    logger.info("[VIDEO] Sending video from Yandex Disk URL...")
    result = send_video(chat_id, download_url, caption, reply_markup)

    # Кэшируем file_id для следующих отправок
    if result.get("ok"):
        video_obj = result.get("result", {}).get("video")
        if video_obj and video_obj.get("file_id"):
            _welcome_video_file_id = video_obj["file_id"]
            logger.info(f"[VIDEO] Cached file_id: {_welcome_video_file_id[:20]}...")
    else:
        logger.error(f"[VIDEO] Failed to send video: {result}")

    return result


STATES = {
    "start": "start",
    "q1": "question_1",
    "q1_custom": "question_1_custom",
    "q2": "question_2",
    "q3": "question_3",
    "q4": "question_4",
    "results": "results",
    "case": "case",
    "consultation_intro": "consultation_intro",
    "ask_name": "ask_name",
    "ask_contact": "ask_contact",
    "ask_format": "ask_format",
    "ask_time": "ask_time",
    "ask_time_custom": "ask_time_custom",
    "done": "done",
}


def get_db():
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = True
    return conn


def db_execute(query, params=None):
    conn = get_db()
    cur = conn.cursor()
    if params:
        cur.execute(query, params)
    else:
        cur.execute(query)
    try:
        rows = cur.fetchall()
    except Exception:
        rows = []
    cur.close()
    conn.close()
    return rows


def get_or_create_user(user_id, username, first_name, utm_source=None):
    rows = db_execute(
        f"SELECT current_state FROM {_qual_tbl('users')} WHERE {_qual_id_col()} = %s",
        [user_id],
    )
    if rows:
        db_execute(
            f"UPDATE {_qual_tbl('users')} SET last_active_at = NOW() WHERE {_qual_id_col()} = %s",
            [user_id],
        )
        return rows[0][0]
    db_execute(
        f"INSERT INTO {_qual_tbl('users')} ({_qual_id_col()}, username, first_name, utm_source) VALUES (%s, %s, %s, %s)",
        [user_id, username, first_name, utm_source],
    )
    return "start"


def set_state(user_id, state):
    db_execute(
        f"UPDATE {_qual_tbl('users')} SET current_state = %s, last_active_at = NOW() WHERE {_qual_id_col()} = %s",
        [state, user_id],
    )


def get_state(user_id):
    rows = db_execute(
        f"SELECT current_state FROM {_qual_tbl('users')} WHERE {_qual_id_col()} = %s",
        [user_id],
    )
    if rows:
        return rows[0][0]
    return "start"


def save_answer(user_id, field, value):
    rows = db_execute(
        f"SELECT 1 FROM {_qual_tbl('answers')} WHERE {_qual_id_col()} = %s AND completed_at IS NULL",
        [user_id],
    )
    if not rows:
        db_execute(
            f"INSERT INTO {_qual_tbl('answers')} ({_qual_id_col()}) VALUES (%s)",
            [user_id],
        )
    db_execute(
        f"UPDATE {_qual_tbl('answers')} SET {field} = %s WHERE {_qual_id_col()} = %s AND completed_at IS NULL",
        [value, user_id],
    )


def complete_answers(user_id):
    db_execute(
        f"UPDATE {_qual_tbl('answers')} SET completed_at = NOW() WHERE {_qual_id_col()} = %s AND completed_at IS NULL",
        [user_id],
    )


def get_answers(user_id):
    rows = db_execute(
        f"SELECT niche, pain, automation_level, sales_channel FROM {_qual_tbl('answers')} WHERE {_qual_id_col()} = %s ORDER BY id DESC LIMIT 1",
        [user_id],
    )
    if rows:
        return {
            "niche": rows[0][0],
            "pain": rows[0][1],
            "automation_level": rows[0][2],
            "sales_channel": rows[0][3],
        }
    return {}


def save_lead(user_id, field, value):
    rows = db_execute(
        f"SELECT 1 FROM {_qual_tbl('leads')} WHERE {_qual_id_col()} = %s AND status = 'new'",
        [user_id],
    )
    if not rows:
        db_execute(
            f"INSERT INTO {_qual_tbl('leads')} ({_qual_id_col()}) VALUES (%s)",
            [user_id],
        )
    db_execute(
        f"UPDATE {_qual_tbl('leads')} SET {field} = %s WHERE {_qual_id_col()} = %s AND status = 'new'",
        [value, user_id],
    )


def get_lead(user_id):
    rows = db_execute(
        f"SELECT contact_name, contact_phone, contact_telegram, preferred_format, preferred_time FROM {_qual_tbl('leads')} WHERE {_qual_id_col()} = %s AND status = 'new' ORDER BY id DESC LIMIT 1",
        [user_id],
    )
    if rows:
        return {
            "contact_name": rows[0][0],
            "contact_phone": rows[0][1],
            "contact_telegram": rows[0][2],
            "preferred_format": rows[0][3],
            "preferred_time": rows[0][4],
        }
    return {}


def build_solutions_text(pain):
    data = SOLUTIONS.get(pain)
    if not data:
        return "Я подобрал для вас несколько решений. Давайте обсудим их на консультации!"

    text = f"✅ Понял вашу ситуацию\n\n{data['intro']}\n\nВот что можно автоматизировать в вашем случае:"

    for i, sol in enumerate(data["solutions"], 1):
        text += f"\n\n━━━━━━━━━━━━━━━━━━━━\n🤖 РЕШЕНИЕ {i}: {sol['title']}\n\n<b>Что делает:</b>\n{sol['description']}\n\n<b>Что это даёт:</b>\n{sol['benefit']}"

    text += "\n\n━━━━━━━━━━━━━━━━━━━━"
    return text


def get_case_for_niche(niche):
    if niche in CASES:
        return CASES[niche]
    return CASES["default"]


def generate_ai_solutions(answers):
    if not VSEGPT_API_KEY:
        return None

    niche = answers.get("niche", "не указано")
    pain = answers.get("pain", "не указано")
    automation = answers.get("automation_level", "не указано")
    channel = answers.get("sales_channel", "не указано")

    prompt = f"""Ты — эксперт по автоматизации бизнес-процессов с помощью чат-ботов и ИИ.

Пользователь прошёл диагностику:
- Ниша: {niche}
- Главная боль: {pain}
- Уровень автоматизации: {automation}
- Основной канал продаж: {channel}

Напиши короткое персонализированное дополнение к рекомендациям (2-3 предложения). 
Учти специфику ниши и канала продаж. Без технических терминов, простым языком.
Обращайся на "вы". Начни с конкретного совета."""

    try:
        resp = requests.post(
            "https://api.vsegpt.ru/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {VSEGPT_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "deepseek/deepseek-chat-3.1-alt-fast",
                "messages": [
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 500,
                "temperature": 0.7,
            },
            timeout=30,
        )
        data = resp.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return content.strip() if content else None
    except Exception as e:
        logger.error(f"AI error: {e}")
        return None


def send_admin_notification(user_id, username, answers, lead):
    from platform_context import get_platform
    is_vk = get_platform() == 'vk'
    # VK platform can't send to Telegram chat IDs, skip admin notification
    if is_vk:
        return
    target_chat = NOTIFY_CHAT_ID or ADMIN_CHAT_ID
    if not target_chat:
        logger.warning(f"[ADMIN] No notification chat configured, skipping for user {user_id}")
        return
    logger.info(f"[ADMIN] Sending notification to {target_chat} about user {user_id}")

    now = datetime.now().strftime("%d.%m.%Y %H:%M")
    contact = lead.get("contact_phone") or lead.get("contact_telegram") or "не указан"

    text = f"""НОВАЯ ЗАЯВКА НА КОНСУЛЬТАЦИЮ

👤 Имя: {lead.get('contact_name', 'не указано')}
📱 Контакт: {contact}
🔗 {'VK' if is_vk else 'Telegram'} ID: {user_id}
🔗 Username: @{username if username else 'нет'}

📊 ДАННЫЕ КВАЛИФИКАЦИИ:
Ниша: {answers.get('niche', 'не указано')}
Основная боль: {answers.get('pain', 'не указано')}
Уровень автоматизации: {answers.get('automation_level', 'не указано')}
Канал продаж: {answers.get('sales_channel', 'не указано')}

⚙️ ПРЕДПОЧТЕНИЯ ПО СВЯЗИ:
Формат: {lead.get('preferred_format', 'не указано')}
Время: {lead.get('preferred_time', 'не указано')}

🕐 Заявка создана: {now}"""

    buttons = {"inline_keyboard": []}
    if not is_vk:
        buttons["inline_keyboard"].append(
            [{"text": "✍️ Написать клиенту", "url": f"tg://user?id={user_id}"}]
        )

    result = send_message(target_chat, text, buttons)
    print(f"[ADMIN] send_message to {target_chat} result: {result}")


def handle_start(chat_id, user_id, username, first_name, start_param=None):
    print(f"[QUALIFIER] handle_start called: chat={chat_id} user={user_id} name={first_name} param={start_param}")
    utm = start_param if start_param and start_param != "start" else None
    get_or_create_user(user_id, username, first_name, utm)
    set_state(user_id, STATES["start"])

    db_execute(
        f"DELETE FROM {_qual_tbl('answers')} WHERE {_qual_id_col()} = %s AND completed_at IS NULL",
        [user_id],
    )

    # Отправляем приветственное видео с текстом и кнопками
    video_result = send_welcome_video(
        chat_id,
        caption=WELCOME_TEXT,
        buttons=[
            "Поехали 🚀",
            "Примеры автоматизаций",
        ],
    )

    # Если видео не удалось отправить — отправляем текст как раньше
    if not video_result or not video_result.get("ok"):
        logger.warning("[START] Video send failed, falling back to text message")
        send_result = send_message_inline(chat_id, WELCOME_TEXT, [
            "Поехали 🚀",
            "Примеры автоматизаций",
        ])
        logger.info(f"[QUALIFIER] send_message_inline result: ok={send_result.get('ok')} error={send_result.get('error','')[:100]}")

    set_state(user_id, STATES["q1"])


def handle_callback(chat_id, user_id, username, callback_data, callback_query_id):
    answer_callback(callback_query_id)
    state = get_state(user_id)

    if state == STATES["done"]:
        send_message(chat_id, "✅ Вы уже отправили заявку. Я свяжусь с вами в ближайшее время!")
        return

    # Resolve short callback key to full text via CALLBACK_MAP
    full_text = CALLBACK_MAP.get(callback_data, callback_data)

    if callback_data == "go" or callback_data == "diag_yes":
        print(f"[QUALIFIER-CB] go/diag_yes: user={user_id} chat={chat_id}")
        db_execute(
            f"DELETE FROM {_qual_tbl('answers')} WHERE {_qual_id_col()} = %s AND completed_at IS NULL",
            [user_id],
        )
        result = send_message_inline(chat_id, QUESTION_1_TEXT, QUESTION_1_OPTIONS)
        print(f"[QUALIFIER-CB] go result: {result.get('ok')} err={result.get('error','')[:80]}", flush=True)
        set_state(user_id, STATES["q1"])
        return

    if callback_data == "go_start":
        fn_rows = db_execute(
            f"SELECT first_name FROM {_qual_tbl('users')} WHERE {_qual_id_col()} = %s",
            [user_id],
        )
        fn = fn_rows[0][0] if fn_rows else ""
        handle_start(chat_id, user_id, username, fn)
        return

    if callback_data == "examples":
        print(f"[QUALIFIER-CB] examples: user={user_id}")
        send_message_inline(chat_id, EXAMPLES_TEXT, [
            "Да, пройти диагностику",
            "Сразу на консультацию",
        ])
        return

    if callback_data == "consult_now":
        print(f"[QUALIFIER-CB] consult_now: user={user_id}")
        db_execute(
            f"DELETE FROM {_qual_tbl('answers')} WHERE {_qual_id_col()} = %s AND completed_at IS NULL",
            [user_id],
        )
        db_execute(
            f"INSERT INTO {_qual_tbl('answers')} ({_qual_id_col()}) VALUES (%s)",
            [user_id],
        )
        send_message(chat_id, CONSULTATION_TEXT)
        send_message(chat_id, ASK_NAME_TEXT)
        set_state(user_id, STATES["ask_name"])
        return

    if callback_data in ["q1_1", "q1_2", "q1_3", "q1_4", "q1_5"]:
        print(f"[QUALIFIER-CB] q1 answer: user={user_id} data={callback_data}")
        if callback_data == "q1_5":
            send_message(chat_id, "Напишите вашу нишу в 1-2 словах:")
            set_state(user_id, STATES["q1_custom"])
            return
        save_answer(user_id, "niche", full_text)
        send_message_inline(chat_id, QUESTION_2_TEXT, QUESTION_2_OPTIONS)
        set_state(user_id, STATES["q2"])
        return

    if callback_data in ["q2_1", "q2_2", "q2_3", "q2_4", "q2_5"]:
        print(f"[QUALIFIER-CB] q2 answer: user={user_id} data={callback_data}")
        save_answer(user_id, "pain", full_text)
        send_message_inline(chat_id, QUESTION_3_TEXT, QUESTION_3_OPTIONS)
        set_state(user_id, STATES["q3"])
        return

    if callback_data in ["q3_1", "q3_2", "q3_3"]:
        print(f"[QUALIFIER-CB] q3 answer: user={user_id} data={callback_data}")
        save_answer(user_id, "automation_level", full_text)
        send_message_inline(chat_id, QUESTION_4_TEXT, QUESTION_4_OPTIONS)
        set_state(user_id, STATES["q4"])
        return

    if callback_data in ["q4_1", "q4_2", "q4_3", "q4_4", "q4_5", "q4_6"]:
        print(f"[QUALIFIER-CB] q4 answer: user={user_id} data={callback_data}")
        save_answer(user_id, "sales_channel", full_text)
        complete_answers(user_id)
        show_results(chat_id, user_id)
        return

    if callback_data == "show_case":
        print(f"[QUALIFIER-CB] show_case: user={user_id}")
        answers = get_answers(user_id)
        niche = answers.get("niche", "")
        case_text = get_case_for_niche(niche)
        send_message_inline(chat_id, case_text, [
            "Хочу так же — обсудить на консультации",
        ])
        set_state(user_id, STATES["case"])
        return

    if callback_data == "want_consult" or callback_data == "want_same":
        print(f"[QUALIFIER-CB] want_consult/same: user={user_id}")
        send_message(chat_id, CONSULTATION_TEXT)
        send_message(chat_id, ASK_NAME_TEXT)
        set_state(user_id, STATES["ask_name"])
        return

    if callback_data in ["fmt_1", "fmt_2", "fmt_3", "fmt_4"]:
        print(f"[QUALIFIER-CB] format: user={user_id} data={callback_data}")
        save_lead(user_id, "preferred_format", full_text)
        send_message_inline(chat_id, ASK_TIME_TEXT, TIME_OPTIONS)
        set_state(user_id, STATES["ask_time"])
        return

    if callback_data in ["time_1", "time_2", "time_3", "time_4"]:
        print(f"[QUALIFIER-CB] time: user={user_id} data={callback_data}")
        if callback_data == "time_4":
            send_message(chat_id, "Напишите удобное время (по МСК):")
            set_state(user_id, STATES["ask_time_custom"])
            return
        save_lead(user_id, "preferred_time", full_text)
        finalize_lead(chat_id, user_id, username)
        return

    if callback_data == "go_channel":
        return

    if callback_data == "sign_consult":
        print(f"[QUALIFIER-CB] sign_consult: user={user_id}")
        send_message(chat_id, CONSULTATION_TEXT)
        send_message(chat_id, ASK_NAME_TEXT)
        set_state(user_id, STATES["ask_name"])
        return


def show_results(chat_id, user_id):
    answers = get_answers(user_id)
    pain = answers.get("pain", "")

    solutions_text = build_solutions_text(pain)
    send_message(chat_id, solutions_text)

    send_message_inline(chat_id, "Что дальше?", [
        {"text": "Покажите пример из реального бизнеса", "callback_data": "show_case"},
        {"text": "Хочу разобрать это на консультации", "callback_data": "want_consult"},
    ])
    set_state(user_id, STATES["results"])

    import threading
    def ai_followup():
        try:
            ai_addition = generate_ai_solutions(answers)
            if ai_addition:
                send_message(chat_id, f"💡 <b>Персональная рекомендация:</b>\n\n{ai_addition}")
        except Exception:
            pass
    threading.Thread(target=ai_followup, daemon=True).start()


def finalize_lead(chat_id, user_id, username):
    print(f"[FINALIZE] Starting finalize_lead for user {user_id}, username={username}")
    answers = get_answers(user_id)
    lead = get_lead(user_id)
    print(f"[FINALIZE] answers={answers}, lead={lead}")

    send_admin_notification(user_id, username, answers, lead)

    final_text = LEAD_SENT_TEXT

    buttons = {
        "inline_keyboard": [
            [{"text": "Вернуться в начало", "callback_data": "go_start"}],
        ]
    }

    if CHANNEL_LINK and CHANNEL_LINK != "https://t.me/your_channel":
        buttons["inline_keyboard"].insert(0, [{"text": "📢 Перейти в канал", "url": CHANNEL_LINK}])

    send_message(chat_id, final_text, buttons)
    set_state(user_id, STATES["done"])


def handle_text_message(chat_id, user_id, username, text):
    state = get_state(user_id)

    if state == STATES["done"]:
        send_message(chat_id, "✅ Вы уже отправили заявку. Я свяжусь с вами в ближайшее время!")
        return

    if state == STATES["q1_custom"]:
        save_answer(user_id, "niche", text.strip())
        send_message_inline(chat_id, QUESTION_2_TEXT, QUESTION_2_OPTIONS)
        set_state(user_id, STATES["q2"])
        return

    if state == STATES["ask_name"]:
        save_lead(user_id, "contact_name", text.strip())
        send_message_contact_keyboard(chat_id, ASK_CONTACT_TEXT)
        set_state(user_id, STATES["ask_contact"])
        return

    if state == STATES["ask_contact"]:
        contact = text.strip()
        if contact.startswith("@") or contact.startswith("+") or contact.replace(" ", "").replace("-", "").replace("(", "").replace(")", "").isdigit():
            if contact.startswith("@"):
                save_lead(user_id, "contact_telegram", contact)
            else:
                save_lead(user_id, "contact_phone", contact)
            remove_keyboard(chat_id, "Принято!")
            send_message_inline(chat_id, ASK_FORMAT_TEXT, FORMAT_OPTIONS)
            set_state(user_id, STATES["ask_format"])
        else:
            save_lead(user_id, "contact_telegram", contact)
            remove_keyboard(chat_id, "Принято!")
            send_message_inline(chat_id, ASK_FORMAT_TEXT, FORMAT_OPTIONS)
            set_state(user_id, STATES["ask_format"])
        return

    if state == STATES["ask_time_custom"]:
        save_lead(user_id, "preferred_time", text.strip())
        finalize_lead(chat_id, user_id, username)
        return

    lower_text = text.lower().strip()
    for keyword, response in FREE_TEXT_RESPONSES.items():
        if keyword in lower_text:
            send_message_inline(chat_id, response, [
                "Записаться на консультацию",
            ])
            return

    for keyword, response in OBJECTIONS.items():
        if keyword in lower_text:
            send_message_inline(chat_id, response, [
                "Записаться на консультацию",
            ])
            return

    if state in [STATES["q1"], STATES["q2"], STATES["q3"], STATES["q4"]]:
        send_message(chat_id, BUTTON_INCORRECT_TEXT)
        return

    send_message_inline(chat_id, "Отличный вопрос! Давайте обсудим это на консультации, там смогу ответить подробнее.", [
        "Записаться на консультацию",
        "Вернуться в начало",
    ])


def handle_contact(chat_id, user_id, username, contact):
    state = get_state(user_id)
    if state == STATES["ask_contact"]:
        phone = contact.get("phone_number", "")
        if phone:
            save_lead(user_id, "contact_phone", phone)
        remove_keyboard(chat_id, "Принято!")
        send_message_inline(chat_id, ASK_FORMAT_TEXT, FORMAT_OPTIONS)
        set_state(user_id, STATES["ask_format"])


def is_update_processed(update_id):
    rows = db_execute(
        f"SELECT 1 FROM {_qual_tbl('processed_updates')} WHERE update_id = %s",
        [update_id],
    )
    return len(rows) > 0


def mark_update_processed(update_id):
    db_execute(
        f"INSERT INTO {_qual_tbl('processed_updates')} (update_id) VALUES (%s) ON CONFLICT DO NOTHING",
        [update_id],
    )


def handler(event, context):
    """Обработчик Telegram webhook для бота-квалификатора предпринимателей."""
    if event.get("httpMethod") == "OPTIONS":
        return {
            "statusCode": 200,
            "headers": {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type",
                "Access-Control-Max-Age": "86400",
            },
            "body": "",
        }

    if event.get("httpMethod") == "GET":
        return {
            "statusCode": 200,
            "headers": {"Access-Control-Allow-Origin": "*"},
            "body": json.dumps({"status": "ok", "bot": "qualifier-bot"}),
        }

    try:
        body = json.loads(event.get("body", "{}"))
    except Exception:
        return {
            "statusCode": 200,
            "headers": {"Access-Control-Allow-Origin": "*"},
            "body": json.dumps({"status": "ok"}),
        }

    if not body:
        return {
            "statusCode": 200,
            "headers": {"Access-Control-Allow-Origin": "*"},
            "body": json.dumps({"status": "ok"}),
        }

    update_id = body.get("update_id")
    if update_id and is_update_processed(update_id):
        return {"statusCode": 200, "headers": {"Access-Control-Allow-Origin": "*"}, "body": "ok"}
    if update_id:
        mark_update_processed(update_id)

    try:
        if "callback_query" in body:
            cq = body["callback_query"]
            chat_id = cq["message"]["chat"]["id"]
            user_id = cq["from"]["id"]
            username = cq["from"].get("username", "")
            callback_data = cq.get("data", "")
            callback_query_id = cq["id"]
            handle_callback(chat_id, user_id, username, callback_data, callback_query_id)

        elif "message" in body:
            msg = body["message"]
            print(f"[QUALIFIER] message received: chat={msg.get('chat',{}).get('id')} "
                  f"user={msg.get('from',{}).get('id')} "
                  f"text={msg.get('text','')[:50]} "
                  f"is_bot_reply={msg.get('_is_bot_reply')}")
            # Skip bot's own replies (VK message_reply events)
            if msg.get('_is_bot_reply'):
                return {"statusCode": 200, "headers": {"Access-Control-Allow-Origin": "*"}, "body": json.dumps({"status": "ok"})}
            chat_id = msg["chat"]["id"]
            user_id = msg["from"]["id"]
            username = msg["from"].get("username", "")
            first_name = msg["from"].get("first_name", "")

            if "contact" in msg:
                handle_contact(chat_id, user_id, username, msg["contact"])
            elif "text" in msg:
                text = msg["text"]

                if text == "/start" or text.startswith("/start "):
                    start_param = text.split(" ", 1)[1] if " " in text else None
                    handle_start(chat_id, user_id, username, first_name, start_param)
                elif text == "/restart":
                    handle_start(chat_id, user_id, username, first_name)
                elif text == "/help":
                    send_message(chat_id, HELP_TEXT)
                elif text == "/about":
                    send_message(chat_id, ABOUT_TEXT)
                else:
                    get_or_create_user(user_id, username, first_name)
                    handle_text_message(chat_id, user_id, username, text)

    except Exception as e:
        logger.error(f"Error processing update: {e}", exc_info=True)

    return {
        "statusCode": 200,
        "headers": {"Access-Control-Allow-Origin": "*"},
        "body": json.dumps({"status": "ok"}),
    }