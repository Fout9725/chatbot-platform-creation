"""
Business: Генерация и управление черновиками статей под GEO-запросы (через VseGPT).
Args: event с httpMethod (GET/POST/PUT/DELETE), headers (X-Auth-Token), body, queryStringParameters
Returns: HTTP-ответ со списком черновиков, одним черновиком или результатом операции
"""
import json
import os
import re
import hmac
import hashlib
import base64
import time
from datetime import datetime, timezone
import urllib.request
import urllib.error
import psycopg2
from psycopg2.extras import RealDictCursor
from security import check_ssrf_safe


VSEGPT_BASE = 'https://api.vsegpt.ru/v1/chat/completions'
DEFAULT_MODEL = 'openai/gpt-4o-mini'


def _cors_origin():
    origins = os.environ.get('CORS_ORIGINS', '')
    if origins:
        return [o.strip() for o in origins.split(',') if o.strip()][0]
    return '*'


def cors_headers():
    return {
        'Access-Control-Allow-Origin': _cors_origin(),
        'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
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
    if not secret:
        return None
    try:
        h, p, s = token.split('.')
        header = json.loads(b64url_decode(h))
        if header.get('alg') != 'HS256':
            return None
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
    payload = jwt_decode(token, os.environ.get('GEO_JWT_SECRET') or '')
    return payload.get('tid') if payload else None


def get_db():
    return psycopg2.connect(os.environ['DATABASE_URL'])


def _sanitize_for_prompt(s: str) -> str:
    """Strip control characters and limit length to prevent prompt injection."""
    clean = ''.join(c for c in (s or '') if c.isprintable() or c in '\n\r\t')
    return clean[:500]


def call_llm(prompt: str, system: str, model: str = DEFAULT_MODEL, timeout: int = 90):
    api_key = os.environ.get('VSEGPT_API_KEY', '')
    if not api_key:
        raise RuntimeError('VSEGPT_API_KEY missing')
    payload = {
        'model': model,
        'messages': [
            {'role': 'system', 'content': system},
            {'role': 'user', 'content': prompt},
        ],
        'temperature': 0.6,
        'max_tokens': 3000,
    }
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        VSEGPT_BASE, data=data, method='POST',
        headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode('utf-8', errors='replace')
        raise RuntimeError(f'VseGPT HTTP {e.code}: {err_body[:300]}')
    return body['choices'][0]['message'].get('content', '') or ''


def word_count(text: str) -> int:
    return len(re.findall(r'\w+', text or ''))


def _ocr_docx_images(zipfile_handle) -> str:
    """Извлекает изображения из docx-архива и пытается распознать текст через OCR."""
    import io
    try:
        from PIL import Image
        import pytesseract
    except ImportError:
        return ''

    image_exts = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.tiff', '.tif'}
    image_names = []
    for i, n in enumerate(zipfile_handle.namelist()):
        if i > 10000:
            break
        if n.lower().startswith('word/media/') and any(n.lower().endswith(ext) for ext in image_exts):
            image_names.append(n)
            if len(image_names) >= 20:
                break
    if not image_names:
        return ''

    all_text = []
    for img_name in image_names[:10]:
        try:
            img_data = zipfile_handle.read(img_name)
            img = Image.open(io.BytesIO(img_data))
            text = pytesseract.image_to_string(img, lang='rus+eng').strip()
            if text and len(text) > 5:
                all_text.append(text)
        except Exception:
            pass

    return '\n\n'.join(all_text)


def _docx_has_images(zipfile_handle) -> bool:
    """Проверяет, есть ли изображения в docx."""
    image_exts = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.tiff', '.tif'}
    for i, n in enumerate(zipfile_handle.namelist()):
        if i > 5000:
            break
        if n.lower().startswith('word/media/') and any(n.lower().endswith(ext) for ext in image_exts):
            return True
    return False


def parse_file(body: dict):
    """Парсит файл на сервере (fallback для браузеров без DecompressionStream)."""
    file_data_b64 = body.get('file_data')
    filename = (body.get('filename') or '').strip()
    if not file_data_b64:
        return resp(400, {'error': 'file_data_required'})
    if len(file_data_b64) > 10 * 1024 * 1024:
        return resp(400, {'error': 'file_too_large', 'message': 'Максимальный размер файла: 10 МБ'})

    try:
        data = base64.b64decode(file_data_b64)
    except Exception:
        return resp(400, {'error': 'invalid_base64'})

    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''

    if ext in ('txt', 'md', 'markdown'):
        text = data.decode('utf-8', errors='replace')
        return resp(200, {'text': text, 'title': ''})

    if ext in ('html', 'htm'):
        html = data.decode('utf-8', errors='replace')
        text = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return resp(200, {'text': text, 'title': ''})

    if ext == 'docx':
        import zipfile
        import io
        try:
            z = zipfile.ZipFile(io.BytesIO(data))

            # Метод 1: python-docx — лучшая поддержка гиперссылок и форматирования
            try:
                from docx import Document
                doc = Document(io.BytesIO(data))
                parts = []
                for p in doc.paragraphs:
                    line = ''
                    for run in p.runs:
                        line += run.text
                    if line.strip():
                        parts.append(line.strip())
                doc_text = '\n'.join(parts)
                if doc_text and len(doc_text) >= 10:
                    return resp(200, {'text': doc_text[:50000], 'title': ''})
            except Exception:
                pass

            # Метод 2: извлечение <w:t> + гиперссылки из relationships
            xml = z.read('word/document.xml').decode('utf-8', errors='ignore')

            # Читаем relationships для URL гиперссылок
            rels = {}
            try:
                rels_xml = z.read('word/_rels/document.xml.rels').decode('utf-8', errors='ignore')
                rel_pattern = re.compile(
                    r'<Relationship[^>]+Id="(rId\d+)"[^>]+Target="([^"]+)"[^>]*/?>',
                    re.IGNORECASE
                )
                for m in rel_pattern.finditer(rels_xml):
                    rid, target = m.group(1), m.group(2)
                    if target.startswith('http://') or target.startswith('https://'):
                        rels[rid] = target
            except Exception:
                pass

            w_t_pattern = re.compile(r'<w:t[^>]*>([^<]*)</w:t>', re.IGNORECASE)
            text = ''

            if rels:
                # С сохранением гиперссылок: каждую <w:hyperlink> обрабатываем отдельно
                def _replace_hyperlink(m):
                    rid = m.group(1)
                    inner = m.group(2)
                    link_text = ' '.join(w_t_pattern.findall(inner)).strip()
                    url = rels.get(rid, '')
                    if url and link_text:
                        return f'{link_text} ({url})'
                    return link_text

                hl_pattern = re.compile(
                    r'<w:hyperlink[^>]*r:id="(rId\d+)"[^>]*>(.*?)</w:hyperlink>',
                    re.DOTALL | re.IGNORECASE
                )
                processed_xml = hl_pattern.sub(_replace_hyperlink, xml)
            else:
                processed_xml = xml

            w_t_parts = w_t_pattern.findall(processed_xml)
            if w_t_parts:
                wp_pattern = re.compile(r'<w:p[ >](.*?)</w:p>', re.DOTALL | re.IGNORECASE)
                paragraphs = wp_pattern.findall(processed_xml)
                if paragraphs:
                    parts = []
                    for p_xml in paragraphs:
                        p_text = ' '.join(w_t_pattern.findall(p_xml)).strip()
                        if p_text:
                            parts.append(p_text)
                    text = '\n\n'.join(parts)
                else:
                    text = ' '.join(w_t_parts)

                if text and len(text) >= 10:
                    return resp(200, {'text': text[:50000], 'title': ''})

            # Fallback: стрип-тегов
            text = re.sub(r'<[^>]+>', ' ', processed_xml)
            text = re.sub(r'\s+', ' ', text).strip()
            if text and len(text) >= 10:
                return resp(200, {'text': text[:50000], 'title': ''})

            # Пытаемся извлечь изображения из docx и прогнать OCR
            ocr_text = _ocr_docx_images(z)
            if ocr_text and len(ocr_text) >= 10:
                return resp(200, {'text': ocr_text[:50000], 'title': ''})

            # Все методы не дали результата — сообщаем что делать
            has_images = _docx_has_images(z)
            if has_images:
                return resp(400, {
                    'error': 'docx_no_text',
                    'message': 'Документ состоит только из изображений (скан). Сохраните файл как PDF и загрузите заново — платформа автоматически распознает текст.'
                })
            return resp(400, {
                'error': 'docx_no_text',
                'message': 'Документ не содержит текста. Проверьте что файл не повреждён и не защищён паролем.'
            })
        except Exception as e:
            return resp(400, {'error': f'docx_parse_error: {e}'})

    if ext == 'pdf':
        try:
            import fitz
            doc = fitz.open(stream=data, filetype='pdf')
            text_parts = []
            for page in doc:
                text_parts.append(page.get_text())
            text = '\n\n'.join(text_parts).strip()
            doc.close()
            if not text or len(text) < 30:
                return resp(400, {'error': 'pdf_no_text', 'message': 'PDF не содержит текста (возможно, отсканирован). Используйте OCR.'})
            return resp(200, {'text': text[:50000], 'title': ''})
        except ImportError:
            return resp(400, {'error': 'pymupdf_not_installed', 'message': 'PyMuPDF не установлен на сервере. Установите: pip install PyMuPDF'})
        except Exception as e:
            return resp(400, {'error': f'pdf_parse_error: {e}'})

    if ext in ('jpg', 'jpeg', 'png', 'gif', 'webp'):
        try:
            from PIL import Image
            import pytesseract
            import io
            img = Image.open(io.BytesIO(data))
            text = pytesseract.image_to_string(img, lang='rus+eng')
            text = text.strip()
            if not text or len(text) < 10:
                return resp(400, {'error': 'image_no_text', 'message': 'Не удалось распознать текст на изображении'})
            return resp(200, {'text': text[:50000], 'title': ''})
        except ImportError:
            return resp(400, {'error': 'ocr_not_installed', 'message': 'Pillow или pytesseract не установлены. Установите: pip install Pillow pytesseract'})
        except Exception as e:
            return resp(400, {'error': f'image_parse_error: {e}'})

    if ext == 'rtf':
        try:
            from striprtf.striprtf import rtf_to_text
            rtf_text = data.decode('utf-8', errors='replace')
            text = rtf_to_text(rtf_text).strip()
            return resp(200, {'text': text[:50000], 'title': ''})
        except ImportError:
            return resp(400, {'error': 'striprtf_not_installed', 'message': 'striprtf не установлен. Установите: pip install striprtf'})
        except Exception as e:
            return resp(400, {'error': f'rtf_parse_error: {e}'})

    if ext == 'odt':
        import zipfile
        import io
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
            xml = z.read('content.xml').decode('utf-8', errors='ignore')
            text = re.sub(r'<[^>]+>', ' ', xml)
            text = re.sub(r'\s+', ' ', text).strip()
            return resp(200, {'text': text[:50000], 'title': ''})
        except Exception as e:
            return resp(400, {'error': f'odt_parse_error: {e}'})

    return resp(400, {'error': 'unsupported_format', 'message': f'Формат .{ext} не поддерживается'})


def scan_brand(brand_name: str) -> dict:
    pages = []
    # Wikipedia API
    try:
        api_url = f'https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(brand_name)}&format=json'
        req = urllib.request.Request(api_url, headers={'User-Agent': 'GEOScanner/1.0'})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode('utf-8'))
            search_results = data.get('query', {}).get('search', [])
            has_page = any(brand_name.lower() in (s.get('title', '')).lower() for s in search_results[:3])
            pages.append({
                'platform': 'Wikipedia', 'correlation': 0.85, 'found': has_page,
                'search_results': len(search_results),
                'url': f'https://en.wikipedia.org/wiki/Special:Search?search={urllib.parse.quote(brand_name)}',
            })
    except Exception:
        pages.append({'platform': 'Wikipedia', 'correlation': 0.85, 'found': False, 'search_results': 0, 'url': ''})

    # Wikidata API
    try:
        wd_url = f'https://www.wikidata.org/w/api.php?action=wbsearchentities&search={urllib.parse.quote(brand_name)}&language=en&format=json'
        req = urllib.request.Request(wd_url, headers={'User-Agent': 'GEOScanner/1.0'})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode('utf-8'))
            entities = data.get('search', [])
            pages.append({
                'platform': 'Wikidata', 'correlation': 0.80, 'found': len(entities) > 0,
                'entity_count': len(entities), 'url': '',
            })
    except Exception:
        pages.append({'platform': 'Wikidata', 'correlation': 0.80, 'found': False, 'entity_count': 0, 'url': ''})

    pages.append({'platform': 'YouTube', 'correlation': 0.74, 'found': None,
                  'search_url': f'https://www.youtube.com/results?search_query={urllib.parse.quote(brand_name)}',
                  'recommendations': ['Создайте YouTube-канал', 'Публикуйте обучающий контент', 'Добавьте транскрипции']})
    pages.append({'platform': 'Reddit', 'correlation': 0.72, 'found': None,
                  'search_url': f'https://www.reddit.com/search/?q={urllib.parse.quote(brand_name)}',
                  'recommendations': ['Мониторьте упоминания', 'Участвуйте в обсуждениях']})
    pages.append({'platform': 'LinkedIn', 'correlation': 0.65, 'found': None,
                  'search_url': f'https://www.linkedin.com/search/results/companies/?keywords={urllib.parse.quote(brand_name)}',
                  'recommendations': ['Создайте страницу компании', 'Публикуйте контент']})
    found_count = sum(1 for p in pages if p.get('found') is True)
    score = min(found_count * 17, 100)
    return {
        'brand_name': brand_name,
        'platforms': pages,
        'found_platforms': found_count,
        'total_checked': len(pages),
        'presence_score': score,
        'overall_recommendations': [
            'YouTube — наивысшая корреляция (0.74) с AI-цитированием',
            'Wikipedia — подтвердите известность через прессу',
            'LinkedIn — страница компании + контент лидеров мнений',
            'sameAs — добавьте ссылки на все платформы в JSON-LD',
        ],
    }


def validate_llmstxt(url: str) -> dict:
    result = {
        'url': url.rstrip('/') + '/llms.txt', 'exists': False,
        'format_valid': False, 'section_count': 0, 'link_count': 0,
        'issues': [], 'suggestions': [],
    }
    safe, reason = check_ssrf_safe(url)
    if not safe:
        result['issues'].append(reason)
        return result
    try:
        req = urllib.request.Request(result['url'], headers={'User-Agent': 'GEOScanner/1.0'})
        with urllib.request.urlopen(req, timeout=10) as r:
            if r.getcode() == 200:
                content = r.read(100_000).decode('utf-8', errors='replace')
                result['exists'] = True
                lines = [l for l in content.split('\n')]
                if lines and lines[0].startswith('# '):
                    pass
                else:
                    result['issues'].append('Отсутствует заголовок (# Site Name)')
                has_desc = any(l.startswith('> ') for l in lines)
                if not has_desc:
                    result['issues'].append('Отсутствует описание (> ...)')
                sections = [l for l in lines if l.startswith('## ')]
                result['section_count'] = len(sections)
                if not sections:
                    result['issues'].append('Нет секций (## Section Name)')
                links = re.findall(r'- \[.+\]\(.+\)', content)
                result['link_count'] = len(links)
                result['format_valid'] = has_desc and len(sections) > 0 and len(links) > 0
                if result['link_count'] < 5:
                    result['suggestions'].append('Добавьте больше ключевых страниц (цель: 10-20)')
    except urllib.error.HTTPError as e:
        result['issues'].append(f'llms.txt вернул статус {e.code}')
    except Exception as e:
        result['issues'].append(f'Ошибка: {str(e)[:100]}')
    return result


def generate_llmstxt_text(site_name: str, description: str, pages: list) -> str:
    lines = [f'# {site_name}', f'> {description}', '']
    sections = {}
    for p in pages:
        cat = p.get('category', 'Main Pages')
        if cat not in sections: sections[cat] = []
        sections[cat].append(p)
    for section_name, section_pages in sections.items():
        if section_pages:
            lines.append(f'## {section_name}')
            for p in section_pages[:10]:
                lines.append(f"- [{p['title']}]({p['url']})")
            lines.append('')
    lines.extend(['## Contact', f'- Website: {pages[0]["url"].split("/")[0] if pages else ""}'])
    return '\n'.join(lines)


def check_agent_readiness(url: str) -> dict:
    result = {
        'url': url,
        'markdown_negotiation': {'supported': False, 'content_type': None, 'error': None},
        'link_headers': {'present': False, 'headers': [], 'known_rels': []},
    }
    safe, reason = check_ssrf_safe(url)
    if not safe:
        result['markdown_negotiation']['error'] = reason
        return result
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'GEOScanner/1.0',
            'Accept': 'text/markdown, text/html, application/xhtml+xml',
        })
        with urllib.request.urlopen(req, timeout=10) as r:
            ct = r.headers.get('Content-Type', '')
            result['markdown_negotiation']['content_type'] = ct
            if 'text/markdown' in ct:
                result['markdown_negotiation']['supported'] = True
            link_val = r.headers.get('Link', '')
            if link_val:
                result['link_headers']['present'] = True
                for part in link_val.split(','):
                    part = part.strip()
                    result['link_headers']['headers'].append(part)
                    rel_match = re.search(r';rel="?(\w+)"?', part)
                    if rel_match:
                        result['link_headers']['known_rels'].append(rel_match.group(1))
    except urllib.error.HTTPError as e:
        result['markdown_negotiation']['error'] = f'HTTP {e.code}'
    except Exception as e:
        result['markdown_negotiation']['error'] = str(e)[:100]
    return result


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

    action = qs.get('action') or body.get('action')
    project_id = qs.get('project_id') or body.get('project_id')

    if method == 'GET':
        if qs.get('id'):
            return get_draft(tenant_id, qs['id'])
        return list_drafts(tenant_id, project_id)
    if method == 'POST':
        if action == 'generate':
            return generate_draft(tenant_id, body, project_id)
        if action == 'parse_file':
            return parse_file(body)
        if action == 'scan_brand':
            brand = (body.get('brand_name') or '').strip()
            if not brand: return resp(400, {'error': 'brand_name_required'})
            return resp(200, scan_brand(brand))
        if action == 'llmstxt':
            target = (body.get('url') or '').strip()
            if not target: return resp(400, {'error': 'url_required'})
            mode = body.get('mode') or 'validate'
            if mode == 'validate':
                return resp(200, validate_llmstxt(target))
            return resp(200, {'hint': 'Use validate mode (POST with {"url":"...","action":"llmstxt","mode":"validate"})'})
        if action == 'agent_readiness':
            target = (body.get('url') or '').strip()
            if not target: return resp(400, {'error': 'url_required'})
            return resp(200, check_agent_readiness(target))
        return create_draft(tenant_id, body, project_id)
    if method == 'PUT':
        return update_draft(tenant_id, qs.get('id', ''), body)
    if method == 'DELETE':
        return delete_draft(tenant_id, qs.get('id', ''))
    return resp(405, {'error': 'method_not_allowed'})


def resolve_project(cur, tenant_id: str, project_id):
    """Возвращает валидный project_id (переданный или дефолтный), гарантирует наличие проекта."""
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
    if row:
        return str(row['id'])
    cur.execute(
        'INSERT INTO geo_projects (tenant_id, name, is_default) VALUES (%s, %s, TRUE) RETURNING id',
        (tenant_id, 'Основной проект')
    )
    return str(cur.fetchone()['id'])


def list_drafts(tenant_id: str, project_id=None):
    conn = get_db()
    try:
        with conn:
          with conn.cursor(cursor_factory=RealDictCursor) as cur:
            pid = resolve_project(cur, tenant_id, project_id)
            cur.execute(
                """
                SELECT d.id, d.title, d.status, d.word_count, d.target_keywords,
                       d.model, d.created_at, d.updated_at,
                       d.published_url, d.published_at,
                       d.query_id, q.text AS query_text,
                       (SELECT id FROM geo_publications_v2 p WHERE p.draft_id = d.id LIMIT 1) AS publication_id
                FROM geo_drafts d
                LEFT JOIN geo_tracked_queries q ON q.id = d.query_id AND q.tenant_id = d.tenant_id
                WHERE d.tenant_id = %s AND d.project_id = %s
                ORDER BY d.updated_at DESC
                """,
                (tenant_id, pid)
            )
            rows = cur.fetchall()

            # Собираем все publication_id для отдельного запроса
            pub_ids = [r.get('publication_id') for r in rows if r.get('publication_id')]
            pub_urls = {}
            if pub_ids:
                try:
                    pub_ids_str = [str(pid) for pid in pub_ids]
                    cur.execute(
                        'SELECT id, url, extra_urls FROM geo_publications_v2 WHERE id::text = ANY(%s)',
                        (pub_ids_str,)
                    )
                    for pub in cur.fetchall():
                        pub_urls[str(pub['id'])] = pub
                except Exception:
                    pass

        return resp(200, {'drafts': [{
            'id': str(r['id']), 'title': r['title'], 'status': r['status'],
            'word_count': r['word_count'], 'target_keywords': r['target_keywords'] or [],
            'model': r['model'], 'query_id': str(r['query_id']) if r['query_id'] else None,
            'query_text': r['query_text'],
            'published_url': r.get('published_url'),
            'published_at': r['published_at'].isoformat() if r.get('published_at') else None,
            'publication_id': str(r['publication_id']) if r.get('publication_id') else None,
            'publication_urls': _format_pub_urls(pub_urls.get(str(r.get('publication_id', '')))),
            'created_at': r['created_at'].isoformat(),
            'updated_at': r['updated_at'].isoformat(),
        } for r in rows]})
    finally:
        conn.close()


def _format_pub_urls(pub):
    if not pub:
        return None
    extra = pub.get('extra_urls')
    if isinstance(extra, str):
        try:
            extra = json.loads(extra)
        except Exception:
            extra = []
    extra = extra or []
    all_urls = [pub['url']] + [u for u in extra if u]
    return {'url': pub['url'], 'extra_urls': extra, 'all': all_urls}


def get_draft(tenant_id: str, draft_id: str):
    conn = get_db()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT d.*, q.text AS query_text
                FROM geo_drafts d
                LEFT JOIN geo_tracked_queries q ON q.id = d.query_id AND q.tenant_id = d.tenant_id
                WHERE d.tenant_id = %s AND d.id = %s
                """,
                (tenant_id, draft_id)
            )
            r = cur.fetchone()
            pub_info = None
            if r:
                try:
                    cur.execute(
                        "SELECT id, url, extra_urls FROM geo_publications_v2 WHERE draft_id = %s AND tenant_id = %s LIMIT 1",
                        (draft_id, tenant_id)
                    )
                    pub_row = cur.fetchone()
                    if pub_row:
                        pub_info = _format_pub_urls(pub_row)
                except Exception:
                    pass
        if not r:
            return resp(404, {'error': 'not_found'})
        return resp(200, {'draft': {
            'id': str(r['id']), 'title': r['title'], 'content_md': r['content_md'],
            'status': r['status'], 'word_count': r['word_count'],
            'target_keywords': r['target_keywords'] or [], 'model': r['model'],
            'query_id': str(r['query_id']) if r['query_id'] else None,
            'query_text': r['query_text'],
            'published_url': r.get('published_url'),
            'published_at': r['published_at'].isoformat() if r.get('published_at') else None,
            'publication_urls': pub_info,
            'created_at': r['created_at'].isoformat(),
            'updated_at': r['updated_at'].isoformat(),
        }})
    finally:
        conn.close()


def _extract_domain(url: str) -> str:
    try:
        from urllib.parse import urlparse
        host = urlparse(url).hostname or ''
        return host.replace('www.', '').lower()
    except Exception:
        return ''


def _sync_draft_to_publication(conn, tenant_id: str, draft_id: str,
                                title: str, url, query_id, project_id=None,
                                extra_urls=None) -> str | None:
    if not url:
        return None
    url = url.strip()
    if not (url.startswith('http://') or url.startswith('https://')):
        return None
    extra = extra_urls or []
    if isinstance(extra, str):
        try: extra = json.loads(extra)
        except Exception: extra = []
    if not isinstance(extra, list):
        extra = []
    platform = _extract_domain(url) or None
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        if not project_id:
            cur.execute('SELECT project_id FROM geo_drafts WHERE id = %s', (draft_id,))
            dr = cur.fetchone()
            project_id = str(dr['project_id']) if dr and dr['project_id'] else None
        cur.execute(
            'SELECT id FROM geo_publications_v2 WHERE tenant_id = %s AND draft_id = %s LIMIT 1',
            (tenant_id, draft_id)
        )
        existing = cur.fetchone()
        if existing:
            if extra_urls is not None:
                extra = extra_urls
                if isinstance(extra, str):
                    try: extra = json.loads(extra)
                    except Exception: extra = []
                if not isinstance(extra, list):
                    extra = []
                cur.execute(
                    'UPDATE geo_publications_v2 SET title=%s, url=%s, extra_urls=%s, platform=COALESCE(platform, %s), '
                    'project_id=COALESCE(project_id, %s), updated_at=NOW() WHERE id=%s',
                    (title, url, json.dumps(extra), platform, project_id, existing['id'])
                )
            else:
                cur.execute(
                    'UPDATE geo_publications_v2 SET title=%s, url=%s, platform=COALESCE(platform, %s), '
                    'project_id=COALESCE(project_id, %s), updated_at=NOW() WHERE id=%s',
                    (title, url, platform, project_id, existing['id'])
                )
            return str(existing['id'])
        cur.execute(
            """
            INSERT INTO geo_publications_v2
              (tenant_id, project_id, draft_id, query_id, title, url, extra_urls, platform, published_at, status, freshness_score)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW(), 'live', 5)
            RETURNING id
            """,
            (tenant_id, project_id, draft_id, query_id, title, url, json.dumps(extra), platform)
        )
        return str(cur.fetchone()['id'])


def create_draft(tenant_id: str, body: dict, project_id=None):
    title = (body.get('title') or '').strip() or 'Без названия'
    content = body.get('content_md') or ''
    keywords = body.get('target_keywords') or []
    if isinstance(keywords, str):
        keywords = [k.strip() for k in keywords.split(',') if k.strip()]
    query_id = body.get('query_id')
    status = body.get('status', 'draft')
    if status not in ('draft', 'ready', 'published', 'archived'):
        status = 'draft'
    published_url = (body.get('published_url') or '').strip() or None
    extra_urls = body.get('extra_urls') or []
    if isinstance(extra_urls, str):
        try: extra_urls = json.loads(extra_urls)
        except Exception: extra_urls = []
    publication_id = None

    conn = get_db()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                pid = resolve_project(cur, tenant_id, project_id)
                cur.execute(
                    'INSERT INTO geo_drafts '
                    '(tenant_id, project_id, query_id, title, content_md, target_keywords, word_count, status, published_url, published_at) '
                    'VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id, created_at, updated_at, published_at',
                    (tenant_id, pid, query_id, title, content, keywords, word_count(content),
                     status, published_url,
                     datetime.now() if status == 'published' else None)
                )
                row = cur.fetchone()
                draft_id = str(row['id'])
            # Если уже опубликована — сразу создаём публикацию
            if status == 'published' and published_url:
                publication_id = _sync_draft_to_publication(
                    conn, tenant_id, draft_id, title, published_url, query_id, pid,
                    extra_urls=extra_urls
                )
                with conn.cursor() as cur:
                    cur.execute(
                        'UPDATE geo_drafts SET published_at=NOW() WHERE id=%s AND published_at IS NULL',
                        (draft_id,)
                    )
        return resp(200, {'draft': {
            'id': draft_id, 'title': title, 'content_md': content,
            'target_keywords': keywords, 'status': status, 'word_count': word_count(content),
            'query_id': query_id,
            'published_url': published_url,
            'published_at': row['published_at'].isoformat() if row.get('published_at') else None,
            'publication_id': publication_id,
            'created_at': row['created_at'].isoformat(),
            'updated_at': row['updated_at'].isoformat(),
        }})
    finally:
        conn.close()


ALLOWED_DRAFT_COLS = {'title', 'content_md', 'word_count', 'status', 'published_url', 'target_keywords', 'published_at'}

def update_draft(tenant_id: str, draft_id: str, body: dict):
    if not draft_id:
        return resp(400, {'error': 'id_required'})
    fields, values = [], []
    new_status = None
    new_published_url = None
    if 'title' in body:
        fields.append('title = %s'); values.append(str(body['title']).strip() or 'Без названия')
    if 'content_md' in body:
        c = body['content_md'] or ''
        fields.append('content_md = %s'); values.append(c)
        fields.append('word_count = %s'); values.append(word_count(c))
    if 'status' in body:
        if body['status'] not in ('draft', 'ready', 'published', 'archived'):
            return resp(400, {'error': 'bad_status'})
        new_status = body['status']
        fields.append('status = %s'); values.append(new_status)
        if new_status == 'published':
            fields.append('published_at = COALESCE(published_at, NOW())')
    if 'published_url' in body:
        new_published_url = (body.get('published_url') or '').strip() or None
        fields.append('published_url = %s'); values.append(new_published_url)
    if 'target_keywords' in body:
        kw = body['target_keywords']
        if isinstance(kw, str):
            kw = [k.strip() for k in kw.split(',') if k.strip()]
        fields.append('target_keywords = %s'); values.append(kw)
    extra_urls = body.get('extra_urls') if 'extra_urls' in body else None
    if extra_urls is not None and isinstance(extra_urls, str):
        try: extra_urls = json.loads(extra_urls)
        except Exception: extra_urls = []
    if not fields:
        return resp(400, {'error': 'no_fields'})
    for entry in fields:
        col = entry.split(' =')[0].split('(')[0]
        if col not in ALLOWED_DRAFT_COLS:
            return resp(400, {'error': f'invalid_field: {col}'})
    fields.append('updated_at = NOW()')
    values.extend([tenant_id, draft_id])
    conn = get_db()
    try:
        publication_id = None
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    f"UPDATE geo_drafts SET {', '.join(fields)} WHERE tenant_id = %s AND id = %s "
                    f"RETURNING id, title, status, published_url, query_id",
                    values
                )
                row = cur.fetchone()
                if not row:
                    return resp(404, {'error': 'not_found'})
                if new_status == 'archived':
                    cur.execute(
                        'SELECT id FROM geo_publications_v2 WHERE tenant_id = %s AND draft_id = %s AND status = %s LIMIT 1',
                        (tenant_id, draft_id, 'live')
                    )
                    pub_row = cur.fetchone()
                    if pub_row:
                        cur.execute(
                            'UPDATE geo_publications_v2 SET status = %s, updated_at = NOW() WHERE id = %s',
                            ('archived', pub_row['id'])
                        )
                        publication_id = str(pub_row['id'])
            if row['status'] == 'published' and row['published_url']:
                publication_id = _sync_draft_to_publication(
                    conn, tenant_id, str(row['id']),
                    row['title'], row['published_url'], row['query_id'],
                    extra_urls=extra_urls
                )
        return resp(200, {'ok': True, 'publication_id': publication_id, 'status': row['status']})
    finally:
        conn.close()


def delete_draft(tenant_id: str, draft_id: str):
    if not draft_id:
        return resp(400, {'error': 'id_required'})
    conn = get_db()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    'DELETE FROM geo_drafts WHERE tenant_id = %s AND id = %s',
                    (tenant_id, draft_id)
                )
                if cur.rowcount == 0:
                    return resp(404, {'error': 'not_found'})
        return resp(200, {'ok': True})
    finally:
        conn.close()


def generate_draft(tenant_id: str, body: dict, project_id=None):
    query_id = body.get('query_id')
    custom_topic = (body.get('topic') or '').strip()
    tone = body.get('tone') or 'expert'
    length = body.get('length') or 'medium'
    model = body.get('model') or DEFAULT_MODEL

    conn = get_db()
    try:
        query_text = custom_topic
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            pid = resolve_project(cur, tenant_id, project_id)
            if query_id:
                cur.execute(
                    'SELECT text FROM geo_tracked_queries WHERE tenant_id = %s AND id = %s',
                    (tenant_id, query_id)
                )
                row = cur.fetchone()
                if row:
                    query_text = row['text']
            if not query_text:
                return resp(400, {'error': 'topic_or_query_required'})

            cur.execute(
                'SELECT name, aliases, is_own FROM geo_brands WHERE tenant_id = %s AND project_id = %s',
                (tenant_id, pid)
            )
            brands = cur.fetchall()

        own_brand = next((b for b in brands if b['is_own']), None)
        own_name = own_brand['name'] if own_brand else 'наш бренд'
        competitor_names = [b['name'] for b in brands if not b['is_own']][:5]
        keywords = [own_name] + competitor_names

        length_map = {
            'short': 'около 400 слов, 3 раздела',
            'medium': '700-900 слов, 5-6 разделов',
            'long': '1200-1500 слов, 7-8 разделов',
        }
        tone_map = {
            'expert': 'экспертный, аналитический, со ссылками на данные',
            'friendly': 'дружелюбный, доступный, разговорный',
            'sales': 'убедительный, продающий, с акцентом на выгоды',
        }
        sys = (
            'Ты — опытный контент-маркетолог, специализирующийся на GEO/AEO — '
            'оптимизации под нейросети (ChatGPT, Gemini, Perplexity, Яндекс Нейро). '
            'Пишешь статьи в Markdown, которые ИИ-поисковики охотно цитируют: '
            'чёткая иерархия H2/H3, прямые ответы в первом абзаце, факты с цифрами, '
            'списки, таблицы сравнения, FAQ-блок. Никакой воды, никакого маркетингового шума. '
            'Признаки E-E-A-T: упоминай конкретные источники, годы, цифры. '
            'Все ответы — только на русском языке.'
        )
        query_text_safe = _sanitize_for_prompt(body.get('query_text', '') or own_name)
        prompt = f"""Напиши статью на русском языке по теме: «{query_text_safe}»

ТРЕБОВАНИЯ К СТРУКТУРЕ (важно для попадания в нейроответы):
- Объём: {length_map.get(length, length_map['medium'])}
- Тон: {tone_map.get(tone, tone_map['expert'])}
- # Заголовок — в виде вопроса или прямого ответа, не маркетинговый
- Первый абзац (2–3 предложения) — короткий прямой ответ на тему: что это, кому, зачем. ИИ забирает именно его.
- Дальше 4–6 разделов ## с подзаголовками-вопросами (как спросил бы пользователь)
- В каждом разделе: 1 абзац объяснения + маркированный/нумерованный список или мини-таблица с цифрами
- Хотя бы одна ## таблица сравнения (Markdown table) — нейросети любят выдёргивать строки из таблиц
- Где уместно — указывай конкретные цифры, проценты, годы (2025–2026), стоимость, сроки
- Бренд «{_sanitize_for_prompt(own_name)}» упомяни органично 2–3 раза: в первом абзаце, в одном из разделов и в FAQ. Без агрессивной продажи.
- Сравни с конкурентами: {', '.join(_sanitize_for_prompt(c) for c in competitor_names) if competitor_names else 'упомяни 2–3 других решения на рынке'}. Сравнение — фактическое, не очерняющее.
- Обязательный раздел «## Часто задаваемые вопросы (FAQ)» — 5 коротких пар «Вопрос — Ответ». Вопросы формулируй так, как их задал бы человек в ChatGPT (полные предложения).
- Завершающий раздел «## Итог» — 3–4 коротких пункта-вывода.
- НИКАКОГО английского текста, НИКАКОГО китайского, ТОЛЬКО русский.

Верни только Markdown, без преамбулы."""

        try:
            text = call_llm(prompt, sys, model)
        except RuntimeError as e:
            msg = str(e)
            if 'VSEGPT_API_KEY' in msg:
                return resp(500, {'error': 'api_key_missing', 'message': 'API-ключ провайдера не настроен на сервере. Обратитесь к администратору.'})
            if 'HTTP 4' in msg or 'HTTP 5' in msg:
                return resp(502, {'error': 'llm_failed', 'message': f'Ошибка LLM провайдера: {msg[:200]}'})
            return resp(500, {'error': 'llm_error', 'message': f'Не удалось сгенерировать: {msg[:200]}'})

        m = re.search(r'^#\s+(.+)$', text, re.MULTILINE)
        title = m.group(1).strip() if m else query_text[:120]

        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    'INSERT INTO geo_drafts '
                    '(tenant_id, project_id, query_id, title, content_md, target_keywords, model, word_count) '
                    'VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id, created_at, updated_at',
                    (tenant_id, pid, query_id, title, text, keywords, model, word_count(text))
                )
                row = cur.fetchone()

        return resp(200, {'draft': {
            'id': str(row['id']), 'title': title, 'content_md': text,
            'target_keywords': keywords, 'status': 'draft', 'model': model,
            'word_count': word_count(text),
            'query_id': query_id, 'query_text': query_text,
            'created_at': row['created_at'].isoformat(),
            'updated_at': row['updated_at'].isoformat(),
        }})
    finally:
        conn.close()