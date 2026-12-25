"""
Shared utilities for all GEO backend modules.
Replaces copy-pasted code across 9+ modules.
"""
import json
import os
import hmac
import hashlib
import base64
import time
import urllib.parse
import psycopg2
from psycopg2.extras import RealDictCursor


GEO_JWT_SECRET = os.environ.get('GEO_JWT_SECRET')
if not GEO_JWT_SECRET:
    raise RuntimeError(
        'CRITICAL: GEO_JWT_SECRET environment variable is not set. '
        'All JWT authentication will fail. Set it in .env or environment.'
    )

# CORS — разрешаем только доверенные origins
_CORS_ORIGINS = (
    os.environ.get('CORS_ORIGINS', 'http://localhost:5173,http://127.0.0.1:8000')
    .replace(' ', '')
    .split(',')
)
_DEFAULT_ORIGIN = _CORS_ORIGINS[0] if _CORS_ORIGINS else 'http://localhost:5173'


def b64url_decode(s: str) -> bytes:
    pad = '=' * (-len(s) % 4)
    return base64.urlsafe_b64decode(s + pad)


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def jwt_decode(token: str):
    try:
        h, p, s = token.split('.')
        sig_input = f'{h}.{p}'.encode()
        expected = hmac.new(GEO_JWT_SECRET.encode(), sig_input, hashlib.sha256).digest()
        if not hmac.compare_digest(b64url(expected), s):
            return None
        payload = json.loads(b64url_decode(p))
        if payload.get('exp', 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def get_tenant(headers: dict):
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    payload = jwt_decode(token)
    return payload.get('tid') if payload else None


def get_token_payload(headers: dict):
    """Returns full JWT payload (not just tenant_id). Used for admin role checks."""
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    return jwt_decode(token)


# Lazy connection pool — инициализируем при первом запросе
_PG_POOL = None


def _init_pool():
    global _PG_POOL
    if _PG_POOL is not None:
        return
    dsn = os.environ['DATABASE_URL']
    try:
        from psycopg2 import pool as _pool_module
        _PG_POOL = _pool_module.ThreadedConnectionPool(
            minconn=1,
            maxconn=20,
            dsn=dsn,
        )
    except Exception:
        _PG_POOL = False  # False means "failed, use ad-hoc"


class _PooledConnWrapper:
    """Обёртка: conn.close() возвращает соединение в пул вместо закрытия."""

    def __init__(self, conn, pool):
        self._conn = conn
        self._pool = pool

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def __enter__(self):
        return self._conn.__enter__()

    def __exit__(self, *args):
        return self._conn.__exit__(*args)

    def close(self):
        try:
            self._pool.putconn(self._conn)
        except Exception:
            try:
                self._conn.close()
            except Exception:
                pass


def get_db():
    if _PG_POOL is None:
        _init_pool()
    if _PG_POOL and _PG_POOL is not False:
        raw = _PG_POOL.getconn()
        return _PooledConnWrapper(raw, _PG_POOL)
    return psycopg2.connect(os.environ['DATABASE_URL'])


def cors_headers(origin: str = ''):
    allowed = origin if origin in _CORS_ORIGINS else _DEFAULT_ORIGIN
    return {
        'Access-Control-Allow-Origin': allowed,
        'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, X-Auth-Token',
        'Access-Control-Max-Age': '86400',
        'Content-Type': 'application/json',
    }


def resp(status, body, origin: str = ''):
    return {'statusCode': status, 'headers': cors_headers(origin), 'isBase64Encoded': False,
            'body': json.dumps(body, ensure_ascii=False, default=str)}


def extract_domain(url: str) -> str:
    try:
        host = urllib.parse.urlparse(url).hostname or ''
        return host.replace('www.', '').lower()
    except Exception:
        return ''


def resolve_project(cur, tenant_id: str, project_id):
    if project_id:
        cur.execute('SELECT id FROM geo_projects WHERE tenant_id = %s AND id = %s',
                    (tenant_id, project_id))
        row = cur.fetchone()
        if row:
            return str(row['id'])
    cur.execute(
        'SELECT id FROM geo_projects WHERE tenant_id = %s ORDER BY is_default DESC, created_at ASC LIMIT 1',
        (tenant_id,)
    )
    row = cur.fetchone()
    if row:
        return str(row['id'])
    # Atomic: INSERT only if tenant has no projects yet (race-safe)
    cur.execute(
        'INSERT INTO geo_projects (tenant_id, name, is_default) '
        'SELECT %s, %s, TRUE WHERE NOT EXISTS '
        '(SELECT 1 FROM geo_projects WHERE tenant_id = %s) '
        'RETURNING id',
        (tenant_id, 'Основной проект', tenant_id)
    )
    row = cur.fetchone()
    if row:
        return str(row['id'])
    # Fallback: another concurrent request already created one
    cur.execute(
        'SELECT id FROM geo_projects WHERE tenant_id = %s ORDER BY is_default DESC, created_at ASC LIMIT 1',
        (tenant_id,)
    )
    return str(cur.fetchone()['id'])


def get_admin_for_tenant(tenant_id: str, conn=None):
    """Check if user is admin (owner) of this tenant."""
    if not tenant_id:
        return None
    own_conn = False
    if conn is None:
        conn = get_db()
        own_conn = True
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'SELECT id FROM geo_users WHERE tenant_id = %s AND is_owner = TRUE LIMIT 1',
                (tenant_id,)
            )
            row = cur.fetchone()
            return str(row['id']) if row else None
    finally:
        if own_conn:
            conn.close()
