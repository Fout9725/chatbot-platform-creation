"""
Business: Аутентификация для GEO-платформы (регистрация, вход, профиль).
Создаёт tenant + user, выдаёт JWT-токен. Возвращает данные текущего пользователя.
Args: event с httpMethod, headers (X-Auth-Token), body (json email/password/company)
Returns: HTTP-ответ с токеном и данными пользователя
"""
import json
import os
import hmac
import hashlib
import base64
import time
import secrets
import re
import urllib.request
import psycopg2
from psycopg2.extras import RealDictCursor


def _cors_origin():
    origins = os.environ.get('CORS_ORIGINS', '')
    if origins:
        return [o.strip() for o in origins.split(',') if o.strip()][0]
    return '*'


def cors_headers():
    return {
        'Access-Control-Allow-Origin': _cors_origin(),
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, X-Auth-Token',
        'Access-Control-Max-Age': '86400',
        'Content-Type': 'application/json',
    }


def resp(status, body):
    return {
        'statusCode': status,
        'headers': cors_headers(),
        'isBase64Encoded': False,
        'body': json.dumps(body, ensure_ascii=False, default=str),
    }


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def b64url_decode(s: str) -> bytes:
    pad = '=' * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def jwt_encode(payload: dict, secret: str) -> str:
    header = {'alg': 'HS256', 'typ': 'JWT'}
    h = b64url(json.dumps(header, separators=(',', ':')).encode())
    p = b64url(json.dumps(payload, separators=(',', ':')).encode())
    sig_input = f'{h}.{p}'.encode()
    sig = hmac.new(secret.encode(), sig_input, hashlib.sha256).digest()
    return f'{h}.{p}.{b64url(sig)}'


def jwt_decode(token: str, secret: str) -> dict | None:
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


def hash_password(password: str, salt: str | None = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 200_000)
    return f'pbkdf2$200000${salt}${dk.hex()}'


def verify_password(password: str, hashed: str) -> bool:
    try:
        algo, iters, salt, hex_hash = hashed.split('$')
        if algo != 'pbkdf2':
            return False
        dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), int(iters))
        return hmac.compare_digest(dk.hex(), hex_hash)
    except Exception:
        return False


def check_pwned(password: str) -> int:
    try:
        sha1 = hashlib.sha1(password.encode()).hexdigest().upper()
        prefix, suffix = sha1[:5], sha1[5:]
        req = urllib.request.Request(f'https://api.pwnedpasswords.com/range/{prefix}',
                                     headers={'User-Agent': 'GEO-Factory/1.0'})
        with urllib.request.urlopen(req, timeout=5) as resp:
            for line in resp.read().decode().splitlines():
                if line.startswith(suffix):
                    return int(line.split(':')[1])
    except Exception:
        pass
    return 0


def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])


def get_user_from_token(headers: dict) -> dict | None:
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    secret = os.environ.get('GEO_JWT_SECRET', '')
    payload = jwt_decode(token, secret)
    if not payload:
        return None
    return payload


def make_token(user_id: str, tenant_id: str) -> str:
    secret = os.environ.get('GEO_JWT_SECRET', '')
    now = int(time.time())
    return jwt_encode({
        'sub': user_id,
        'tid': tenant_id,
        'iat': now,
        'exp': now + 60 * 60 * 24 * 7,
    }, secret)


EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
PASSWORD_MIN = 8

_auth_attempts = {}

def _check_auth_rate_limit(ip: str, action: str) -> bool:
    now = int(time.time())
    key = f'{ip}:{action}'
    window = 300
    max_attempts = 10
    if key not in _auth_attempts:
        _auth_attempts[key] = []
    _auth_attempts[key] = [t for t in _auth_attempts[key] if now - t < window]
    if len(_auth_attempts[key]) >= max_attempts:
        return False
    _auth_attempts[key].append(now)
    return True


def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': cors_headers(), 'isBase64Encoded': False, 'body': ''}

    path = event.get('path', '') or ''
    qs = event.get('queryStringParameters') or {}
    action = qs.get('action') or ''
    if not action:
        if path.endswith('/register'): action = 'register'
        elif path.endswith('/login'): action = 'login'
        elif path.endswith('/me'): action = 'me'

    body_raw = event.get('body') or '{}'
    try:
        body = json.loads(body_raw) if isinstance(body_raw, str) else (body_raw or {})
    except json.JSONDecodeError:
        body = {}

    headers = event.get('headers') or {}
    source_ip = event.get('requestContext', {}).get('identity', {}).get('sourceIp', 'unknown')

    if action in ('register', 'login') and method == 'POST':
        if not _check_auth_rate_limit(source_ip, action):
            return resp(429, {'error': 'too_many_requests', 'retry_after': 300})

    if action == 'register' and method == 'POST':
        return register(body)
    if action == 'login' and method == 'POST':
        return login(body)
    if action == 'me' and method == 'GET':
        return me(headers)
    if action == 'change_password' and method == 'POST':
        return change_password(body, headers)

    return resp(400, {'error': 'unknown_action', 'hint': 'use ?action=register|login|me|change_password'})


def change_password(body: dict, headers: dict):
    payload = get_user_from_token(headers)
    if not payload:
        return resp(401, {'error': 'unauthorized'})

    current_password = body.get('current_password') or ''
    new_password = body.get('new_password') or ''
    new_password_confirm = body.get('new_password_confirm') or ''

    if not current_password or not new_password or not new_password_confirm:
        return resp(400, {'error': 'missing_fields'})
    if new_password != new_password_confirm:
        return resp(400, {'error': 'passwords_do_not_match'})
    if len(new_password) < PASSWORD_MIN:
        return resp(400, {'error': 'new_password_too_short', 'min_length': PASSWORD_MIN})
    if current_password == new_password:
        return resp(400, {'error': 'same_password'})

    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'SELECT id, hashed_password FROM geo_users WHERE id = %s',
                (payload['sub'],)
            )
            row = cur.fetchone()
            if not row:
                return resp(404, {'error': 'user_not_found'})
            if not verify_password(current_password, row['hashed_password']):
                return resp(403, {'error': 'wrong_password'})

            pwned_count = check_pwned(new_password)
            if pwned_count > 0:
                return resp(400, {'error': 'password_pwned', 'breach_count': pwned_count})

            new_hash = hash_password(new_password)
            cur.execute(
                'UPDATE geo_users SET hashed_password = %s WHERE id = %s',
                (new_hash, payload['sub'])
            )
            conn.commit()
    finally:
        conn.close()

    return resp(200, {'ok': True})


def register(body: dict):
    email = (body.get('email') or '').strip().lower()
    password = body.get('password') or ''
    company = (body.get('company') or '').strip() or 'My Company'
    referral_code = (body.get('referral_code') or '').strip().upper()

    if not EMAIL_RE.match(email):
        return resp(400, {'error': 'invalid_email'})
    if len(password) < 6:
        return resp(400, {'error': 'password_too_short'})

    conn = get_db()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute('SELECT id FROM geo_users WHERE email = %s', (email,))
                if cur.fetchone():
                    return resp(409, {'error': 'email_taken'})

                referred_by = None
                if referral_code:
                    cur.execute(
                        'SELECT id FROM geo_tenants WHERE referral_code = %s',
                        (referral_code,)
                    )
                    ref_row = cur.fetchone()
                    if ref_row:
                        referred_by = str(ref_row['id'])

                cur.execute(
                    'INSERT INTO geo_tenants (name, referred_by) VALUES (%s, %s) RETURNING id',
                    (company, referred_by)
                )
                tenant_id = str(cur.fetchone()['id'])

                hashed = hash_password(password)
                cur.execute(
                    'INSERT INTO geo_users (tenant_id, email, hashed_password, is_owner) '
                    'VALUES (%s, %s, %s, TRUE) RETURNING id',
                    (tenant_id, email, hashed)
                )
                user_id = str(cur.fetchone()['id'])

                if referred_by:
                    cur.execute(
                        'INSERT INTO geo_referrals (referrer_tenant_id, referred_tenant_id, referral_code) '
                        'VALUES (%s, %s, %s)',
                        (referred_by, tenant_id, referral_code)
                    )

        token = make_token(user_id, tenant_id)
        return resp(200, {
            'token': token,
            'user': {'id': user_id, 'email': email, 'tenant_id': tenant_id, 'company': company, 'is_owner': True},
            'bonus': 'referral_bonus_applied' if referred_by else None,
        })
    finally:
        conn.close()


def login(body: dict):
    email = (body.get('email') or '').strip().lower()
    password = body.get('password') or ''
    if not email or not password:
        return resp(400, {'error': 'missing_credentials'})

    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # 1. Try geo_users first (existing GEO accounts)
            cur.execute(
                'SELECT u.id, u.tenant_id, u.email, u.hashed_password, u.is_owner, t.name AS company '
                'FROM geo_users u JOIN geo_tenants t ON t.id = u.tenant_id '
                'WHERE u.email = %s AND u.is_active = TRUE',
                (email,)
            )
            row = cur.fetchone()
            if row and verify_password(password, row['hashed_password']):
                token = make_token(str(row['id']), str(row['tenant_id']))
                return resp(200, {
                    'token': token,
                    'user': {
                        'id': str(row['id']),
                        'email': row['email'],
                        'tenant_id': str(row['tenant_id']),
                        'company': row['company'],
                        'is_owner': row['is_owner'],
                    },
                })

            # 2. Fallback: auto-provision from platform_users (main site)
            cur.execute(
                'SELECT id, email, password_hash, full_name FROM platform_users WHERE email = %s',
                (email,)
            )
            pu = cur.fetchone()
            if pu and pu.get('password_hash'):
                incoming_hash = password if len(password) == 64 else hashlib.sha256(password.encode('utf-8')).hexdigest()
                double_hash = hashlib.sha256(incoming_hash.encode('utf-8')).hexdigest()
                stored = pu['password_hash']
                if incoming_hash == stored or double_hash == stored:
                    tenant_name = (pu.get('full_name') or email.split('@')[0])

                    # lock to avoid race
                    cur.execute("SELECT pg_try_advisory_xact_lock(hashtext('geo_provision'))")                    

                    cur.execute('SELECT id FROM geo_tenants WHERE name = %s', (tenant_name,))
                    tenant_row = cur.fetchone()
                    if tenant_row:
                        tenant_id = str(tenant_row['id'])
                    else:
                        cur.execute(
                            'INSERT INTO geo_tenants (name) VALUES (%s) RETURNING id',
                            (tenant_name,)
                        )
                        tenant_id = str(cur.fetchone()['id'])

                    # check if geo_user already exists (race)
                    cur.execute('SELECT id FROM geo_users WHERE email = %s', (email,))
                    existing = cur.fetchone()
                    if existing:
                        return resp(409, {'error': 'email_taken_geo'})

                    hashed = hash_password(password)
                    cur.execute(
                        'INSERT INTO geo_users (tenant_id, email, hashed_password, is_owner) '
                        'VALUES (%s, %s, %s, TRUE) RETURNING id',
                        (tenant_id, email, hashed)
                    )
                    user_id = str(cur.fetchone()['id'])
                    conn.commit()

                    token = make_token(user_id, tenant_id)
                    return resp(200, {
                        'token': token,
                        'user': {
                            'id': user_id,
                            'email': email,
                            'tenant_id': tenant_id,
                            'company': tenant_name,
                            'is_owner': True,
                        },
                    })

        return resp(401, {'error': 'invalid_credentials'})
    finally:
        conn.close()


def me(headers: dict):
    payload = get_user_from_token(headers)
    if not payload:
        return resp(401, {'error': 'unauthorized'})

    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'SELECT u.id, u.tenant_id, u.email, u.is_owner, t.name AS company, t.plan '
                'FROM geo_users u JOIN geo_tenants t ON t.id = u.tenant_id '
                'WHERE u.id = %s',
                (payload['sub'],)
            )
            row = cur.fetchone()
        if not row:
            return resp(401, {'error': 'user_not_found'})
        return resp(200, {
            'user': {
                'id': str(row['id']),
                'email': row['email'],
                'tenant_id': str(row['tenant_id']),
                'company': row['company'],
                'plan': row['plan'],
                'is_owner': row['is_owner'],
            },
        })
    finally:
        conn.close()
