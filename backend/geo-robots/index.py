"""
Business: Проверка robots.txt на доступность для AI-краулеров (GPTBot, PerplexityBot, ClaudeBot и др.)
Args: event с httpMethod=POST, headers (X-Auth-Token), body: {url}
Returns: {robots_found, crawlers: [{name, allowed, rules}], recommendations}
"""
import json
import os
import re
import hmac
import hashlib
import base64
import time
import urllib.parse
import urllib.request
import urllib.error
import psycopg2
from psycopg2.extras import RealDictCursor


AI_CRAWLERS = [
    {'name': 'GPTBot', 'owner': 'OpenAI', 'purpose': 'ChatGPT training & search', 'tier': 1, 'recommendation': 'ALLOW'},
    {'name': 'OAI-SearchBot', 'owner': 'OpenAI', 'purpose': 'ChatGPT search (no training)', 'tier': 1, 'recommendation': 'ALLOW'},
    {'name': 'ChatGPT-User', 'owner': 'OpenAI', 'purpose': 'ChatGPT browsing', 'tier': 1, 'recommendation': 'ALLOW'},
    {'name': 'PerplexityBot', 'owner': 'Perplexity', 'purpose': 'Perplexity search', 'tier': 1, 'recommendation': 'ALLOW'},
    {'name': 'ClaudeBot', 'owner': 'Anthropic', 'purpose': 'Claude search', 'tier': 1, 'recommendation': 'ALLOW'},
    {'name': 'Google-Extended', 'owner': 'Google', 'purpose': 'Gemini/AI training', 'tier': 2, 'recommendation': 'ALLOW'},
    {'name': 'GoogleOther', 'owner': 'Google', 'purpose': 'Google AI research', 'tier': 2, 'recommendation': 'ALLOW'},
    {'name': 'Applebot-Extended', 'owner': 'Apple', 'purpose': 'Apple Intelligence', 'tier': 2, 'recommendation': 'ALLOW'},
    {'name': 'Amazonbot', 'owner': 'Amazon', 'purpose': 'Alexa & Amazon AI', 'tier': 2, 'recommendation': 'ALLOW'},
    {'name': 'FacebookBot', 'owner': 'Meta', 'purpose': 'Meta AI features', 'tier': 2, 'recommendation': 'ALLOW'},
    {'name': 'CCBot', 'owner': 'Common Crawl', 'purpose': 'Web archive (AI training)', 'tier': 3, 'recommendation': 'CONTEXT'},
    {'name': 'anthropic-ai', 'owner': 'Anthropic', 'purpose': 'Claude training', 'tier': 3, 'recommendation': 'CONTEXT'},
    {'name': 'cohere-ai', 'owner': 'Cohere', 'purpose': 'Cohere training', 'tier': 3, 'recommendation': 'CONTEXT'},
    {'name': 'Bytespider', 'owner': 'ByteDance', 'purpose': 'TikTok/Doubao AI', 'tier': 3, 'recommendation': 'BLOCK'},
]


def _cors_origin():
    origins = os.environ.get('CORS_ORIGINS', '')
    if origins:
        return [o.strip() for o in origins.split(',') if o.strip()][0]
    return '*'


def cors_headers():
    return {
        'Access-Control-Allow-Origin': _cors_origin(),
        'Access-Control-Allow-Methods': 'POST, OPTIONS',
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


def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': cors_headers(), 'isBase64Encoded': False, 'body': ''}
    if method != 'POST':
        return resp(405, {'error': 'method_not_allowed'})

    headers = event.get('headers') or {}
    tenant_id = get_tenant(headers)
    if not tenant_id:
        return resp(401, {'error': 'unauthorized'})

    body_raw = event.get('body') or '{}'
    try:
        body = json.loads(body_raw) if isinstance(body_raw, str) else (body_raw or {})
    except json.JSONDecodeError:
        body = {}

    url = (body.get('url') or '').strip()
    if not url:
        return resp(400, {'error': 'url_required'})

    parsed = urllib.parse.urlparse(url)
    if not parsed.scheme or not parsed.hostname:
        return resp(400, {'error': 'invalid_url'})

    robots_url = f'{parsed.scheme}://{parsed.hostname}/robots.txt'
    result = check_robots(robots_url, parsed.path or '/')
    return resp(200, result)


def _fetch_robots(url: str) -> str | None:
    try:
        # SSRF check
        from security import check_ssrf_safe
        safe, reason = check_ssrf_safe(url)
        if not safe:
            return None
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (compatible; GEOChecker/1.0)'
        })
        with urllib.request.urlopen(req, timeout=10) as r:
            if r.getcode() == 200:
                return r.read(100_000).decode('utf-8', errors='replace')
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return ''
    except Exception:
        pass
    return None


def _parse_robots_rules(robots_text: str) -> dict:
    rules = {}
    current_agents = []

    for line in robots_text.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue

        if ':' not in line:
            continue

        key, _, value = line.partition(':')
        key = key.strip().lower()
        value = value.strip()

        if key == 'user-agent':
            agent = value.strip()
            if agent not in rules:
                rules[agent] = {'disallow': [], 'allow': []}
            current_agents = [agent]
        elif key in ('disallow', 'allow'):
            for agent in current_agents:
                rules[agent][key].append(value)

    return rules


def _is_crawler_allowed(crawler_name: str, path: str, rules: dict) -> tuple[bool, list]:
    matched_rules = []

    specific = rules.get(crawler_name, {})
    wildcard = rules.get('*', {})

    agent_rules = specific if specific else wildcard
    agent_name = crawler_name if specific else '*'

    if not agent_rules:
        return True, []

    for pattern in agent_rules.get('allow', []):
        if pattern and _path_matches(path, pattern):
            matched_rules.append({'type': 'allow', 'pattern': pattern, 'agent': agent_name})

    for pattern in agent_rules.get('disallow', []):
        if pattern and _path_matches(path, pattern):
            matched_rules.append({'type': 'disallow', 'pattern': pattern, 'agent': agent_name})

    if not matched_rules:
        return True, []

    best_allow = None
    best_disallow = None

    for r in matched_rules:
        plen = len(r['pattern'])
        if r['type'] == 'allow':
            if best_allow is None or plen > len(best_allow['pattern']):
                best_allow = r
        else:
            if best_disallow is None or plen > len(best_disallow['pattern']):
                best_disallow = r

    if best_allow and best_disallow:
        if len(best_allow['pattern']) >= len(best_disallow['pattern']):
            return True, matched_rules
        return False, matched_rules
    elif best_disallow:
        return False, matched_rules
    return True, matched_rules


def _path_matches(path: str, pattern: str) -> bool:
    if not pattern:
        return False
    if pattern == '/':
        return True
    regex = re.escape(pattern).replace(r'\*', '.*').replace(r'\$', '$')
    return bool(re.match(regex, path))


def _parse_content_signals(robots_text: str) -> dict:
    result = {'present': False, 'signals': {}, 'valid': False, 'warnings': []}
    valid_keys = {'ai-train', 'search', 'ai-personalization', 'ai-retrieval'}
    for line in robots_text.splitlines():
        if line.strip().lower().startswith('content-signal:'):
            result['present'] = True
            _, _, value = line.partition(':')
            pairs = [p.strip() for p in value.split(',') if '=' in p]
            for pair in pairs:
                k, _, v = pair.partition('=')
                k, v = k.strip(), v.strip()
                if k not in valid_keys:
                    result['warnings'].append(f'Unknown Content-Signal key: {k}')
                if v not in ('yes', 'no'):
                    result['warnings'].append(f'Invalid value for {k}: {v} (must be yes/no)')
                result['signals'][k] = v
            result['valid'] = len(result['warnings']) == 0 and len(result['signals']) > 0
            break
    return result


def _calc_visibility_score(crawler_results: list) -> dict:
    tier1_total = sum(1 for c in crawler_results if c['tier'] == 1)
    tier1_allowed = sum(1 for c in crawler_results if c['tier'] == 1 and c['allowed'])
    tier2_total = sum(1 for c in crawler_results if c['tier'] == 2)
    tier2_allowed = sum(1 for c in crawler_results if c['tier'] == 2 and c['allowed'])
    tier1_score = (tier1_allowed / tier1_total * 50) if tier1_total else 0
    tier2_score = (tier2_allowed / tier2_total * 25) if tier2_total else 0
    total = round(tier1_score + tier2_score + 15 + 10)
    return {'total': min(total, 100), 'tier1_allowed': tier1_allowed, 'tier1_total': tier1_total,
            'tier2_allowed': tier2_allowed, 'tier2_total': tier2_total}


def check_robots(robots_url: str, path: str = '/') -> dict:
    robots_text = _fetch_robots(robots_url)
    recommendations = []

    if robots_text is None:
        return {
            'robots_found': False,
            'robots_url': robots_url,
            'error': 'could_not_fetch',
            'crawlers': [],
            'recommendations': ['Не удалось загрузить robots.txt. Проверьте доступность сайта.'],
        }

    if robots_text == '':
        return {
            'robots_found': True,
            'robots_url': robots_url,
            'robots_empty': True,
            'crawlers': [{'name': c['name'], 'owner': c['owner'], 'purpose': c['purpose'],
                          'tier': c['tier'], 'recommendation': c['recommendation'],
                          'allowed': True, 'rules': []} for c in AI_CRAWLERS],
            'recommendations': ['robots.txt пуст — все краулеры имеют доступ. Это хорошо для GEO.'],
            'content_signals': {'present': False, 'signals': {}, 'valid': False, 'warnings': []},
            'visibility_score': _calc_visibility_score(
                [{'name': c['name'], 'tier': c['tier'], 'allowed': True} for c in AI_CRAWLERS]
            ),
        }

    rules = _parse_robots_rules(robots_text)
    content_signals = _parse_content_signals(robots_text)
    crawler_results = []
    blocked_count = 0

    for crawler in AI_CRAWLERS:
        allowed, matched = _is_crawler_allowed(crawler['name'], path, rules)
        crawler_results.append({
            'name': crawler['name'],
            'owner': crawler['owner'],
            'purpose': crawler['purpose'],
            'tier': crawler['tier'],
            'recommendation': crawler['recommendation'],
            'allowed': allowed,
            'rules': matched,
        })
        if not allowed:
            blocked_count += 1

    if blocked_count > 0:
        blocked_names = [c['name'] for c in crawler_results if not c['allowed']]
        tier1_blocked = [c['name'] for c in crawler_results if not c['allowed'] and c['tier'] == 1]
        rec = f'Заблокированы {blocked_count} AI-краулеров: {", ".join(blocked_names)}. '
        if tier1_blocked:
            rec += f'КРИТИЧНО: заблокированы Tier 1 краулеры ({", ".join(tier1_blocked)}) — контент не виден в AI-поиске.'
        else:
            rec += 'Для GEO рекомендуется разрешить доступ GPTBot, PerplexityBot, ClaudeBot и Google-Extended.'
        recommendations.append(rec)

    has_sitemap = bool(re.search(r'^Sitemap:\s*.+', robots_text, re.MULTILINE | re.IGNORECASE))
    if not has_sitemap:
        recommendations.append('Добавьте строку Sitemap: в robots.txt для лучшего индексирования')

    geo_crawlers = ['GPTBot', 'PerplexityBot', 'ClaudeBot', 'Google-Extended']
    all_geo_allowed = all(
        c['allowed'] for c in crawler_results if c['name'] in geo_crawlers
    )
    if all_geo_allowed:
        recommendations.append('Все основные AI-краулеры имеют доступ — отлично для GEO')

    if content_signals['present']:
        recommendations.append('Content-Signal директива найдена — сайт явно декларирует AI-предпочтения')
    else:
        recommendations.append('Добавьте Content-Signal: в robots.txt (IETF draft) для явного указания AI-предпочтений')

    visibility_score = _calc_visibility_score(crawler_results)

    return {
        'robots_found': True,
        'robots_url': robots_url,
        'crawlers': crawler_results,
        'blocked_count': blocked_count,
        'total_checked': len(AI_CRAWLERS),
        'has_sitemap': has_sitemap,
        'content_signals': content_signals,
        'visibility_score': visibility_score,
        'recommendations': recommendations,
    }
