"""
Business: Настройки tenant (расписание авто-опросов и проверок) + история запусков CRON.
Args: event с httpMethod=GET/PUT, headers (X-Auth-Token), action=runs для истории
Returns: настройки tenant или список последних запусков расписания
"""
import json
import os
import urllib.request
from psycopg2.extras import RealDictCursor

try:
    from shared import geo_common
    from shared import geo_plan_limits
except ImportError:
    import geo_common as geo_common
    import geo_plan_limits as geo_plan_limits


GEO_CRON_URL = os.environ.get('GEO_CRON_URL',
    'https://functions.intellect-pro.online/cab0cab4-16c4-4522-95e3-b95f8fb0fb12')

AVAILABLE_MODELS = [
    {'id': 'openai/gpt-4o-mini', 'label': 'OpenAI GPT-4o Mini', 'provider': 'openai_gpt4o'},
    {'id': 'openai/gpt-4o', 'label': 'OpenAI GPT-4o', 'provider': 'openai_gpt4o'},
    {'id': 'openai/gpt-4', 'label': 'OpenAI GPT-4', 'provider': 'openai_gpt4o'},
    {'id': 'openai/o1-mini', 'label': 'OpenAI o1 Mini', 'provider': 'openai_gpt4o'},
    {'id': 'openai/o3-mini', 'label': 'OpenAI o3 Mini', 'provider': 'openai_gpt4o'},
    {'id': 'yandexgpt/latest', 'label': 'YandexGPT Latest', 'provider': 'yandex_gpt'},
    {'id': 'yandexgpt/pro', 'label': 'YandexGPT Pro', 'provider': 'yandex_gpt'},
    {'id': 'claude/sonnet-4', 'label': 'Claude Sonnet 4', 'provider': 'openai_gpt4o'},
    {'id': 'claude/haiku-3.5', 'label': 'Claude Haiku 3.5', 'provider': 'openai_gpt4o'},
    {'id': 'google/gemini-2.0-flash', 'label': 'Gemini 2.0 Flash', 'provider': 'openai_gpt4o'},
    {'id': 'google/gemini-2.5-pro', 'label': 'Gemini 2.5 Pro', 'provider': 'openai_gpt4o'},
    {'id': 'deepseek/deepseek-chat', 'label': 'DeepSeek V3', 'provider': 'openai_gpt4o'},
    {'id': 'deepseek/deepseek-r1', 'label': 'DeepSeek R1', 'provider': 'openai_gpt4o'},
]

MODEL_IDS = {m['id'] for m in AVAILABLE_MODELS}


def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': geo_common.cors_headers(), 'isBase64Encoded': False, 'body': ''}

    headers = event.get('headers') or {}
    tenant_id = geo_common.get_tenant(headers)
    if not tenant_id:
        return geo_common.resp(401, {'error': 'unauthorized'})

    qs = event.get('queryStringParameters') or {}
    body_raw = event.get('body') or '{}'
    try:
        body = json.loads(body_raw) if isinstance(body_raw, str) else (body_raw or {})
    except json.JSONDecodeError:
        body = {}

    if method == 'GET':
        if qs.get('action') == 'runs':
            try:
                limit = max(1, min(50, int(qs.get('limit', '20'))))
            except (TypeError, ValueError):
                limit = 20
            return list_runs(tenant_id, limit)
        if qs.get('action') == 'models':
            return geo_common.resp(200, {'models': AVAILABLE_MODELS})
        if qs.get('action') == 'plan':
            return get_plan_info(tenant_id)
        return get_settings(tenant_id)
    if method == 'POST':
        if qs.get('action') == 'run_now':
            kind = (body.get('kind') or 'all').strip()
            if kind not in ('poll', 'pub_check', 'all'):
                kind = 'all'
            return run_now(tenant_id, kind)
        return geo_common.resp(400, {'error': 'unknown_action'})
    if method == 'PUT':
        return update_settings(tenant_id, body)
    return geo_common.resp(405, {'error': 'method_not_allowed'})


def get_settings(tenant_id):
    conn = geo_common.get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT name, plan, poll_enabled, poll_interval_hours,
                       pub_check_enabled, pub_check_interval_hours,
                       reddit_client_id, reddit_client_secret, youtube_api_key,
                       last_auto_poll_at, last_auto_pub_check_at,
                       poll_llm_model, polls_this_month
                FROM geo_tenants WHERE id = %s
                """,
                (tenant_id,)
            )
            r = cur.fetchone()
        if not r:
            return geo_common.resp(404, {'error': 'not_found'})
        llm_model = (r['poll_llm_model'] or '').strip() or 'openai/gpt-4o-mini'
        plan_cfg = geo_plan_limits.get_plan(r['plan'])
        return geo_common.resp(200, {'settings': {
            'company': r['name'], 'plan': r['plan'],
            'plan_label': plan_cfg['label'],
            'poll_enabled': r['poll_enabled'],
            'poll_interval_hours': r['poll_interval_hours'],
            'pub_check_enabled': r['pub_check_enabled'],
            'pub_check_interval_hours': r['pub_check_interval_hours'],
            'reddit_client_id': r['reddit_client_id'] or '',
            'reddit_client_secret': r['reddit_client_secret'] or '',
            'youtube_api_key': r['youtube_api_key'] or '',
            'last_auto_poll_at': r['last_auto_poll_at'].isoformat() if r['last_auto_poll_at'] else None,
            'last_auto_pub_check_at': r['last_auto_pub_check_at'].isoformat() if r['last_auto_pub_check_at'] else None,
            'poll_llm_model': llm_model,
            'available_models': AVAILABLE_MODELS,
            'polls_this_month': r['polls_this_month'],
            'plan_limits': {
                'polls_per_month': plan_cfg['polls_per_month'],
                'queries_per_poll': plan_cfg['queries_per_poll'],
                'projects': plan_cfg['projects'],
                'min_interval_hours': plan_cfg['min_interval_hours'],
                'history_days': plan_cfg['history_days'],
                'team_members': plan_cfg['team_members'],
                'reports': plan_cfg['reports'],
                'api_access': plan_cfg['api_access'],
            },
        }})
    finally:
        conn.close()


def get_plan_info(tenant_id):
    conn = geo_common.get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'SELECT plan, polls_this_month, referral_code FROM geo_tenants WHERE id = %s',
                (tenant_id,)
            )
            r = cur.fetchone()
        if not r:
            return geo_common.resp(404, {'error': 'not_found'})
        plan_cfg = geo_plan_limits.get_plan(r['plan'])
        return geo_common.resp(200, {
            'plan': {'id': r['plan'], **plan_cfg},
            'usage': {'polls_this_month': r['polls_this_month']},
            'referral_code': r['referral_code'],
        })
    finally:
        conn.close()


def update_settings(tenant_id, body):
    conn = geo_common.get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT plan FROM geo_tenants WHERE id = %s', (tenant_id,))
            r = cur.fetchone()
            if not r:
                return geo_common.resp(404, {'error': 'not_found'})
            tenant_plan = r['plan']
            plan_cfg = geo_plan_limits.get_plan(tenant_plan)
        conn.close()
    except:
        conn.close()
        return geo_common.resp(500, {'error': 'db_error'})

    fields, values = [], []
    if 'poll_enabled' in body:
        fields.append('poll_enabled = %s'); values.append(bool(body['poll_enabled']))
    if 'poll_interval_hours' in body:
        try:
            v = max(1, min(168, int(body['poll_interval_hours'])))
        except (TypeError, ValueError):
            return geo_common.resp(400, {'error': 'bad_poll_interval'})
        min_interval = plan_cfg['min_interval_hours']
        if v < min_interval:
            return geo_common.resp(400, {
                'error': f'min_interval_for_plan_is_{min_interval}h',
                'plan_min_interval': min_interval,
            })
        fields.append('poll_interval_hours = %s'); values.append(v)
    if 'pub_check_enabled' in body:
        fields.append('pub_check_enabled = %s'); values.append(bool(body['pub_check_enabled']))
    if 'pub_check_interval_hours' in body:
        try:
            v = max(24, min(720, int(body['pub_check_interval_hours'])))
        except (TypeError, ValueError):
            return geo_common.resp(400, {'error': 'bad_pub_check_interval'})
        fields.append('pub_check_interval_hours = %s'); values.append(v)
    if 'company' in body:
        c = (body.get('company') or '').strip()
        if not c:
            return geo_common.resp(400, {'error': 'company_name_required'})
        fields.append('name = %s'); values.append(c)
    if 'reddit_client_id' in body:
        v = (body['reddit_client_id'] or '').strip()
        if v and not v.startswith('App_'):
            return geo_common.resp(400, {'error': 'reddit_client_id_dolzhen_nachinatsya_s_App_'})
        fields.append('reddit_client_id = %s'); values.append(v)
    if 'reddit_client_secret' in body:
        v = (body['reddit_client_secret'] or '').strip()
        fields.append('reddit_client_secret = %s'); values.append(v)
    if 'youtube_api_key' in body:
        v = (body['youtube_api_key'] or '').strip()
        if v and (not v.startswith('AIza') or len(v) < 20):
            return geo_common.resp(400, {'error': 'invalid_youtube_api_key_format'})
        fields.append('youtube_api_key = %s'); values.append(v)
    if 'poll_llm_model' in body:
        v = (body['poll_llm_model'] or '').strip()
        if v and v not in MODEL_IDS:
            return geo_common.resp(400, {'error': f'unknown_model. Available: {", ".join(sorted(MODEL_IDS))}'})
        allowed = plan_cfg.get('allowed_models')
        if allowed is not None and v not in allowed:
            return geo_common.resp(400, {
                'error': f'model_not_allowed_for_plan_{tenant_plan}',
                'allowed_models': allowed,
            })
        fields.append('poll_llm_model = %s'); values.append(v or 'openai/gpt-4o-mini')
    if not fields:
        return geo_common.resp(400, {'error': 'no_fields'})
    ALLOWED = {'poll_enabled', 'poll_interval_hours', 'pub_check_enabled', 'pub_check_interval_hours', 'name', 'reddit_client_id', 'reddit_client_secret', 'youtube_api_key', 'poll_llm_model'}
    for entry in fields:
        col = entry.split(' =')[0]
        if col not in ALLOWED:
            return geo_common.resp(400, {'error': f'invalid_field: {col}'})
    fields.append('updated_at = NOW()')
    values.append(tenant_id)

    conn = geo_common.get_db()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE geo_tenants SET {', '.join(fields)} WHERE id = %s",
                    values
                )
        return get_settings(tenant_id)
    finally:
        conn.close()


def run_now(tenant_id, kind):
    conn = geo_common.get_db()
    try:
        with conn:
            with conn.cursor() as cur:
                if kind in ('poll', 'all'):
                    cur.execute(
                        'UPDATE geo_tenants SET last_auto_poll_at = NULL WHERE id = %s',
                        (tenant_id,)
                    )
                if kind in ('pub_check', 'all'):
                    cur.execute(
                        'UPDATE geo_tenants SET last_auto_pub_check_at = NULL WHERE id = %s',
                        (tenant_id,)
                    )
    finally:
        conn.close()

    cron_triggered = False
    cron_key = os.environ.get('GEO_CRON_KEY', '')
    try:
        headers = {'Content-Type': 'application/json'}
        data = json.dumps({'key': cron_key}).encode()
        req = urllib.request.Request(GEO_CRON_URL, data=data, headers=headers, method='POST')
        with urllib.request.urlopen(req, timeout=10):
            cron_triggered = True
    except Exception:
        pass

    return geo_common.resp(200, {
        'ok': True, 'kind': kind,
        'cron_triggered': cron_triggered,
        'message': 'CRON triggered' if cron_triggered else 'CRON not triggered (fallback)',
    })


def list_runs(tenant_id, limit):
    conn = geo_common.get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT id, kind, status, polled, responses, mentions,
                       checked, found, error, started_at, finished_at
                FROM geo_schedule_runs
                WHERE tenant_id = %s
                ORDER BY started_at DESC LIMIT %s
            """, (tenant_id, limit))
            rows = [dict(r) for r in cur.fetchall()]
        return geo_common.resp(200, {'runs': rows})
    finally:
        conn.close()
