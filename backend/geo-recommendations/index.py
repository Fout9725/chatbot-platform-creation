"""
Business: Комплексный анализ данных GEO после опроса + генерация рекомендаций.
Собирает данные с дашборда (SOV, сентимент), источников (цитирования, Reddit, YouTube)
и контента (публикации, свежесть), анализирует и формирует отчёт с рекомендациями.
Args: event с httpMethod=GET/POST, headers (X-Auth-Token), action=list|analyze|generate
Returns: {recommendations: [...], summary, report} — рекомендации + аналитический отчёт
"""
import json
import os
import re
import hmac
import hashlib
import base64
import time
import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime, timedelta


def _cors_origin():
    origins = os.environ.get('CORS_ORIGINS', '')
    if origins:
        return [o.strip() for o in origins.split(',') if o.strip()][0]
    return '*'


def cors_headers():
    return {
        'Access-Control-Allow-Origin': _cors_origin(),
        'Access-Control-Allow-Methods': 'GET, POST, PUT, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, X-Auth-Token',
        'Access-Control-Max-Age': '86400',
        'Content-Type': 'application/json',
    }


def resp(status, body):
    return {'statusCode': status, 'headers': cors_headers(), 'isBase64Encoded': False,
            'body': json.dumps(body, ensure_ascii=False, default=str)}


def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])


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


def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': cors_headers(), 'isBase64Encoded': False, 'body': ''}

    headers = event.get('headers') or {}
    tenant_id = get_tenant(headers)

    # Поддержка внутреннего вызова через X-Internal-Key (из geo-poll)
    if not tenant_id:
        internal_key = headers.get('X-Internal-Key') or headers.get('x-internal-key')
        expected = os.environ.get('GEO_INTERNAL_KEY', '')
        if internal_key and expected and hmac.compare_digest(internal_key, expected):
            body_raw = event.get('body') or '{}'
            try:
                body = json.loads(body_raw) if isinstance(body_raw, str) else (body_raw or {})
            except json.JSONDecodeError:
                body = {}
            tenant_id = body.get('tenant_id')

    if not tenant_id:
        return resp(401, {'error': 'unauthorized'})

    qs = event.get('queryStringParameters') or {}
    action = qs.get('action') or ''

    body_raw = event.get('body') or '{}'
    try:
        body = json.loads(body_raw) if isinstance(body_raw, str) else (body_raw or {})
    except json.JSONDecodeError:
        body = {}

    if not action:
        action = body.get('action', 'list')

    project_id = qs.get('project_id') or body.get('project_id') or ''

    if method == 'GET' and action == 'list':
        return list_recommendations(tenant_id, qs, project_id)
    if method == 'GET' and action == 'analyze':
        return full_analysis(tenant_id, project_id)
    if method == 'PUT':
        return update_recommendation(tenant_id, qs.get('id'), body)
    if method == 'POST' and action == 'generate':
        return generate_recommendations(tenant_id, project_id)
    return resp(405, {'error': 'method_not_allowed'})


def resolve_project(cur, tenant_id, project_id):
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
    return str(row['id']) if row else None


def list_recommendations(tenant_id, qs, project_id):
    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            project_id = resolve_project(cur, tenant_id, project_id)
            if not project_id:
                return resp(200, {'recommendations': [], 'summary': {}, 'by_category': {}})
            cur.execute(
                'SELECT id, category, severity, title, description, impact, effort, '
                'metric_name, metric_current, metric_target, status, action_url, '
                'created_at, updated_at '
                'FROM geo_recommendations '
                'WHERE tenant_id = %s AND project_id = %s '
                'ORDER BY CASE severity '
                "  WHEN 'high' THEN 1 WHEN 'medium' THEN 2 WHEN 'low' THEN 3 "
                'END, created_at DESC',
                (tenant_id, project_id)
            )
            rows = cur.fetchall()

            if not rows:
                rows = _seed_static(conn, cur, tenant_id, project_id)

            recs = [{
                'id': str(r['id']),
                'category': r['category'],
                'severity': r['severity'],
                'title': r['title'],
                'description': r['description'],
                'impact': r['impact'],
                'effort': r['effort'],
                'metric_name': r['metric_name'],
                'metric_current': float(r['metric_current']) if r['metric_current'] is not None else 0,
                'metric_target': float(r['metric_target']) if r['metric_target'] is not None else 0,
                'status': r['status'],
                'action_url': r['action_url'],
                'created_at': r['created_at'].isoformat() if r['created_at'] else None,
                'updated_at': r['updated_at'].isoformat() if r['updated_at'] else None,
            } for r in rows]

    finally:
        conn.close()

    summary = {'open': sum(1 for r in recs if r['status'] == 'open'),
               'done': sum(1 for r in recs if r['status'] == 'done'),
               'dismissed': sum(1 for r in recs if r['status'] == 'dismissed')}
    by_category = {}
    for r in recs:
        cat = r['category']
        if cat not in by_category:
            by_category[cat] = {'open': 0, 'done': 0, 'total': 0}
        by_category[cat]['total'] += 1
        if r['status'] == 'open':
            by_category[cat]['open'] += 1
        elif r['status'] == 'done':
            by_category[cat]['done'] += 1

    return resp(200, {'recommendations': recs, 'summary': summary, 'by_category': by_category})


def _seed_static(conn, cur, tenant_id, project_id):
    # Собираем актуальные метрики
    cur.execute("SELECT COUNT(*)::int AS c FROM geo_publications_v2 WHERE tenant_id = %s AND project_id = %s", (tenant_id, project_id))
    total_pubs = cur.fetchone()['c'] or 0
    cur.execute("SELECT COALESCE(AVG(freshness_score), 0)::float AS f FROM geo_publications_v2 WHERE tenant_id = %s AND project_id = %s", (tenant_id, project_id))
    avg_fresh = cur.fetchone()['f']
    cur.execute("SELECT COUNT(*)::int AS c FROM geo_response_sources WHERE tenant_id = %s", (tenant_id,))
    total_src = cur.fetchone()['c'] or 0
    cur.execute("SELECT COUNT(*)::int AS total, COUNT(*) FILTER (WHERE category = 'informational')::int AS info FROM geo_tracked_queries WHERE tenant_id = %s AND is_active = TRUE AND project_id = %s", (tenant_id, project_id))
    qr = cur.fetchone()
    total_q = qr['total'] or 0
    info_q = qr['info'] or 0
    info_pct = round(info_q / max(total_q, 1) * 100, 1)
    cur.execute("SELECT COUNT(*)::int AS total, COUNT(*) FILTER (WHERE is_own = TRUE)::int AS own FROM geo_brands WHERE tenant_id = %s AND project_id = %s", (tenant_id, project_id))
    br = cur.fetchone()
    total_b = br['total'] or 0
    own_b = br['own'] or 0
    sov_ok = own_b == total_b and total_b > 0

    STATIC = [
        {'category': 'content', 'severity': 'high', 'title': 'Добавьте FAQ-блоки в статьи',
         'description': 'Страницы с FAQ цитируются AI на 40% чаще. Добавьте блок "Вопрос-ответ" с 5-10 парами.',
         'impact': 'Повышение шанса цитирования в ответах LLM', 'effort': 'low',
         'metric_name': 'coverage', 'metric_current': total_pubs, 'metric_target': 5},
        {'category': 'content', 'severity': 'high', 'title': 'Используйте заголовки-вопросы в H1',
         'description': 'Заголовки-вопросы увеличивают вероятность попадания в ответы AI.',
         'impact': 'Рост цитируемости AI', 'effort': 'low',
         'metric_name': 'h1_questions', 'metric_current': 0 if total_pubs < 5 else 1, 'metric_target': 1},
        {'category': 'content', 'severity': 'high', 'title': 'Укажите автора и дату публикации',
         'description': 'E-E-A-T сигналы — критический фактор ранжирования в AI-ответах.',
         'impact': 'Улучшение E-E-A-T сигналов', 'effort': 'low',
         'metric_name': 'eeat_score', 'metric_current': 0, 'metric_target': 1},
        {'category': 'content', 'severity': 'medium', 'title': 'Добавьте конкретные цифры и статистику',
         'description': 'Контент с цифрами цитируется AI на 3x чаще.',
         'impact': 'Повышение качества контента', 'effort': 'medium',
         'metric_name': 'numbers_density', 'metric_current': 0, 'metric_target': 5},
        {'category': 'brand', 'severity': 'high', 'title': 'Увеличьте SOV (долю голоса)',
         'description': 'SOV ниже 50% — конкуренты упоминаются чаще. Требуется больше контента.',
         'impact': 'Рост узнаваемости бренда в AI', 'effort': 'high',
         'metric_name': 'sov', 'metric_current': 100 if sov_ok else 0, 'metric_target': 50},
        {'category': 'brand', 'severity': 'medium', 'title': 'Добавьте алиасы бренда',
         'description': 'Синонимы и сокращения бренда помогают AI точнее определять упоминания.',
         'impact': 'Точность мониторинга', 'effort': 'low',
         'metric_name': 'aliases_count', 'metric_current': 0, 'metric_target': 3},
        {'category': 'queries', 'severity': 'medium', 'title': 'Добавьте больше информационных запросов',
         'description': 'Доля коммерческих запросов > 70%. Информационные запросы лучше для AEO.',
         'impact': 'Баланс контент-стратегии', 'effort': 'medium',
         'metric_name': 'info_queries_pct', 'metric_current': info_pct, 'metric_target': 40},
        {'category': 'publications', 'severity': 'high', 'title': 'Добавьте ссылки на первоисточники',
         'description': 'AI ссылается на авторитетные источники. Добавьте 3-5 ссылок на исследования/статьи.',
         'impact': 'Рост авторитетности', 'effort': 'low',
         'metric_name': 'sources_count', 'metric_current': total_src, 'metric_target': 3},
        {'category': 'publications', 'severity': 'medium', 'title': 'Проверьте публикации на актуальность',
         'description': 'AI предпочитает свежий контент (< 6 мес). Обновите старые статьи.',
         'impact': 'Freshness сигнал', 'effort': 'medium',
         'metric_name': 'freshness_score', 'metric_current': round(avg_fresh, 1), 'metric_target': 3},
        {'category': 'monitoring', 'severity': 'high', 'title': 'Настройте API-ключи для Reddit и YouTube',
         'description': 'Для мониторинга внешних платформ требуются API-ключи. Введите их в настройках.',
         'impact': 'Расширение источников данных', 'effort': 'low',
         'metric_name': 'api_keys_configured', 'metric_current': 0, 'metric_target': 1},
    ]
    for rec in STATIC:
        cur.execute(
            'INSERT INTO geo_recommendations '
            '(tenant_id, project_id, category, severity, title, description, impact, effort, '
            'metric_name, metric_current, metric_target, status) '
            'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)',
            (tenant_id, project_id, rec['category'], rec['severity'], rec['title'],
             rec['description'], rec['impact'], rec['effort'],
             rec['metric_name'], rec['metric_current'], rec['metric_target'], 'open')
        )
    conn.commit()
    cur.execute(
        'SELECT id, category, severity, title, description, impact, effort, '
        'metric_name, metric_current, metric_target, status, action_url, '
        'created_at, updated_at '
        'FROM geo_recommendations WHERE tenant_id = %s AND project_id = %s ORDER BY created_at',
        (tenant_id, project_id)
    )
    return cur.fetchall()


def update_recommendation(tenant_id, rec_id, body):
    status = body.get('status', '').strip()
    if status not in ('open', 'done', 'dismissed'):
        return resp(400, {'error': 'invalid_status'})
    conn = get_db()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    'UPDATE geo_recommendations SET status = %s, updated_at = NOW() '
                    'WHERE tenant_id = %s AND id = %s',
                    (status, tenant_id, rec_id)
                )
    finally:
        conn.close()
    return resp(200, {'ok': True})


# ─── Комплексный анализ после опроса ─────────────────────────────────────────


def full_analysis(tenant_id, project_id):
    """Возвращает полный аналитический отчёт по данным tenant (или проекта)."""
    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            project_id = resolve_project(cur, tenant_id, project_id)
            report = _build_report(cur, tenant_id, project_id) if project_id else _build_report(cur, tenant_id)
    finally:
        conn.close()
    return resp(200, {'report': report})


def _build_report(cur, tenant_id, project_id=None):
    """Собирает все метрики и формирует отчёт."""
    now = datetime.utcnow()
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    project_filter = " AND project_id = %s" if project_id else ""
    project_param = (project_id,) if project_id else ()

    # ── 1. Основные метрики ──────────────────────────────────────────────
    cur.execute(f"SELECT COUNT(*)::int AS c FROM geo_brands WHERE tenant_id = %s{project_filter}", (tenant_id,) + project_param)
    total_brands = cur.fetchone()['c'] or 0

    cur.execute(f"SELECT COUNT(*)::int AS c FROM geo_brands WHERE tenant_id = %s AND is_own = TRUE{project_filter}", (tenant_id,) + project_param)
    own_brands = cur.fetchone()['c'] or 0

    cur.execute(f"SELECT COUNT(*)::int AS c FROM geo_tracked_queries WHERE tenant_id = %s AND is_active = TRUE{project_filter}", (tenant_id,) + project_param)
    total_queries = cur.fetchone()['c'] or 0

    cur.execute(f"SELECT COUNT(*)::int AS c FROM geo_tracked_queries WHERE tenant_id = %s AND is_active = TRUE AND category = 'informational'{project_filter}", (tenant_id,) + project_param)
    info_queries = cur.fetchone()['c'] or 0

    # ── 2. SOV — доля голоса ─────────────────────────────────────────────
    if project_id:
        cur.execute("""
            SELECT b.id, b.name, b.is_own,
                   COUNT(m.id)::int AS mention_count
            FROM geo_brands b
            LEFT JOIN geo_mentions m ON m.brand_id = b.id AND m.tenant_id = %s
            WHERE b.tenant_id = %s AND b.project_id = %s
            GROUP BY b.id, b.name, b.is_own
            ORDER BY mention_count DESC
        """, (tenant_id, tenant_id, project_id))
    else:
        cur.execute("""
            SELECT b.id, b.name, b.is_own,
                   COUNT(m.id)::int AS mention_count
            FROM geo_brands b
            LEFT JOIN geo_mentions m ON m.brand_id = b.id AND m.tenant_id = %s
            WHERE b.tenant_id = %s
            GROUP BY b.id, b.name, b.is_own
            ORDER BY mention_count DESC
        """, (tenant_id, tenant_id))
    brand_stats = cur.fetchall()

    total_mentions = sum(r['mention_count'] for r in brand_stats)
    sov_data = {}
    for r in brand_stats:
        sov = round(r['mention_count'] / max(total_mentions, 1) * 100, 1)
        sov_data[str(r['id'])] = {
            'name': r['name'],
            'is_own': r['is_own'],
            'mentions': r['mention_count'],
            'sov_pct': sov,
        }

    own_mention_count = sum(r['mention_count'] for r in brand_stats if r['is_own'])
    own_sov = round(own_mention_count / max(total_mentions, 1) * 100, 1)

    # ── 3. Сентимент ─────────────────────────────────────────────────────
    if project_id:
        cur.execute("""
            SELECT COALESCE(AVG(m.sentiment_score), 0)::float AS avg_sent
            FROM geo_mentions m
            JOIN geo_brands b ON b.id = m.brand_id
            WHERE m.tenant_id = %s AND b.project_id = %s
        """, (tenant_id, project_id))
        avg_sentiment = round(cur.fetchone()['avg_sent'], 3)

        cur.execute("""
            SELECT m.sentiment, COUNT(*)::int AS c
            FROM geo_mentions m
            JOIN geo_brands b ON b.id = m.brand_id
            WHERE m.tenant_id = %s AND b.project_id = %s
            GROUP BY m.sentiment
        """, (tenant_id, project_id))
        sent_dist = {r['sentiment']: r['c'] for r in cur.fetchall()}
    else:
        cur.execute("""
            SELECT COALESCE(AVG(sentiment_score), 0)::float AS avg_sent
            FROM geo_mentions WHERE tenant_id = %s
        """, (tenant_id,))
        avg_sentiment = round(cur.fetchone()['avg_sent'], 3)

        cur.execute("""
            SELECT sentiment, COUNT(*)::int AS c
            FROM geo_mentions WHERE tenant_id = %s
            GROUP BY sentiment
        """, (tenant_id,))
        sent_dist = {r['sentiment']: r['c'] for r in cur.fetchall()}

    # ── 4. Покрытие запросов ─────────────────────────────────────────────
    if project_id:
        cur.execute("""
            SELECT COUNT(DISTINCT q.id)::int AS covered
            FROM geo_tracked_queries q
            WHERE q.tenant_id = %s AND q.is_active = TRUE AND q.project_id = %s
              AND EXISTS (
                  SELECT 1 FROM geo_llm_responses r
                  JOIN geo_mentions m ON m.response_id = r.id
                  JOIN geo_brands b ON b.id = m.brand_id
                  WHERE r.query_id = q.id AND b.tenant_id = %s AND b.is_own = TRUE AND b.project_id = %s
              )
        """, (tenant_id, project_id, tenant_id, project_id))
    else:
        cur.execute("""
            SELECT COUNT(DISTINCT q.id)::int AS covered
            FROM geo_tracked_queries q
            WHERE q.tenant_id = %s AND q.is_active = TRUE
              AND EXISTS (
                  SELECT 1 FROM geo_llm_responses r
                  JOIN geo_mentions m ON m.response_id = r.id
                  JOIN geo_brands b ON b.id = m.brand_id
                  WHERE r.query_id = q.id AND b.tenant_id = %s AND b.is_own = TRUE
              )
        """, (tenant_id, tenant_id))
    covered_queries = cur.fetchone()['covered'] or 0
    coverage_pct = round(covered_queries / max(total_queries, 1) * 100, 1)

    # ── 5. Источники цитирования ─────────────────────────────────────────
    if project_id:
        cur.execute("""
            SELECT rs.domain, COUNT(*)::int AS c
            FROM geo_response_sources rs
            JOIN geo_llm_responses r ON r.id = rs.response_id
            JOIN geo_tracked_queries q ON q.id = r.query_id
            WHERE rs.tenant_id = %s AND q.project_id = %s
              AND rs.created_at >= %s
            GROUP BY rs.domain
            ORDER BY c DESC
            LIMIT 20
        """, (tenant_id, project_id, week_ago))
        top_sources = [{'domain': r['domain'], 'count': r['c']} for r in cur.fetchall()]

        cur.execute("""
            SELECT COUNT(*)::int AS total_sources
            FROM geo_response_sources rs
            JOIN geo_llm_responses r ON r.id = rs.response_id
            JOIN geo_tracked_queries q ON q.id = r.query_id
            WHERE rs.tenant_id = %s AND q.project_id = %s
        """, (tenant_id, project_id))
        total_sources = cur.fetchone()['total_sources'] or 0
    else:
        cur.execute("""
            SELECT domain, COUNT(*)::int AS c
            FROM geo_response_sources
            WHERE tenant_id = %s
              AND created_at >= %s
            GROUP BY domain
            ORDER BY c DESC
            LIMIT 20
        """, (tenant_id, week_ago))
        top_sources = [{'domain': r['domain'], 'count': r['c']} for r in cur.fetchall()]

        cur.execute("""
            SELECT COUNT(*)::int AS total_sources
            FROM geo_response_sources WHERE tenant_id = %s
        """, (tenant_id,))
        total_sources = cur.fetchone()['total_sources'] or 0

    # ── 6. Публикации и свежесть ─────────────────────────────────────────
    cur.execute(f"""
        SELECT COUNT(*)::int AS c,
               COALESCE(AVG(freshness_score), 0)::float AS avg_freshness
        FROM geo_publications_v2 WHERE tenant_id = %s{project_filter}
    """, (tenant_id,) + project_param)
    pub_stats = cur.fetchone()
    total_pubs = pub_stats['c'] or 0
    avg_freshness = round(pub_stats['avg_freshness'], 2)

    cur.execute(f"""
        SELECT COUNT(*)::int AS c
        FROM geo_publications_v2
        WHERE tenant_id = %s{project_filter}
          AND published_at IS NOT NULL
          AND published_at >= %s
    """, (tenant_id,) + project_param + (month_ago,))
    fresh_pubs = cur.fetchone()['c'] or 0

    cur.execute(f"""
        SELECT COUNT(*)::int AS c
        FROM geo_publications_v2
        WHERE tenant_id = %s{project_filter}
          AND freshness_score IS NOT NULL
          AND freshness_score >= 3
    """, (tenant_id,) + project_param)
    pub_fresh_ok = cur.fetchone()['c'] or 0

    # ── 7. Reddit упоминания ─────────────────────────────────────────────
    if project_id:
        cur.execute("""
            SELECT COUNT(*)::int AS c FROM geo_reddit_mentions rm
            JOIN geo_brands b ON b.id = rm.brand_id
            WHERE rm.tenant_id = %s AND b.project_id = %s
        """, (tenant_id, project_id))
        reddit_total = cur.fetchone()['c'] or 0

        cur.execute("""
            SELECT COUNT(*)::int AS c FROM geo_reddit_mentions rm
            JOIN geo_brands b ON b.id = rm.brand_id
            WHERE rm.tenant_id = %s AND b.project_id = %s AND rm.created_at >= %s
        """, (tenant_id, project_id, week_ago))
        reddit_recent = cur.fetchone()['c'] or 0
    else:
        cur.execute("""
            SELECT COUNT(*)::int AS c FROM geo_reddit_mentions WHERE tenant_id = %s
        """, (tenant_id,))
        reddit_total = cur.fetchone()['c'] or 0

        cur.execute("""
            SELECT COUNT(*)::int AS c FROM geo_reddit_mentions
            WHERE tenant_id = %s AND created_at >= %s
        """, (tenant_id, week_ago))
        reddit_recent = cur.fetchone()['c'] or 0

    # ── 8. YouTube/G2 упоминания ─────────────────────────────────────────
    if project_id:
        cur.execute("""
            SELECT pm.platform, COUNT(*)::int AS c
            FROM geo_platform_mentions pm
            JOIN geo_brands b ON b.id = pm.brand_id
            WHERE pm.tenant_id = %s AND b.project_id = %s
            GROUP BY pm.platform
        """, (tenant_id, project_id))
        platform_stats = {r['platform']: r['c'] for r in cur.fetchall()}
    else:
        cur.execute("""
            SELECT platform, COUNT(*)::int AS c
            FROM geo_platform_mentions
            WHERE tenant_id = %s
            GROUP BY platform
        """, (tenant_id,))
        platform_stats = {r['platform']: r['c'] for r in cur.fetchall()}

    # ── 9. API-ключи ─────────────────────────────────────────────────────
    cur.execute("""
        SELECT reddit_client_id, reddit_client_secret, youtube_api_key
        FROM geo_tenants WHERE id = %s
    """, (tenant_id,))
    creds = cur.fetchone()
    has_reddit = bool((creds['reddit_client_id'] or '').strip() and (creds['reddit_client_secret'] or '').strip())
    has_youtube = bool((creds['youtube_api_key'] or '').strip())

    # ── 10. Контент (статьи) ─────────────────────────────────────────────
    cur.execute(f"SELECT COUNT(*)::int AS c FROM geo_drafts WHERE tenant_id = %s{project_filter}", (tenant_id,) + project_param)
    total_drafts = cur.fetchone()['c'] or 0

    cur.execute(f"SELECT COUNT(*)::int AS c FROM geo_drafts WHERE tenant_id = %s AND status = 'published'{project_filter}", (tenant_id,) + project_param)
    published_drafts = cur.fetchone()['c'] or 0

    return {
        'generated_at': now.isoformat(),
        'brands': {
            'total': total_brands,
            'own': own_brands,
            'competitors': total_brands - own_brands,
        },
        'queries': {
            'total': total_queries,
            'informational': info_queries,
            'commercial': total_queries - info_queries,
            'info_pct': round(info_queries / max(total_queries, 1) * 100, 1),
        },
        'sov': {
            'own_sov_pct': own_sov,
            'total_mentions': total_mentions,
            'own_mentions': own_mention_count,
            'brands': sov_data,
        },
        'sentiment': {
            'avg_score': avg_sentiment,
            'distribution': sent_dist,
            'positive_pct': round(sent_dist.get('positive', 0) / max(total_mentions, 1) * 100, 1),
            'negative_pct': round(sent_dist.get('negative', 0) / max(total_mentions, 1) * 100, 1),
            'neutral_pct': round(sent_dist.get('neutral', 0) / max(total_mentions, 1) * 100, 1),
        },
        'coverage': {
            'covered_queries': covered_queries,
            'total_queries': total_queries,
            'coverage_pct': coverage_pct,
        },
        'sources': {
            'total': total_sources,
            'recent_week': sum(s['count'] for s in top_sources),
            'top_domains': top_sources[:10],
        },
        'publications': {
            'total': total_pubs,
            'published_last_month': fresh_pubs,
            'avg_freshness': avg_freshness,
            'fresh_ok_count': pub_fresh_ok,
        },
        'content': {
            'total_drafts': total_drafts,
            'published': published_drafts,
        },
        'reddit': {
            'total': reddit_total,
            'recent_week': reddit_recent,
        },
        'platforms': {
            'youtube': platform_stats.get('youtube', 0),
            'g2': platform_stats.get('g2', 0),
        },
        'api_keys': {
            'reddit_configured': has_reddit,
            'youtube_configured': has_youtube,
        },
    }


def generate_recommendations(tenant_id, project_id):
    """
    Динамическая генерация рекомендаций на основе глубокого анализа данных БД.
    Вызывается автоматически после завершения опроса.
    Возвращает { generated: N, report: {...} }
    """
    conn = get_db()
    generated = 0
    report = {}
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            project_id = resolve_project(cur, tenant_id, project_id)
            if not project_id:
                return resp(200, {'generated': 0, 'report': {}})
            report = _build_report(cur, tenant_id, project_id)
            cur2 = conn.cursor()

            def _rec_exists(metric_name):
                cur2.execute(
                    "SELECT COUNT(*) FROM geo_recommendations "
                    "WHERE tenant_id = %s AND project_id = %s AND metric_name = %s",
                    (tenant_id, project_id, metric_name)
                )
                return cur2.fetchone()[0] > 0

            # ── SOV ──────────────────────────────────────────────────────
            sov = report['sov']['own_sov_pct']
            competitors = report['brands']['competitors']
            if competitors > 0 and sov < 30 and not _rec_exists('sov'):
                _insert(cur2, tenant_id, project_id, 'brand', 'high',
                        f'Критически низкая доля голоса (SOV): {sov}%',
                        f'Ваш бренд упоминается только в {sov}% случаев. '
                        f'Конкуренты доминируют. Требуется активная контент-стратегия: '
                        f'публикуйте статьи на vc.ru, Habr, Дзен.',
                        'Рост узнаваемости', 'high',
                        'sov', float(sov), 50.0)
                generated += 1
            elif competitors > 0 and sov < 50 and not _rec_exists('sov'):
                _insert(cur2, tenant_id, project_id, 'brand', 'medium',
                        f'Доля голоса {sov}% — можно улучшить',
                        f'Ваш SOV {sov}%. Для доминирования нужно 50%+. '
                        f'Создайте 2-3 сравнительные статьи.',
                        'Рост SOV', 'medium',
                        'sov', float(sov), 50.0)
                generated += 1

            # ── Сентимент ────────────────────────────────────────────────
            avg_sent = report['sentiment']['avg_score']
            if avg_sent < -0.1 and not _rec_exists('avg_sentiment'):
                _insert(cur2, tenant_id, project_id, 'brand', 'high',
                        f'Негативный сентимент ({avg_sent:.2f}) требует реакции',
                        f'Средний сентимент {avg_sent:.2f} — преобладает негатив. '
                        f'Проверьте контент и отзывы, усильте позитивные сигналы.',
                        'Улучшение репутации', 'high',
                        'avg_sentiment', avg_sent, 0.2)
                generated += 1

            # ── Покрытие запросов ────────────────────────────────────────
            cov = report['coverage']['coverage_pct']
            if cov < 30 and not _rec_exists('query_coverage'):
                _insert(cur2, tenant_id, project_id, 'queries', 'high',
                        f'Слабое покрытие запросов: {cov}%',
                        f'Ваш бренд найден только в {cov}% запросов. '
                        f'Создайте контент под каждый непокрытый запрос.',
                        'Рост цитируемости', 'high',
                        'query_coverage', float(cov), 70.0)
                generated += 1
            elif cov < 60 and not _rec_exists('query_coverage'):
                _insert(cur2, tenant_id, project_id, 'queries', 'medium',
                        f'Покрытие запросов {cov}% — есть потенциал',
                        f'Ваш бренд не найден в {round(100 - cov)}% запросов. '
                        f'Проанализируйте непокрытые запросы и создайте под них контент.',
                        'Рост покрытия', 'medium',
                        'query_coverage', float(cov), 70.0)
                generated += 1

            # ── Информационные запросы ───────────────────────────────────
            info_pct = report['queries']['info_pct']
            total_queries = report['queries']['total']
            if total_queries > 0:
                if info_pct < 30 and not _rec_exists('info_queries_pct'):
                    _insert(cur2, tenant_id, project_id, 'queries', 'medium',
                            f'Доля информационных запросов {info_pct}% — ниже нормы',
                            f'Только {info_pct}% запросов информационные. '
                            f'Добавьте вопросы "как", "что такое", "почему" — они лучше работают для AEO.',
                            'Баланс контент-стратегии', 'medium',
                            'info_queries_pct', float(info_pct), 40.0)
                    generated += 1

            # ── Алиасы ───────────────────────────────────────────────────
            cur.execute(
                "SELECT COALESCE(AVG(array_length(COALESCE(aliases, ARRAY[]::text[]), 1)), 0)::float AS avg_aliases "
                "FROM geo_brands WHERE tenant_id = %s AND project_id = %s", (tenant_id, project_id)
            )
            avg_aliases = float(cur.fetchone()['avg_aliases'] or 0)
            if avg_aliases < 1 and not _rec_exists('aliases_count'):
                _insert(cur2, tenant_id, project_id, 'brand', 'medium',
                        'Добавьте алиасы для брендов',
                        'У брендов нет алиасов — AI может не распознать '
                        'упоминания в сокращённой форме.',
                        'Точность мониторинга', 'low',
                        'aliases_count', float(avg_aliases), 3.0)
                generated += 1

            # ── API-ключи ────────────────────────────────────────────────
            if not report['api_keys']['reddit_configured'] and not _rec_exists('api_keys_configured'):
                _insert(cur2, tenant_id, project_id, 'monitoring', 'high',
                        'Настройте Reddit API для мониторинга упоминаний',
                        'Reddit — источник реальных отзывов. Без API-ключей '
                        'мониторинг Reddit недоступен. Перейдите в Настройки → API-ключи.',
                        'Мониторинг Reddit', 'low',
                        'api_keys_configured', 0.0, 1.0)
                generated += 1

            if not report['api_keys']['youtube_configured'] and not _rec_exists('youtube_key_configured'):
                _insert(cur2, tenant_id, project_id, 'monitoring', 'high',
                        'Настройте YouTube API для мониторинга видео',
                        'YouTube — вторая по величине поисковая система. '
                        'Без API-ключа мониторинг YouTube недоступен.',
                        'Мониторинг YouTube', 'low',
                        'youtube_key_configured', 0.0, 1.0)
                generated += 1

            # ── Публикации — свежесть ────────────────────────────────────
            avg_fresh = report['publications']['avg_freshness']
            total_pubs = report['publications']['total']
            if total_pubs > 0:
                if avg_fresh < 2 and not _rec_exists('freshness_score'):
                    _insert(cur2, tenant_id, project_id, 'publications', 'medium',
                            f'Средняя свежесть публикаций {avg_fresh}/5 — обновите контент',
                            f'AI предпочитает свежий контент (< 6 мес). Обновите старые '
                            f'публикации, добавьте актуальные данные.',
                            'Freshness сигнал', 'medium',
                            'freshness_score', float(avg_fresh), 3.0)
                    generated += 1

            # ── Публикаций слишком мало ──────────────────────────────────
            if total_pubs < 3 and not _rec_exists('publications_count'):
                _insert(cur2, tenant_id, project_id, 'publications', 'high',
                        f'Всего {total_pubs} публикаций — крайне мало',
                        'Для попадания в AI-ответы нужно минимум 5-10 публикаций. '
                        'Опубликуйте статьи на vc.ru, Habr, Дзен.',
                        'База для цитирования', 'high',
                        'publications_count', float(total_pubs), 5.0)
                generated += 1

            # ── Контента (драфтов) слишком мало ──────────────────────────
            total_drafts = report['content']['total_drafts']
            if total_drafts < 3 and not _rec_exists('content_count'):
                _insert(cur2, tenant_id, project_id, 'content', 'high',
                        f'Создано всего {total_drafts} статей',
                        'Используйте генератор контента или импортируйте свои статьи. '
                        'Качественные статьи — основа GEO-продвижения.',
                        'База контента', 'medium',
                        'content_count', float(total_drafts), 5.0)
                generated += 1

            # ── Reddit мониторинг ────────────────────────────────────────
            if report['reddit']['total'] == 0 and report['api_keys']['reddit_configured']:
                if not _rec_exists('reddit_mentions'):
                    _insert(cur2, tenant_id, project_id, 'monitoring', 'low',
                            'Reddit API настроен, но упоминаний пока нет',
                            'Запустите мониторинг Reddit в разделе "Платформы". '
                            'Если упоминаний нет, проверьте алиасы брендов.',
                            'Активация мониторинга', 'low',
                            'reddit_mentions', 0.0, 1.0)
                    generated += 1

            # ── YouTube мониторинг ───────────────────────────────────────
            if report['platforms']['youtube'] == 0 and report['api_keys']['youtube_configured']:
                if not _rec_exists('youtube_mentions'):
                    _insert(cur2, tenant_id, project_id, 'monitoring', 'low',
                            'YouTube API настроен, но видео не найдены',
                            'Запустите мониторинг YouTube. Убедитесь, что бренд '
                            'упоминается в видео.',
                            'Активация мониторинга', 'low',
                            'youtube_mentions', 0.0, 1.0)
                    generated += 1

            # ── Непокрытые запросы — топ ─────────────────────────────────
            cur.execute("""
                SELECT q.id, q.text, q.category
                FROM geo_tracked_queries q
                WHERE q.tenant_id = %s
                  AND q.project_id = %s
                  AND q.is_active = TRUE
                  AND EXISTS (
                      SELECT 1 FROM geo_llm_responses r
                      WHERE r.query_id = q.id
                  )
                  AND NOT EXISTS (
                      SELECT 1 FROM geo_llm_responses r2
                      JOIN geo_mentions m ON m.response_id = r2.id
                      JOIN geo_brands b ON b.id = m.brand_id
                      WHERE r2.query_id = q.id
                        AND b.tenant_id = %s
                        AND b.project_id = %s
                        AND b.is_own = TRUE
                  )
                ORDER BY q.created_at DESC
                LIMIT 5
            """, (tenant_id, project_id, tenant_id, project_id))
            uncovered = cur.fetchall()
            if uncovered and not _rec_exists('uncovered_queries'):
                names = ', '.join(r['text'][:60] for r in uncovered[:3])
                _insert(cur2, tenant_id, project_id, 'queries', 'high',
                        f'{len(uncovered)} запросов без упоминания вашего бренда',
                        f'В этих запросах вас не цитируют: {names}. '
                        f'Создайте контент под каждый запрос.',
                        'Рост цитируемости', 'medium',
                        'uncovered_queries', float(len(uncovered)), 0.0)
                generated += 1

            cur2.close()
        conn.commit()
    finally:
        conn.close()

    return resp(200, {'generated': generated, 'report': report})


def _insert(cur, tenant_id, project_id, category, severity, title, description, impact, effort,
            metric_name, metric_current, metric_target):
    cur.execute(
        'INSERT INTO geo_recommendations '
        '(tenant_id, project_id, category, severity, title, description, impact, effort, '
        'metric_name, metric_current, metric_target, status) '
        'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)',
        (tenant_id, project_id, category, severity, title, description, impact, effort,
         metric_name, metric_current, metric_target, 'open')
    )
