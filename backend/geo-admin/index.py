import json
import os
import hmac
import hashlib
import base64
import time
import datetime
import psycopg2
from psycopg2.extras import RealDictCursor

from shared import geo_plan_limits


def b64url_decode(s: str) -> bytes:
    pad = '=' * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def jwt_decode(token: str, secret: str):
    try:
        h, p, s = token.split('.')
        sig_input = f'{h}.{p}'.encode()
        expected = hmac.new(secret.encode(), sig_input, hashlib.sha256).digest()
        if not hmac.compare_digest(b64url(expected), s):
            return None
        payload = json.loads(b64url_decode(p))
        if payload.get('exp', 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def check_admin(headers: dict) -> str | None:
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    secret = os.environ.get('GEO_JWT_SECRET', '')
    if not secret:
        return None
    payload = jwt_decode(token, secret)
    if not payload:
        return None
    user_id = payload.get('sub')
    if not user_id:
        return None
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute('SELECT is_owner FROM geo_users WHERE id = %s AND is_active = TRUE', (user_id,))
        row = cur.fetchone()
        if row and row.get('is_owner'):
            return user_id
        return None
    finally:
        cur.close()
        conn.close()


def check_admin_soft(headers: dict) -> dict | None:
    """Returns JWT payload if token is valid, without requiring admin role."""
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    secret = os.environ.get('GEO_JWT_SECRET', '')
    if not secret:
        return None
    return jwt_decode(token, secret)


def _cors_origin():
    origins = os.environ.get('CORS_ORIGINS', '')
    if origins:
        return [o.strip() for o in origins.split(',') if o.strip()][0]
    return '*'


CORS_HEADERS = {
    'Access-Control-Allow-Origin': _cors_origin(),
    'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, X-Auth-Token',
    'Access-Control-Max-Age': '86400',
    'Content-Type': 'application/json',
}


def resp(status, body):
    return {
        'statusCode': status,
        'headers': dict(CORS_HEADERS),
        'isBase64Encoded': False,
        'body': json.dumps(body, ensure_ascii=False, default=str),
    }


def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])


def list_tenants(cur):
    cur.execute("""
        SELECT t.*,
            (SELECT COUNT(*) FROM geo_users u WHERE u.tenant_id = t.id) AS user_count,
            (SELECT COUNT(*) FROM geo_brands b WHERE b.tenant_id = t.id) AS brand_count,
            (SELECT COUNT(*) FROM geo_tracked_queries q WHERE q.tenant_id = t.id) AS query_count,
            (SELECT COUNT(*) FROM geo_projects p WHERE p.tenant_id = t.id) AS project_count
        FROM geo_tenants t
        ORDER BY t.created_at DESC
    """)
    rows = cur.fetchall()
    return resp(200, {'tenants': [dict(r) for r in rows]})


def list_users(cur, qs):
    tenant_id = qs.get('tenant_id', '')
    if tenant_id:
        cur.execute("""
            SELECT u.*, t.name AS tenant_name
            FROM geo_users u
            JOIN geo_tenants t ON t.id = u.tenant_id
            WHERE u.tenant_id = %s
            ORDER BY u.created_at DESC
        """, (tenant_id,))
    else:
        cur.execute("""
            SELECT u.*, t.name AS tenant_name
            FROM geo_users u
            JOIN geo_tenants t ON t.id = u.tenant_id
            ORDER BY u.created_at DESC
        """)
    rows = cur.fetchall()
    users = []
    for r in rows:
        d = dict(r)
        d['password_hash'] = '***'
        users.append(d)
    return resp(200, {'users': users})


def list_brands(cur, qs):
    tenant_id = qs.get('tenant_id', '')
    if tenant_id:
        cur.execute("""
            SELECT b.*, t.name AS tenant_name, p.name AS project_name
            FROM geo_brands b
            JOIN geo_tenants t ON t.id = b.tenant_id
            LEFT JOIN geo_projects p ON p.id = b.project_id
            WHERE b.tenant_id = %s
            ORDER BY t.name, b.created_at DESC
        """, (tenant_id,))
    else:
        cur.execute("""
            SELECT b.*, t.name AS tenant_name, p.name AS project_name
            FROM geo_brands b
            JOIN geo_tenants t ON t.id = b.tenant_id
            LEFT JOIN geo_projects p ON p.id = b.project_id
            ORDER BY t.name, b.created_at DESC
        """)
    return resp(200, {'brands': [dict(r) for r in cur.fetchall()]})


def list_queries(cur, qs):
    tenant_id = qs.get('tenant_id', '')
    if tenant_id:
        cur.execute("""
            SELECT q.*, t.name AS tenant_name
            FROM geo_tracked_queries q
            JOIN geo_tenants t ON t.id = q.tenant_id
            WHERE q.tenant_id = %s
            ORDER BY q.created_at DESC
        """, (tenant_id,))
    else:
        cur.execute("""
            SELECT q.*, t.name AS tenant_name
            FROM geo_tracked_queries q
            JOIN geo_tenants t ON t.id = q.tenant_id
            ORDER BY q.created_at DESC
        """)
    return resp(200, {'queries': [dict(r) for r in cur.fetchall()]})


def list_projects(cur, qs):
    tenant_id = qs.get('tenant_id', '')
    if tenant_id:
        cur.execute("""
            SELECT p.*, t.name AS tenant_name,
                (SELECT COUNT(*) FROM geo_brands b WHERE b.project_id = p.id) AS brand_count,
                (SELECT COUNT(*) FROM geo_tracked_queries q WHERE q.project_id = p.id) AS query_count
            FROM geo_projects p
            JOIN geo_tenants t ON t.id = p.tenant_id
            WHERE p.tenant_id = %s
            ORDER BY p.created_at DESC
        """, (tenant_id,))
    else:
        cur.execute("""
            SELECT p.*, t.name AS tenant_name,
                (SELECT COUNT(*) FROM geo_brands b WHERE b.project_id = p.id) AS brand_count,
                (SELECT COUNT(*) FROM geo_tracked_queries q WHERE q.project_id = p.id) AS query_count
            FROM geo_projects p
            JOIN geo_tenants t ON t.id = p.tenant_id
            ORDER BY p.created_at DESC
        """)
    return resp(200, {'projects': [dict(r) for r in cur.fetchall()]})


def list_cron_runs(cur):
    cur.execute("""
        SELECT * FROM geo_cron_runs
        ORDER BY started_at DESC
        LIMIT 50
    """)
    return resp(200, {'cron_runs': [dict(r) for r in cur.fetchall()]})


def get_stats(cur):
    cur.execute("SELECT COUNT(*) FROM geo_tenants")
    tenant_count = cur.fetchone()['count']
    cur.execute("SELECT COUNT(*) FROM geo_users")
    user_count = cur.fetchone()['count']
    cur.execute("SELECT COUNT(*) FROM geo_brands")
    brand_count = cur.fetchone()['count']
    cur.execute("SELECT COUNT(*) FROM geo_tracked_queries")
    query_count = cur.fetchone()['count']
    cur.execute("SELECT COUNT(*) FROM geo_projects")
    project_count = cur.fetchone()['count']
    cur.execute("SELECT COUNT(*) FROM geo_mentions")
    mention_count = cur.fetchone()['count']
    cur.execute("SELECT COUNT(*) FROM geo_llm_responses")
    response_count = cur.fetchone()['count']
    cur.execute("SELECT COUNT(*) FROM geo_schedule_runs")
    schedule_count = cur.fetchone()['count']
    return resp(200, {
        'stats': {
            'tenants': tenant_count,
            'users': user_count,
            'brands': brand_count,
            'queries': query_count,
            'projects': project_count,
            'mentions': mention_count,
            'llm_responses': response_count,
            'schedule_runs': schedule_count,
        }
    })


def create_tenant(cur, conn, body):
    name = (body.get('name') or '').strip()
    plan = body.get('plan', 'trial')
    if not name:
        return resp(400, {'error': 'Tenant name is required'})
    cur.execute(
        'INSERT INTO geo_tenants (name, plan) VALUES (%s, %s) RETURNING *',
        (name, plan)
    )
    conn.commit()
    return resp(201, {'tenant': dict(cur.fetchone())})


def update_tenant(cur, conn, body):
    tenant_id = body.get('id')
    if not tenant_id:
        return resp(400, {'error': 'Tenant ID is required'})
    updates = []
    params = []
    for field in ('name', 'plan', 'poll_enabled', 'poll_interval_hours',
                  'pub_check_enabled', 'pub_check_interval_hours'):
        if field in body:
            if field == 'poll_interval_hours':
                try:
                    body[field] = max(1, min(168, int(body[field])))
                except (TypeError, ValueError):
                    return resp(400, {'error': 'bad_poll_interval'})
            elif field == 'pub_check_interval_hours':
                try:
                    body[field] = max(24, min(720, int(body[field])))
                except (TypeError, ValueError):
                    return resp(400, {'error': 'bad_pub_check_interval'})
            updates.append(f'{field} = %s')
            params.append(body[field])
    if not updates:
        return resp(400, {'error': 'No fields to update'})
    ALLOWED_TENANT = {'name', 'plan', 'poll_enabled', 'poll_interval_hours', 'pub_check_enabled', 'pub_check_interval_hours'}
    for entry in updates:
        col = entry.split(' =')[0]
        if col not in ALLOWED_TENANT:
            return resp(400, {'error': f'invalid_field: {col}'})
    updates.append('updated_at = NOW()')
    params.append(tenant_id)
    cur.execute(
        f'UPDATE geo_tenants SET {", ".join(updates)} WHERE id = %s RETURNING *',
        params
    )
    row = cur.fetchone()
    if not row:
        return resp(404, {'error': 'Tenant not found'})
    conn.commit()
    return resp(200, {'tenant': dict(row)})


def delete_tenant(cur, conn, body):
    tenant_id = body.get('id')
    if not tenant_id:
        return resp(400, {'error': 'Tenant ID is required'})
    cur.execute('SELECT id FROM geo_tenants WHERE id = %s', (tenant_id,))
    if not cur.fetchone():
        return resp(404, {'error': 'Tenant not found'})
    tables = [
        'geo_publication_checks_v2', 'geo_publication_checks',
        'geo_publications_v2', 'geo_publications',
        'geo_drafts', 'geo_content_drafts',
        'geo_schedule_runs', 'geo_mentions',
        'geo_llm_responses', 'geo_tracked_queries',
        'geo_brands', 'geo_projects', 'geo_users',
    ]
    for tbl in tables:
        cur.execute(f'DELETE FROM {tbl} WHERE tenant_id = %s', (tenant_id,))
    cur.execute('DELETE FROM geo_tenants WHERE id = %s', (tenant_id,))
    conn.commit()
    return resp(200, {'success': True})


def create_user(cur, conn, body):
    email = (body.get('email') or '').strip().lower()
    password = body.get('password', '')
    tenant_id = body.get('tenant_id', '')
    is_owner = body.get('is_owner', False)
    if not email or not password or not tenant_id:
        return resp(400, {'error': 'email, password and tenant_id are required'})
    import hashlib, secrets
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 200_000)
    hashed = f'pbkdf2$200000${salt}${dk.hex()}'
    try:
        cur.execute(
            'INSERT INTO geo_users (tenant_id, email, hashed_password, is_owner) '
            'VALUES (%s, %s, %s, %s) RETURNING id, tenant_id, email, is_owner, is_active, created_at',
            (tenant_id, email, hashed, is_owner)
        )
        conn.commit()
        return resp(201, {'user': dict(cur.fetchone())})
    except Exception as e:
        return resp(409, {'error': str(e)})


def update_user(cur, conn, body):
    user_id = body.get('id')
    if not user_id:
        return resp(400, {'error': 'User ID is required'})
    updates = []
    params = []
    if 'is_active' in body:
        updates.append('is_active = %s')
        params.append(body['is_active'])
    if 'is_owner' in body:
        updates.append('is_owner = %s')
        params.append(body['is_owner'])
    if 'email' in body:
        updates.append('email = %s')
        params.append(body['email'])
    if not updates:
        return resp(400, {'error': 'No fields to update'})
    ALLOWED_USER = {'is_active', 'is_owner', 'email'}
    for entry in updates:
        col = entry.split(' =')[0]
        if col not in ALLOWED_USER:
            return resp(400, {'error': f'invalid_field: {col}'})
    updates.append('updated_at = NOW()')
    params.append(user_id)
    cur.execute(
        f'UPDATE geo_users SET {", ".join(updates)} WHERE id = %s RETURNING id, tenant_id, email, is_owner, is_active, created_at, updated_at',
        params
    )
    row = cur.fetchone()
    if not row:
        return resp(404, {'error': 'User not found'})
    conn.commit()
    return resp(200, {'user': dict(row)})


def delete_user(cur, conn, body):
    user_id = body.get('id')
    if not user_id:
        return resp(400, {'error': 'User ID is required'})
    cur.execute('DELETE FROM geo_users WHERE id = %s RETURNING id', (user_id,))
    if not cur.fetchone():
        return resp(404, {'error': 'User not found'})
    conn.commit()
    return resp(200, {'success': True})


# ─── Реферальные API ───────────────────────────────────────────────────────

def get_referral_stats(cur, tenant_id: str):
    cur.execute("""
        SELECT
            COUNT(*) AS total_referrals,
            COUNT(*) FILTER (WHERE status = 'active') AS active_referrals,
            COALESCE(SUM(lifetime_earnings), 0) AS total_earnings
        FROM geo_referrals WHERE referrer_tenant_id = %s
    """, (tenant_id,))
    row = dict(cur.fetchone())

    cur.execute("""
        SELECT COALESCE(SUM(amount), 0) AS unpaid
        FROM geo_referral_commissions c
        JOIN geo_referrals r ON r.id = c.referral_id
        WHERE r.referrer_tenant_id = %s AND c.status = 'pending'
    """, (tenant_id,))
    unpaid = dict(cur.fetchone())

    cur.execute("""
        SELECT COALESCE(SUM(amount), 0) AS total_paid
        FROM geo_referral_payouts WHERE referrer_tenant_id = %s AND status = 'paid'
    """, (tenant_id,))
    paid = dict(cur.fetchone())

    return {
        'total_referrals': row['total_referrals'],
        'active_referrals': row['active_referrals'],
        'total_earnings': float(row['total_earnings']),
        'current_balance': float(unpaid['unpaid']),
        'total_paid_out': float(paid['total_paid']),
    }


def list_referrals_handler(cur, tenant_id: str):
    cur.execute("""
        SELECT r.id, r.status, r.lifetime_earnings, r.commission_rate, r.created_at,
               t.name AS referred_company, t.plan AS referred_plan
        FROM geo_referrals r
        JOIN geo_tenants t ON t.id = r.referred_tenant_id
        WHERE r.referrer_tenant_id = %s
        ORDER BY r.created_at DESC LIMIT 50
    """, (tenant_id,))
    rows = [dict(r) for r in cur.fetchall()]
    return resp(200, {'referrals': rows})


def list_payouts_handler(cur, tenant_id: str):
    cur.execute("""
        SELECT * FROM geo_referral_payouts
        WHERE referrer_tenant_id = %s
        ORDER BY created_at DESC LIMIT 50
    """, (tenant_id,))
    rows = [dict(r) for r in cur.fetchall()]
    return resp(200, {'payouts': rows})


def request_payout_handler(cur, conn, tenant_id: str):
    cur.execute("""
        SELECT COALESCE(SUM(amount), 0) AS unpaid
        FROM geo_referral_commissions c
        JOIN geo_referrals r ON r.id = c.referral_id
        WHERE r.referrer_tenant_id = %s AND c.status = 'pending'
    """, (tenant_id,))
    row = cur.fetchone()
    amount = float(row['unpaid']) if row else 0
    if amount < 1000:
        return resp(400, {'error': 'minimum_payout_1000', 'current_balance': amount})

    now = datetime.date.today()
    month_start = now.replace(day=1)
    cur.execute(
        'INSERT INTO geo_referral_payouts (referrer_tenant_id, period_start, period_end, amount, status) '
        'VALUES (%s, %s, %s, %s, %s) RETURNING *',
        (tenant_id, month_start, now, amount, 'pending')
    )
    row = dict(cur.fetchone())

    cur.execute("""
        UPDATE geo_referral_commissions c SET status = 'paying'
        FROM geo_referrals r
        WHERE c.referral_id = r.id AND r.referrer_tenant_id = %s AND c.status = 'pending'
    """, (tenant_id,))
    conn.commit()
    return resp(200, {'payout': row})


# ─── Plan info API ──────────────────────────────────────────────────────────

def plan_info_handler(cur, tenant_id: str):
    cur.execute(
        'SELECT plan, polls_this_month, referral_code, referred_by FROM geo_tenants WHERE id = %s',
        (tenant_id,)
    )
    row = cur.fetchone()
    if not row:
        return resp(404, {'error': 'tenant_not_found'})
    plan = row['plan']
    plan_cfg = geo_plan_limits.get_plan(plan)
    cur.execute('SELECT COUNT(*) FROM geo_referrals WHERE referrer_tenant_id = %s', (tenant_id,))
    ref_count = cur.fetchone()['count']
    return resp(200, {
        'plan': {
            'id': plan,
            **plan_cfg,
        },
        'usage': {
            'polls_this_month': row['polls_this_month'],
        },
        'referral': {
            'code': row['referral_code'],
            'referred_by': row['referred_by'],
            'active_referrals': ref_count,
        },
    })


# ─── Handler routing ────────────────────────────────────────────────────────

def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': CORS_HEADERS, 'body': ''}

    headers = event.get('headers') or {}
    qs = event.get('queryStringParameters') or {}
    action = qs.get('action', '')

    body_raw = event.get('body') or '{}'
    try:
        body = json.loads(body_raw) if isinstance(body_raw, str) else {}
    except json.JSONDecodeError:
        body = {}

    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Public endpoints (no admin auth needed)
            if action == 'plan_info':
                token_payload = check_admin_soft(headers)
                if not token_payload:
                    return resp(401, {'error': 'unauthorized'})
                return plan_info_handler(cur, token_payload['tid'])

            if action in ('referral_stats', 'referral_list', 'payout_list', 'request_payout'):
                token_payload = check_admin_soft(headers)
                if not token_payload:
                    return resp(401, {'error': 'unauthorized'})
                tid = token_payload['tid']
                if action == 'referral_stats':
                    return resp(200, get_referral_stats(cur, tid))
                if action == 'referral_list':
                    return list_referrals_handler(cur, tid)
                if action == 'payout_list':
                    return list_payouts_handler(cur, tid)
                if action == 'request_payout' and method == 'POST':
                    return request_payout_handler(cur, conn, tid)

            # Admin-only endpoints
            if not check_admin(headers):
                return resp(403, {'error': 'forbidden'})

            if action == 'tenants':
                return list_tenants(cur)
            elif action == 'users':
                return list_users(cur, qs)
            elif action == 'brands':
                return list_brands(cur, qs)
            elif action == 'queries':
                return list_queries(cur, qs)
            elif action == 'projects':
                return list_projects(cur, qs)
            elif action == 'cron_runs':
                return list_cron_runs(cur)
            elif action == 'stats':
                return get_stats(cur)
            elif action == 'create_tenant' and method == 'POST':
                return create_tenant(cur, conn, body)
            elif action == 'update_tenant' and method in ('POST', 'PUT'):
                return update_tenant(cur, conn, body)
            elif action == 'delete_tenant' and method in ('POST', 'DELETE'):
                return delete_tenant(cur, conn, body)
            elif action == 'create_user' and method == 'POST':
                return create_user(cur, conn, body)
            elif action == 'update_user' and method in ('POST', 'PUT'):
                return update_user(cur, conn, body)
            elif action == 'delete_user' and method in ('POST', 'DELETE'):
                return delete_user(cur, conn, body)
            else:
                return resp(400, {'error': 'unknown_action', 'available': ['tenants','users','brands','queries','projects','cron_runs','stats','create_tenant','update_tenant','delete_tenant','create_user','update_user','delete_user','plan_info','referral_stats','referral_list','payout_list','request_payout']})
    finally:
        conn.close()
