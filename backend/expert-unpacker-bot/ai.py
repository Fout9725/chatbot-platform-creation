import json
import re
import urllib.request
from exp_config import VSEGPT_API_KEY, SYSTEM_PROMPT

_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'


def clean_markdown(text):
    if not text:
        return None
    text = re.sub(r'#{1,6}\s*', '', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'__(.+?)__', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'_(.+?)_', r'\1', text)
    text = re.sub(r'```[\s\S]*?```', '', text)
    text = re.sub(r'`(.+?)`', r'\1', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def generate_unpacking(answers_text):
    if not VSEGPT_API_KEY:
        return None, 'VSEGPT_API_KEY не настроен'

    url = 'https://api.vsegpt.ru/v1/chat/completions'
    payload = {
        'model': 'deepseek/deepseek-chat-3.1-alt-fast',
        'messages': [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {'role': 'user', 'content':
                f'Вот ответы эксперта на 17 вопросов распаковки:\n\n{answers_text}\n\n'
                f'Создай полную профессиональную распаковку по всем 5 разделам структуры.'}
        ],
        'max_tokens': 50000,
        'temperature': 0.7,
        'stream': False
    }

    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        url, data=data,
        headers={
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {VSEGPT_API_KEY}',
            'User-Agent': _UA
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=290) as resp:
            raw = resp.read()
            result = json.loads(raw)
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', errors='replace')
        return None, f'HTTP {e.code}: {body[:300]}'
    except Exception as e:
        return None, str(e)

    if 'error' in result:
        return None, str(result['error'])

    choices = result.get('choices', [])
    if not choices:
        return None, 'Нет вариантов ответа от модели'

    message = choices[0].get('message', {})
    finish_reason = choices[0].get('finish_reason', '')
    content = message.get('content')

    if not content:
        for field in ('reasoning', 'reasoning_content'):
            val = message.get(field)
            if val and isinstance(val, str) and len(val) > 100:
                content = val
                break

    if not content and message.get('reasoning_details'):
        details = message['reasoning_details']
        if isinstance(details, list):
            parts = []
            for d in details:
                if isinstance(d, dict):
                    parts.append(d.get('content', ''))
                else:
                    parts.append(str(d))
            content = '\n'.join(p for p in parts if p)
        elif isinstance(details, str):
            content = details
        if content and len(content) <= 100:
            content = None

    if not content:
        return None, f'Модель вернула пустой ответ (finish_reason={finish_reason})'

    return clean_markdown(content), None
