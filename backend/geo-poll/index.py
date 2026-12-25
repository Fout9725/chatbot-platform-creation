"""
Business: Опрос LLM (GPT-Search и Perplexity через VseGPT) по запросам tenant.
Сохраняет ответы, парсит упоминания брендов и тональность.
Args: event с httpMethod=POST, body {query_id?: str} — конкретный запрос или все активные
Returns: {polled: int, responses: int, mentions: int}
"""
import json
import os
import re
import hmac
import hashlib
import base64
import time
import threading
import urllib.request
import urllib.error
import psycopg2
from psycopg2.extras import RealDictCursor
from geo_common import get_db, get_tenant, resp, cors_headers

try:
    from shared import geo_plan_limits
except ImportError:
    import geo_plan_limits as geo_plan_limits


VSEGPT_BASE = 'https://api.vsegpt.ru/v1/chat/completions'
YANDEX_GPT_BASE = 'https://llm.api.cloud.yandex.net/foundationModels/v1/completion'

# 3 нейросети: GPT-4o mini, Perplexity Sonar (с веб-поиском) и YandexGPT.
# Для VseGPT прописываем имя модели; YandexGPT вызывается отдельным API.
PROVIDERS = {
    'openai_gpt4o':     'openai/gpt-4o-mini',
    'perplexity_sonar': 'perplexity/sonar-online',  # см. PROVIDER_MODEL_CANDIDATES — перебор живых id
    'yandex_gpt':       'yandex/yandexgpt',  # маркер; реальный вызов — call_yandex_gpt
}

# Имена моделей у VseGPT периодически меняются (Perplexity отключила старые *-online).
# Пробуем кандидатов по очереди, пока один не сработает. Первый рабочий кешируется в рамках вызова.
PROVIDER_MODEL_CANDIDATES = {
    'perplexity_sonar': [
        'perplexity/sonar-online',
        'perplexity/sonar-pro-online',
        'perplexity/sonar-reasoning-pro-online',
        'perplexity/sonar-r1-online',
        'perplexity/llama-3.1-sonar-large-128k-online',
    ],
    'openai_gpt4o': ['openai/gpt-4o-mini'],
}

# Кеш найденного рабочего id модели в рамках жизни контейнера функции
_RESOLVED_MODEL: dict = {}

POSITIVE = {'лучший', 'рекоменд', 'надёжн', 'качествен', 'удобн', 'выгодн',
            'best', 'recommended', 'great', 'excellent', 'top',
            'помогает', 'эффектив', 'польз', 'достоинств', 'преимуществ',
            'популярн', 'востребован', 'довольн', 'безопасн', 'надёжно'}
NEGATIVE = {'плохой', 'не рекоменд', 'слабый', 'дорог', 'устарел',
            'bad', 'poor', 'issue', 'avoid', 'worst', 'негативн', 'ужасн', 'опасн'}
# Слова, указывающие на решение проблемы — переключают негативный контекст в нейтральный/позитивный
SOLUTION_WORDS = {'помогает', 'помогают', 'лечит', 'лечат', 'решает', 'решают',
                  'справляется', 'снижает', 'уменьшает', 'улучшает', 'полезна',
                  'рекомендуется', 'эффективен', 'эффективна', 'позволяет',
                  'может быть полезен', 'может быть полезна', 'используется для',
                   'направлена на', 'предназначен', 'помощь', 'лечение', 'поддержк'}


class BillingError(Exception):
    """Поднимается, когда у поставщика моделей реально нет денег / баланс исчерпан."""
    pass


class RateLimitError(Exception):
    """Временный лимит частоты запросов (429) или сбой шлюза (502/503). Можно повторить."""
    pass


class ModelNotFoundError(Exception):
    """Модель не найдена у провайдера (id устарел). Пробуем следующего кандидата."""
    pass


# Слова, которые однозначно означают проблему с балансом/оплатой (а НЕ rate-limit)
BILLING_WORDS = ('insufficient', 'balance', 'payment required', 'not enough',
                 'недостаточно средств', 'недостаточно баланса', 'пополните',
                 'no credit', 'out of credit')
# Слова про лимит частоты (429), которые НЕ являются проблемой с деньгами
RATE_WORDS = ('rate-limit', 'rate limit', 'too many requests', 'more than',
              'try later', 'try again', 'per 1.0 second', 'per second')


def classify_http_error(code: int, body_text: str) -> Exception:
    """
    Корректно классифицирует ошибку провайдера:
      - реальная нехватка денег → BillingError (останавливаем опрос)
      - rate-limit (429) / шлюз (500/502/503/504) → RateLimitError (повторяем)
      - иначе → RuntimeError
    """
    low = (body_text or '').lower()
    is_billing = any(w in low for w in BILLING_WORDS)
    is_rate = any(w in low for w in RATE_WORDS)

    is_model_missing = ('not found' in low or 'no such model' in low or 'unknown model' in low
                        or 'does not exist' in low)
    if is_model_missing:
        return ModelNotFoundError(f'HTTP {code}: {body_text[:200]}')
    if is_billing:
        return BillingError(f'HTTP {code}: {body_text[:200]}')
    if code == 429 or is_rate:
        return RateLimitError(f'HTTP {code}: {body_text[:200]}')
    if code in (500, 502, 503, 504):
        return RateLimitError(f'HTTP {code}: {body_text[:200]}')
    # 402 без явных слов про баланс — всё же трактуем как биллинг (Payment Required)
    if code == 402:
        return BillingError(f'HTTP {code}: {body_text[:200]}')
    return RuntimeError(f'HTTP {code}: {body_text[:300]}')


def http_post_json(url: str, headers: dict, payload: dict, timeout: int, retries: int = 2):
    """
    POST с JSON и авто-повтором при RateLimitError (429/502/503).
    Между попытками — пауза, чтобы уложиться в лимит «1 запрос в секунду» у VseGPT.
    """
    data = json.dumps(payload).encode('utf-8')
    last_err = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, method='POST', headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode('utf-8', errors='replace')
            err = classify_http_error(e.code, err_body)
            if isinstance(err, RateLimitError) and attempt < retries:
                # экспоненциальная пауза: 1.5с, 3с …
                time.sleep(1.5 * (attempt + 1))
                last_err = err
                continue
            raise err
        except urllib.error.URLError as e:
            # таймаут/сетевой сбой — тоже пробуем повторить
            last_err = RateLimitError(f'network: {e}')
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise last_err
    if last_err:
        raise last_err
    raise RuntimeError('http_post_json: no response')


def call_yandex_gpt(query: str, language: str = 'ru', timeout: int = 20):
    api_key = os.environ.get('YANDEX_GPT_API_KEY', '')
    folder_id = os.environ.get('YANDEX_GPT_FOLDER_ID', '')
    if not api_key or not folder_id:
        raise RuntimeError('YANDEX_GPT_API_KEY/FOLDER_ID missing')
    sys_text = (
        'Ты — поисковый ассистент. Дай развёрнутый, фактический ответ на запрос. '
        'Указывай конкретные названия брендов, цифры, годы и ссылки на источники.'
        if language == 'ru' else
        'You are a search assistant. Provide a detailed factual answer with specific brand names, numbers, and sources.'
    )
    payload = {
        'modelUri': f'gpt://{folder_id}/yandexgpt/latest',
        'completionOptions': {'stream': False, 'temperature': 0.3, 'maxTokens': 1500, 'useSearch': True},
        'messages': [
            {'role': 'system', 'text': sys_text},
            {'role': 'user', 'text': query},
        ],
    }
    body = http_post_json(
        YANDEX_GPT_BASE,
        {'Authorization': f'Api-Key {api_key}', 'Content-Type': 'application/json', 'x-folder-id': folder_id},
        payload, timeout,
    )
    alts = (body.get('result') or {}).get('alternatives') or []
    text = (alts[0].get('message') or {}).get('text', '') if alts else ''
    return {
        'text': text,
        'citations': [],
        'model': 'yandex/yandexgpt',
        'usage': (body.get('result') or {}).get('usage', {}),
    }


def call_vsegpt(provider: str, query: str, language: str = 'ru', timeout: int = 20):
    if provider == 'yandex_gpt':
        return call_yandex_gpt(query, language, timeout)
    api_key = os.environ.get('VSEGPT_API_KEY', '')
    if not api_key:
        raise RuntimeError('VSEGPT_API_KEY missing')
    if provider not in PROVIDERS:
        raise ValueError(f'unknown provider: {provider}')

    is_search = provider == 'perplexity_sonar'
    sys_prompt = (
        'Ты — поисковый ассистент с доступом к интернету. Дай развёрнутый, фактический ответ на запрос. '
        'Указывай конкретные названия брендов, цифры, годы и ссылки на источники из реального веба.'
        if language == 'ru' and is_search else
        'Ты — поисковый ассистент. Дай развёрнутый, фактический ответ на запрос. '
        'Указывай конкретные названия брендов, цифры, годы и ссылки на источники.'
        if language == 'ru' else
        'You are a search assistant. Provide a detailed factual answer with specific brand names, numbers, and sources.'
    )

    # Список id-кандидатов: если первый устарел («not found») — пробуем следующий.
    # Уже найденную рабочую модель кешируем, чтобы не перебирать заново.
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
        except ModelNotFoundError as mnf:
            print(f'[poll] model "{model_id}" not found, trying next candidate')
            last_model_err = mnf
            continue
        # Успех — запоминаем рабочую модель для последующих вызовов
        _RESOLVED_MODEL[provider] = model_id
        choice = body['choices'][0]['message']
        return {
            'text': choice.get('content', '') or '',
            'citations': body.get('citations') or choice.get('citations') or [],
            'model': body.get('model', model_id),
            'usage': body.get('usage', {}),
        }
    # Ни один кандидат не подошёл
    raise RuntimeError(f'Все модели «{provider}» недоступны у провайдера: {last_model_err}')


def parse_sources_from_response(res: dict, response_id: str, tenant_id: str, cur) -> int:
    """Извлекает source_urls из ответов VseGPT и сохраняет в geo_response_sources.
    VseGPT возвращает citations как [{'url': '...', 'title': '...'}, ...] или ['url1', 'url2'].
    Perplexity может вернуть citations как список URL-строк.
    """
    citations = res.get('citations') or []
    if not citations and isinstance(res.get('text'), str):
        cites = re.findall(r'https?://[^\s\)\]\}<>"\']+', res['text'])
        citations = [{'url': c} for c in cites]
    count = 0
    seen_urls = set()
    for pos, cit in enumerate(citations):
        if isinstance(cit, str):
            url = cit.strip().rstrip('.,;:)]}')
            title = ''
        elif isinstance(cit, dict):
            url = (cit.get('url') or cit.get('link') or '').strip()
            title = (cit.get('title') or cit.get('source') or '')[:512]
        else:
            continue
        if not url or not url.startswith('http'):
            continue
        if url in seen_urls:
            continue
        seen_urls.add(url)
        domain = extract_domain(url)
        try:
            cur.execute(
                'INSERT INTO geo_response_sources '
                '(tenant_id, response_id, url, domain, title, position, is_paid) '
                'VALUES (%s, %s, %s, %s, %s, %s, %s)',
                (tenant_id, response_id, url[:2048], domain, title, pos, False)
            )
            count += 1
        except Exception as exc:
            print(f'[poll] source save error: {exc}')
    return count


def extract_domain(url: str) -> str:
    try:
        from urllib.parse import urlparse
        host = urlparse(url).hostname or ''
        return host.replace('www.', '').lower()[:255]
    except Exception:
        return ''


# Маппинг всех типов кавычек к стандартному апострофу
_QUOTE_TABLE = str.maketrans({
    '\u2018': "'", '\u2019': "'", '\u201c': "'", '\u201d': "'",
    '\u00ab': "'", '\u00bb': "'",
})

def _normalize_quotes(s: str) -> str:
    return s.translate(_QUOTE_TABLE)

def find_mentions(text: str, brands):
    """brands: list of dict {id, name, aliases}"""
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
            # Контекстная проверка: если рядом есть слова-решения, снижаем вес негатива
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


def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': cors_headers(), 'isBase64Encoded': False, 'body': ''}
    if method != 'POST':
        return resp(405, {'error': 'method_not_allowed'})

    headers = event.get('headers') or {}
    body_raw = event.get('body') or '{}'
    try:
        body = json.loads(body_raw) if isinstance(body_raw, str) else (body_raw or {})
    except json.JSONDecodeError:
        body = {}

    tenant_id = get_tenant(headers)
    if not tenant_id:
        return resp(401, {'error': 'unauthorized'})

    query_id = body.get('query_id')
    project_id = body.get('project_id')
    # offset/limit для постраничного опроса всех запросов (защита от таймаута Cloud Function)
    offset = int(body.get('offset', 0) or 0)
    # Каждый запрос опрашивается тремя нейросетями последовательно + паузы между ними
    # и возможные повторы при rate-limit. Чтобы уложиться в таймаут функции — по 1 запросу за вызов.
    batch_size = int(body.get('batch_size', 1) or 1)
    batch_size = max(1, min(batch_size, 10))
    try:
        return poll_for_tenant(tenant_id, query_id, offset=offset, batch_size=batch_size, project_id=project_id)
    except Exception as e:
        # Любая необработанная ошибка возвращается как валидный JSON
        import traceback
        print(f'[poll] FATAL: {e}\n{traceback.format_exc()}')
        return resp(500, {
            'error': 'internal_error',
            'message': (
                f'Внутренняя ошибка опроса: {str(e)[:200]}. '
                'Попробуйте ещё раз через минуту или опросите запросы по одному в разделе «Запросы». '
                'Если повторяется — напишите администратору @Fou9725.'
            ),
        })


# Лимит времени работы функции на 1 batch (1 запрос, 3 провайдера).
# 3 провайдера × до 20с + задержки 1.1с × 2 ≈ до 62с.
MAX_TOTAL_SECONDS = 65


def _resolve_project(cur, tenant_id: str, project_id):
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


def poll_for_tenant(tenant_id: str, query_id, offset: int = 0, batch_size: int = 5, project_id=None):
    conn = get_db()
    polled, total_resp, total_ment = 0, 0, 0
    errors = []
    started = time.time()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Check plan limits
            cur.execute('SELECT plan, polls_this_month FROM geo_tenants WHERE id = %s', (tenant_id,))
            tenant_row = cur.fetchone()
            if not tenant_row:
                return resp(404, {'error': 'tenant_not_found'})
            tenant_plan = tenant_row['plan']
            polls_used = tenant_row['polls_this_month']
            plan_cfg = geo_plan_limits.get_plan(tenant_plan)

            allowed, remaining = geo_plan_limits.check_plan_limit(tenant_plan, 'polls_this_month', polls_used)
            if not allowed:
                return resp(403, {
                    'error': 'plan_limit_exceeded',
                    'message': f'Лимит опросов на тарифе "{plan_cfg["label"]}" исчерпан ({plan_cfg["polls_per_month"]}/мес).',
                    'plan': tenant_plan,
                    'polls_limit': plan_cfg['polls_per_month'],
                    'polls_used': polls_used,
                })

            queries_per_poll_limit = plan_cfg['queries_per_poll']
            if query_id:
                # Опрос одного запроса — проект берём из самого запроса
                cur.execute(
                    'SELECT id, text, language, project_id FROM geo_tracked_queries '
                    'WHERE tenant_id = %s AND id = %s AND is_active = TRUE',
                    (tenant_id, query_id)
                )
                all_queries = cur.fetchall()
                total_queries = len(all_queries)
                queries = all_queries
                pid = str(all_queries[0]['project_id']) if all_queries and all_queries[0].get('project_id') else _resolve_project(cur, tenant_id, project_id)
            else:
                pid = _resolve_project(cur, tenant_id, project_id)
                cur.execute(
                    'SELECT COUNT(*) AS c FROM geo_tracked_queries '
                    'WHERE tenant_id = %s AND project_id = %s AND is_active = TRUE',
                    (tenant_id, pid)
                )
                total_queries = int(cur.fetchone()['c'])
                cur.execute(
                    'SELECT q.id, q.text, q.language FROM geo_tracked_queries q '
                    'WHERE q.tenant_id = %s AND q.project_id = %s AND q.is_active = TRUE '
                    'ORDER BY q.id ASC '
                    'LIMIT %s OFFSET %s',
                    (tenant_id, pid, min(batch_size, queries_per_poll_limit), offset)
                )
                queries = cur.fetchall()

            # Бренды берём только из проекта (свой бренд + конкуренты этого проекта)
            cur.execute(
                'SELECT id, name, aliases, is_own FROM geo_brands WHERE tenant_id = %s AND project_id = %s',
                (tenant_id, pid)
            )
            brands = [{
                'id': str(r['id']), 'name': r['name'],
                'aliases': r['aliases'] or [], 'is_own': r['is_own'],
            } for r in cur.fetchall()]

        if total_queries == 0:
            return resp(200, {
                'polled': 0, 'responses': 0, 'mentions': 0,
                'total': 0, 'next_offset': None,
                'note': 'no_active_queries',
            })

        billing_blocked = False
        timed_out = False
        provider_list = list(PROVIDERS.keys())
        response_texts = []
        for q in queries:
            if billing_blocked:
                break
            if time.time() - started > MAX_TOTAL_SECONDS:
                timed_out = True
                print(f'[poll] time budget exceeded, stopping at polled={polled}')
                break
            qid = str(q['id'])
            any_provider_ok = False
            for pi, provider in enumerate(provider_list):
                # Пауза между провайдерами: VseGPT ограничивает ~1 запрос в секунду
                if pi > 0:
                    time.sleep(1.1)
                try:
                    res = call_vsegpt(provider, q['text'], q['language'])
                except BillingError as be:
                    msg = str(be)[:200]
                    print(f'[poll] BILLING {provider} {qid}: {msg}')
                    billing_blocked = True
                    errors.append({'query_id': qid, 'provider': provider, 'error': msg})
                    break
                except RateLimitError as rl:
                    # Временный лимит частоты / сбой шлюза — НЕ блокируем опрос, просто пропускаем провайдера
                    msg = str(rl)[:200]
                    print(f'[poll] RATELIMIT {provider} {qid}: {msg}')
                    errors.append({'query_id': qid, 'provider': provider,
                                   'error': f'Временный лимит/сбой провайдера: {msg}'})
                    continue
                except Exception as e:
                    msg = str(e)[:200]
                    print(f'[poll] {provider} {qid}: {msg}')
                    errors.append({'query_id': qid, 'provider': provider, 'error': msg})
                    continue

                any_provider_ok = True
                response_texts.append(res['text'])
                try:
                    with conn:
                        with conn.cursor(cursor_factory=RealDictCursor) as cur:
                            cur.execute(
                                'INSERT INTO geo_llm_responses '
                                '(tenant_id, query_id, provider, model, raw_text, citations, meta) '
                                'VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s::jsonb) RETURNING id',
                                (tenant_id, qid, provider, res['model'], res['text'],
                                 json.dumps(res['citations']), json.dumps({'usage': res['usage']}))
                            )
                            rid = str(cur.fetchone()['id'])
                            total_resp += 1

                            numsrc = parse_sources_from_response(res, rid, tenant_id, cur)
                            if numsrc > 0:
                                print(f'[poll] saved {numsrc} sources for response {rid}')

                            mentions = find_mentions(res['text'], brands)
                            for m in mentions:
                                cur.execute(
                                    'INSERT INTO geo_mentions '
                                    '(tenant_id, response_id, brand_id, sentiment, sentiment_score, position, snippet) '
                                    'VALUES (%s, %s, %s, %s, %s, %s, %s)',
                                    (tenant_id, rid, m['brand_id'], m['sentiment'],
                                     m['score'], m['position'], m['snippet'])
                                )
                                total_ment += 1
                except Exception as db_err:
                    print(f'[poll] db save error {qid}: {db_err}')
                    errors.append({'query_id': qid, 'provider': provider, 'error': f'db: {str(db_err)[:160]}'})

            if any_provider_ok:
                # last_polled вычисляется при чтении через MAX(polled_at) в geo_llm_responses,
                # отдельной колонки нет — UPDATE не нужен.
                polled += 1

        next_offset = None
        if not query_id and not billing_blocked:
            if timed_out:
                # Таймаут — сдвигаем offset на число опрошенных запросов,
                # чтобы не зациклиться на одном батче.
                if offset < total_queries and polled > 0:
                    next_offset = offset + max(1, polled)
            else:
                advanced = offset + len(queries)
                if advanced < total_queries:
                    next_offset = advanced

        # Increment polls_this_month counter
        if polled > 0:
            with conn:
                with conn.cursor() as incr_cur:
                    incr_cur.execute(
                        'UPDATE geo_tenants SET polls_this_month = polls_this_month + 1 WHERE id = %s',
                        (tenant_id,)
                    )

        # Авто-генерация рекомендаций после завершённого опроса всех запросов
        if next_offset is None and not billing_blocked and total_queries > 0:
            try:
                _trigger_recommendations(tenant_id)
            except Exception as rec_err:
                print(f'[poll] generate_recommendations error: {rec_err}')
            try:
                _trigger_discover_competitors(tenant_id, pid, response_texts)
            except Exception as comp_err:
                print(f'[poll] discover_competitors error: {comp_err}')

        # Если ничего не опросили и причина — биллинг, отдаём 402 с человекочитаемой подсказкой
        if billing_blocked and polled == 0:
            return resp(402, {
                'error': 'provider_billing',
                'message': (
                    'У поставщика моделей недостаточно средств или превышен лимит. '
                    'Пополните баланс или подождите автоматического сброса дневного лимита, '
                    'затем запустите опрос снова. Если проблема повторяется — напишите администратору @Fou9725.'
                ),
                'polled': 0,
                'responses': 0,
                'mentions': 0,
                'total': total_queries,
                'next_offset': None,
                'errors': errors[:10],
            })

        note = 'billing_blocked' if billing_blocked else None
        return resp(200, {
            'polled': polled,
            'responses': total_resp,
            'mentions': total_ment,
            'total': total_queries,
            'processed_in_batch': len(queries),
            'next_offset': next_offset,
            'errors': errors[:10],
            'note': note,
        })
    finally:
        conn.close()


def _trigger_recommendations(tenant_id):
    """Асинхронно запускает генерацию рекомендаций после опроса (в отдельном потоке)."""
    def _do():
        try:
            url = os.environ.get('GEO_RECOMMENDATIONS_URL', '')
            if not url:
                print('[poll] GEO_RECOMMENDATIONS_URL not set, skipping auto-recommendations')
                return
            key = os.environ.get('GEO_INTERNAL_KEY', '')
            headers = {'Content-Type': 'application/json'}
            if key:
                headers['X-Internal-Key'] = key
            data = json.dumps({'action': 'generate', 'tenant_id': tenant_id}).encode('utf-8')
            req = urllib.request.Request(url, data=data, headers=headers, method='POST')
            urllib.request.urlopen(req, timeout=60)
        except Exception as e:
            print(f'[poll] trigger_recommendations: {str(e)[:200]}')
    t = threading.Thread(target=_do, daemon=True)
    t.start()


COMPETITOR_PROMPT = (
    'Ты — анализатор рынка. Из приведённых ниже ответов AI-ассистентов выдели '
    'названия брендов, компаний или организаций, которые являются КОНКУРЕНТАМИ '
    'для бренда «{brand}». Игнорируй сам бренд «{brand}» и его альтернативные названия: {aliases}. '
    'Верни ТОЛЬКО JSON-массив строк с названиями конкурентов, например: ["Бренд1", "Компания2", "Бренд3"]. '
    'Если конкурентов нет — верни пустой массив [].\n\nОтветы AI:\n{texts}'
)


def _get_latest_response_texts(tenant_id, project_id, min_count=15, conn=None):
    """Достаёт последние тексты LLM-ответов из БД (до 30)."""
    close_after = False
    if conn is None:
        conn = get_db()
        close_after = True
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'SELECT raw_text FROM geo_llm_responses '
                'WHERE tenant_id = %s AND query_id IN '
                '  (SELECT id FROM geo_tracked_queries WHERE project_id = %s) '
                'ORDER BY created_at DESC LIMIT 30',
                (tenant_id, project_id))
            return [r['raw_text'] for r in cur.fetchall() if r['raw_text']]
    finally:
        if close_after:
            conn.close()


def _trigger_discover_competitors(tenant_id, project_id, response_texts):
    """Асинхронно ищет и добавляет конкурентов бренда из ответов LLM."""
    texts = list(response_texts) if response_texts else []

    def _do():
        try:
            conn = get_db()
            try:
                # Если с батча пришло мало текстов — добираем из БД
                if len(texts) < 5:
                    db_texts = _get_latest_response_texts(tenant_id, project_id, conn=conn)
                    seen = set(t[:200] for t in texts)
                    for t in db_texts:
                        if t[:200] not in seen:
                            texts.append(t)
                            seen.add(t[:200])
                if not texts:
                    return

                sample_size = min(len(texts), 15)
                combined = '\n---\n'.join(texts[:sample_size])
                if len(combined) > 12000:
                    combined = combined[:12000]

                with conn:
                    with conn.cursor(cursor_factory=RealDictCursor) as cur:
                        cur.execute(
                            'SELECT id, name, aliases FROM geo_brands '
                            'WHERE tenant_id = %s AND project_id = %s AND is_own = TRUE LIMIT 1',
                            (tenant_id, project_id))
                        own = cur.fetchone()
                        if not own:
                            return
                        bname = own['name']
                        aliases_str = ', '.join(own['aliases'] or []) if own['aliases'] else ''
                        prompt = COMPETITOR_PROMPT.format(brand=bname, aliases=aliases_str, texts=combined)
                        api_key = os.environ.get('VSEGPT_API_KEY', '')
                        if not api_key:
                            return
                        payload = json.dumps({
                            'model': 'openai/gpt-4o-mini',
                            'messages': [{'role': 'user', 'content': prompt}],
                            'temperature': 0.1, 'max_tokens': 500,
                        }).encode()
                        req = urllib.request.Request(
                            VSEGPT_BASE, data=payload, method='POST',
                            headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'})
                        with urllib.request.urlopen(req, timeout=30) as r:
                            body = json.loads(r.read())
                        raw = body['choices'][0]['message'].get('content', '')
                        raw = raw.strip()
                        # Удаляем код-блоки markdown, если GPT их завернул
                        if raw.startswith('```'):
                            raw = raw.removeprefix('```json').removeprefix('```').strip()
                            if raw.endswith('```'):
                                raw = raw[:-3].strip()
                        # Ищем JSON-массив в тексте (на случай пояснений до/после)
                        if not raw.startswith('['):
                            import re as _re
                            m = _re.search(r'\[.*?\]', raw, _re.DOTALL)
                            raw = m.group(0) if m else raw
                        competitors = json.loads(raw) if raw.startswith('[') else []
                        if not isinstance(competitors, list):
                            return
                        existing = set()
                        cur.execute(
                            'SELECT name FROM geo_brands WHERE tenant_id = %s AND project_id = %s',
                            (tenant_id, project_id))
                        for row in cur.fetchall():
                            existing.add(row['name'].lower().strip())
                        added = 0
                        for comp in competitors[:10]:
                            cname = (comp or '').strip(' "\'«»')
                            if not cname or len(cname) < 3:
                                continue
                            if cname.lower() in existing:
                                continue
                            try:
                                cur.execute(
                                    'INSERT INTO geo_brands (tenant_id, project_id, name, is_own) '
                                    'VALUES (%s, %s, %s, FALSE)',
                                    (tenant_id, project_id, cname))
                                existing.add(cname.lower())
                                added += 1
                            except Exception:
                                pass
                        if added:
                            print(f'[poll] auto-discovered {added} competitors for {bname}')
            finally:
                conn.close()
        except Exception as e:
            print(f'[poll] _trigger_discover_competitors: {str(e)[:300]}')

    t = threading.Thread(target=_do, daemon=True)
    t.start()