"""Admin command handlers for Neurophoto bot."""
import time
from neuro_config import SCHEMA, ADMIN_USER_IDS, VK_ADMIN_USER_IDS
from tg import tg, send_msg
from db import set_session, set_session_field, get_user_by_ident, update_user_generations, check_admin_password, get_admin_password_plain, set_admin_password
from platform_context import get_platform


def is_admin(tid):
    try:
        plat = get_platform()
        if plat == 'vk':
            return int(tid) in VK_ADMIN_USER_IDS
        return int(tid) in ADMIN_USER_IDS
    except (TypeError, ValueError):
        return False


def handle_admin_wait_password(conn, chat_id, tid, text):
    if check_admin_password(conn, text):
        set_session(conn, tid, f'admin_verified_{int(time.time())}')
        send_msg(chat_id,
            '✅ Пароль верный.',
            reply_markup={'inline_keyboard': [
                [{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}],
            ]})
    else:
        send_msg(chat_id,
            '❌ Неверный пароль. Попробуйте ещё раз или нажмите "Отмена".',
            reply_markup={'inline_keyboard': [
                [{'text': '❌ Отмена', 'callback_data': 'admin_cancel'}],
            ]})


def handle_admin_wait_uid(conn, chat_id, tid, text, state):
    action = state.replace('admin_wait_uid_', '', 1)
    ident = text.strip().lstrip('@')

    row = get_user_by_ident(conn, ident)
    if not row:
        send_msg(chat_id,
            f'⚠️ Пользователь <code>{text.strip()}</code> не найден.\n\n'
            'Отправьте корректный ID или @username, либо отмените.',
            reply_markup={'inline_keyboard': [
                [{'text': '❌ Отмена', 'callback_data': 'admin_cancel'}],
            ]}
        )
        return

    target_id = row[0]
    target_user = {'username': row[1], 'name': row[2], 'left': row[3]}

    set_session(conn, tid, f'admin_wait_amount_{action}', str(target_id))

    handle = f'@{target_user["username"]}' if target_user['username'] else f'id{target_id}'
    verb = 'Сколько генераций ВЫДАТЬ' if action == 'grant' else 'Сколько генераций СПИСАТЬ'
    send_msg(chat_id,
        f'👤 Пользователь: <b>{target_user["name"] or "—"}</b> ({handle})\n'
        f'💎 Сейчас доступно: <b>{target_user["left"]}</b>\n\n'
        f'{verb}? Отправьте число.',
        reply_markup={'inline_keyboard': [
            [{'text': '❌ Отмена', 'callback_data': 'admin_cancel'}],
        ]}
    )


def handle_admin_wait_amount(conn, chat_id, tid, text, state, user):
    action = state.replace('admin_wait_amount_', '', 1)
    amount_text = text.strip()
    if not amount_text.isdigit() or int(amount_text) <= 0:
        send_msg(chat_id, '⚠️ Нужно положительное целое число. Попробуйте ещё раз.',
            reply_markup={'inline_keyboard': [
                [{'text': '❌ Отмена', 'callback_data': 'admin_cancel'}],
            ]}
        )
        return

    amount = int(amount_text)
    target_id_str = user.get('photo')
    if not target_id_str or not str(target_id_str).isdigit():
        set_session(conn, tid, None)
        send_msg(chat_id, '⚠️ Сессия потеряна. Начните заново.',
            reply_markup={'inline_keyboard': [
                [{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}],
            ]}
        )
        return

    target_id = int(target_id_str)
    row = update_user_generations(conn, target_id, action, amount)
    set_session(conn, tid, None)

    if not row:
        send_msg(chat_id, '⚠️ Пользователь не найден.',
            reply_markup={'inline_keyboard': [
                [{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}],
            ]}
        )
        return

    new_left, t_uname, t_fname = row
    handle = f'@{t_uname}' if t_uname else f'id{target_id}'
    if action == 'grant':
        title = f'✅ Выдано <b>+{amount}</b> генераций'
        notify = f'🎁 Администратор выдал вам <b>+{amount}</b> генераций!\n💎 Ваш баланс: <b>{new_left}</b>'
    else:
        title = f'➖ Списано <b>{amount}</b> генераций'
        notify = f'⚠️ Администратор списал у вас <b>{amount}</b> генераций.\n💎 Ваш баланс: <b>{new_left}</b>'

    try:
        tg('sendMessage', {'chat_id': target_id, 'text': notify, 'parse_mode': 'HTML'})
    except Exception:
        pass

    send_msg(chat_id,
        f'{title}\n\n'
        f'👤 {t_fname or "—"} ({handle})\n'
        f'💎 Новый баланс: <b>{new_left}</b>',
        reply_markup={'inline_keyboard': [
            [{'text': '👑 Админ-панель', 'callback_data': 'admin_panel'}],
            [{'text': '🏠 На главную', 'callback_data': 'go_start'}],
        ]}
    )


def handle_admin_broadcast(conn, chat_id, tid, text):
    from platform_context import get_platform
    msg_text = text.strip()
    if len(msg_text) < 3:
        send_msg(chat_id, '⚠️ Текст слишком короткий. Минимум 3 символа.',
            reply_markup={'inline_keyboard': [
                [{'text': '❌ Отмена', 'callback_data': 'admin_cancel'}],
            ]}
        )
        return

    set_session_field(conn, tid, 'session_photo_url', msg_text)

    total_recipients = 0
    cur = conn.cursor()
    try:
        table = 'neurophoto_vk_users' if get_platform() == 'vk' else 'neurophoto_users'
        cur.execute(f"SELECT COUNT(*) FROM {SCHEMA}.{table}")
        cnt = cur.fetchone()
        if cnt:
            total_recipients = cnt[0]
    finally:
        cur.close()

    preview = msg_text if len(msg_text) <= 600 else msg_text[:600] + '…'
    send_msg(chat_id,
        f'📢 <b>Предпросмотр рассылки</b>\n\n'
        f'━━━━━━━━━━━━━━━\n{preview}\n━━━━━━━━━━━━━━━\n\n'
        f'👥 Получателей: <b>{total_recipients}</b>\n\n'
        f'Подтвердите отправку?',
        reply_markup={'inline_keyboard': [
            [{'text': '✅ Отправить', 'callback_data': 'admin_broadcast_confirm'}],
            [{'text': '❌ Отмена', 'callback_data': 'admin_cancel'}],
        ]}
    )
