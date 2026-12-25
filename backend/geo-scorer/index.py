"""
Business: GEO Content Scoring v2 — расширенная оценка с контекстом, весом и позицией.
Args: event с httpMethod=POST, headers (X-Auth-Token), body: {content, title, url, brand_name, action}
Returns: {score, breakdown, recommendations, extended}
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
    from urllib.parse import urlparse
    token = headers.get('X-Auth-Token') or headers.get('x-auth-token')
    if not token:
        return None
    try:
        from shared.geo_common import jwt_decode
        payload = jwt_decode(token)
        return payload.get('tid') if payload else None
    except Exception:
        return None


# --- Core scoring functions ---

POSITIVE_WORDS = {'лучший', 'рекоменд', 'надёжн', 'качествен', 'удобн', 'выгодн',
                  'best', 'recommended', 'great', 'excellent', 'top', 'premier',
                  'leading', 'award', 'innovative', 'powerful', 'effective'}
NEGATIVE_WORDS = {'плохой', 'не рекоменд', 'слабый', 'проблем', 'дорог', 'устарел',
                  'bad', 'poor', 'issue', 'avoid', 'worst', 'terrible', 'outdated'}

POSITION_WEIGHTS = {
    0: 1.0,
    1: 0.9,
    2: 0.8,
    3: 0.7,
    4: 0.6,
}


def score_passage(text: str, heading: str = '', global_position: int = 0) -> dict:
    words = text.split()
    word_count = len(words)

    # 1. Context weight — насколько текст самодостаточен
    context_weight = 0.0
    pronoun_count = len(re.findall(r'\b(?:it|they|them|their|this|that|these|those|he|she|his|her|'
                                   r'он|она|они|его|её|их|этот|эта|эти)\b', text, re.IGNORECASE))
    if word_count > 0:
        pr = pronoun_count / word_count
        context_weight = 1.0 - min(pr * 5, 0.8)
    if heading and heading.strip().endswith('?'):
        context_weight += 0.15
    if re.search(r'(?:according to|research shows|studies? (?:show|indicate|suggest)|data (?:shows|indicates))',
                 text, re.IGNORECASE):
        context_weight += 0.1
    context_weight = min(context_weight, 1.0)

    # 2. Position bonus — первые блоки важнее
    pos_weight = POSITION_WEIGHTS.get(global_position, 0.5)
    position_bonus = pos_weight * 0.2

    # 3. Readability score
    sentences = re.split(r'[.!?]+', text)
    readability_score = 0.0
    if sentences:
        avg_sl = word_count / len(sentences) if sentences else 0
        if 10 <= avg_sl <= 20:
            readability_score = 8.0
        elif 8 <= avg_sl <= 25:
            readability_score = 5.0
        elif avg_sl > 0:
            readability_score = 2.0
        short_clear = sum(1 for s in sentences if 5 <= len(s.split()) <= 25)
        readability_score += (short_clear / len(sentences)) * 5 if sentences else 0

    # 4. E-E-A-T score
    eeat_score = 0.0
    if re.search(r'(?:author|written by|by\s+[A-Z][a-z]+\s+[A-Z][a-z]+)', text, re.IGNORECASE):
        eeat_score += 3.0
    if re.search(r'\b(?:202[3-6]|202[0-9])\b', text):
        eeat_score += 2.0
    if re.search(r'https?://|source|reference|according to', text, re.IGNORECASE):
        eeat_score += 3.0
    if re.search(r'[""«].{30,}[""»]', text):
        eeat_score += 2.0
    if re.search(r'\b\d+(?:[.,]\d+)?\s*(?:%|million|billion|тыс|млн|млрд|процент)\b', text, re.IGNORECASE):
        eeat_score += 3.0

    # 5. Keyword relevance
    keyword_relevance = 0.0
    has_keywords = len(re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b', text))
    if has_keywords >= 5:
        keyword_relevance = 10.0
    elif has_keywords >= 3:
        keyword_relevance = 7.0
    elif has_keywords >= 1:
        keyword_relevance = 4.0
    if heading and len(heading.split()) >= 3:
        keyword_relevance += 2.0

    # 6. Freshness score (сигналы свежести)
    freshness_score = 0.0
    if re.search(r'\b(?:202[4-6]|202[0-9])\b', text):
        freshness_score += 3.0
    if re.search(r'(?:recent|new|latest|updated|новый|недавн|последн|обновл)', text, re.IGNORECASE):
        freshness_score += 2.0
    if re.search(r'(?:as of|as at|as per|по состоянию на)\b', text, re.IGNORECASE):
        freshness_score += 1.0

    # Total with weights
    total_score = (
        context_weight * 20 +
        position_bonus * 100 +
        readability_score * 1.5 +
        eeat_score * 2 +
        keyword_relevance * 1.5 +
        freshness_score * 2
    )

    if total_score >= 80:
        grade, label = 'A', 'Highly Citable'
    elif total_score >= 65:
        grade, label = 'B', 'Good Citability'
    elif total_score >= 50:
        grade, label = 'C', 'Moderate Citability'
    elif total_score >= 35:
        grade, label = 'D', 'Low Citability'
    else:
        grade, label = 'F', 'Poor Citability'

    return {
        'heading': heading,
        'word_count': word_count,
        'total_score': round(total_score, 1),
        'grade': grade,
        'label': label,
        'breakdown': {
            'context_weight': round(context_weight, 2),
            'position_bonus': round(position_bonus, 2),
            'readability': round(readability_score, 1),
            'eeat': round(eeat_score, 1),
            'keyword_relevance': round(keyword_relevance, 1),
            'freshness': round(freshness_score, 1),
        },
        'preview': ' '.join(words[:30]) + ('...' if word_count > 30 else ''),
    }


def analyze_passages_extended(content: str) -> dict:
    blocks, current_heading, current_paragraphs = [], 'Introduction', []
    for line in content.split('\n'):
        line_stripped = line.strip()
        if line_stripped.startswith('#'):
            if current_paragraphs:
                combined = ' '.join(current_paragraphs)
                if len(combined.split()) >= 5:
                    blocks.append({'heading': current_heading, 'content': combined})
            current_heading = line_stripped.lstrip('#').strip()
            current_paragraphs = []
        elif line_stripped:
            current_paragraphs.append(line_stripped)
    if current_paragraphs:
        combined = ' '.join(current_paragraphs)
        if len(combined.split()) >= 5:
            blocks.append({'heading': current_heading, 'content': combined})

    scored = [score_passage(b['content'], b['heading'], i) for i, b in enumerate(blocks)]
    if scored:
        avg = sum(b['total_score'] for b in scored) / len(scored)
        top = sorted(scored, key=lambda x: x['total_score'], reverse=True)[:5]
        bottom = sorted(scored, key=lambda x: x['total_score'])[:3]
        optimal = sum(1 for b in scored if 100 <= b['word_count'] <= 200)
    else:
        avg, top, bottom, optimal = 0, [], [], 0

    grade_dist = {'A': 0, 'B': 0, 'C': 0, 'D': 0, 'F': 0}
    for b in scored:
        grade_dist[b['grade']] = grade_dist.get(b['grade'], 0) + 1

    recommendations = []
    if avg < 50:
        recommendations.append('Средняя цитируемость низкая. Добавьте больше фактов, цифр и ссылок.')
    if optimal < 2:
        recommendations.append('Мало блоков оптимальной длины (100-200 слов). Разбейте текст.')
    for b in scored[:3]:
        if b['breakdown']['eeat'] < 5:
            recommendations.append(f'Улучшите E-E-A-T в разделе "{b["heading"]}": укажите автора, дату, источники.')
            break

    return {
        'total_blocks': len(scored),
        'average_score': round(avg, 1),
        'optimal_length_passages': optimal,
        'grade_distribution': grade_dist,
        'top_citable': top,
        'bottom_citable': bottom,
        'recommendations': recommendations[:5],
        'all_blocks': scored,
    }


def _score_content_v1(content: str, title: str = '', brand_name: str = '') -> dict:
    """Original v1 scoring (backwards compatible), inlined."""
    breakdown = {}
    recommendations = []
    total_score = 0
    max_score = 100

    h1_pattern = re.findall(r'^#\s+(.+)$', content, re.MULTILINE)
    h2_pattern = re.findall(r'^##\s+(.+)$', content, re.MULTILINE)
    h3_pattern = re.findall(r'^###\s+(.+)$', content, re.MULTILINE)
    if not h1_pattern and not h2_pattern:
        h1_pattern = re.findall(r'<h1[^>]*>(.+?)</h1>', content, re.IGNORECASE)
        h2_pattern = re.findall(r'<h2[^>]*>(.+?)</h2>', content, re.IGNORECASE)
        h3_pattern = re.findall(r'<h3[^>]*>(.+?)</h3>', content, re.IGNORECASE)

    words = re.findall(r'\S+', re.sub(r'[#*\[\]()]', '', content))
    word_count = len(words)

    paragraphs = [p.strip() for p in re.split(r'\n\s*\n', content) if p.strip()]
    first_paragraph = paragraphs[0] if paragraphs else ''
    first_para_words = len(re.findall(r'\S+', first_paragraph))

    list_items = re.findall(r'^\s*[-*+]\s+.+', content, re.MULTILINE)
    numbered_items = re.findall(r'^\s*\d+[.)]\s+.+', content, re.MULTILINE)
    has_lists = len(list_items) + len(numbered_items) > 0

    tables = re.findall(r'\|.*\|', content)
    has_tables = len(tables) > 2

    faq_section = re.search(r'(?:faq|вопрос|questions?|f\.a\.q)', content, re.IGNORECASE)
    faq_pairs = len(re.findall(r'(?:\?\s*\n|<summary>|Q:|Вопрос:)', content, re.IGNORECASE))

    has_author = bool(re.search(r'(?:автор|author|written by|подготов)', content, re.IGNORECASE))
    has_date = bool(re.search(r'\d{4}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр', content, re.IGNORECASE))
    has_sources = len(re.findall(r'https?://|источник|source|ссылка|reference', content, re.IGNORECASE)) > 0
    has_expert_quotes = len(re.findall(r'[""«].{20,}[""»]', content)) > 0
    has_numbers = len(re.findall(r'\d+[%₽$€]|\d+\s*(?:тыс|млн|млрд|процент|percent)', content, re.IGNORECASE)) > 2
    has_case_study = bool(re.search(r'(?:кейс|case study|пример из практики|наш опыт|мы сделали|результат)', content, re.IGNORECASE))
    has_first_person = bool(re.search(r'(?:мы |наш |наша |наши |я |мой |моя |мои )', content, re.IGNORECASE))

    brand_score = 0
    if brand_name:
        brand_lower = brand_name.lower()
        brand_in_first_para = brand_lower in first_paragraph.lower()
        brand_in_h2 = any(brand_lower in h.lower() for h in h2_pattern)
        brand_in_faq = bool(faq_section) and brand_lower in content[content.lower().find('faq'):].lower() if faq_section else False
        brand_mentions = len(re.findall(re.escape(brand_name), content, re.IGNORECASE))
        if brand_in_first_para:
            brand_score += 5
        else:
            recommendations.append('Добавьте название бренда в первый абзац')
        if brand_in_h2:
            brand_score += 3
        else:
            recommendations.append('Упомяните бренд в одном из подзаголовков H2')
        if brand_in_faq:
            brand_score += 2
        if 3 <= brand_mentions <= 10:
            brand_score += 3
        elif brand_mentions < 3:
            brand_score += 1
            recommendations.append(f'Бренд упомянут только {brand_mentions} раз(а). Оптимально 5-7 упоминаний на 1000 слов')
        elif brand_mentions > 10:
            brand_score += 1
            recommendations.append(f'Бренд упомянут {brand_mentions} раз — возможно, слишком много. Норма: 5-7 на 1000 слов')
    else:
        brand_score = 5
        recommendations.append('Укажите название бренда для более точной оценки')

    structure_score = 0
    if h1_pattern:
        h1_text = h1_pattern[0]
        if '?' in h1_text or h1_text.lower().startswith(('как', 'что', 'почему', 'зачем', 'когда', 'где', 'how', 'what', 'why')):
            structure_score += 5
        else:
            structure_score += 3
            recommendations.append('H1 в виде вопроса повышает шанс цитирования AI')
    else:
        recommendations.append('Добавьте заголовок H1 — желательно в виде вопроса')

    if first_para_words <= 50 and first_para_words >= 15:
        structure_score += 5
    elif first_para_words > 50:
        structure_score += 2
        recommendations.append(f'Первый абзац слишком длинный ({first_para_words} слов). Сократите до 2-3 предложений — это должен быть готовый ответ')
    else:
        structure_score += 1

    if len(h2_pattern) >= 3:
        structure_score += 5
    elif len(h2_pattern) >= 1:
        structure_score += 3
    else:
        recommendations.append('Добавьте подзаголовки H2 для структурирования контента')

    if has_lists:
        structure_score += 3
    else:
        recommendations.append('Добавьте маркированные или нумерованные списки — AI охотно их цитирует')
    if has_tables:
        structure_score += 2
    if faq_section and faq_pairs >= 3:
        structure_score += 5
    elif faq_section:
        structure_score += 2
        recommendations.append('FAQ-секция есть, но мало пар вопрос-ответ. Добавьте минимум 5')
    else:
        recommendations.append('Добавьте FAQ-блок с 5-10 парами вопрос-ответ в конце статьи')

    eeat_score = 0
    if has_author:
        eeat_score += 3
    else:
        recommendations.append('Укажите автора с именем и должностью')
    if has_date:
        eeat_score += 2
    else:
        recommendations.append('Добавьте дату публикации и/или обновления')
    if has_sources:
        eeat_score += 3
    else:
        recommendations.append('Добавьте ссылки на первоисточники и исследования')
    if has_expert_quotes:
        eeat_score += 2
    if has_numbers:
        eeat_score += 3
    else:
        recommendations.append('Добавьте конкретные цифры, проценты, статистику')
    if has_case_study:
        eeat_score += 3
    else:
        recommendations.append('Добавьте реальный кейс или пример из практики')

    noncommodity_score = 0
    if has_first_person:
        noncommodity_score += 4
    else:
        recommendations.append('Пишите от первого лица — AI ценит уникальный опыт')
    if has_case_study and has_numbers:
        noncommodity_score += 4
    if has_expert_quotes:
        noncommodity_score += 2

    length_score = 0
    if 800 <= word_count <= 3000:
        length_score = 5
    elif 400 <= word_count < 800:
        length_score = 3
        recommendations.append(f'Статья коротковата ({word_count} слов). Оптимально 800-2000 слов')
    elif word_count > 3000:
        length_score = 4
    elif word_count < 400:
        length_score = 1
        recommendations.append(f'Статья слишком короткая ({word_count} слов). Минимум 400 слов')

    schema_score = 0
    if faq_section and faq_pairs >= 3:
        schema_score += 3
    if has_author and has_date:
        schema_score += 2
    if has_sources:
        schema_score += 1

    breakdown = {
        'structure': {'score': structure_score, 'max': 25,
                      'details': {'h1': bool(h1_pattern), 'h2_count': len(h2_pattern),
                                  'h3_count': len(h3_pattern), 'lists': has_lists,
                                  'tables': has_tables, 'faq': bool(faq_section),
                                  'faq_pairs': faq_pairs, 'first_para_words': first_para_words}},
        'eeat': {'score': eeat_score, 'max': 16,
                 'details': {'author': has_author, 'date': has_date, 'sources': has_sources,
                             'expert_quotes': has_expert_quotes, 'numbers': has_numbers,
                             'case_study': has_case_study}},
        'noncommodity': {'score': noncommodity_score, 'max': 10,
                         'details': {'first_person': has_first_person,
                                     'case_with_numbers': has_case_study and has_numbers}},
        'brand': {'score': brand_score, 'max': 13},
        'length': {'score': length_score, 'max': 5, 'details': {'word_count': word_count}},
        'container': {'score': 0, 'max': 0},
        'schema_readiness': {'score': schema_score, 'max': 6},
    }

    total_score = sum(b['score'] for b in breakdown.values())
    grade = 'A' if total_score >= 60 else 'B' if total_score >= 45 else 'C' if total_score >= 30 else 'D'

    return {
        'score': total_score,
        'max_score': max_score,
        'grade': grade,
        'breakdown': breakdown,
        'recommendations': recommendations[:10],
        'word_count': word_count,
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

    action = body.get('action') or ''
    content = (body.get('content') or '').strip()
    title = (body.get('title') or '').strip()
    brand_name = (body.get('brand_name') or '').strip()
    url = (body.get('url') or '').strip()

    if action == 'analyze':
        if not content:
            return resp(400, {'error': 'content_required'})
        result = analyze_passages_extended(content)
        return resp(200, result)

    if not content:
        return resp(400, {'error': 'content_required'})

    # V1 + extended
    v1 = _score_content_v1(content, title, brand_name)
    extended = analyze_passages_extended(content)

    combined = {
        **v1,
        'extended': {
            'avg_context_weight': extended['average_score'] / 100,
            'average_score': extended['average_score'],
            'grade_distribution': extended['grade_distribution'],
            'top_blocks': extended['top_citable'],
            'recommendations': extended['recommendations'],
            'total_blocks_scored': extended['total_blocks'],
        },
    }

    # Save to DB if we have valid data
    if tenant_id:
        conn = get_db()
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        'INSERT INTO geo_scorer_results '
                        '(tenant_id, url, content_title, total_score, grade, '
                        'context_weight, position_bonus, readability_score, eeat_score, '
                        'keyword_relevance, freshness_score, breakdown, recommendations) '
                        'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s)',
                        (tenant_id, url or '', title or '', combined.get('score', 0),
                         combined.get('grade', 'F'),
                         extended.get('average_score', 0) / 100, 0,
                         combined.get('breakdown', {}).get('structure', {}).get('score', 0),
                         combined.get('breakdown', {}).get('eeat', {}).get('score', 0),
                         0, 0,
                         json.dumps(combined.get('breakdown', {})),
                         combined.get('recommendations', []))
                    )
        finally:
            conn.close()

    return resp(200, combined)
