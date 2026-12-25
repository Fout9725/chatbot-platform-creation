import json, os, hmac, hashlib, base64, time, psycopg2
from psycopg2.extras import RealDictCursor

def cors_headers():
    origins = os.environ.get('CORS_ORIGINS', '')
    origin = [o.strip() for o in origins.split(',') if o.strip()][0] if origins else '*'
    return {
        'Access-Control-Allow-Origin': origin,
        'Access-Control-Allow-Methods': 'GET, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, X-Auth-Token',
        'Access-Control-Max-Age': '86400',
        'Content-Type': 'application/json',
    }

def resp(status, body):
    return {'statusCode': status, 'headers': cors_headers(), 'isBase64Encoded': False,
            'body': json.dumps(body, ensure_ascii=False, default=str)}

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

def get_tenant(headers):
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    payload = jwt_decode(token, os.environ.get('GEO_JWT_SECRET', ''))
    return payload.get('tid') if payload else None

def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])

def list_sources(tenant_id, days, limit):
    conn = get_db()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    "SELECT COUNT(*) AS total FROM geo_response_sources rs "
                    "JOIN geo_llm_responses r ON r.id = rs.response_id "
                    "WHERE rs.tenant_id = %s AND r.polled_at >= NOW() - (%s || ' days')::interval",
                    (tenant_id, days)
                )
                total = cur.fetchone()['total']
                cur.execute(
                    "SELECT rs.id, rs.url, rs.domain, rs.title, rs.position, r.provider "
                    "FROM geo_response_sources rs "
                    "JOIN geo_llm_responses r ON r.id = rs.response_id "
                    "WHERE rs.tenant_id = %s AND r.polled_at >= NOW() - (%s || ' days')::interval "
                    "ORDER BY rs.created_at DESC LIMIT %s",
                    (tenant_id, days, limit)
                )
                sources = [dict(r) for r in cur.fetchall()]
        return resp(200, {'sources': sources, 'total': total})
    finally:
        conn.close()

def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': cors_headers(), 'isBase64Encoded': False, 'body': ''}
    if method != 'GET':
        return resp(405, {'error': 'method_not_allowed'})

    headers = event.get('headers') or {}
    tenant_id = get_tenant(headers)
    if not tenant_id:
        return resp(401, {'error': 'unauthorized'})

    qs = event.get('queryStringParameters') or {}
    try:
        days = max(1, min(365, int(qs.get('days', '30'))))
    except (TypeError, ValueError):
        days = 30
    try:
        limit = max(1, min(100, int(qs.get('limit', '20'))))
    except (TypeError, ValueError):
        limit = 20

    return list_sources(tenant_id, days, limit)
