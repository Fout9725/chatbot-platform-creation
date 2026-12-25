"""
Competitive batch polling — массовый опрос конкурентных запросов.
Расширение geo-poll: анализирует не только свой бренд, но и все бренды проекта.
"""
import json
import os
import re
import time
import urllib.request
import urllib.error
import psycopg2
from psycopg2.extras import RealDictCursor

VSEGPT_BASE = 'https://api.vsegpt.ru/v1/chat/completions'
PROVIDERS = {
    'openai_gpt4o': 'openai/gpt-4o-mini',
    'perplexity_sonar': 'perplexity/sonar-online',
}
PROVIDER_MODEL_CANDIDATES = {
    'perplexity_sonar': [
        'perplexity/sonar-online',
        'perplexity/sonar-pro-online',
        'perplexity/sonar-reasoning-pro-online',
        'perplexity/sonar-r1-online',
    ],
    'openai_gpt4o': ['openai/gpt-4o-mini'],
}

_RESOLVED_MODEL: dict = {}


def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])


def http_post_json(url, headers, payload, timeout, retries=2):
    data = json.dumps(payload).encode('utf-8')
    last_err = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, method='POST', headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode('utf-8', errors='replace')
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                last_err = e
                continue
            raise RuntimeError(f'HTTP {e.code}: {err_body[:200]}')
        except urllib.error.URLError as e:
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                last_err = e
                continue
            raise RuntimeError(f'Network: {e}')
    raise RuntimeError('http_post_json: no response')


def call_vsegpt(provider, query, language='ru', timeout=25):
    api_key = os.environ.get('VSEGPT_API_KEY', '')
    if not api_key:
        raise RuntimeError('VSEGPT_API_KEY missing')
    is_search = provider == 'perplexity_sonar'
    sys_prompt = (
        'Ты — поисковый ассистент с доступом к интернету. Дай развёрнутый, фактический ответ на запрос. '
        'Указывай конкретные названия брендов, цифры, годы и ссылки на источники из реального веба.'
        if language == 'ru' and is_search else
        'Ты — поисковый ассистент. Дай развёрнутый, фактический ответ на запрос. '
        'Указывай конкретные названия брендов, цифры, годы и ссылки на источники.'
    )
    candidates = _RESOLVED_MODEL.get(provider) and [_RESOLVED_MODEL[provider]] \
        or PROVIDER_MODEL_CANDIDATES.get(provider, [PROVIDERS[provider]])
    last_model_err = None
    for model_id in candidates:
        payload = {
            'model': model_id,
            'messages': [
                {'role': 'system', 'content': sys_prompt},
                {'role': 'user', 'content': query},
            ],
            'temperature': 0.3,
            'max_tokens': 1500 if is_search else 700,
        }
        try:
            body = http_post_json(
                VSEGPT_BASE,
                {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
                payload, timeout,
            )
        except RuntimeError as e:
            if 'not found' in str(e).lower() or 'no such model' in str(e).lower():
                last_model_err = e
                continue
            raise
        _RESOLVED_MODEL[provider] = model_id
        choice = body['choices'][0]['message']
        return {
            'text': choice.get('content', '') or '',
            'citations': body.get('citations') or choice.get('citations') or [],
            'model': body.get('model', model_id),
            'usage': body.get('usage', {}),
        }
    raise RuntimeError(f'All models for {provider} unavailable: {last_model_err}')


def analyze_competitor_text(text, own_brands, competitor_brands):
    """Анализирует текст ответа на упоминания всех брендов (своих и конкурентов)."""
    text_lower = text.lower()
    results = []
    all_brands = [{'id': b['id'], 'name': b['name'], 'aliases': b.get('aliases') or [], 'is_own': True} for b in own_brands] \
        + [{'id': b['id'], 'name': b['name'], 'aliases': b.get('aliases') or [], 'is_own': False} for b in competitor_brands]
    for brand in all_brands:
        for name in [brand['name']] + (brand.get('aliases') or []):
            n = name.strip().lower()
            if not n:
                continue
            try:
                m = re.search(rf'\b{re.escape(n)}\b', text_lower)
            except re.error:
                continue
            if m:
                start = max(0, m.start() - 100)
                end = min(len(text), m.end() + 100)
                results.append({
                    'brand_id': brand['id'],
                    'is_own': brand['is_own'],
                    'position': m.start(),
                    'snippet': text[start:end].strip()[:512],
                })
                break
    return results


def run_competitive_poll(tenant_id, project_id=None, max_queries=5):
    """Опрашивает запросы и анализирует упоминания ВСЕХ брендов (своих + конкурентов)."""
    conn = get_db()
    polled, found_own, found_comp = 0, 0, 0
    errors = []
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if project_id:
                cur.execute(
                    'SELECT id, text, language FROM geo_tracked_queries '
                    'WHERE tenant_id = %s AND project_id = %s AND is_active = TRUE '
                    'ORDER BY id ASC LIMIT %s',
                    (tenant_id, project_id, max_queries)
                )
                queries = cur.fetchall()
                cur.execute(
                    'SELECT id, name, aliases FROM geo_brands '
                    'WHERE tenant_id = %s AND project_id = %s AND is_own = TRUE',
                    (tenant_id, project_id)
                )
                own_brands = cur.fetchall()
                cur.execute(
                    'SELECT id, name, aliases FROM geo_brands '
                    'WHERE tenant_id = %s AND project_id = %s AND is_own = FALSE',
                    (tenant_id, project_id)
                )
                comp_brands = cur.fetchall()
            else:
                cur.execute(
                    'SELECT id, text, language FROM geo_tracked_queries '
                    'WHERE tenant_id = %s AND is_active = TRUE ORDER BY id ASC LIMIT %s',
                    (tenant_id, max_queries)
                )
                queries = cur.fetchall()
                cur.execute(
                    'SELECT id, name, aliases FROM geo_brands '
                    'WHERE tenant_id = %s AND is_own = TRUE',
                    (tenant_id,)
                )
                own_brands = cur.fetchall()
                cur.execute(
                    'SELECT id, name, aliases FROM geo_brands '
                    'WHERE tenant_id = %s AND is_own = FALSE',
                    (tenant_id,)
                )
                comp_brands = cur.fetchall()

        for q in queries:
            qid = str(q['id'])
            for provider in PROVIDERS:
                try:
                    res = call_vsegpt(provider, q['text'], q['language'])
                except Exception as e:
                    errors.append({'query_id': qid, 'provider': provider, 'error': str(e)[:200]})
                    continue
                with conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            'INSERT INTO geo_llm_responses '
                            '(tenant_id, query_id, provider, model, raw_text, citations, meta) '
                            'VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s::jsonb) RETURNING id',
                            (tenant_id, qid, provider, res['model'], res['text'],
                             json.dumps(res['citations']), json.dumps({'usage': res['usage']}))
                        )
                        rid = str(cur.fetchone()['id'])

                        mentions = analyze_competitor_text(res['text'], own_brands, comp_brands)
                        for m in mentions:
                            cur.execute(
                                'INSERT INTO geo_mentions '
                                '(tenant_id, response_id, brand_id, sentiment, sentiment_score, position, snippet) '
                                'VALUES (%s, %s, %s, %s, %s, %s, %s)',
                                (tenant_id, rid, m['brand_id'], 'neutral', 0.0, m['position'], m['snippet'])
                            )
                            if m['is_own']:
                                found_own += 1
                            else:
                                found_comp += 1
            polled += 1

    finally:
        conn.close()

    return {
        'polled': polled,
        'own_mentions_found': found_own,
        'competitor_mentions_found': found_comp,
        'errors': errors[:10],
    }
