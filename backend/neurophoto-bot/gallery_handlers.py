"""Gallery handler for Neurophoto bot — VK-only generation gallery."""
import os
import sys
import glob
import traceback
from pathlib import Path
from tg import send_msg, send_photo_url, send_photo_bytes, answer_cb, edit_msg
from db import get_db
from keyboards import gallery_keyboard
from neuro_config import SCHEMA

def _vk_table(base_name):
    return f"{SCHEMA}.neurophoto_vk_{base_name}"


def handle_gallery(conn_arg, chat_id, msg_id, cb_id, tid, page=0):
    answer_cb(cb_id)

    ITEMS_PER_PAGE = 5
    conn = get_db()
    try:
        items = _get_vk_generations(conn, limit=50)
        print(f"[GALLERY] got {len(items)} items from DB", flush=True)
    except Exception as e:
        print(f"[GALLERY] DB query error: {e}", flush=True)
        traceback.print_exc(file=sys.stdout)
        conn.close()
        send_msg(chat_id,
            '🖼 <b>Галерея</b>\n\n'
            'Пока нет работ. Будьте первым, кто создаст изображение!',
            reply_markup=gallery_keyboard(page, 1))
        return {'statusCode': 200, 'body': '{}'}
    finally:
        conn.close()

    total_pages = max(1, (len(items) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)
    page = max(0, min(page, total_pages - 1))
    start = page * ITEMS_PER_PAGE
    page_items = items[start:start + ITEMS_PER_PAGE]
    print(f"[GALLERY] total_pages={total_pages} page={page} page_items={len(page_items)}", flush=True)

    if not page_items:
        send_msg(chat_id,
            '🖼 <b>Галерея</b>\n\n'
            'Пока нет работ. Будьте первым, кто создаст изображение!',
            reply_markup=gallery_keyboard(page, total_pages))
        return {'statusCode': 200, 'body': '{}'}

    first = page_items[0]
    user_handle = f'@{first["username"]}' if first['username'] else first['first_name']
    caption = (
        f'🖼 <b>Галерея работ</b> (стр. {page+1}/{total_pages})\n\n'
        f'👤 {user_handle or "Аноним"}\n'
        f'💬 <i>{first["prompt"][:100]}</i>\n'
        f'🤖 {first["model"]}'
    )

    edit_msg(chat_id, msg_id,
        f'🖼 <b>Галерея работ</b> (стр. {page+1}/{total_pages})',
        reply_markup=gallery_keyboard(page, total_pages))

    if first['url']:
        res = send_photo_url(chat_id, first['url'], caption,
                       reply_markup=gallery_keyboard(page, total_pages))
        if not res.get('ok'):
            _send_gallery_local(chat_id, first, caption, page, total_pages)
    else:
        _send_gallery_local(chat_id, first, caption, page, total_pages)

    return {'statusCode': 200, 'body': '{}'}


def _send_gallery_local(chat_id, item, caption, page, total_pages):
    """Try to send gallery image from local cache."""
    try:
        cache_dir = Path(__file__).parent.parent.parent / 'static' / 'neurophoto'
        if not cache_dir.is_dir():
            send_msg(chat_id, caption, reply_markup=gallery_keyboard(page, total_pages))
            return
        uid = item.get('tid', '')
        patterns = [f'{uid}_*', f'inpaint_{uid}_*', f'upscale_{uid}_*', f'var_{uid}_*']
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
                data = f.read()
            res = send_photo_bytes(chat_id, data, caption, reply_markup=gallery_keyboard(page, total_pages))
            if res.get('ok'):
                return
    except Exception:
        pass
    send_msg(chat_id, caption, reply_markup=gallery_keyboard(page, total_pages))


def _get_vk_generations(conn, limit=50):
    """Fetch recent generations from VK users table."""
    cur = conn.cursor()
    try:
        cur.execute(
            f"SELECT g.image_url, g.prompt, g.model, g.created_at, "
            f"COALESCE(u.username, ''), COALESCE(u.first_name, ''), u.vk_user_id "
            f"FROM {_vk_table('generations')} g "
            f"LEFT JOIN {_vk_table('users')} u ON g.vk_user_id = u.vk_user_id "
            f"ORDER BY g.created_at DESC LIMIT %s",
            (limit,)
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
