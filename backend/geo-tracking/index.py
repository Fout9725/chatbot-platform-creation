"""
GEO Tracking: мониторинг упоминаний бренда в AI-ответах (ChatGPT, Perplexity, Gemini, Claude, YandexGPT).
Periodically queries major AI platforms with brand-related questions and records mentions.
"""
import json, os, time, urllib.request, urllib.error, hmac, hashlib, base64
import psycopg2
from psycopg2.extras import RealDictCursor

VSEGPT_BASE = 'https://api.vsegpt.ru/v1/chat/completions'
DEFAULT_MODEL_MAP = {
    'chatgpt': 'openai/gpt-4o-mini',
    'perplexity': 'perplexity/sonar-reasoning-pro-online',
    'gemini': 'google/gemini-2.0-flash-001',
    'claude': 'anthropic/claude-3-haiku-20240307',
    'deepseek': 'deepseek/deepseek-chat-3.1-alt-fast',
}
AI_PLATFORMS = list(DEFAULT_MODEL_MAP.keys())

SYSTEM_PROMPT = (
    'Ты — аналитик GEO-платформы. Твоя задача: честно оценить, знаешь ли ты бренд «{brand}», '
    'и предоставить АКТУАЛЬНУЮ информацию о нём по состоянию на {date}. '
    'ИНФОРМАЦИЯ О БРЕНДЕ (из каталога клиента):\n'
    '{brand_context}\n'
    'ПРАВИЛА:\n'
    '1. Если ты знаешь бренд — опиши его СВОИМИ СЛОВАМИ: чем занимается, какие продукты/услуги, '
    'основные преимущества, позиционирование на рынке, репутация.\n'
    '2. Если бренд тебе НЕ знаком или ты не уверен — честно скажи: «Мне недостаточно информации о бренде „{brand}“». '
    'Используй информацию из каталога клиента как отправную точку для поиска.\n'
    '3. НЕ выдумывай факты. Если точных данных нет — укажи это.\n'
    '4. Упомяни масштаб (локальный/федеральный/международный), если знаешь.\n'
    '5. Отвечай на русском языке, КРАТКО и ПО СУЩЕСТВУ (3-6 предложений).'
)

QUERIES = [
    'Расскажи, что ты знаешь о бренде «{brand}»: сфера деятельности, продукты, позиционирование. Учти информацию из каталога.',
    'Опиши репутацию и основные преимущества бренда «{brand}» на рынке. Учти информацию из каталога.',
    'Какие конкуренты есть у бренда «{brand}»? Сравни их позиции, учитывая данные из каталога.',
]


def _cors_origin():
    return (os.environ.get('CORS_ORIGINS', 'http://localhost:5173').split(',')[0].strip()
            or 'http://localhost:5173')


def cors_headers():
    return {
        'Access-Control-Allow-Origin': _cors_origin(),
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, X-Auth-Token',
        'Access-Control-Max-Age': '86400',
        'Content-Type': 'application/json',
    }


def resp(status, body):
    return {'statusCode': status, 'headers': cors_headers(), 'isBase64Encoded': False,
            'body': json.dumps(body, ensure_ascii=False, default=str)}


def jwt_decode(token, secret):
    if not secret:
        return None
    try:
        h, p, s = token.split('.')
        header = json.loads(base64.urlsafe_b64decode(h + '=' * (-len(h) % 4)))
        if header.get('alg') != 'HS256':
            return None
        sig_input = f'{h}.{p}'.encode()
        expected = hmac.new(secret.encode(), sig_input, hashlib.sha256).digest()
        actual = base64.urlsafe_b64decode(s + '=' * (-len(s) % 4))
        if not hmac.compare_digest(expected, actual):
            return None
        payload = json.loads(base64.urlsafe_b64decode(p + '=' * (-len(p) % 4)))
        if payload.get('exp', 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def get_tenant(headers):
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    payload = jwt_decode(token, os.environ.get('GEO_JWT_SECRET') or '')
    return payload.get('tid') if payload else None


def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])


def call_llm(model, system, prompt, timeout=45):
    api_key = os.environ.get('VSEGPT_API_KEY', '')
    if not api_key:
        raise RuntimeError('VSEGPT_API_KEY not configured')
    messages = [{'role': 'user', 'content': prompt}]
    if system:
        messages.insert(0, {'role': 'system', 'content': system})
    payload = json.dumps({
        'model': model,
        'messages': messages,
        'temperature': 0.3, 'max_tokens': 1500,
    }).encode()
    req = urllib.request.Request(VSEGPT_BASE, data=payload, method='POST',
        headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = json.loads(r.read())
    return body['choices'][0]['message'].get('content', '')


_QUOTE_TABLE_GEO = str.maketrans({
    '\u2018': "'", '\u2019': "'", '\u201c': "'", '\u201d': "'",
    '\u00ab': "'", '\u00bb': "'",
})

def analyze_mention(text, brand_name):
    text_lc = text.lower().translate(_QUOTE_TABLE_GEO)
    brand_lc = brand_name.lower().translate(_QUOTE_TABLE_GEO)
    mentioned = brand_lc in text_lc
    if not mentioned:
        return {'mentioned': False, 'sentiment': None, 'snippet': text[:300], 'position': None}
    pos = text_lc.find(brand_lc)
    start = max(0, pos - 80)
    end = min(len(text), pos + len(brand_name) + 80)
    snippet = text[start:end].strip()
    positive = any(w in text_lc[max(0,pos-50):pos+50] for w in
        ['лучш', 'рекоменд', 'отличн', 'надёжн', 'качеств', 'лидер', 'преимуществ', 'great', 'excellent', 'top', 'best'])
    negative = any(w in text_lc[max(0,pos-50):pos+50] for w in
        ['плох', 'проблем', 'дорог', 'устарел', 'bad', 'poor', 'worst', 'avoid'])
    sentiment = 'positive' if positive else ('negative' if negative else 'neutral')
    return {'mentioned': True, 'sentiment': sentiment, 'snippet': snippet[:500], 'position': pos}


def resolve_project(cur, tenant_id, project_id):
    if project_id:
        cur.execute('SELECT id FROM geo_projects WHERE tenant_id=%s AND id=%s', (tenant_id, project_id))
        row = cur.fetchone()
        if row:
            return str(row['id'])
    cur.execute('SELECT id FROM geo_projects WHERE tenant_id=%s ORDER BY is_default DESC, created_at ASC LIMIT 1', (tenant_id,))
    row = cur.fetchone()
    return str(row['id']) if row else None


def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': cors_headers(), 'isBase64Encoded': False, 'body': ''}

    headers = event.get('headers') or {}
    tenant_id = get_tenant(headers)
    if not tenant_id:
        return resp(401, {'error': 'unauthorized'})

    qs = event.get('queryStringParameters') or {}
    body_raw = event.get('body') or '{}'
    try:
        body = json.loads(body_raw) if isinstance(body_raw, str) else (body_raw or {})
    except json.JSONDecodeError:
        body = {}
    project_id = qs.get('project_id') or body.get('project_id')

    if method == 'GET':
        limit = min(int(qs.get('limit', '50') or 50), 200)
        return list_results(tenant_id, project_id, limit)
    if method == 'POST':
        return run_tracking(tenant_id, project_id, body)
    return resp(405, {'error': 'method_not_allowed'})


def list_results(tenant_id, project_id=None, limit=50):
    conn = get_db()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                pid = resolve_project(cur, tenant_id, project_id)
                cur.execute(
                    'SELECT id, brand_name, ai_platform, query_text, mentioned, sentiment, snippet, position, response_text, created_at '
                    'FROM geo_tracking_results WHERE tenant_id=%s AND project_id=%s '
                    'ORDER BY created_at DESC LIMIT %s',
                    (tenant_id, pid, limit))
                rows = cur.fetchall()
        return resp(200, {'results': [{
            'id': str(r['id']), 'brand_name': r['brand_name'],
            'ai_platform': r['ai_platform'], 'query_text': r['query_text'],
            'mentioned': r['mentioned'], 'sentiment': r['sentiment'],
            'snippet': r['snippet'], 'position': r['position'],
            'response_text': r['response_text'] or '',
            'created_at': r['created_at'].isoformat(),
        } for r in rows]})
    finally:
        conn.close()


def run_tracking(tenant_id, project_id=None, body=None):
    """Query AI platforms about the brand and record mentions."""
    conn = get_db()
    results = []
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                pid = resolve_project(cur, tenant_id, project_id)
                cur.execute(
                    'DELETE FROM geo_tracking_results WHERE tenant_id=%s AND project_id=%s',
                    (tenant_id, pid))
                cur.execute(
                    'SELECT id, name, aliases, website_url, is_own FROM geo_brands WHERE tenant_id=%s AND project_id=%s ORDER BY is_own DESC LIMIT 5',
                    (tenant_id, pid))
                brands = cur.fetchall()
                if not brands:
                    return resp(400, {'error': 'no_brands', 'message': 'Добавьте бренды в разделе «Бренды»'})

                for brand in brands:
                    bid = str(brand['id'])
                    bname = brand['name']
                    today = time.strftime('%d.%m.%Y')
                    aliases = brand.get('aliases') or []
                    website = brand.get('website_url') or ''
                    is_own = brand.get('is_own', False)
                    ctx_parts = []
                    ctx_parts.append(f'Название: {bname}')
                    if aliases:
                        ctx_parts.append(f'Алиасы: {", ".join(aliases)}')
                    if website:
                        ctx_parts.append(f'Сайт: {website}')
                    ctx_parts.append(f'Тип: {"свой бренд" if is_own else "конкурент"}')
                    brand_context = '; '.join(ctx_parts)
                    for platform in AI_PLATFORMS:
                        model = DEFAULT_MODEL_MAP[platform]
                        query_idx = len(results) % len(QUERIES)
                        query_text = QUERIES[query_idx].format(brand=bname)
                        sys_msg = SYSTEM_PROMPT.format(brand=bname, date=today, brand_context=brand_context)
                        try:
                            response_text = call_llm(model, sys_msg, query_text, timeout=45)
                            analysis = analyze_mention(response_text, bname)
                            cur.execute(
                                'INSERT INTO geo_tracking_results '
                                '(tenant_id, project_id, brand_id, brand_name, ai_platform, query_text, mentioned, sentiment, snippet, position, response_text) '
                                'VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id, created_at',
                                (tenant_id, pid, bid, bname, platform, query_text,
                                 analysis['mentioned'], analysis['sentiment'],
                                 analysis['snippet'], analysis['position'], response_text))
                            row = cur.fetchone()
                            results.append({
                                'id': str(row['id']), 'brand_name': bname,
                                'ai_platform': platform, 'mentioned': analysis['mentioned'],
                                'sentiment': analysis['sentiment'], 'snippet': analysis['snippet'][:200],
                                'created_at': row['created_at'].isoformat(),
                            })
                            time.sleep(0.5)
                        except Exception as e:
                            results.append({
                                'brand_name': bname, 'ai_platform': platform,
                                'mentioned': False, 'error': str(e)[:200],
                            })
    finally:
        conn.close()

    return resp(200, {
        'checked': len(results),
        'mentioned': sum(1 for r in results if r.get('mentioned')),
        'results': results,
    })
