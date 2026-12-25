"""
Business: Schema.org валидатор — проверка микроразметки для GEO (FAQPage, Article, Organization).
Args: event с httpMethod=POST, headers (X-Auth-Token), body: {url} или {html}
Returns: {schemas_found, schemas: [{type, valid, properties, errors}], score, recommendations}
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


GEO_SCHEMAS = {
    'FAQPage': {
        'required': ['mainEntity'],
        'recommended': [],
        'description': 'FAQ-разметка — AI охотно цитируют FAQ-блоки',
    },
    'Article': {
        'required': ['headline', 'author', 'datePublished'],
        'recommended': ['publisher', 'image', 'dateModified', 'description'],
        'description': 'Статья — базовая разметка для E-E-A-T',
    },
    'NewsArticle': {
        'required': ['headline', 'author', 'datePublished'],
        'recommended': ['publisher', 'image', 'dateModified'],
        'description': 'Новостная статья',
    },
    'BlogPosting': {
        'required': ['headline', 'author', 'datePublished'],
        'recommended': ['publisher', 'image', 'dateModified', 'description'],
        'description': 'Блог-пост',
    },
    'Organization': {
        'required': ['name', 'url'],
        'recommended': ['logo', 'sameAs', 'contactPoint', 'address'],
        'description': 'Организация — помогает AI идентифицировать бренд',
    },
    'Person': {
        'required': ['name'],
        'recommended': ['url', 'sameAs', 'jobTitle', 'worksFor'],
        'description': 'Автор — усиливает E-E-A-T сигналы',
    },
    'BreadcrumbList': {
        'required': ['itemListElement'],
        'recommended': [],
        'description': 'Хлебные крошки — навигация для AI',
    },
    'Product': {
        'required': ['name'],
        'recommended': ['description', 'brand', 'offers', 'aggregateRating', 'review'],
        'description': 'Продукт — для e-commerce GEO',
    },
    'HowTo': {
        'required': ['name', 'step'],
        'recommended': ['description', 'image', 'totalTime'],
        'description': 'Инструкция — AI часто цитируют пошаговые гайды',
    },
    'WebSite': {
        'required': ['name', 'url'],
        'recommended': ['potentialAction'],
        'description': 'Сайт — базовая идентификация',
    },
}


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


SAMEAS_PLATFORMS = [
    {'id': 'wikipedia', 'label': 'Wikipedia', 'priority': 'high', 'pattern': r'wikipedia\.org'},
    {'id': 'wikidata', 'label': 'Wikidata', 'priority': 'high', 'pattern': r'wikidata\.org'},
    {'id': 'youtube', 'label': 'YouTube', 'priority': 'high', 'pattern': r'youtube\.com'},
    {'id': 'linkedin', 'label': 'LinkedIn', 'priority': 'high', 'pattern': r'linkedin\.com'},
    {'id': 'twitter', 'label': 'Twitter/X', 'priority': 'high', 'pattern': r'(?:twitter\.com|x\.com)'},
    {'id': 'facebook', 'label': 'Facebook', 'priority': 'medium', 'pattern': r'facebook\.com'},
    {'id': 'github', 'label': 'GitHub', 'priority': 'medium', 'pattern': r'github\.com'},
    {'id': 'crunchbase', 'label': 'Crunchbase', 'priority': 'medium', 'pattern': r'crunchbase\.com'},
    {'id': 'reddit', 'label': 'Reddit', 'priority': 'medium', 'pattern': r'reddit\.com'},
    {'id': 'instagram', 'label': 'Instagram', 'priority': 'medium', 'pattern': r'instagram\.com'},
    {'id': 'telegram', 'label': 'Telegram', 'priority': 'medium', 'pattern': r't\.me'},
    {'id': 'pinterest', 'label': 'Pinterest', 'priority': 'low', 'pattern': r'pinterest\.com'},
    {'id': 'tiktok', 'label': 'TikTok', 'priority': 'low', 'pattern': r'tiktok\.com'},
    {'id': 'producthunt', 'label': 'Product Hunt', 'priority': 'low', 'pattern': r'producthunt\.com'},
]


def _audit_same_as(schema: dict) -> dict:
    same_as_urls = schema.get('sameAs', [])
    if isinstance(same_as_urls, str):
        same_as_urls = [same_as_urls]
    if not isinstance(same_as_urls, list):
        same_as_urls = []
    found = []
    for url in same_as_urls:
        if isinstance(url, str) and (url.startswith('http://') or url.startswith('https://')):
            matched = None
            for plat in SAMEAS_PLATFORMS:
                if re.search(plat['pattern'], url, re.IGNORECASE):
                    matched = plat['id']; break
            found.append({'url': url, 'platform': matched or 'other'})
    platform_map = {}
    for plat in SAMEAS_PLATFORMS:
        exists = any(f['platform'] == plat['id'] for f in found)
        platform_map[plat['id']] = {'present': exists, 'label': plat['label'], 'priority': plat['priority']}
    high_count = sum(1 for p in platform_map.values() if p['priority'] == 'high' and p['present'])
    medium_count = sum(1 for p in platform_map.values() if p['priority'] == 'medium' and p['present'])
    low_count = sum(1 for p in platform_map.values() if p['priority'] == 'low' and p['present'])
    total_weight = high_count * 5 + medium_count * 3 + low_count * 1
    completeness = min(int(total_weight / 21 * 100), 100)  # 3*5 + 5*3 + 6*1 = 36 max -> scale to 100
    return {
        'total_urls': len(same_as_urls),
        'matched_platforms': high_count + medium_count + low_count,
        'high_priority_found': high_count,
        'platforms': platform_map,
        'urls': found,
        'completeness': completeness,
    }


def _check_speakable(html: str, schemas: list) -> dict:
    result = {'present': False, 'selectors': [], 'css_count': 0, 'recommended': True}
    for s in schemas:
        if 'speakable' in s:
            result['present'] = True
            sp = s['speakable']
            if isinstance(sp, list):
                result['selectors'] = sp
                result['css_count'] = sum(1 for x in sp if isinstance(x, str) and x.startswith('.'))
            elif isinstance(sp, dict):
                result['selectors'].append(sp)
            break
    return result


def _generate_schema_templates(schema_results: list, found_types: set, url: str) -> list:
    templates = []
    if 'Organization' not in found_types:
        templates.append({
            'type': 'Organization', 'priority': 'high',
            'jsonld': json.dumps({
                '@context': 'https://schema.org', '@type': 'Organization',
                'name': '[REPLACE: Company Name]', 'url': url,
                'logo': '[REPLACE: https://example.com/logo.png]',
                'description': '[REPLACE: Brief company description]',
                'sameAs': ['[REPLACE: https://wikipedia.org/...]', '[REPLACE: https://linkedin.com/company/...]', '[REPLACE: https://youtube.com/@...]'],
            }, indent=2, ensure_ascii=False),
        })
    if 'Person' not in found_types:
        templates.append({
            'type': 'Person', 'priority': 'high',
            'jsonld': json.dumps({
                '@context': 'https://schema.org', '@type': 'Person',
                'name': '[REPLACE: Author Name]', 'url': '[REPLACE: https://example.com/author]',
                'jobTitle': '[REPLACE: Job Title]',
                'worksFor': {'@type': 'Organization', 'name': '[REPLACE: Company Name]'},
                'sameAs': ['[REPLACE: https://linkedin.com/in/...]'],
            }, indent=2, ensure_ascii=False),
        })
    article_types = {'Article', 'BlogPosting', 'NewsArticle'}
    if not (found_types & article_types):
        templates.append({
            'type': 'Article', 'priority': 'high',
            'jsonld': json.dumps({
                '@context': 'https://schema.org', '@type': 'Article',
                'headline': '[REPLACE: Article Title]', 'datePublished': '[REPLACE: 2026-01-01]',
                'dateModified': '[REPLACE: 2026-01-01]',
                'author': {'@type': 'Person', 'name': '[REPLACE: Author Name]'},
                'publisher': {'@type': 'Organization', 'name': '[REPLACE: Company Name]'},
                'description': '[REPLACE: Article summary]',
                'speakable': {'@type': 'SpeakableSpecification', 'cssSelector': ['.article-content']},
            }, indent=2, ensure_ascii=False),
        })
    if 'BreadcrumbList' not in found_types:
        templates.append({
            'type': 'BreadcrumbList', 'priority': 'medium',
            'jsonld': json.dumps({
                '@context': 'https://schema.org', '@type': 'BreadcrumbList',
                'itemListElement': [{'@type': 'ListItem', 'position': 1, 'name': 'Home', 'item': url}],
            }, indent=2, ensure_ascii=False),
        })
    if 'WebSite' not in found_types:
        templates.append({
            'type': 'WebSite', 'priority': 'medium',
            'jsonld': json.dumps({
                '@context': 'https://schema.org', '@type': 'WebSite',
                'name': '[REPLACE: Site Name]', 'url': url.split('?')[0].rstrip('/'),
                'potentialAction': {
                    '@type': 'SearchAction',
                    'target': {'@type': 'EntryPoint', 'urlTemplate': url.rstrip('/') + '/search?q={search_term_string}'},
                    'query-input': 'required name=search_term_string',
                },
            }, indent=2, ensure_ascii=False),
        })
    return templates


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

    action = body.get('action') or 'validate'
    url = (body.get('url') or '').strip()
    html = (body.get('html') or '').strip()

    if action == 'templates':
        schemas = _extract_json_ld(html) if html else []
        found_types = set(s.get('@type', '') for s in schemas if isinstance(s.get('@type'), str))
        templates = _generate_schema_templates(schemas, found_types, url or 'https://example.com')
        return resp(200, {'templates': templates, 'count': len(templates)})

    if not url and not html:
        return resp(400, {'error': 'url_or_html_required'})

    if url and not html:
        html = _fetch_page(url)
        if html is None:
            return resp(200, {'error': 'could_not_fetch', 'url': url,
                              'schemas_found': 0, 'schemas': [], 'score': 0,
                              'recommendations': ['Не удалось загрузить страницу']})

    result = validate_schema(html, url)
    return resp(200, result)


def _fetch_page(url: str) -> str | None:
    try:
        from security import check_ssrf_safe
        safe, reason = check_ssrf_safe(url)
        if not safe:
            return None
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
        })
        with urllib.request.urlopen(req, timeout=15) as r:
            if 200 <= (r.getcode() or 0) < 400:
                return r.read(500_000).decode('utf-8', errors='replace')
    except Exception:
        pass
    return None


def _extract_json_ld(html: str) -> list:
    schemas = []
    pattern = re.compile(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        re.DOTALL | re.IGNORECASE
    )
    for match in pattern.finditer(html):
        raw = match.group(1).strip()
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                schemas.extend(data)
            else:
                schemas.append(data)
        except json.JSONDecodeError:
            pass
    return schemas


def _extract_microdata_types(html: str) -> list:
    types = re.findall(r'itemtype=["\']https?://schema\.org/(\w+)["\']', html, re.IGNORECASE)
    return types


def _validate_single_schema(schema: dict) -> dict:
    schema_type = schema.get('@type', '')
    if isinstance(schema_type, list):
        schema_type = schema_type[0] if schema_type else ''

    spec = GEO_SCHEMAS.get(schema_type)
    if not spec:
        return {
            'type': schema_type,
            'recognized': False,
            'valid': True,
            'properties': list(schema.keys()),
            'errors': [],
            'warnings': [],
        }

    errors = []
    warnings = []
    present_props = [k for k in schema.keys() if not k.startswith('@')]

    for req in spec['required']:
        if req not in schema:
            errors.append(f'Отсутствует обязательное свойство: {req}')

    for rec in spec['recommended']:
        if rec not in schema:
            warnings.append(f'Рекомендуется добавить: {rec}')

    if schema_type == 'FAQPage':
        main_entity = schema.get('mainEntity', [])
        if isinstance(main_entity, list):
            if len(main_entity) < 3:
                warnings.append(f'FAQ содержит только {len(main_entity)} вопросов. Рекомендуется минимум 5')
            for i, item in enumerate(main_entity):
                if not item.get('name') and not item.get('acceptedAnswer'):
                    errors.append(f'FAQ #{i+1}: отсутствует name или acceptedAnswer')

    if schema_type in ('Article', 'BlogPosting', 'NewsArticle'):
        author = schema.get('author')
        if author and isinstance(author, dict) and not author.get('name'):
            warnings.append('author.name не указан')

    valid = len(errors) == 0
    return {
        'type': schema_type,
        'recognized': True,
        'valid': valid,
        'properties': present_props,
        'required_present': [r for r in spec['required'] if r in schema],
        'required_missing': [r for r in spec['required'] if r not in schema],
        'recommended_present': [r for r in spec['recommended'] if r in schema],
        'recommended_missing': [r for r in spec['recommended'] if r not in schema],
        'errors': errors,
        'warnings': warnings,
        'description': spec['description'],
    }


def validate_schema(html: str, url: str = '') -> dict:
    json_ld_schemas = _extract_json_ld(html)
    microdata_types = _extract_microdata_types(html)

    schema_results = []
    for s in json_ld_schemas:
        schema_results.append(_validate_single_schema(s))

    found_types = set(s.get('type', '') for s in schema_results)
    microdata_set = set(microdata_types)

    recommendations = []
    score = 0
    max_score = 100

    if 'FAQPage' in found_types:
        score += 25
    else:
        recommendations.append('Добавьте разметку FAQPage — AI активно цитируют FAQ-блоки')

    article_types = {'Article', 'BlogPosting', 'NewsArticle'}
    if found_types & article_types:
        article_schemas = [s for s in schema_results if s.get('type') in article_types]
        if article_schemas and article_schemas[0].get('valid'):
            score += 20
        elif article_schemas:
            score += 10
            recommendations.append(f'Article/{article_schemas[0]["type"]} найдена, но есть ошибки валидации')
        else:
            score += 10
    else:
        recommendations.append('Добавьте разметку Article или BlogPosting для E-E-A-T сигналов')

    if 'Organization' in found_types or 'Organization' in microdata_set:
        score += 15
    else:
        recommendations.append('Добавьте разметку Organization — помогает AI идентифицировать бренд')

    if 'Person' in found_types:
        score += 10
    else:
        recommendations.append('Добавьте разметку Person для автора статьи (E-E-A-T)')

    if 'BreadcrumbList' in found_types:
        score += 5

    if 'Product' in found_types:
        score += 10

    if 'HowTo' in found_types:
        score += 10

    if 'WebSite' in found_types:
        score += 5

    has_title = bool(re.search(r'<title[^>]*>.+</title>', html, re.IGNORECASE))
    has_meta_desc = bool(re.search(r'<meta[^>]+name=["\']description["\']', html, re.IGNORECASE))
    has_og = bool(re.search(r'<meta[^>]+property=["\']og:', html, re.IGNORECASE))
    has_canonical = bool(re.search(r'<link[^>]+rel=["\']canonical["\']', html, re.IGNORECASE))

    meta_score = 0
    if has_title:
        meta_score += 3
    else:
        recommendations.append('Отсутствует тег <title>')
    if has_meta_desc:
        meta_score += 3
    else:
        recommendations.append('Отсутствует meta description')
    if has_og:
        meta_score += 2
    if has_canonical:
        meta_score += 2
    score += meta_score

    valid_count = sum(1 for s in schema_results if s.get('valid'))
    invalid_count = sum(1 for s in schema_results if not s.get('valid') and s.get('recognized'))

    same_as_audit = {'org_audit': None, 'person_audit': None}
    for s in json_ld_schemas:
        st = s.get('@type', '')
        if isinstance(st, list): st = st[0] if st else ''
        if st in ('Organization', 'LocalBusiness') and not same_as_audit['org_audit']:
            same_as_audit['org_audit'] = _audit_same_as(s)
        if st == 'Person' and not same_as_audit['person_audit']:
            same_as_audit['person_audit'] = _audit_same_as(s)

    speakable = _check_speakable(html, json_ld_schemas)

    grade = 'A' if score >= 70 else 'B' if score >= 50 else 'C' if score >= 30 else 'D'

    return {
        'schemas_found': len(schema_results),
        'microdata_types': microdata_types,
        'schemas': schema_results,
        'valid_count': valid_count,
        'invalid_count': invalid_count,
        'same_as_audit': same_as_audit,
        'speakable': speakable,
        'score': score,
        'max_score': max_score,
        'grade': grade,
        'meta': {
            'title': has_title,
            'meta_description': has_meta_desc,
            'og_tags': has_og,
            'canonical': has_canonical,
        },
        'recommendations': recommendations[:15],
        'url': url,
    }
