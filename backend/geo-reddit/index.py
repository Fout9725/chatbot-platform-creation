"""
Business: Reddit API мониторинг упоминаний бренда.
Ищет посты в Reddit, где упоминается название бренда или его алиасы.
Args: event с httpMethod=POST, headers (X-Auth-Token)
Returns: {checked, mentions_found, errors}
"""
import json
import os
import re
import urllib.parse
import urllib.request
import urllib.error
import base64
import psycopg2
from psycopg2.extras import RealDictCursor
from geo_common import get_db, get_tenant, resp, cors_headers

REDDIT_OAUTH = 'https://www.reddit.com/api/v1/access_token'
REDDIT_API = 'https://oauth.reddit.com'


def get_reddit_token_for_tenant(tenant_id: str):
    """Читает Reddit API ключи из БД (per-tenant), а не из env."""
    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'SELECT reddit_client_id, reddit_client_secret FROM geo_tenants WHERE id = %s',
                (tenant_id,)
            )
            r = cur.fetchone()
    finally:
        conn.close()
    if not r:
        raise RuntimeError('Tenant not found')
    client_id = (r['reddit_client_id'] or '').strip()
    client_secret = (r['reddit_client_secret'] or '').strip()
    if not client_id or not client_secret:
        raise RuntimeError('Reddit API credentials not configured')
    auth = base64.b64encode(f'{client_id}:{client_secret}'.encode()).decode()
    data = 'grant_type=client_credentials'.encode()
    req = urllib.request.Request(
        REDDIT_OAUTH, data=data,
        headers={
            'Authorization': f'Basic {auth}',
            'User-Agent': 'GEOFactory/1.0 (by /u/geo_factory)',
            'Content-Type': 'application/x-www-form-urlencoded',
        },
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        body = json.loads(r.read().decode())
    return body.get('access_token', '')


def search_reddit(token, query, limit=25, after=None):
    params = urllib.parse.urlencode({
        'q': query, 'limit': limit, 'sort': 'new', 't': 'month',
    })
    if after:
        params += f'&after={after}'
    if after:
        params += f'&after={after}'
    url = f'{REDDIT_API}/search?{params}'
    req = urllib.request.Request(
        url,
        headers={
            'Authorization': f'Bearer {token}',
            'User-Agent': 'GEOFactory/1.0 (by /u/geo_factory)',
        },
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


POSITIVE_RU = {'лучший', 'рекоменд', 'отличн', 'классн', 'супер', 'топ', 'прекрасн',
               'крут', 'нравится', 'удобн', 'качествен', 'быстр', 'эффективн',
               'great', 'excellent', 'awesome', 'amazing', 'love', 'best', 'recommend'}
NEGATIVE_RU = {'плох', 'ужасн', 'отвратительн', 'слаб', 'проблем', 'дорог', 'устарел',
               'сломан', 'не работ', 'ошибк', 'груст', 'разочарован', 'хуже',
               'bad', 'terrible', 'awful', 'poor', 'worst', 'avoid', 'broken', 'buggy'}


def analyze_sentiment(text):
    low = text.lower()
    pos = sum(1 for w in POSITIVE_RU if w in low)
    neg = sum(1 for w in NEGATIVE_RU if w in low)
    score = (pos - neg) / max(1, pos + neg)
    if score > 0.2:
        return 'positive', score
    elif score < -0.2:
        return 'negative', score
    return 'neutral', score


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

    brand_id = body.get('brand_id')
    project_id = body.get('project_id')

    try:
        return monitor_reddit(tenant_id, brand_id, project_id)
    except Exception as e:
        import traceback
        print(f'[reddit] FATAL: {e}\n{traceback.format_exc()}')
        return resp(500, {'error': str(e)[:300]})


def monitor_reddit(tenant_id, brand_id=None, project_id=None):
    conn = get_db()
    checked, found = 0, 0
    errors = []
    rows = []
    try:
        token = get_reddit_token_for_tenant(tenant_id)
    except Exception as e:
        return resp(500, {'error': f'Reddit auth: {str(e)[:200]}'})

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if brand_id:
                cur.execute(
                    'SELECT id, name, aliases FROM geo_brands WHERE tenant_id = %s AND id = %s',
                    (tenant_id, brand_id)
                )
                rows = cur.fetchall()
            elif project_id:
                cur.execute(
                    'SELECT id, name, aliases FROM geo_brands WHERE tenant_id = %s AND project_id = %s',
                    (tenant_id, project_id)
                )
                rows = cur.fetchall()
            else:
                cur.execute(
                    'SELECT id, name, aliases FROM geo_brands WHERE tenant_id = %s',
                    (tenant_id,)
                )
                rows = cur.fetchall()

            for brand in rows:
                bid = str(brand['id'])
                names = [brand['name']] + (brand.get('aliases') or [])
                for name in names[:3]:
                    n = name.strip()
                    if not n or len(n) < 2:
                        continue
                    try:
                        data = search_reddit(token, n)
                    except Exception as e:
                        errors.append({'brand_id': bid, 'query': n, 'error': str(e)[:200]})
                        continue
                    posts = data.get('data', {}).get('children', [])
                    checked += len(posts)
                    for post in posts:
                        pdata = post.get('data', {})
                        post_id = pdata.get('id', '')
                        title = (pdata.get('title') or '')[:512]
                        subreddit = pdata.get('subreddit', '')
                        score = pdata.get('score', 0)
                        num_com = pdata.get('num_comments', 0)
                        permalink = pdata.get('permalink', '')
                        url = f'https://www.reddit.com{permalink}'
                        selftext = (pdata.get('selftext') or '')[:1024]
                        is_self = pdata.get('is_self', True)
                        created_ts = pdata.get('created_utc')
                        mentioned_at = time.strftime(
                            '%Y-%m-%d %H:%M:%S+00',
                            time.gmtime(float(created_ts))
                        ) if created_ts else None

                        combined = f'{title} {selftext}'
                        sentiment, sent_score = analyze_sentiment(combined)
                        snippet = (title + ' ' + selftext)[:512]

                        try:
                            with conn:
                                with conn.cursor() as icur:
                                    icur.execute(
                                        'INSERT INTO geo_reddit_mentions '
                                        '(tenant_id, brand_id, post_id, post_title, post_url, subreddit, '
                                        'score, num_comments, sentiment, sentiment_score, snippet, '
                                        'is_self_post, mentioned_at) '
                                        'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) '
                                        'ON CONFLICT (tenant_id, brand_id, post_id) DO NOTHING',
                                        (tenant_id, bid, post_id, title, url[:2048], subreddit,
                                         score, num_com, sentiment, sent_score, snippet,
                                         is_self, mentioned_at)
                                    )
                                    if icur.rowcount > 0:
                                        found += 1
                        except Exception as db_err:
                            print(f'[reddit] db save {post_id}: {db_err}')
    finally:
        conn.close()

    return resp(200, {
        'checked': checked,
        'mentions_found': found,
        'brands_processed': len(rows),
        'errors': errors[:10],
    })
