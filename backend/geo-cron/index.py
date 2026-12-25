"""
Business: CRON-обработчик расписания GEO-платформы. Опрашивает все активные tenant
по расписанию (poll_interval_hours), запускает проверку публикаций (pub_check_interval_hours).
Args: event с httpMethod=POST, headers (X-Cron-Key), body: {kind: 'poll'|'pub_check'|'all'}
Returns: {tenants_processed, polls_run, pub_checks_run, runs}
"""
import json
import os
import re
import time
import hmac
import hashlib
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime, timedelta, timezone
import psycopg2
from psycopg2.extras import RealDictCursor


VSEGPT_BASE = 'https://api.vsegpt.ru/v1/chat/completions'
YANDEX_GPT_BASE = 'https://llm.api.cloud.yandex.net/foundationModels/v1/completion'
PROVIDERS = {
    'openai_gpt4o': 'openai/gpt-4o-mini',
    'perplexity_sonar': 'perplexity/sonar-online',
    'yandex_gpt': 'yandexgpt/latest',
}
MAX_QUERIES_PER_RUN = 20
POSITIVE = {'лучший', 'рекоменд', 'надёжн', 'качествен', 'удобн', 'выгодн',
            'best', 'recommended', 'great', 'excellent', 'top'}
NEGATIVE = {'плохой', 'не рекоменд', 'слабый', 'проблем', 'дорог', 'устарел',
            'bad', 'poor', 'issue', 'avoid', 'worst'}


def _cors_origin():
    origins = os.environ.get('CORS_ORIGINS', '')
    if origins:
        return [o.strip() for o in origins.split(',') if o.strip()][0]
    return '*'


def cors_headers():
    return {
        'Access-Control-Allow-Origin': _cors_origin(),
        'Access-Control-Allow-Methods': 'POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, X-Cron-Key',
        'Access-Control-Max-Age': '86400',
        'Content-Type': 'application/json',
    }


def resp(status, body):
    return {'statusCode': status, 'headers': cors_headers(), 'isBase64Encoded': False,
            'body': json.dumps(body, ensure_ascii=False, default=str)}


def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])


def call_yandex_gpt(query, timeout=60):
    api_key = os.environ.get('YANDEX_GPT_API_KEY', '')
    folder_id = os.environ.get('YANDEX_GPT_FOLDER_ID', '')
    if not api_key or not folder_id:
        raise RuntimeError('YANDEX_GPT_API_KEY or YANDEX_GPT_FOLDER_ID missing')
    payload = {
        'modelUri': f'gpt://{folder_id}/yandexgpt/latest',
        'completionOptions': {'stream': False, 'temperature': 0.3, 'maxTokens': 700, 'useSearch': True},
        'messages': [
            {'role': 'system', 'text': 'Ты — поисковый ассистент. Дай развёрнутый, фактический ответ с конкретными названиями брендов, цифрами и источниками.'},
            {'role': 'user', 'text': query},
        ],
    }
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        YANDEX_GPT_BASE, data=data, method='POST',
        headers={'Authorization': f'Api-Key {api_key}', 'Content-Type': 'application/json', 'x-folder-id': folder_id},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = json.loads(r.read().decode('utf-8'))
    alts = (body.get('result') or {}).get('alternatives') or []
    text = (alts[0].get('message') or {}).get('text', '') if alts else ''
    usage = (body.get('result') or {}).get('usage') or {}
    return {
        'text': text,
        'citations': [],
        'model': 'yandexgpt/latest',
        'usage': usage,
    }


def call_vsegpt(provider, query, language='ru', timeout=60, model_id=None):
    if provider == 'yandex_gpt':
        return call_yandex_gpt(query, timeout)
    api_key = os.environ.get('VSEGPT_API_KEY', '')
    if not api_key:
        raise RuntimeError('VSEGPT_API_KEY missing')
    sys_prompt = (
        'Ты — поисковый ассистент. Дай развёрнутый, фактический ответ на запрос. '
        'Указывай конкретные названия брендов, цифры, годы и ссылки на источники.'
        if language == 'ru' else
        'You are a search assistant. Provide a detailed factual answer with specific brand names, numbers, and sources.'
    )
    model = model_id or PROVIDERS[provider]
    payload = {
        'model': model,
        'messages': [
            {'role': 'system', 'content': sys_prompt},
            {'role': 'user', 'content': query},
        ],
        'temperature': 0.3,
        'max_tokens': 700,
    }
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        VSEGPT_BASE, data=data, method='POST',
        headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = json.loads(r.read().decode('utf-8'))
    choice = body['choices'][0]['message']
    return {
        'text': choice.get('content', '') or '',
        'citations': body.get('citations') or choice.get('citations') or [],
        'model': body.get('model', model),
        'usage': body.get('usage', {}),
    }


# Маппинг всех типов кавычек к стандартному апострофу
_QUOTE_TABLE = str.maketrans({
    '\u2018': "'", '\u2019': "'", '\u201c': "'", '\u201d': "'",
    '\u00ab': "'", '\u00bb': "'",
})

def _normalize_quotes(s: str) -> str:
    return s.translate(_QUOTE_TABLE)

SOLUTION_WORDS = {'помогает', 'помогают', 'лечит', 'лечат', 'решает', 'решают',
                  'справляется', 'снижает', 'уменьшает', 'улучшает', 'полезна',
                  'рекомендуется', 'эффективен', 'эффективна', 'позволяет',
                  'может быть полезен', 'может быть полезна', 'используется для',
                   'направлена на', 'предназначен', 'помощь', 'лечение', 'поддержк'}

def find_mentions(text, brands):
    text_lower = _normalize_quotes(text.lower())
    found = []
    for b in brands:
        names = [b['name']] + (b.get('aliases') or [])
        for name in names:
            n = _normalize_quotes(name.strip().lower())
            if not n:
                continue
            try:
                m = re.search(rf'\b{re.escape(n)}\b', text_lower)
            except re.error:
                continue
            if not m:
                continue
            start = max(0, m.start() - 120)
            end = min(len(text), m.end() + 120)
            snippet = text[start:end].strip()
            snip_lc = snippet.lower()
            pos = sum(1 for w in POSITIVE if w in snip_lc)
            neg = sum(1 for w in NEGATIVE if w in snip_lc)
            has_solution_context = any(w in snip_lc for w in SOLUTION_WORDS)
            if has_solution_context and neg > 0:
                neg = max(0, neg - 1)
            score = (pos - neg) / max(1, pos + neg)
            if score > 0.2:
                sentiment = 'positive'
            elif score < -0.2 and neg >= 2:
                sentiment = 'negative'
            elif score < -0.2:
                sentiment = 'neutral'
            else:
                sentiment = 'neutral'
            found.append({
                'brand_id': b['id'],
                'sentiment': sentiment,
                'score': float(score),
                'position': m.start(),
                'snippet': snippet[:1024],
            })
            break
    return found


def extract_domain(url):
    try:
        host = urllib.parse.urlparse(url).hostname or ''
        return host.replace('www.', '').lower()
    except Exception:
        return ''


def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': cors_headers(), 'isBase64Encoded': False, 'body': ''}
    if method != 'POST':
        return resp(405, {'error': 'method_not_allowed'})

    headers = event.get('headers') or {}
    cron_key = os.environ.get('GEO_CRON_KEY', '')
    if not cron_key:
        return resp(401, {'error': 'cron_key_not_configured'})
    provided = headers.get('X-Cron-Key') or headers.get('x-cron-key') or ''
    if not hmac.compare_digest(provided, cron_key):
        return resp(401, {'error': 'unauthorized'})

    body_raw = event.get('body') or '{}'
    try:
        body = json.loads(body_raw) if isinstance(body_raw, str) else (body_raw or {})
    except json.JSONDecodeError:
        body = {}
    kind = body.get('kind') or 'all'

    summary = {'tenants_processed': 0, 'polls_run': 0, 'pub_checks_run': 0, 'runs': []}

    if kind in ('poll', 'all'):
        run_polls(summary)
    if kind in ('pub_check', 'all'):
        run_pub_checks(summary)
    if kind in ('all', 'hof'):
        run_hof_and_freshness(summary)

    return resp(200, summary)


def run_polls(summary):
    conn = get_db()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    UPDATE geo_tenants
                    SET last_auto_poll_at = NOW()
                    WHERE poll_enabled = TRUE
                      AND (last_auto_poll_at IS NULL
                           OR last_auto_poll_at < NOW() - (COALESCE(poll_interval_hours, 24) || ' hours')::interval)
                    RETURNING id
                    """
                )
                tenants = cur.fetchall()
            for t in tenants:
                tenant_id = str(t['id'])
                # Poll each project separately so brands/queries don't mix
                with conn.cursor(cursor_factory=RealDictCursor) as cur:
                    cur.execute(
                        'SELECT id, name FROM geo_projects WHERE tenant_id = %s ORDER BY is_default DESC, created_at ASC',
                        (tenant_id,)
                    )
                    projects = cur.fetchall()
                if not projects:
                    continue
                for p in projects:
                    project_id = str(p['id'])
                    run_id = log_start(conn, tenant_id, 'poll')
                    try:
                        stats = poll_tenant(conn, tenant_id, project_id=project_id)
                        log_finish(conn, run_id, 'ok', stats)
                        summary['polls_run'] += 1
                        summary['runs'].append({
                            'tenant_id': tenant_id, 'project_id': project_id,
                            'project_name': p['name'], 'kind': 'poll', **stats
                        })
                    except Exception as e:
                        print(f'[cron-poll] tenant {tenant_id} project {p["name"]}: {e}')
                        log_finish(conn, run_id, 'error', {}, error=str(e)[:500])
                summary['tenants_processed'] += 1
    finally:
        conn.close()


def _save_provider_result(tenant_id, qid, provider, r, brands, conn=None):
    mentions_count = 0
    own_conn = conn is None
    if own_conn:
        conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'INSERT INTO geo_llm_responses '
                '(tenant_id, query_id, provider, model, raw_text, citations, meta) '
                'VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s::jsonb) RETURNING id',
                (tenant_id, qid, provider, r['model'], r['text'],
                 json.dumps(r['citations']), json.dumps({'usage': r['usage']}))
            )
            rid = str(cur.fetchone()['id'])
            for m in find_mentions(r['text'], brands):
                cur.execute(
                    'INSERT INTO geo_mentions '
                    '(tenant_id, response_id, brand_id, sentiment, sentiment_score, position, snippet) '
                    'VALUES (%s, %s, %s, %s, %s, %s, %s)',
                    (tenant_id, rid, m['brand_id'], m['sentiment'],
                     m['score'], m['position'], m['snippet'])
                )
                mentions_count += 1
        return {'resp': 1, 'ment': mentions_count}
    except Exception as e:
        print(f'[cron-poll] save {provider} {qid}: {e}')
        return {'resp': 0, 'ment': 0}
    finally:
        if own_conn:
            conn.close()


def _poll_query(tenant_id, q, brands, model_id=None):
    qid = str(q['id'])
    text = q['text']
    lang = q['language']
    model_id = model_id or 'openai/gpt-4o-mini'
    # Определяем провайдера по префиксу модели
    if model_id.startswith('yandexgpt/'):
        provider = 'yandex_gpt'
    elif model_id.startswith('anthropic/') or model_id.startswith('claude'):
        provider = 'anthropic'
    elif model_id.startswith('perplexity/'):
        provider = 'perplexity'
    elif model_id.startswith('google/') or model_id.startswith('gemini'):
        provider = 'google'
    elif model_id.startswith('deepseek/'):
        provider = 'deepseek'
    else:
        provider = 'openai_gpt4o'
    try:
        r = call_vsegpt(provider, text, lang, model_id=model_id)
        save_result = _save_provider_result(tenant_id, qid, provider, r, brands)
        total_r = save_result['resp']
        total_m = save_result['ment']
    except Exception as e:
        print(f'[cron-poll] {provider}/{model_id} {qid}: {e}')
        total_r, total_m = 0, 0
    return {'polled': 1, 'responses': total_r, 'mentions': total_m}


POLL_MODELS = ['openai/gpt-4o-mini', 'perplexity/sonar-online', 'yandexgpt/latest']

def poll_tenant(conn, tenant_id, project_id=None):
    total_polled, total_resp, total_ment = 0, 0, 0
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        if project_id:
            cur.execute(
                """
                SELECT q.id, q.text, q.language,
                       (SELECT MAX(polled_at) FROM geo_llm_responses r
                        WHERE r.query_id = q.id AND r.tenant_id = q.tenant_id) AS last_polled
                FROM geo_tracked_queries q
                WHERE q.tenant_id = %s AND q.project_id = %s AND q.is_active = TRUE
                ORDER BY last_polled NULLS FIRST, q.created_at ASC
                """,
                (tenant_id, project_id)
            )
        else:
            cur.execute(
                """
                SELECT q.id, q.text, q.language,
                       (SELECT MAX(polled_at) FROM geo_llm_responses r
                        WHERE r.query_id = q.id AND r.tenant_id = q.tenant_id) AS last_polled
                FROM geo_tracked_queries q
                WHERE q.tenant_id = %s AND q.is_active = TRUE
                ORDER BY last_polled NULLS FIRST, q.created_at ASC
                """,
                (tenant_id,)
            )
        queries = cur.fetchall()
        if project_id:
            cur.execute(
                'SELECT id, name, aliases FROM geo_brands WHERE tenant_id = %s AND project_id = %s',
                (tenant_id, project_id)
            )
        else:
            cur.execute(
                'SELECT id, name, aliases FROM geo_brands WHERE tenant_id = %s',
                (tenant_id,)
            )
        brands = [{'id': str(r['id']), 'name': r['name'], 'aliases': r['aliases'] or []}
                  for r in cur.fetchall()]

    for q in queries[:MAX_QUERIES_PER_RUN]:
        for mi, model_id in enumerate(POLL_MODELS):
            if mi > 0:
                time.sleep(1.1)
            result = _poll_query(tenant_id, q, brands, model_id=model_id)
            total_polled += result['polled']
            total_resp += result['responses']
            total_ment += result['mentions']
    return {'polled': total_polled, 'responses': total_resp, 'mentions': total_ment}


def run_pub_checks(summary):
    conn = get_db()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    UPDATE geo_tenants
                    SET last_auto_pub_check_at = NOW()
                    WHERE pub_check_enabled = TRUE
                      AND (last_auto_pub_check_at IS NULL
                           OR last_auto_pub_check_at < NOW() - (COALESCE(pub_check_interval_hours, 48) || ' hours')::interval)
                    RETURNING id, pub_check_interval_hours
                    """
                )
                tenants = cur.fetchall()
            for t in tenants:
                tenant_id = str(t['id'])
                run_id = log_start(conn, tenant_id, 'pub_check')
                try:
                    stats = check_tenant_pubs(conn, tenant_id)
                    log_finish(conn, run_id, 'ok', stats)
                    summary['pub_checks_run'] += 1
                    if tenant_id not in [r.get('tenant_id') for r in summary['runs'] if r.get('kind') == 'poll']:
                        summary['tenants_processed'] += 1
                    summary['runs'].append({'tenant_id': tenant_id, 'kind': 'pub_check', **stats})
                except Exception as e:
                    print(f'[cron-pub] tenant {tenant_id}: {e}')
                    log_finish(conn, run_id, 'error', {}, error=str(e)[:500])
    finally:
        conn.close()


def check_tenant_pubs(conn, tenant_id):
    checked, found = 0, 0
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT p.id, p.url, p.extra_urls, p.title, q.text AS query_text
            FROM geo_publications_v2 p
            LEFT JOIN geo_tracked_queries q ON q.id = p.query_id AND q.tenant_id = p.tenant_id
            WHERE p.tenant_id = %s AND p.status = 'live'
            """,
            (tenant_id,)
        )
        pubs = cur.fetchall()

    for pub in pubs:
        query_text = pub['query_text'] or pub['title']
        if not query_text:
            continue
        extra = pub.get('extra_urls') or []
        if isinstance(extra, str):
            try:
                extra = json.loads(extra)
            except Exception:
                extra = []
        all_urls = [pub['url']] + [u for u in extra if u]
        url_pairs = [(u.lower(), extract_domain(u)) for u in all_urls]
        title_lc = (pub['title'] or '').lower()
        any_found = False
        for provider in PROVIDERS:
            try:
                r = call_vsegpt(provider, query_text)
            except Exception as e:
                print(f'[cron-pub] {provider}: {e}')
                continue
            text_lc = (r['text'] or '').lower()
            citations = r.get('citations') or []
            in_cit = False; in_text = False; matched_dom = ''
            for url_lc, dom in url_pairs:
                if dom and any(dom in str(c).lower() for c in citations):
                    in_cit = True; matched_dom = dom; break
                if (dom and dom in text_lc) or url_lc in text_lc:
                    in_text = True; matched_dom = dom; break
            by_title = title_lc and title_lc in text_lc and len(title_lc) > 15
            f = bool(in_cit or in_text or by_title)
            snippet = ''
            if matched_dom and matched_dom in text_lc:
                idx = text_lc.find(matched_dom)
                snippet = r['text'][max(0, idx - 100):idx + 200]
            with conn.cursor() as cur:
                cur.execute(
                    'INSERT INTO geo_publication_checks_v2 '
                    '(tenant_id, publication_id, provider, found, snippet, raw_response) '
                    'VALUES (%s, %s, %s, %s, %s, %s)',
                    (tenant_id, str(pub['id']), provider, f, snippet[:1024], r['text'][:5000])
                )
            if f:
                any_found = True
        with conn.cursor() as cur:
            cur.execute(
                'UPDATE geo_publications_v2 SET last_check_at = NOW(), last_check_found = %s, '
                'updated_at = NOW() WHERE tenant_id = %s AND id = %s',
                (any_found, tenant_id, str(pub['id']))
            )
        checked += 1
        if any_found:
            found += 1
    return {'checked': checked, 'found': found}


def log_start(conn, tenant_id, kind):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            'INSERT INTO geo_schedule_runs (tenant_id, kind, status) '
            'VALUES (%s, %s, %s) RETURNING id',
            (tenant_id, kind, 'running')
        )
        return str(cur.fetchone()['id'])


def log_finish(conn, run_id, status, stats, error=None):
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE geo_schedule_runs
            SET status = %s,
                polled = %s, responses = %s, mentions = %s,
                checked = %s, found = %s,
                error = %s, finished_at = NOW()
            WHERE id = %s
            """,
            (
                status,
                stats.get('polled', 0), stats.get('responses', 0), stats.get('mentions', 0),
                stats.get('checked', 0), stats.get('found', 0),
                error, run_id,
            )
        )


# ─── Hall of Fame / Penalty Box + Freshness Audit ─────────────────────────────


def update_hall_of_fame(tenant_id: str):
    """Еженедельный расчёт: лучшие и худшие публикации по упоминаниям/цитированию."""
    conn = get_db()
    week_start = (datetime.now(timezone.utc) - timedelta(days=7)).strftime('%Y-%m-%d')
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Best performing publications by mention count
            cur.execute(
                """
                SELECT p.id, p.title, p.url, COUNT(DISTINCT m.id) AS mention_count
                FROM geo_publications_v2 p
                LEFT JOIN geo_publication_checks_v2 c ON c.publication_id = p.id
                LEFT JOIN geo_mentions m ON m.response_id IN (
                    SELECT r.id FROM geo_llm_responses r
                    JOIN geo_tracked_queries q ON q.id = r.query_id
                    WHERE q.id = p.query_id
                )
                WHERE p.tenant_id = %s AND p.status = 'live'
                GROUP BY p.id, p.title, p.url
                ORDER BY mention_count DESC
                LIMIT 5
                """,
                (tenant_id,)
            )
            top_pubs = cur.fetchall()

            # Batch insert Hall of Fame + penalty box
            hof_records = []
            if top_pubs:
                for tp in top_pubs:
                    hof_records.append((
                        tenant_id, str(tp['id']), tp['title'], tp['url'],
                        'hall_of_fame', 'Top cited publication this week',
                        'mentions', tp['mention_count'], week_start,
                    ))

            cur.execute(
                """
                SELECT p.id, p.title, p.url, p.last_check_found
                FROM geo_publications_v2 p
                WHERE p.tenant_id = %s AND p.status = 'live'
                  AND (p.last_check_found IS NULL OR p.last_check_found = FALSE)
                  AND p.last_check_at IS NOT NULL
                ORDER BY p.last_check_at DESC
                LIMIT 3
                """,
                (tenant_id,)
            )
            worst = cur.fetchall()
            if worst:
                for w in worst:
                    hof_records.append((
                        tenant_id, str(w['id']), w['title'], w['url'],
                        'penalty_box', 'Not found in AI responses this week',
                        'found', 0, week_start,
                    ))

            if hof_records:
                cur.executemany(
                    'INSERT INTO geo_content_hall_of_fame '
                    '(tenant_id, publication_id, title, url, entry_type, reason, metric_name, metric_value, week_start) '
                    'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)',
                    hof_records
                )
    finally:
        conn.close()


def update_freshness_scores(tenant_id: str):
    """Обновляет freshness_score для всех публикаций tenant (single query)."""
    conn = get_db()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE geo_publications_v2
                    SET freshness_score = CASE
                        WHEN COALESCE(published_at, created_at) >= NOW() - INTERVAL '30 days' THEN 5.0
                        WHEN COALESCE(published_at, created_at) >= NOW() - INTERVAL '90 days' THEN 4.0
                        WHEN COALESCE(published_at, created_at) >= NOW() - INTERVAL '180 days' THEN 3.0
                        WHEN COALESCE(published_at, created_at) >= NOW() - INTERVAL '365 days' THEN 2.0
                        ELSE 1.0
                    END
                    WHERE tenant_id = %s AND status = 'live'
                    """,
                    (tenant_id,)
                )
    finally:
        conn.close()


def run_hof_and_freshness(summary):
    """Запускает Hall of Fame и freshness audit для всех tenant."""
    conn = get_db()
    hof_count = 0
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT id FROM geo_tenants')
            tenants = cur.fetchall()
        for t in tenants:
            tid = str(t['id'])
            try:
                update_hall_of_fame(tid)
                update_freshness_scores(tid)
                hof_count += 1
            except Exception as e:
                print(f'[cron-hof] tenant {tid}: {e}')
    finally:
        conn.close()
    summary['hof_generated'] = hof_count
