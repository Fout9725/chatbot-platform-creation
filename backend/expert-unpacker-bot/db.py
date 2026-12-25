import psycopg2
from psycopg2 import pool as pg_pool
from exp_config import DATABASE_URL

VK_TABLE_USER = 'expert_vk_users'
VK_TABLE_ANSWERS = 'expert_vk_answers'
VK_TABLE_UPDATES = 'expert_vk_processed_updates'
TG_TABLE_USER = 'expert_users'
TG_TABLE_ANSWERS = 'expert_answers'
TG_TABLE_UPDATES = 'expert_processed_updates'

_PG_POOL = None

def _init_pool():
    global _PG_POOL
    if _PG_POOL is None:
        _PG_POOL = pg_pool.ThreadedConnectionPool(1, 10, DATABASE_URL)


def _vk():
    from platform_context import get_platform
    return get_platform() == 'vk'


def _uid(tid):
    return int(tid) if _vk() else tid


def _users():
    return VK_TABLE_USER if _vk() else TG_TABLE_USER


def _answers():
    return VK_TABLE_ANSWERS if _vk() else TG_TABLE_ANSWERS


def _updates():
    return VK_TABLE_UPDATES if _vk() else TG_TABLE_UPDATES


def _id_col():
    return 'vk_user_id' if _vk() else 'telegram_id'


def get_db():
    if not DATABASE_URL:
        raise RuntimeError('DATABASE_URL not set')
    _init_pool()
    c = _PG_POOL.getconn()
    c.autocommit = True
    return c


def put_db(conn):
    if conn and _PG_POOL is not None:
        _PG_POOL.putconn(conn)


def ensure_conn(conn):
    try:
        cur = conn.cursor()
        cur.execute('SELECT 1')
        cur.close()
        return conn
    except Exception:
        try:
            conn.close()
        except Exception:
            pass
        return get_db()


def get_or_create_user(conn, telegram_id, username, first_name):
    uid_col = _id_col()
    table = _users()
    uid = _uid(telegram_id)
    cur = conn.cursor()
    if _vk():
        cur.execute(
            f"SELECT vk_user_id, question_step, status, payment_status, generations_count "
            f"FROM {table} WHERE {uid_col} = %s",
            (uid,)
        )
    else:
        cur.execute(
            f"SELECT id, question_step, status, payment_status, generations_count "
            f"FROM {table} WHERE {uid_col} = %s",
            (uid,)
        )
    row = cur.fetchone()
    if row:
        cur.close()
        return {
            'id': row[0], 'question_step': row[1], 'status': row[2],
            'payment_status': row[3], 'generations_count': row[4] or 0
        }
    if _vk():
        cur.execute(
            f"INSERT INTO {table} ({uid_col}, username, first_name, question_step, status, generations_count) "
            f"VALUES (%s, %s, %s, 0, 'new', 0) RETURNING {uid_col}",
            (uid, username or '', first_name or 'User')
        )
    else:
        cur.execute(
            f"INSERT INTO {table} ({uid_col}, username, first_name, question_step, status, generations_count) "
            f"VALUES (%s, %s, %s, 0, 'new', 0) RETURNING id",
            (uid, username or '', first_name or 'User')
        )
    new_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    return {
        'id': new_id, 'question_step': 0, 'status': 'new',
        'payment_status': 'unpaid', 'generations_count': 0
    }


def reset_user(conn, telegram_id, username, first_name):
    uid_col = _id_col()
    uid = _uid(telegram_id)
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {_answers()} WHERE {uid_col} = %s", (uid,))
    cur.execute(
        f"UPDATE {_users()} SET question_step = 1, status = 'new', "
        f"username = %s, first_name = %s, updated_at = NOW() WHERE {uid_col} = %s",
        (username or '', first_name or 'User', uid)
    )
    if cur.rowcount == 0:
        cur.execute(
            f"INSERT INTO {_users()} ({uid_col}, username, first_name, question_step, status, generations_count) "
            f"VALUES (%s, %s, %s, 1, 'new', 0)",
            (uid, username or '', first_name or 'User')
        )
    conn.commit()
    cur.close()


def save_answer(conn, telegram_id, question_number, question_text, answer):
    uid_col = _id_col()
    uid = _uid(telegram_id)
    cur = conn.cursor()
    cur.execute(
        f"INSERT INTO {_answers()} ({uid_col}, question_number, question_text, answer) "
        f"VALUES (%s, %s, %s, %s) "
        f"ON CONFLICT ({uid_col}, question_number) "
        f"DO UPDATE SET answer = %s, question_text = %s, created_at = NOW()",
        (uid, question_number, question_text, answer, answer, question_text)
    )
    conn.commit()
    cur.close()


def update_step(conn, telegram_id, new_step):
    uid_col = _id_col()
    uid = _uid(telegram_id)
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {_users()} SET question_step = %s, updated_at = NOW() WHERE {uid_col} = %s",
        (new_step, uid)
    )
    conn.commit()
    cur.close()


def get_answer(conn, telegram_id, question_number):
    uid_col = _id_col()
    uid = _uid(telegram_id)
    cur = conn.cursor()
    cur.execute(
        f"SELECT question_text, answer FROM {_answers()} "
        f"WHERE {uid_col} = %s AND question_number = %s",
        (uid, question_number)
    )
    row = cur.fetchone()
    cur.close()
    if row:
        return {'question': row[0], 'answer': row[1]}
    return None


def get_all_answers(conn, telegram_id):
    uid_col = _id_col()
    uid = _uid(telegram_id)
    cur = conn.cursor()
    cur.execute(
        f"SELECT question_number, question_text, answer FROM {_answers()} "
        f"WHERE {uid_col} = %s ORDER BY question_number",
        (uid,)
    )
    rows = cur.fetchall()
    cur.close()
    return rows


def mark_finished(conn, telegram_id):
    uid_col = _id_col()
    uid = _uid(telegram_id)
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {_users()} SET status = 'finished', question_step = 0, "
        f"generations_count = COALESCE(generations_count, 0) + 1, "
        f"payment_status = 'unpaid', updated_at = NOW() WHERE {uid_col} = %s",
        (uid,)
    )
    conn.commit()
    cur.close()


def set_generating(conn, telegram_id):
    uid_col = _id_col()
    uid = _uid(telegram_id)
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {_users()} SET status = 'generating', updated_at = NOW() WHERE {uid_col} = %s",
        (uid,)
    )
    conn.commit()
    cur.close()


def set_status(conn, telegram_id, status_val):
    uid_col = _id_col()
    uid = _uid(telegram_id)
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {_users()} SET status = %s, updated_at = NOW() WHERE {uid_col} = %s",
        (status_val, uid)
    )
    conn.commit()
    cur.close()


def mark_update_processed(conn, update_id):
    uid_val = int(update_id)
    cur = conn.cursor()
    cur.execute(
        f"INSERT INTO {_updates()} (update_id) VALUES (%s) ON CONFLICT DO NOTHING",
        (uid_val,)
    )
    conn.commit()
    cur.close()


def is_update_processed(conn, update_id):
    uid_val = int(update_id)
    cur = conn.cursor()
    cur.execute(
        f"SELECT 1 FROM {_updates()} WHERE update_id = %s",
        (uid_val,)
    )
    exists = cur.fetchone() is not None
    cur.close()
    return exists


def cleanup_old_updates(conn):
    cur = conn.cursor()
    if _vk():
        cur.execute(f"DELETE FROM {_updates()} WHERE created_at < NOW() - INTERVAL '1 hour'")
    else:
        cur.execute(f"DELETE FROM {_updates()} WHERE created_at < NOW() - INTERVAL '1 hour'")
    conn.commit()
    cur.close()
