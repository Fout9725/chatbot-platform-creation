"""Database operations for Neurophoto bot."""
import os
import psycopg2
from neuro_config import SCHEMA, DEFAULT_MODEL, MODELS


def get_db():
    dsn = os.environ.get('DATABASE_URL', '')
    if not dsn:
        raise RuntimeError('DATABASE_URL secret is not set.')
    try:
        conn = psycopg2.connect(dsn)
        conn.autocommit = True
        return conn
    except Exception as e:
        print(f"[NEURO-DB] connect failed: {e}", flush=True)
        raise


def put_db(conn):
    if conn:
        try:
            conn.close()
        except Exception:
            pass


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


def is_update_processed(conn, update_id):
    cur = conn.cursor()
    cur.execute(
        f"SELECT 1 FROM {SCHEMA}.neurophoto_processed_updates WHERE update_id = %s::text",
        (update_id,)
    )
    exists = cur.fetchone() is not None
    cur.close()
    return exists


def mark_update_processed(conn, update_id):
    cur = conn.cursor()
    cur.execute(
        f"INSERT INTO {SCHEMA}.neurophoto_processed_updates (update_id) VALUES (%s::text) ON CONFLICT DO NOTHING",
        (update_id,)
    )
    cur.close()


def get_user(conn, tid, uname, fname):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_get_or_create_user(conn, tid, uname, fname)
    cur = conn.cursor()
    cur.execute(
        f"SELECT telegram_id, free_generations, paid_generations, total_used, "
        f"preferred_model, session_state, session_photo_url, session_media_group, "
        f"original_photo_url FROM {SCHEMA}.neurophoto_users WHERE telegram_id = %s",
        (tid,)
    )
    row = cur.fetchone()
    if row:
        cur.close()
        model = row[4] or DEFAULT_MODEL
        if model not in MODELS:
            model = DEFAULT_MODEL
        return {
            'tid': row[0], 'free': row[1], 'paid': row[2], 'used': row[3],
            'model': model, 'state': row[5], 'photo': row[6],
            'media_group': row[7], 'original_photo': row[8]
        }
    cur.execute(
        f"INSERT INTO {SCHEMA}.neurophoto_users "
        f"(telegram_id, username, first_name, free_generations, paid_generations, preferred_model) "
        f"VALUES (%s, %s, %s, 3, 0, %s)",
        (tid, uname or '', fname or 'User', DEFAULT_MODEL)
    )
    cur.close()
    return {
        'tid': tid, 'free': 3, 'paid': 0, 'used': 0,
        'model': DEFAULT_MODEL, 'state': None, 'photo': None,
        'media_group': None, 'original_photo': None
    }


def set_session(conn, tid, state, photo=None):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_set_session(conn, tid, state, photo)
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {SCHEMA}.neurophoto_users SET session_state = %s, "
        f"session_photo_url = %s, session_updated_at = CURRENT_TIMESTAMP WHERE telegram_id = %s",
        (state, photo, tid)
    )
    cur.close()


def save_album_photo(conn, tid, media_group_id, photo_url, order_num):
    cur = conn.cursor()
    cur.execute(
        f"INSERT INTO {SCHEMA}.neurophoto_album_photos "
        f"(telegram_id, media_group_id, photo_url, photo_order) VALUES (%s, %s, %s, %s)",
        (tid, media_group_id, photo_url, order_num)
    )
    cur.close()


def get_album_photos(conn, tid, media_group_id):
    cur = conn.cursor()
    cur.execute(
        f"SELECT photo_url FROM {SCHEMA}.neurophoto_album_photos "
        f"WHERE telegram_id = %s AND media_group_id = %s ORDER BY photo_order",
        (tid, media_group_id)
    )
    rows = cur.fetchall()
    cur.close()
    return [r[0] for r in rows]


def set_session_album(conn, tid, state, media_group_id):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_set_session_album(conn, tid, state, media_group_id)
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {SCHEMA}.neurophoto_users SET session_state = %s, "
        f"session_media_group = %s, session_updated_at = CURRENT_TIMESTAMP WHERE telegram_id = %s",
        (state, media_group_id, tid)
    )
    cur.close()


def get_user_media_group(conn, tid):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_get_user_media_group(conn, tid)
    cur = conn.cursor()
    cur.execute(
        f"SELECT session_media_group FROM {SCHEMA}.neurophoto_users WHERE telegram_id = %s",
        (tid,)
    )
    row = cur.fetchone()
    cur.close()
    return row[0] if row else None


def set_model(conn, tid, model_key):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_set_model(conn, tid, model_key)
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {SCHEMA}.neurophoto_users SET preferred_model = %s WHERE telegram_id = %s",
        (model_key, tid)
    )
    cur.close()


def record_gen(conn, tid, prompt, model_key, url, consumed_paid_generation):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_record_gen(conn, tid, prompt, model_key, url, consumed_paid_generation)
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT paid_generations, free_generations FROM {SCHEMA}.neurophoto_users WHERE telegram_id = %s FOR UPDATE", (tid,)
            )
            row = cur.fetchone()
            if not row:
                conn.rollback()
                return
            if consumed_paid_generation and (row[0] or 0) <= 0:
                conn.rollback()
                return
            if not consumed_paid_generation and (row[1] or 0) <= 0:
                consumed_paid_generation = True
                if (row[0] or 0) <= 0:
                    conn.rollback()
                    return

            cur.execute(
                f"INSERT INTO {SCHEMA}.neurophoto_generations "
                f"(telegram_id, prompt, model, image_url, is_paid) VALUES (%s, %s, %s, %s, %s)",
                (tid, prompt[:500], model_key, url, consumed_paid_generation)
            )
            cur.execute(
                f"UPDATE {SCHEMA}.neurophoto_users SET total_used = total_used + 1, "
                f"last_generation_at = CURRENT_TIMESTAMP WHERE telegram_id = %s",
                (tid,)
            )
            if consumed_paid_generation:
                cur.execute(
                    f"UPDATE {SCHEMA}.neurophoto_users SET paid_generations = "
                    f"GREATEST(COALESCE(paid_generations, 0) - 1, 0) WHERE telegram_id = %s",
                    (tid,)
                )
            else:
                cur.execute(
                    f"UPDATE {SCHEMA}.neurophoto_users SET free_generations = "
                    f"GREATEST(COALESCE(free_generations, 0) - 1, 0) WHERE telegram_id = %s",
                    (tid,)
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True


def get_last_generation(conn, tid):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_get_last_generation(conn, tid)
    cur = conn.cursor()
    cur.execute(
        f"SELECT image_url, prompt, model FROM {SCHEMA}.neurophoto_generations "
        f"WHERE telegram_id = %s AND image_url IS NOT NULL AND image_url != '' "
        f"ORDER BY created_at DESC LIMIT 1",
        (tid,)
    )
    row = cur.fetchone()
    cur.close()
    if row:
        return {'url': row[0], 'prompt': row[1], 'model': row[2]}
    return None


def remaining(user):
    return max(0, (user['free'] + user['paid']) - user['used'])


def consume_generation(user):
    """Atomically determine if user can generate. Returns (can_generate, is_paid)."""
    left = remaining(user)
    if left <= 0:
        return False, False
    user['used'] += 1
    return True, user['paid'] > 0


def get_generations_history(conn, tid, limit=20):
    cur = conn.cursor()
    cur.execute(
        f"SELECT image_url, prompt, model, created_at FROM {SCHEMA}.neurophoto_generations "
        f"WHERE telegram_id = %s AND image_url IS NOT NULL AND image_url != '' "
        f"ORDER BY created_at DESC LIMIT %s",
        (tid, limit)
    )
    rows = cur.fetchall()
    cur.close()
    return [{'url': r[0], 'prompt': r[1], 'model': r[2], 'created_at': r[3].isoformat() if r[3] else None}
            for r in rows]


def get_all_generations(conn, limit=50, offset=0):
    """Get recent generations from all users for gallery."""
    cur = conn.cursor()
    try:
        cur.execute(
            f"SELECT g.image_url, g.prompt, g.model, g.created_at, "
            f"COALESCE(u.username, ''), COALESCE(u.first_name, ''), u.telegram_id "
            f"FROM {SCHEMA}.neurophoto_generations g "
            f"LEFT JOIN {SCHEMA}.neurophoto_users u ON g.telegram_id = u.telegram_id "
            f"WHERE g.image_url IS NOT NULL AND g.image_url != '' "
            f"ORDER BY g.created_at DESC LIMIT %s OFFSET %s",
            (limit, offset)
        )
        rows = cur.fetchall()
        return [{
            'url': r[0], 'prompt': r[1], 'model': r[2],
            'created_at': r[3].isoformat() if r[3] else None,
            'username': r[4] or '', 'first_name': r[5] or '',
            'tid': r[6]
        } for r in rows]
    finally:
        cur.close()


def get_user_stats(conn):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_get_user_stats(conn)
    cur = conn.cursor()
    try:
        cur.execute(f'SELECT COUNT(*) FROM {SCHEMA}.neurophoto_users')
        total_users = cur.fetchone()[0]
        cur.execute(f"SELECT COUNT(*) FROM {SCHEMA}.neurophoto_users "
                     f"WHERE created_at > NOW() - INTERVAL '7 days'")
        new_week = cur.fetchone()[0]
        cur.execute(f'SELECT COUNT(*) FROM {SCHEMA}.neurophoto_generations')
        total_gens = cur.fetchone()[0]
        cur.execute(f"SELECT COUNT(*) FROM {SCHEMA}.neurophoto_generations "
                     f"WHERE created_at > NOW() - INTERVAL '24 hours'")
        gens_day = cur.fetchone()[0]
        return {'users': total_users, 'new_week': new_week, 'generations': total_gens, 'gens_day': gens_day}
    finally:
        cur.close()


def get_users_list(conn, limit=20):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_get_users_list(conn, limit)
    cur = conn.cursor()
    try:
        cur.execute(
            f"SELECT telegram_id, COALESCE(username, ''), COALESCE(first_name, ''), "
            f"COALESCE(free_generations, 0) + COALESCE(paid_generations, 0), created_at "
            f"FROM {SCHEMA}.neurophoto_users ORDER BY created_at DESC LIMIT %s",
            (limit,)
        )
        return cur.fetchall()
    finally:
        cur.close()


def get_user_by_ident(conn, ident):
    """Find user by telegram_id or username."""
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_get_user_by_ident(conn, ident)
    cur = conn.cursor()
    try:
        if ident.isdigit():
            cur.execute(
                f"SELECT telegram_id, COALESCE(username,''), COALESCE(first_name,''), "
                f"COALESCE(free_generations,0)+COALESCE(paid_generations,0) "
                f"FROM {SCHEMA}.neurophoto_users WHERE telegram_id = %s",
                (int(ident),)
            )
        else:
            cur.execute(
                f"SELECT telegram_id, COALESCE(username,''), COALESCE(first_name,''), "
                f"COALESCE(free_generations,0)+COALESCE(paid_generations,0) "
                f"FROM {SCHEMA}.neurophoto_users WHERE LOWER(username) = LOWER(%s)",
                (ident,)
            )
        return cur.fetchone()
    finally:
        cur.close()


def update_user_generations(conn, target_id, action, amount):
    """Grant or revoke paid generations."""
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_update_user_generations(conn, target_id, action, amount)
    cur = conn.cursor()
    try:
        if action == 'grant':
            cur.execute(
                f"UPDATE {SCHEMA}.neurophoto_users "
                f"SET paid_generations = COALESCE(paid_generations, 0) + %s "
                f"WHERE telegram_id = %s",
                (amount, target_id)
            )
        else:
            cur.execute(
                f"UPDATE {SCHEMA}.neurophoto_users "
                f"SET paid_generations = GREATEST(COALESCE(paid_generations, 0) - %s, 0) "
                f"WHERE telegram_id = %s",
                (amount, target_id)
            )
        cur.execute(
            f"SELECT COALESCE(free_generations,0)+COALESCE(paid_generations,0), "
            f"COALESCE(username,''), COALESCE(first_name,'') "
            f"FROM {SCHEMA}.neurophoto_users WHERE telegram_id = %s",
            (target_id,)
        )
        return cur.fetchone()
    finally:
        cur.close()


def get_all_user_ids(conn):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_get_all_user_ids(conn)
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT telegram_id FROM {SCHEMA}.neurophoto_users")
        return [r[0] for r in cur.fetchall()]
    finally:
        cur.close()


_ALLOWED_FIELDS = {'session_photo_url', 'session_media_group'}

def set_session_field(conn, tid, field, value):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_set_session_field(conn, tid, field, value)
    if field not in _ALLOWED_FIELDS:
        raise ValueError(f'Invalid field: {field}')
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {SCHEMA}.neurophoto_users SET {field} = %s, "
        f"session_updated_at = CURRENT_TIMESTAMP WHERE telegram_id = %s",
        (value, tid)
    )
    cur.close()


def set_original_photo(conn, tid, photo_url):
    from platform_context import get_platform
    if get_platform() == 'vk':
        return vk_set_original_photo(conn, tid, photo_url)
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {SCHEMA}.neurophoto_users SET original_photo_url = %s WHERE telegram_id = %s",
        (photo_url, tid)
    )
    cur.close()


def create_media_group_hash(media_group_id):
    """Stable hash for media_group_id deduplication."""
    import hashlib
    return abs(int(hashlib.md5(str(media_group_id).encode()).hexdigest(), 16)) % 2147483647


# ─── VK User functions (separate table) ────────────────────────────────────

def _vk_table(base_name):
    return f"{SCHEMA}.neurophoto_vk_{base_name}"


def _tg_table(base_name):
    return f"{SCHEMA}.neurophoto_{base_name}"


def vk_get_or_create_user(conn, vk_id, uname, fname):
    cur = conn.cursor()
    cur.execute(
        f"SELECT vk_user_id, free_generations, paid_generations, total_used, "
        f"preferred_model, session_state, session_photo_url, session_media_group, "
        f"original_photo_url FROM {_vk_table('users')} WHERE vk_user_id = %s",
        (vk_id,)
    )
    row = cur.fetchone()
    if row:
        cur.close()
        model = row[4] or DEFAULT_MODEL
        if model not in MODELS:
            model = DEFAULT_MODEL
        return {
            'tid': row[0], 'free': row[1], 'paid': row[2], 'used': row[3],
            'model': model, 'state': row[5], 'photo': row[6],
            'media_group': row[7], 'original_photo': row[8]
        }
    cur.execute(
        f"INSERT INTO {_vk_table('users')} "
        f"(vk_user_id, username, first_name, free_generations, paid_generations, preferred_model) "
        f"VALUES (%s, %s, %s, 3, 0, %s)",
        (vk_id, uname or '', fname or 'User', DEFAULT_MODEL)
    )
    cur.close()
    return {
        'tid': vk_id, 'free': 3, 'paid': 0, 'used': 0,
        'model': DEFAULT_MODEL, 'state': None, 'photo': None,
        'media_group': None, 'original_photo': None
    }


def vk_get_users_list(conn, limit=20):
    cur = conn.cursor()
    try:
        cur.execute(
            f"SELECT vk_user_id, COALESCE(username, ''), COALESCE(first_name, ''), "
            f"COALESCE(free_generations, 0) + COALESCE(paid_generations, 0), created_at "
            f"FROM {_vk_table('users')} ORDER BY created_at DESC LIMIT %s",
            (limit,)
        )
        return cur.fetchall()
    finally:
        cur.close()


def vk_get_user_by_ident(conn, ident):
    cur = conn.cursor()
    try:
        if ident.isdigit():
            cur.execute(
                f"SELECT vk_user_id, COALESCE(username,''), COALESCE(first_name,''), "
                f"COALESCE(free_generations,0)+COALESCE(paid_generations,0) "
                f"FROM {_vk_table('users')} WHERE vk_user_id = %s",
                (int(ident),)
            )
        else:
            cur.execute(
                f"SELECT vk_user_id, COALESCE(username,''), COALESCE(first_name,''), "
                f"COALESCE(free_generations,0)+COALESCE(paid_generations,0) "
                f"FROM {_vk_table('users')} WHERE LOWER(username) = LOWER(%s)",
                (ident,)
            )
        return cur.fetchone()
    finally:
        cur.close()


def vk_update_user_generations(conn, target_id, action, amount):
    cur = conn.cursor()
    try:
        if action == 'grant':
            cur.execute(
                f"UPDATE {_vk_table('users')} "
                f"SET paid_generations = COALESCE(paid_generations, 0) + %s "
                f"WHERE vk_user_id = %s",
                (amount, target_id)
            )
        else:
            cur.execute(
                f"UPDATE {_vk_table('users')} "
                f"SET paid_generations = GREATEST(COALESCE(paid_generations, 0) - %s, 0) "
                f"WHERE vk_user_id = %s",
                (amount, target_id)
            )
        cur.execute(
            f"SELECT COALESCE(free_generations,0)+COALESCE(paid_generations,0), "
            f"COALESCE(username,''), COALESCE(first_name,'') "
            f"FROM {_vk_table('users')} WHERE vk_user_id = %s",
            (target_id,)
        )
        return cur.fetchone()
    finally:
        cur.close()


def vk_get_user_stats(conn):
    cur = conn.cursor()
    try:
        cur.execute(f'SELECT COUNT(*) FROM {_vk_table("users")}')
        total_users = cur.fetchone()[0]
        cur.execute(f"SELECT COUNT(*) FROM {_vk_table('users')} "
                     f"WHERE created_at > NOW() - INTERVAL '7 days'")
        new_week = cur.fetchone()[0]
        cur.execute(f'SELECT COUNT(*) FROM {_vk_table("generations")}')
        total_gens = cur.fetchone()[0]
        cur.execute(f"SELECT COUNT(*) FROM {_vk_table('generations')} "
                     f"WHERE created_at > NOW() - INTERVAL '24 hours'")
        gens_day = cur.fetchone()[0]
        return {'users': total_users, 'new_week': new_week, 'generations': total_gens, 'gens_day': gens_day}
    finally:
        cur.close()


def vk_get_all_user_ids(conn):
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT vk_user_id FROM {_vk_table('users')}")
        return [r[0] for r in cur.fetchall()]
    finally:
        cur.close()


def vk_set_session(conn, uid, state, photo=None):
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {_vk_table('users')} SET session_state = %s, "
        f"session_photo_url = %s, session_updated_at = CURRENT_TIMESTAMP WHERE vk_user_id = %s",
        (state, photo, uid)
    )
    cur.close()


def vk_set_session_field(conn, uid, field, value):
    if field not in _ALLOWED_FIELDS:
        raise ValueError(f'Invalid field: {field}')
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {_vk_table('users')} SET {field} = %s, "
        f"session_updated_at = CURRENT_TIMESTAMP WHERE vk_user_id = %s",
        (value, uid)
    )
    cur.close()


def vk_set_session_album(conn, uid, state, media_group_id):
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {_vk_table('users')} SET session_state = %s, "
        f"session_media_group = %s, session_updated_at = CURRENT_TIMESTAMP WHERE vk_user_id = %s",
        (state, media_group_id, uid)
    )
    cur.close()


def vk_get_user_media_group(conn, uid):
    cur = conn.cursor()
    cur.execute(
        f"SELECT session_media_group FROM {_vk_table('users')} WHERE vk_user_id = %s",
        (uid,)
    )
    row = cur.fetchone()
    cur.close()
    return row[0] if row else None


def vk_set_model(conn, uid, model_key):
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {_vk_table('users')} SET preferred_model = %s WHERE vk_user_id = %s",
        (model_key, uid)
    )
    cur.close()


def vk_record_gen(conn, uid, prompt, model_key, url, consumed_paid_generation):
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT paid_generations, free_generations FROM {_vk_table('users')} WHERE vk_user_id = %s FOR UPDATE", (uid,)
            )
            row = cur.fetchone()
            if not row:
                conn.rollback()
                return
            if consumed_paid_generation and (row[0] or 0) <= 0:
                conn.rollback()
                return
            if not consumed_paid_generation and (row[1] or 0) <= 0:
                consumed_paid_generation = True
                if (row[0] or 0) <= 0:
                    conn.rollback()
                    return

            cur.execute(
                f"INSERT INTO {_vk_table('generations')} "
                f"(vk_user_id, prompt, model, image_url, is_paid) VALUES (%s, %s, %s, %s, %s)",
                (uid, prompt[:500], model_key, url, consumed_paid_generation)
            )
            cur.execute(
                f"UPDATE {_vk_table('users')} SET total_used = total_used + 1, "
                f"last_generation_at = CURRENT_TIMESTAMP WHERE vk_user_id = %s",
                (uid,)
            )
            if consumed_paid_generation:
                cur.execute(
                    f"UPDATE {_vk_table('users')} SET paid_generations = "
                    f"GREATEST(COALESCE(paid_generations, 0) - 1, 0) WHERE vk_user_id = %s",
                    (uid,)
                )
            else:
                cur.execute(
                    f"UPDATE {_vk_table('users')} SET free_generations = "
                    f"GREATEST(COALESCE(free_generations, 0) - 1, 0) WHERE vk_user_id = %s",
                    (uid,)
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True


def vk_get_last_generation(conn, uid):
    cur = conn.cursor()
    cur.execute(
        f"SELECT image_url, prompt, model FROM {_vk_table('generations')} "
        f"WHERE vk_user_id = %s "
        f"ORDER BY created_at DESC LIMIT 1",
        (uid,)
    )
    row = cur.fetchone()
    cur.close()
    if row:
        return {'url': row[0], 'prompt': row[1], 'model': row[2]}
    return None


# ─── Admin password functions ────────────────────────────────────────

def get_admin_password_plain(conn):
    cur = conn.cursor()
    try:
        cur.execute(
            f"SELECT value FROM {SCHEMA}.neurophoto_admin_config WHERE key = 'admin_password_plain'"
        )
        row = cur.fetchone()
        return row[0] if row else None
    finally:
        cur.close()


def get_admin_password_hash(conn):
    cur = conn.cursor()
    try:
        cur.execute(
            f"SELECT value FROM {SCHEMA}.neurophoto_admin_config WHERE key = 'admin_password_hash'"
        )
        row = cur.fetchone()
        return row[0] if row else None
    finally:
        cur.close()


def set_admin_password(conn, plain_password):
    import hashlib
    password_hash = hashlib.sha256(plain_password.encode('utf-8')).hexdigest()
    cur = conn.cursor()
    try:
        cur.execute(
            f"INSERT INTO {SCHEMA}.neurophoto_admin_config (key, value) VALUES ('admin_password_hash', %s) "
            f"ON CONFLICT (key) DO UPDATE SET value = %s, updated_at = CURRENT_TIMESTAMP",
            (password_hash, password_hash)
        )
        cur.execute(
            f"INSERT INTO {SCHEMA}.neurophoto_admin_config (key, value) VALUES ('admin_password_plain', %s) "
            f"ON CONFLICT (key) DO UPDATE SET value = %s, updated_at = CURRENT_TIMESTAMP",
            (plain_password, plain_password)
        )
    finally:
        cur.close()


def check_admin_password(conn, password):
    import hashlib
    password_hash = hashlib.sha256(password.encode('utf-8')).hexdigest()
    stored_hash = get_admin_password_hash(conn)
    if not stored_hash:
        return False
    return password_hash == stored_hash


def vk_set_original_photo(conn, uid, photo_url):
    cur = conn.cursor()
    cur.execute(
        f"UPDATE {_vk_table('users')} SET original_photo_url = %s WHERE vk_user_id = %s",
        (photo_url, uid)
    )
    cur.close()
