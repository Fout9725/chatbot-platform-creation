"""
Business: YouTube/G2 API мониторинг упоминаний бренда на внешних платформах.
Args: event с httpMethod=POST, headers (X-Auth-Token)
Returns: {checked, mentions_found, platform_stats}
"""
import json
import os
import re
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime, timezone
import psycopg2
from psycopg2.extras import RealDictCursor
from geo_common import get_db, get_tenant, resp, cors_headers


YOUTUBE_API = 'https://www.googleapis.com/youtube/v3/search'
YOUTUBE_VIDEO_API = 'https://www.googleapis.com/youtube/v3/videos'

POSITIVE_WORDS = {'лучший', 'рекоменд', 'отличн', 'классн', 'супер', 'топ', 'крут',
                  'нравится', 'удобн', 'качествен', 'быстр', 'эффективн',
                  'great', 'excellent', 'awesome', 'amazing', 'love', 'best', 'recommend'}
NEGATIVE_WORDS = {'плох', 'ужасн', 'слаб', 'проблем', 'дорог', 'устарел', 'сломан',
                  'bad', 'terrible', 'awful', 'poor', 'worst', 'avoid', 'broken'}


def analyze_sentiment(text):
    low = text.lower()
    pos = sum(1 for w in POSITIVE_WORDS if w in low)
    neg = sum(1 for w in NEGATIVE_WORDS if w in low)
    score = (pos - neg) / max(1, pos + neg)
    if score > 0.2:
        return 'positive', score
    elif score < -0.2:
        return 'negative', score
    return 'neutral', score


def search_youtube(api_key, query, max_results=10):
    params = urllib.parse.urlencode({
        'part': 'snippet',
        'q': query,
        'type': 'video',
        'maxResults': max_results,
        'order': 'date',
        'relevanceLanguage': 'ru',
        'key': api_key,
    })
    url = f'{YOUTUBE_API}?{params}'
    req = urllib.request.Request(url, headers={'Referer': 'https://intellect-pro.online'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def get_video_stats(api_key, video_ids):
    if not video_ids:
        return {}
    params = urllib.parse.urlencode({
        'part': 'statistics,snippet',
        'id': ','.join(video_ids),
        'key': api_key,
    })
    url = f'{YOUTUBE_VIDEO_API}?{params}'
    req = urllib.request.Request(url, headers={'Referer': 'https://intellect-pro.online'})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.loads(r.read().decode())
    stats = {}
    for item in data.get('items', []):
        vid = item.get('id', '')
        stat = item.get('statistics', {})
        stats[vid] = {
            'view_count': int(stat.get('viewCount', 0)),
            'like_count': int(stat.get('likeCount', 0)),
            'comment_count': int(stat.get('commentCount', 0)),
        }
    return stats


def fetch_g2_reviews(query, api_key=None):
    """G2 API — поиск отзывов о продукте (требуется G2 API ключ)."""
    return []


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

    platform = (body.get('platform') or 'youtube').strip().lower()
    brand_id = body.get('brand_id')
    project_id = body.get('project_id')

    if platform == 'youtube':
        return monitor_youtube(tenant_id, brand_id, project_id)
    elif platform == 'g2':
        return monitor_g2(tenant_id, brand_id, project_id)
    else:
        return resp(400, {'error': f'unsupported_platform: {platform}'})


def monitor_youtube(tenant_id, brand_id=None, project_id=None):
    api_key = _get_youtube_key(tenant_id)
    if not api_key:
        return resp(400, {'error': 'YOUTUBE_API_KEY missing in env'})

    conn = get_db()
    checked, found = 0, 0
    errors = []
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

            all_video_ids = []
            brand_video_map = {}

            for brand in rows:
                bid = str(brand['id'])
                names = [brand['name']] + (brand.get('aliases') or [])
                for name in names[:3]:
                    n = name.strip()
                    if not n or len(n) < 3:
                        continue
                    try:
                        data = search_youtube(api_key, n)
                    except Exception as e:
                        errors.append({'brand_id': bid, 'query': n, 'error': str(e)[:200]})
                        continue
                    items = data.get('items', [])
                    checked += len(items)
                    for item in items:
                        vid = item.get('id', {}).get('videoId', '')
                        if vid:
                            all_video_ids.append(vid)
                            if bid not in brand_video_map:
                                brand_video_map[bid] = []
                            brand_video_map[bid].append({
                                'video_id': vid,
                                'snippet': item.get('snippet', {}),
                            })

            stats = get_video_stats(api_key, all_video_ids) if all_video_ids else {}

            for bid, videos in brand_video_map.items():
                for v in videos:
                    vid = v['video_id']
                    snippet = v['snippet']
                    title = (snippet.get('title') or '')[:512]
                    description = (snippet.get('description') or '')[:1024]
                    published_at = snippet.get('publishedAt', '')
                    channel = (snippet.get('channelTitle') or '')[:255]
                    thumb = snippet.get('thumbnails', {}).get('default', {}).get('url', '')

                    combined = f'{title} {description}'
                    sentiment, sent_score = analyze_sentiment(combined)

                    vid_stats = stats.get(vid, {})
                    url = f'https://www.youtube.com/watch?v={vid}'

                    try:
                        with conn:
                            with conn.cursor() as icur:
                                icur.execute(
                                    'INSERT INTO geo_platform_mentions '
                                    '(tenant_id, brand_id, platform, external_id, title, url, author, '
                                    'content, sentiment, sentiment_score, published_at) '
                                    'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) '
                                    'ON CONFLICT (platform, external_id) DO NOTHING',
                                    (tenant_id, bid, 'youtube', vid, title, url, channel,
                                     f'{description} (views: {vid_stats.get("view_count", 0)}, '
                                     f'likes: {vid_stats.get("like_count", 0)})',
                                     sentiment, sent_score,
                                     published_at or datetime.now(timezone.utc).isoformat())
                                )
                                if icur.rowcount > 0:
                                    found += 1
                    except Exception as db_err:
                        print(f'[youtube] db save {vid}: {db_err}')

    finally:
        conn.close()

    return resp(200, {
        'platform': 'youtube',
        'checked': checked,
        'mentions_found': found,
        'errors': errors[:10],
    })


def monitor_g2(tenant_id, brand_id=None, project_id=None):
    return resp(200, {
        'platform': 'g2',
        'checked': 0,
        'mentions_found': 0,
        'note': 'G2 API requires separate setup. Contact admin for configuration.',
    })


def _get_youtube_key(tenant_id: str) -> str:
    """Читает YouTube API ключ из БД (per-tenant)."""
    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                'SELECT youtube_api_key FROM geo_tenants WHERE id = %s',
                (tenant_id,)
            )
            r = cur.fetchone()
            if r:
                return (r['youtube_api_key'] or '').strip()
            return ''
    finally:
        conn.close()
