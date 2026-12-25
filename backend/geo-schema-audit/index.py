"""
Business: Schema.org аудит — проверка микроразметки на страницах публикаций.
Args: event с httpMethod=POST, headers (X-Auth-Token), body: {url, publication_id}
Returns: {schema_types, errors, score, recommendations}
"""
import json
import os
import re
import urllib.request
import urllib.error
import hmac
import hashlib
import base64
import time
from datetime import datetime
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
        'Access-Control-Allow-Methods': 'POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, X-Auth-Token',
        'Access-Control-Max-Age': '86400',
        'Content-Type': 'application/json',
    }


def resp(status, body):
    return {'statusCode': status, 'headers': cors_headers(), 'isBase64Encoded': False,
            'body': json.dumps(body, ensure_ascii=False, default=str)}


def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])


def get_tenant(headers):
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    try:
        from shared.geo_common import jwt_decode
        payload = jwt_decode(token)
        return payload.get('tid') if payload else None
    except Exception:
        return None


REQUIRED_SCHEMAS = {
    'Article': {'@type': 'Article', 'importance': 'high', 'for': 'blog_posts'},
    'FAQPage': {'@type': 'FAQPage', 'importance': 'high', 'for': 'faq_sections'},
    'HowTo': {'@type': 'HowTo', 'importance': 'medium', 'for': 'guides'},
    'Product': {'@type': 'Product', 'importance': 'high', 'for': 'products'},
    'BreadcrumbList': {'@type': 'BreadcrumbList', 'importance': 'medium', 'for': 'navigation'},
    'Organization': {'@type': 'Organization', 'importance': 'medium', 'for': 'brand'},
    'Person': {'@type': 'Person', 'importance': 'low', 'for': 'author'},
    'VideoObject': {'@type': 'VideoObject', 'importance': 'low', 'for': 'video'},
}


def fetch_page(url, timeout=15):
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': 'Mozilla/5.0 (compatible; GEOFactory/1.0; +https://intellect-pro.online)',
            'Accept': 'text/html,application/xhtml+xml',
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', errors='replace')


def extract_json_ld(html):
    schemas = []
    for m in re.finditer(
        r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html, re.IGNORECASE | re.DOTALL
    ):
        try:
            data = json.loads(m.group(1))
            if isinstance(data, list):
                schemas.extend(data)
            else:
                schemas.append(data)
        except (json.JSONDecodeError, ValueError):
            continue
    return schemas


def extract_microdata(html):
    types = re.findall(r'itemtype=["\']https?://schema\.org/([^"\']+)["\']', html, re.IGNORECASE)
    props = re.findall(r'itemprop=["\']([^"\']+)["\']', html, re.IGNORECASE)
    return {'types': list(set(types)), 'props': list(set(props))}


def extract_rdfa(html):
    types = re.findall(r'typeof=["\']schema:([^"\']+)["\']', html, re.IGNORECASE)
    props = re.findall(r'property=["\']schema:([^"\']+)["\']', html, re.IGNORECASE)
    return {'types': list(set(types)), 'props': list(set(props))}


def analyze_schema(schemas):
    found_types = set()
    props_count = 0
    errors = []
    recommendations = []
    score = 0

    for s in schemas:
        stype = s.get('@type', '')
        if isinstance(stype, list):
            for t in stype:
                found_types.add(t)
        else:
            found_types.add(stype)

    for key, req in REQUIRED_SCHEMAS.items():
        if key in found_types:
            score += 10 if req['importance'] == 'high' else 5 if req['importance'] == 'medium' else 2
        else:
            if req['importance'] == 'high':
                errors.append(f'Missing required schema: {key} ({req["for"]})')
                recommendations.append(f'Add {key} schema for {req["for"]}')
                score -= 5

    for s in schemas:
        props = s.keys()
        props_count += len(props)
        if '@type' in s and 'name' not in s and 'description' not in s:
            errors.append(f'{s["@type"]} missing name or description')

    score = max(0, min(100, score))
    if score >= 70:
        grade = 'A'
    elif score >= 50:
        grade = 'B'
    elif score >= 30:
        grade = 'C'
    else:
        grade = 'D'

    return {
        'found_types': sorted(list(found_types)),
        'schemas_count': len(schemas),
        'props_count': props_count,
        'score': score,
        'grade': grade,
        'errors': errors[:10],
        'recommendations': recommendations[:5],
    }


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
    publication_id = body.get('publication_id')

    if not url and not publication_id:
        return resp(400, {'error': 'url_or_publication_id_required'})

    if publication_id:
        conn = get_db()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    'SELECT url, title FROM geo_publications_v2 '
                    'WHERE tenant_id = %s AND id = %s',
                    (tenant_id, publication_id)
                )
                pub = cur.fetchone()
                if not pub:
                    return resp(404, {'error': 'publication_not_found'})
                url = pub['url']
        finally:
            conn.close()

    if not url:
        return resp(400, {'error': 'url_empty'})

    try:
        html = fetch_page(url)
    except Exception as e:
        return resp(400, {'error': f'Cannot fetch URL: {str(e)[:200]}'})

    jsonld = extract_json_ld(html)
    microdata = extract_microdata(html)
    rdfa = extract_rdfa(html)

    all_schemas = jsonld.copy()
    md_types_parsed = []
    for t in microdata['types']:
        all_schemas.append({'@type': t, 'format': 'microdata'})
        md_types_parsed.append(t)
    for t in rdfa['types']:
        all_schemas.append({'@type': t, 'format': 'rdfa'})

    result = analyze_schema(jsonld + [{'@type': t} for t in md_types_parsed + rdfa['types']])

    title_match = re.search(r'<title[^>]*>(.*?)</title>', html, re.IGNORECASE | re.DOTALL)
    page_title = title_match.group(1).strip() if title_match else ''
    desc_match = re.search(r'<meta[^>]*name=["\']description["\'][^>]*content=["\']([^"\']*)["\']',
                           html, re.IGNORECASE)
    meta_desc = desc_match.group(1).strip() if desc_match else ''
    h1_match = re.findall(r'<h1[^>]*>(.*?)</h1>', html, re.IGNORECASE | re.DOTALL)

    result['page'] = {
        'title': page_title[:200],
        'meta_description': meta_desc[:300],
        'h1_count': len(h1_match),
        'has_jsonld': len(jsonld) > 0,
        'has_microdata': len(microdata['types']) > 0,
        'has_rdfa': len(rdfa['types']) > 0,
    }

    if publication_id and tenant_id:
        conn = get_db()
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        'INSERT INTO geo_content_audit '
                        '(tenant_id, publication_id, audit_type, status, details, score) '
                        'VALUES (%s, %s, %s, %s, %s::jsonb, %s)',
                        (tenant_id, publication_id, 'schema',
                         'done' if result['score'] >= 50 else 'issues_found',
                         json.dumps(result), result['score'])
                    )
                    cur.execute(
                        'UPDATE geo_publications_v2 SET schema_score = %s, last_schema_audit_at = NOW() '
                        'WHERE tenant_id = %s AND id = %s',
                        (result['score'], tenant_id, publication_id)
                    )
        finally:
            conn.close()

    return resp(200, result)
