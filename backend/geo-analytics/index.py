"""
Business: Аналитика GEO-платформы — SOV, динамика, лента упоминаний, покрытие запросов.
Args: event с httpMethod=GET, headers (X-Auth-Token), queryStringParameters (action, days, limit, query_id)
Returns: HTTP-ответ с агрегированными метриками
"""
import json
import os
import hmac
import hashlib
import base64
import time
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


def get_tenant(headers: dict):
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    payload = jwt_decode(token, os.environ.get('GEO_JWT_SECRET', ''))
    return payload.get('tid') if payload else None


def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])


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
    action = qs.get('action') or 'overview'
    project_id = qs.get('project_id')

    try:
        days = max(1, min(90, int(qs.get('days', '7'))))
    except (TypeError, ValueError):
        days = 7

    if action == 'overview':
        return overview(tenant_id, days, project_id)
    if action == 'sov_trend':
        return sov_trend(tenant_id, days, project_id)
    if action == 'mentions':
        try:
            limit = max(1, min(100, int(qs.get('limit', '20'))))
        except (TypeError, ValueError):
            limit = 20
        return mentions_feed(tenant_id, days, limit, project_id)
    if action == 'coverage':
        return coverage(tenant_id, days, project_id)
    if action == 'pub_check_stats':
        return pub_check_stats(tenant_id, days, project_id)
    return resp(400, {'error': 'unknown_action'})


def resolve_project(cur, tenant_id: str, project_id):
    """Возвращает валидный project_id (переданный или дефолтный), гарантирует наличие проекта."""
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
    cur.execute(
        'INSERT INTO geo_projects (tenant_id, name, is_default) VALUES (%s, %s, TRUE) RETURNING id',
        (tenant_id, 'Основной проект')
    )
    return str(cur.fetchone()['id'])


def overview(tenant_id: str, days: int, project_id=None):
    conn = get_db()
    try:
        with conn:
          with conn.cursor(cursor_factory=RealDictCursor) as cur:
            pid = resolve_project(cur, tenant_id, project_id)
            cur.execute(
                'SELECT COUNT(*) FILTER (WHERE is_active) AS active, COUNT(*) AS total '
                'FROM geo_tracked_queries WHERE tenant_id = %s AND project_id = %s', (tenant_id, pid)
            )
            q = cur.fetchone()

            cur.execute(
                'SELECT COUNT(*) FILTER (WHERE is_own) AS own, COUNT(*) AS total '
                'FROM geo_brands WHERE tenant_id = %s AND project_id = %s', (tenant_id, pid)
            )
            b = cur.fetchone()

            cur.execute(
                "SELECT COUNT(*) AS cnt FROM geo_mentions m "
                "JOIN geo_brands br ON br.id = m.brand_id "
                "WHERE m.tenant_id = %s AND br.project_id = %s "
                "AND m.created_at >= NOW() - (%s || ' days')::interval",
                (tenant_id, pid, days)
            )
            mentions_cnt = cur.fetchone()['cnt']

            cur.execute(
                "SELECT COUNT(*) AS cnt FROM geo_llm_responses r "
                "JOIN geo_tracked_queries tq ON tq.id = r.query_id "
                "WHERE r.tenant_id = %s AND tq.project_id = %s "
                "AND r.polled_at >= NOW() - (%s || ' days')::interval",
                (tenant_id, pid, days)
            )
            responses_cnt = cur.fetchone()['cnt']

            cur.execute(
                """
                SELECT COUNT(DISTINCT m.response_id) AS cnt
                FROM geo_mentions m
                JOIN geo_brands br ON br.id = m.brand_id AND br.is_own = TRUE
                WHERE m.tenant_id = %s AND br.project_id = %s
                  AND m.created_at >= NOW() - (%s || ' days')::interval
                """,
                (tenant_id, pid, days)
            )
            responses_with_own_mention = cur.fetchone()['cnt'] or 0

            cur.execute(
                """
                SELECT b.id, b.name, b.is_own, COUNT(m.id) AS mentions,
                       AVG(m.sentiment_score)::float AS avg_sentiment
                FROM geo_brands b
                LEFT JOIN geo_mentions m
                  ON m.brand_id = b.id AND m.tenant_id = b.tenant_id
                  AND m.created_at >= NOW() - (%s || ' days')::interval
                WHERE b.tenant_id = %s AND b.project_id = %s
                GROUP BY b.id, b.name, b.is_own
                ORDER BY mentions DESC
                """,
                (days, tenant_id, pid)
            )
            brands_rows = cur.fetchall()

            total_mentions = sum(r['mentions'] for r in brands_rows) or 0
            sov = []
            own_sov = 0.0
            for r in brands_rows:
                share = (r['mentions'] / total_mentions * 100) if total_mentions else 0.0
                if r['is_own']:
                    own_sov = share
                sov.append({
                    'brand_id': str(r['id']),
                    'name': r['name'],
                    'is_own': r['is_own'],
                    'mentions': r['mentions'],
                    'sov': round(share, 1),
                    'avg_sentiment': round(r['avg_sentiment'] or 0.0, 2),
                })

            cur.execute(
                """
                SELECT COUNT(DISTINCT q.id) AS covered
                FROM geo_tracked_queries q
                JOIN geo_llm_responses r ON r.query_id = q.id AND r.tenant_id = q.tenant_id
                JOIN geo_mentions m ON m.response_id = r.id AND m.tenant_id = q.tenant_id
                JOIN geo_brands b ON b.id = m.brand_id AND b.tenant_id = q.tenant_id
                WHERE q.tenant_id = %s AND q.project_id = %s AND b.is_own = TRUE
                  AND r.polled_at >= NOW() - (%s || ' days')::interval
                """,
                (tenant_id, pid, days)
            )
            covered = cur.fetchone()['covered'] or 0

        mention_rate = round((responses_with_own_mention / responses_cnt) * 100, 1) if responses_cnt else 0.0
        competitors_count = (b['total'] or 0) - (b['own'] or 0)
        return resp(200, {
            'period_days': days,
            'queries': {'active': q['active'] or 0, 'total': q['total'] or 0},
            'brands': {'own': b['own'] or 0, 'total': b['total'] or 0},
            'responses': responses_cnt,
            'mentions': mentions_cnt,
            'mention_rate': mention_rate,
            'responses_with_mention': responses_with_own_mention,
            'competitors_count': competitors_count,
            'own_sov': round(own_sov, 1),
            'covered_queries': covered,
            'sov': sov,
        })
    finally:
        conn.close()


def sov_trend(tenant_id: str, days: int, project_id=None):
    conn = get_db()
    try:
        with conn:
          with conn.cursor(cursor_factory=RealDictCursor) as cur:
            pid = resolve_project(cur, tenant_id, project_id)
            cur.execute(
                """
                WITH days_series AS (
                  SELECT generate_series(
                    (CURRENT_DATE - (%s - 1) * INTERVAL '1 day')::date,
                    CURRENT_DATE,
                    INTERVAL '1 day'
                  )::date AS day
                ),
                daily AS (
                  SELECT date_trunc('day', m.created_at)::date AS day,
                         b.id AS brand_id, b.name, b.is_own,
                         COUNT(*) AS cnt
                  FROM geo_mentions m
                  JOIN geo_brands b ON b.id = m.brand_id AND b.tenant_id = m.tenant_id
                  WHERE m.tenant_id = %s AND b.project_id = %s
                    AND m.created_at >= CURRENT_DATE - (%s - 1) * INTERVAL '1 day'
                  GROUP BY 1, 2, 3, 4
                )
                SELECT ds.day, d.brand_id, d.name, d.is_own, COALESCE(d.cnt, 0) AS cnt
                FROM days_series ds
                LEFT JOIN daily d ON d.day = ds.day
                ORDER BY ds.day, d.brand_id NULLS LAST
                """,
                (days, tenant_id, pid, days)
            )
            rows = cur.fetchall()

        days_map = {}
        brands_set = {}
        for r in rows:
            day = r['day'].isoformat()
            if day not in days_map:
                days_map[day] = {}
            if r['brand_id']:
                bid = str(r['brand_id'])
                days_map[day][bid] = r['cnt']
                brands_set[bid] = {'id': bid, 'name': r['name'], 'is_own': r['is_own']}

        brands_list = list(brands_set.values())
        trend = []
        for day in sorted(days_map.keys()):
            total = sum(days_map[day].values()) or 0
            point = {'day': day, 'total': total}
            for b in brands_list:
                cnt = days_map[day].get(b['id'], 0)
                point[b['name']] = round((cnt / total * 100) if total else 0, 1)
            trend.append(point)

        return resp(200, {'trend': trend, 'brands': brands_list})
    finally:
        conn.close()


def mentions_feed(tenant_id: str, days: int, limit: int, project_id=None):
    conn = get_db()
    try:
        with conn:
          with conn.cursor(cursor_factory=RealDictCursor) as cur:
            pid = resolve_project(cur, tenant_id, project_id)
            cur.execute(
                """
                SELECT m.id, m.sentiment, m.sentiment_score, m.snippet, m.position, m.created_at,
                       b.name AS brand_name, b.is_own,
                       r.provider, r.model, r.raw_text,
                       q.text AS query_text, q.id AS query_id
                FROM geo_mentions m
                JOIN geo_brands b ON b.id = m.brand_id AND b.tenant_id = m.tenant_id
                JOIN geo_llm_responses r ON r.id = m.response_id AND r.tenant_id = m.tenant_id
                JOIN geo_tracked_queries q ON q.id = r.query_id AND q.tenant_id = m.tenant_id
                WHERE m.tenant_id = %s AND b.project_id = %s
                  AND m.created_at >= NOW() - (%s || ' days')::interval
                ORDER BY m.created_at DESC
                LIMIT %s
                """,
                (tenant_id, pid, days, limit)
            )
            rows = cur.fetchall()
        return resp(200, {'mentions': [{
            'id': str(r['id']),
            'brand_name': r['brand_name'],
            'is_own': r['is_own'],
            'sentiment': r['sentiment'],
            'sentiment_score': r['sentiment_score'],
            'snippet': r['snippet'],
            'position': r['position'],
            'provider': r['provider'],
            'model': r['model'],
            'query_text': r['query_text'],
            'query_id': str(r['query_id']),
            'response_text': r['raw_text'],
            'created_at': r['created_at'].isoformat(),
        } for r in rows]})
    finally:
        conn.close()


def pub_check_stats(tenant_id: str, days: int, project_id=None):
    conn = get_db()
    try:
        with conn:
          with conn.cursor(cursor_factory=RealDictCursor) as cur:
            pid = resolve_project(cur, tenant_id, project_id)

            cur.execute(
                """
                WITH base AS (
                  SELECT id, title, published_at,
                    EXTRACT(EPOCH FROM NOW() - p.published_at) / 86400 AS age_days
                  FROM geo_publications_v2 p
                  WHERE p.tenant_id = %s AND p.project_id = %s AND p.status != 'archived'
                    AND p.published_at IS NOT NULL
                ),
                scored AS (
                  SELECT id, title, published_at, age_days,
                    CASE
                      WHEN age_days <= 21 THEN 5.0 - (age_days / 21.0) * 2.0
                      WHEN age_days <= 45 THEN 3.0 - ((age_days - 21) / 24.0) * 3.0
                      ELSE 0.0
                    END AS freshness_score
                  FROM base
                )
                SELECT
                  COUNT(*) AS total,
                  COALESCE(AVG(freshness_score), 0)::float AS avg_score,
                  COUNT(*) FILTER (WHERE freshness_score >= 3.0) AS good_count,
                  COUNT(*) FILTER (WHERE freshness_score < 3.0) AS stale_count
                FROM scored
                """,
                (tenant_id, pid)
            )
            f = cur.fetchone()
            freshness = {
                'total': f['total'],
                'avg_score': round(f['avg_score'], 2),
                'good_count': f['good_count'],
                'stale_count': f['stale_count'],
            }

            cur.execute(
                """
                WITH base AS (
                  SELECT EXTRACT(EPOCH FROM NOW() - p.published_at) / 86400 AS age_days
                  FROM geo_publications_v2 p
                  WHERE p.tenant_id = %s AND p.project_id = %s AND p.status != 'archived'
                    AND p.published_at IS NOT NULL
                ),
                scored AS (
                  SELECT age_days,
                    CASE
                      WHEN age_days <= 21 THEN 5.0 - (age_days / 21.0) * 2.0
                      WHEN age_days <= 45 THEN 3.0 - ((age_days - 21) / 24.0) * 3.0
                      ELSE 0.0
                    END AS freshness_score
                  FROM base
                )
                SELECT
                  COUNT(*) FILTER (WHERE age_days <= 7) AS w1,
                  COUNT(*) FILTER (WHERE age_days > 7 AND age_days <= 14) AS w2,
                  COUNT(*) FILTER (WHERE age_days > 14 AND age_days <= 21) AS w3,
                  COUNT(*) FILTER (WHERE age_days > 21 AND age_days <= 45) AS m2,
                  COUNT(*) FILTER (WHERE age_days > 45) AS old,
                  COUNT(*) AS total,
                  COUNT(*) FILTER (WHERE freshness_score >= 4.0) AS excellent,
                  COUNT(*) FILTER (WHERE freshness_score >= 3.0 AND freshness_score < 4.0) AS good,
                  COUNT(*) FILTER (WHERE freshness_score >= 1.0 AND freshness_score < 3.0) AS weak,
                  COUNT(*) FILTER (WHERE freshness_score < 1.0) AS critical
                FROM scored
                """,
                (tenant_id, pid)
            )
            dist = cur.fetchone()
            freshness['distribution'] = {
                'w1': dist['w1'], 'w2': dist['w2'], 'w3': dist['w3'],
                'm2': dist['m2'], 'old': dist['old'],
                'excellent': dist['excellent'], 'good': dist['good'],
                'weak': dist['weak'], 'critical': dist['critical'],
            }

            cur.execute(
                """
                WITH base AS (
                  SELECT id, title, published_at,
                    EXTRACT(EPOCH FROM NOW() - p.published_at) / 86400 AS age_days
                  FROM geo_publications_v2 p
                  WHERE p.tenant_id = %s AND p.project_id = %s AND p.status != 'archived'
                    AND p.published_at IS NOT NULL
                ),
                scored AS (
                  SELECT id, title, published_at, age_days,
                    CASE
                      WHEN age_days <= 21 THEN 5.0 - (age_days / 21.0) * 2.0
                      WHEN age_days <= 45 THEN 3.0 - ((age_days - 21) / 24.0) * 3.0
                      ELSE 0.0
                    END AS freshness_score
                  FROM base
                )
                SELECT id, title, published_at, age_days,
                       ROUND(freshness_score::numeric, 1)::float AS freshness_score
                FROM scored
                ORDER BY freshness_score ASC, age_days DESC
                LIMIT 20
                """,
                (tenant_id, pid)
            )
            weak_rows = cur.fetchall()

            cur.execute(
                """
                WITH latest AS (
                  SELECT DISTINCT ON (c.publication_id, c.provider)
                    c.provider, c.found
                  FROM geo_publication_checks_v2 c
                  JOIN geo_publications_v2 p ON p.id = c.publication_id
                  WHERE p.tenant_id = %s AND p.project_id = %s AND p.status != 'archived'
                  ORDER BY c.publication_id, c.provider, c.checked_at DESC
                )
                SELECT
                  provider,
                  COUNT(*) AS total_checks,
                  COUNT(*) FILTER (WHERE found) AS found_checks,
                  ROUND((COUNT(*) FILTER (WHERE found))::numeric / GREATEST(COUNT(*), 1) * 100, 1) AS found_rate
                FROM latest
                GROUP BY provider
                ORDER BY provider
                """,
                (tenant_id, pid)
            )
            check_stats: dict = {}
            for r in cur.fetchall():
                check_stats[r['provider']] = {
                    'total': r['total_checks'],
                    'found': r['found_checks'],
                    'found_rate': r['found_rate'],
                }

            cur.execute(
                """
                SELECT
                  m.sentiment,
                  COUNT(*) AS cnt
                FROM geo_mentions m
                JOIN geo_brands b ON b.id = m.brand_id AND b.tenant_id = m.tenant_id
                WHERE m.tenant_id = %s AND b.project_id = %s
                  AND m.created_at >= NOW() - (%s || ' days')::interval
                GROUP BY m.sentiment
                """,
                (tenant_id, pid, days)
            )
            sent_rows = cur.fetchall()
            total_mentions = sum(r['cnt'] for r in sent_rows)
            sentiment = {
                'total': total_mentions,
                'positive': 0,
                'negative': 0,
                'neutral': 0,
            }
            for r in sent_rows:
                sentiment[r['sentiment']] = r['cnt']

            cur.execute(
                """
                SELECT AVG(m.sentiment_score)::float AS avg_score
                FROM geo_mentions m
                JOIN geo_brands b ON b.id = m.brand_id AND b.tenant_id = m.tenant_id
                WHERE m.tenant_id = %s AND b.project_id = %s
                  AND m.created_at >= NOW() - (%s || ' days')::interval
                """,
                (tenant_id, pid, days)
            )
            avg_row = cur.fetchone()
            sentiment['avg_score'] = round(avg_row['avg_score'] or 0.0, 2)

        return resp(200, {
            'freshness': freshness,
            'check_stats': check_stats,
            'sentiment': sentiment,
            'stale_publications': [{
                'id': str(r['id']),
                'title': r['title'],
                'published_at': r['published_at'].isoformat() if r['published_at'] else None,
                'age_days': round(r['age_days'], 1),
                'freshness_score': r['freshness_score'],
            } for r in weak_rows],
        })
    finally:
        conn.close()


def coverage(tenant_id: str, days: int, project_id=None):
    conn = get_db()
    try:
        with conn:
          with conn.cursor(cursor_factory=RealDictCursor) as cur:
            pid = resolve_project(cur, tenant_id, project_id)
            cur.execute(
                """
                SELECT q.id, q.text, q.language,
                       COUNT(DISTINCT r.id) AS responses,
                       COUNT(DISTINCT m.id) FILTER (WHERE b.is_own) AS own_mentions,
                       COUNT(DISTINCT m.id) FILTER (WHERE NOT b.is_own) AS competitor_mentions,
                       MAX(r.polled_at) AS last_polled
                FROM geo_tracked_queries q
                LEFT JOIN geo_llm_responses r
                  ON r.query_id = q.id AND r.tenant_id = q.tenant_id
                  AND r.polled_at >= NOW() - (%s || ' days')::interval
                LEFT JOIN geo_mentions m
                  ON m.response_id = r.id AND m.tenant_id = q.tenant_id
                LEFT JOIN geo_brands b
                  ON b.id = m.brand_id AND b.tenant_id = q.tenant_id
                WHERE q.tenant_id = %s AND q.project_id = %s
                GROUP BY q.id, q.text, q.language
                ORDER BY own_mentions DESC, responses DESC
                """,
                (days, tenant_id, pid)
            )
            rows = cur.fetchall()
        return resp(200, {'coverage': [{
            'query_id': str(r['id']),
            'text': r['text'],
            'language': r['language'],
            'responses': r['responses'],
            'own_mentions': r['own_mentions'],
            'competitor_mentions': r['competitor_mentions'],
            'last_polled': r['last_polled'].isoformat() if r['last_polled'] else None,
        } for r in rows]})
    finally:
        conn.close()