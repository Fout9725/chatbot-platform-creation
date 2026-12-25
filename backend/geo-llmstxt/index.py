"""
Business: LLMs.txt генератор — создаёт llms.txt и llms-full.txt для AI-цитирования.
Основано на спецификации https://llmstxt.org/
Args: event с httpMethod=GET/POST, headers (X-Auth-Token)
Returns: {content, sections, urls_count} или сам файл
"""
import json
import os
import re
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
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, X-Auth-Token',
        'Access-Control-Max-Age': '86400',
        'Content-Type': 'application/json',
    }


def cors_headers_txt():
    h = cors_headers()
    h['Content-Type'] = 'text/plain; charset=utf-8'
    return h


def resp(status, body, txt=False):
    return {'statusCode': status, 'headers': cors_headers_txt() if txt else cors_headers(),
            'isBase64Encoded': False,
            'body': json.dumps(body, ensure_ascii=False, default=str) if not txt else body}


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


def handler(event, context):
    method = event.get('httpMethod', 'GET')
    if method == 'OPTIONS':
        return {'statusCode': 200, 'headers': cors_headers(), 'isBase64Encoded': False, 'body': ''}

    headers = event.get('headers') or {}
    tenant_id = get_tenant(headers)
    if not tenant_id:
        return resp(401, {'error': 'unauthorized'})

    qs = event.get('queryStringParameters') or {}
    action = qs.get('action') or 'generate'
    query_id = qs.get('query_id')
    content_type = qs.get('type') or 'llms-txt'

    if action == 'generate':
        result = generate_llms_txt(tenant_id, query_id, content_type)
        return resp(200, result)
    if action == 'get':
        result = get_llms_txt(tenant_id, query_id, content_type)
        if qs.get('raw') == '1':
            return resp(200, result.get('content', ''), txt=True)
        return resp(200, result)

    return resp(400, {'error': 'unknown_action'})


def generate_llms_txt(tenant_id, query_id=None, content_type='llms-txt'):
    conn = get_db()
    lines = []
    sections = []
    urls_count = 0
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'SELECT name FROM geo_tenants WHERE id = %s', (tenant_id,)
            )
            tenant = cur.fetchone()
            company = tenant['name'] if tenant else 'Company'

            if content_type == 'llms-txt':
                lines.append(f'# {company} — AI Resources')
                lines.append(f'> This file helps LLMs understand {company}\'s content and services.')
                lines.append(f'> Last updated: {datetime.utcnow().strftime("%Y-%m-%d")}')
                lines.append('')

                cur.execute(
                    'SELECT id, name, is_own FROM geo_brands WHERE tenant_id = %s ORDER BY is_own DESC',
                    (tenant_id,)
                )
                brands = cur.fetchall()
                if brands:
                    lines.append(f'## Brands ({len(brands)})')
                    sections.append({'title': 'Brands', 'type': 'brands', 'count': len(brands)})
                    for b in brands:
                        tag = ' (own)' if b['is_own'] else ''
                        lines.append(f'- {b["name"]}{tag}')
                    lines.append('')

                cur.execute(
                    "SELECT id, text, category FROM geo_tracked_queries "
                    "WHERE tenant_id = %s AND is_active = TRUE ORDER BY category",
                    (tenant_id,)
                )
                queries = cur.fetchall()
                if queries:
                    cat_order = ['informational', 'commercial', 'comparison', 'branded', 'navigational', 'local']
                    cat_labels = {
                        'informational': 'Informational', 'commercial': 'Commercial',
                        'comparison': 'Comparison', 'branded': 'Branded',
                        'navigational': 'Navigational', 'local': 'Local',
                    }
                    by_cat = {}
                    for q in queries:
                        cat = q.get('category') or 'other'
                        if cat not in by_cat:
                            by_cat[cat] = []
                        by_cat[cat].append(q['text'])

                    for cat in cat_order:
                        if cat in by_cat:
                            label = cat_labels.get(cat, cat.title())
                            lines.append(f'## {label} Queries ({len(by_cat[cat])})')
                            sections.append({'title': label, 'type': 'queries', 'count': len(by_cat[cat])})
                            for qt in by_cat[cat][:20]:
                                lines.append(f'- {qt}')
                            if len(by_cat[cat]) > 20:
                                lines.append(f'- ... and {len(by_cat[cat]) - 20} more')
                            lines.append('')

                    for cat in by_cat:
                        if cat not in cat_order:
                            label = cat.title()
                            lines.append(f'## {label} Queries ({len(by_cat[cat])})')
                            sections.append({'title': label, 'type': 'queries', 'count': len(by_cat[cat])})
                            for qt in by_cat[cat][:20]:
                                lines.append(f'- {qt}')
                            if len(by_cat[cat]) > 20:
                                lines.append(f'- ... and {len(by_cat[cat]) - 20} more')
                            lines.append('')

                cur.execute(
                    "SELECT p.title, p.url, p.platform, q.text AS query_text "
                    "FROM geo_publications_v2 p "
                    "LEFT JOIN geo_tracked_queries q ON q.id = p.query_id "
                    "WHERE p.tenant_id = %s AND p.status = 'live' "
                    "ORDER BY p.created_at DESC LIMIT 50",
                    (tenant_id,)
                )
                pubs = cur.fetchall()
                if pubs:
                    lines.append(f'## Publications ({len(pubs)})')
                    sections.append({'title': 'Publications', 'type': 'publications', 'count': len(pubs)})
                    for p in pubs:
                        title = p['title'] or 'Untitled'
                        url = p['url'] or ''
                        platform = f' ({p["platform"]})' if p.get('platform') else ''
                        query = f' — Query: {p["query_text"]}' if p.get('query_text') else ''
                        lines.append(f'- [{title}]({url}){platform}{query}')
                        urls_count += 1
                    lines.append('')

            else:
                lines.append(f'# {company} — Full AI Context')
                lines.append(f'> Comprehensive content for LLM training context.')
                lines.append(f'> Last updated: {datetime.utcnow().strftime("%Y-%m-%d")}')
                lines.append('')

                cur.execute(
                    "SELECT d.title, d.content_md, d.target_keywords, d.created_at "
                    "FROM geo_drafts d WHERE d.tenant_id = %s AND d.status = 'published' "
                    "ORDER BY d.created_at DESC LIMIT 20",
                    (tenant_id,)
                )
                drafts = cur.fetchall()
                if drafts:
                    lines.append(f'## Published Content ({len(drafts)})')
                    sections.append({'title': 'Published Content', 'type': 'drafts', 'count': len(drafts)})
                    for d in drafts:
                        lines.append(f'### {d["title"]}')
                        kw = ', '.join(d.get('target_keywords') or [])
                        if kw:
                            lines.append(f'Keywords: {kw}')
                        content = (d['content_md'] or '')[:2000]
                        lines.append(content)
                        lines.append('')
                        urls_count += 1

            content = '\n'.join(lines)
            cur.execute(
                'INSERT INTO geo_llms_txt '
                '(tenant_id, query_id, content_type, content) '
                'VALUES (%s, %s, %s, %s)',
                (tenant_id, query_id, content_type, content)
            )
            conn.commit()

    finally:
        conn.close()

    return {
        'content': content,
        'sections': sections,
        'urls_count': urls_count,
        'type': content_type,
        'generated_at': datetime.utcnow().isoformat(),
    }


def get_llms_txt(tenant_id, query_id=None, content_type='llms-txt'):
    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'SELECT content, generated_at FROM geo_llms_txt '
                'WHERE tenant_id = %s AND content_type = %s '
                'ORDER BY generated_at DESC LIMIT 1',
                (tenant_id, content_type)
            )
            row = cur.fetchone()
            if row:
                return {
                    'content': row['content'],
                    'generated_at': row['generated_at'].isoformat() if row['generated_at'] else None,
                    'type': content_type,
                }
            return generate_llms_txt(tenant_id, query_id, content_type)
    finally:
        conn.close()
