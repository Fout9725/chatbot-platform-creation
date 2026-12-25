import json
import os
from exp_config import QUESTIONS
from db import get_db, put_db, ensure_conn, is_update_processed, mark_update_processed, cleanup_old_updates
from handlers import handle_message, handle_generate

CORS = {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '86400'
}


def handler(event, context):
    import time as _t
    _t0 = _t.time()
    if event.get('httpMethod') == 'OPTIONS':
        return {'statusCode': 200, 'headers': CORS, 'body': ''}

    headers = {**CORS, 'Content-Type': 'application/json'}

    if event.get('httpMethod') == 'GET':
        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps({
                'status': 'ok',
                'bot': 'expert-unpacker',
                'questions': len(QUESTIONS)
            })
        }

    try:
        body = json.loads(event.get('body', '{}'))
    except json.JSONDecodeError:
        return {'statusCode': 200, 'headers': headers, 'body': json.dumps({'ok': True})}

    # Internal async generation callback (only from localhost)
    if body.get('_internal') == 'generate':
        evt_headers = event.get('headers') or {}
        src_ip = evt_headers.get('x-forwarded-for') or evt_headers.get('remote-addr') or ''
        if not src_ip.startswith('127.') and not src_ip.startswith('::1') and src_ip != 'localhost':
            return {'statusCode': 403, 'headers': headers, 'body': json.dumps({'error': 'forbidden'})}
        chat_id = body['chat_id']
        telegram_id = body['telegram_id']
        conn = None
        try:
            conn = get_db()
            handle_generate(conn, chat_id, telegram_id)
        finally:
            put_db(conn)
        return {'statusCode': 200, 'headers': headers, 'body': json.dumps({'ok': True})}

    # Deduplicate update
    update_id = body.get('update_id')
    if update_id:
        conn = None
        try:
            conn = get_db()
            conn = ensure_conn(conn)
            if is_update_processed(conn, update_id):
                return {'statusCode': 200, 'headers': headers, 'body': json.dumps({'ok': True})}
            mark_update_processed(conn, update_id)
            if update_id and int(update_id) % 100 == 0:
                cleanup_old_updates(conn)
        finally:
            put_db(conn)

    # Process message (skip bot's own replies — VK sends message_reply events for bot responses)
    msg = body.get('message')
    if msg and not msg.get('_is_bot_reply'):
        handle_message(body)

    _t1 = _t.time()
    if _t1 - _t0 > 0.3:
        print(f"[EXPERT-IDX] total={_t1-_t0:.3f}s", flush=True)
    return {'statusCode': 200, 'headers': headers, 'body': json.dumps({'ok': True})}
