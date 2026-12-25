"""AI generation services: VseGPT, Gemini, OpenRouter prompter, and new features."""
import json
import os
import base64
import time
import urllib.request
import urllib.error
from neuro_config import MODELS, DEFAULT_MODEL, ASPECT_RATIOS, VSEGPT_KEY, GEMINI_KEY, OPENROUTER_KEY
from tg import download_url

_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'


def vsegpt_generate(model_key, prompt, photo_bytes=None, extra_photos=None,
                    cdn_urls=None, aspect_ratio=None, style_preset=None):
    if not VSEGPT_KEY:
        return None, 'API-ключ не настроен на сервере'

    model_info = MODELS.get(model_key, {})
    api_model = model_info.get('api_id', '')

    body = {
        'model': api_model,
        'prompt': prompt,
        'n': 1,
        'response_format': 'b64_json'
    }

    if aspect_ratio and aspect_ratio in ASPECT_RATIOS:
        body['size'] = ASPECT_RATIOS[aspect_ratio]['size']

    if style_preset:
        from neuro_config import STYLE_PRESETS
        preset = STYLE_PRESETS.get(style_preset)
        if preset and model_key in preset.get('models', []):
            body['style_prompt'] = preset['ru_prompt']

    if cdn_urls:
        body['image_url'] = cdn_urls[0]
        for i, curl in enumerate(cdn_urls[1:]):
            body[f'image{i + 2}_url'] = curl
    elif photo_bytes:
        b64 = base64.b64encode(photo_bytes).decode('utf-8')
        body['image_url'] = f'data:image/jpeg;base64,{b64}'
        if extra_photos:
            for i, extra_bytes in enumerate(extra_photos):
                b64_extra = base64.b64encode(extra_bytes).decode('utf-8')
                body[f'image{i + 2}_url'] = f'data:image/jpeg;base64,{b64_extra}'

    payload = json.dumps(body).encode('utf-8')

    max_retries = 2
    result = None
    last_err = None
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(
            'https://api.vsegpt.ru/v1/images/generations',
            data=payload,
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {VSEGPT_KEY}'
            },
            method='POST'
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                result = json.loads(resp.read().decode('utf-8'))
            break
        except urllib.error.HTTPError as e:
            err_body = e.read().decode('utf-8') if e.fp else ''
            if e.code == 429 and attempt < max_retries:
                time.sleep(3)
                continue
            if e.code == 422:
                detail = err_body[:300] if err_body else 'no body'
                print(f'[VseGPT 422] model={api_model} prompt={prompt[:80]}... body={detail}', flush=True)
                return None, f'Модель отклонила запрос. {detail}'
            return None, f'Ошибка генерации {e.code}: {err_body[:200]}'
        except Exception as e:
            err_str = str(e).lower()
            last_err = str(e)
            if 'timed out' in err_str or 'timeout' in err_str:
                if attempt < max_retries:
                    time.sleep(3)
                    continue
                return None, 'Таймаут: нейросеть не ответила. Попробуйте ещё раз или выберите другую модель.'
            if attempt < max_retries:
                time.sleep(2)
                continue
            return None, f'Ошибка соединения: {last_err[:100]}'

    if result is None:
        return None, f'Ошибка соединения после {max_retries+1} попыток'

    def _extract_image_from_item(item):
        if not isinstance(item, dict):
            return None
        for field in ('b64_json', 'base64', 'b64', 'image', 'data', 'result',
                      'generated_image', 'image_url', 'url'):
            val = item.get(field)
            if not val or not isinstance(val, str):
                continue
            if val.startswith('http://') or val.startswith('https://'):
                img_data = download_url(val)
                if img_data:
                    return img_data
                continue
            if len(val) > 100:
                try:
                    return base64.b64decode(val)
                except Exception:
                    continue
        return None

    data_list = None
    for data_key in ('data', 'images', 'results', 'output', 'generated_images', 'generations'):
        raw = result.get(data_key)
        if isinstance(raw, list) and len(raw) > 0:
            data_list = raw
            break
        if isinstance(raw, dict) and len(raw) > 0:
            data_list = [raw]
            break

    if data_list:
        for item in data_list:
            img = _extract_image_from_item(item)
            if img:
                return img, None

    img = _extract_image_from_item(result)
    if img:
        return img, None

    return None, 'Модель не вернула изображение. Попробуйте другой промпт или модель.'


def gemini_generate(prompt, photo_bytes=None):
    if not GEMINI_KEY:
        return None, 'GEMINI_API_KEY не настроен'

    parts = []
    if photo_bytes:
        parts.append({
            'inlineData': {
                'mimeType': 'image/jpeg',
                'data': base64.b64encode(photo_bytes).decode('utf-8')
            }
        })
    parts.append({'text': prompt})

    payload = json.dumps({
        'contents': [{'parts': parts}],
        'generationConfig': {
            'responseModalities': ['TEXT', 'IMAGE']
        }
    }).encode('utf-8')

    model_id = 'gemini-2.5-flash-image'
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={GEMINI_KEY}'
    req = urllib.request.Request(url, data=payload, headers={'Content-Type': 'application/json'})

    try:
        with urllib.request.urlopen(req, timeout=24) as resp:
            result = json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode('utf-8') if e.fp else ''
        return None, f'Gemini API ошибка {e.code}: {err_body[:200]}'
    except Exception as e:
        err_str = str(e).lower()
        if 'timed out' in err_str or 'timeout' in err_str:
            return None, 'TIMEOUT'
        return None, f'Ошибка соединения: {str(e)[:100]}'

    candidates = result.get('candidates', [])
    if not candidates:
        block = result.get('promptFeedback', {}).get('blockReason', '')
        if block:
            return None, f'Запрос заблокирован: {block}. Попробуйте другой промпт.'
        return None, 'Пустой ответ от Gemini. Попробуйте другой промпт.'

    content_parts = candidates[0].get('content', {}).get('parts', [])
    for part in content_parts:
        if 'inlineData' in part:
            return base64.b64decode(part['inlineData']['data']), None

    texts = [p.get('text', '') for p in content_parts if 'text' in p]
    return None, 'Модель не вернула изображение. ' + (' '.join(texts))[:200]


def generate_image(model_key, prompt, photo_bytes=None, extra_photos=None,
                   cdn_urls=None, aspect_ratio=None, style_preset=None):
    model_info = MODELS.get(model_key)
    if not model_info:
        return None, f'Неизвестная модель: {model_key}'

    if model_info['provider'] == 'gemini':
        return gemini_generate(prompt, photo_bytes)
    else:
        return vsegpt_generate(model_key, prompt, photo_bytes,
                               extra_photos=extra_photos, cdn_urls=cdn_urls,
                               aspect_ratio=aspect_ratio, style_preset=style_preset)


def generate_variation(model_key, prompt, photo_bytes, aspect_ratio=None, style_preset=None):
    """Generate a variation of the input image."""
    return vsegpt_generate(model_key, prompt, photo_bytes=photo_bytes,
                           aspect_ratio=aspect_ratio, style_preset=style_preset)


def upscale_image(model_key, photo_bytes):
    """Upscale the input image using the model's capabilities."""
    upscale_prompt = (
        "Увеличь разрешение этого изображения до максимума. "
        "Повысь детализацию, сделай края чёткими, улучши текстуры. "
        "Сохрани ту же композицию, цвета и содержание. "
        "Максимальное качество, 4x upscale, фотореализм, чёткий фокус"
    )
    return vsegpt_generate(model_key, upscale_prompt, photo_bytes=photo_bytes,
                           aspect_ratio='square')


def inpaint_image(model_key, photo_bytes, mask_prompt):
    """Inpaint/replace parts of the image based on the mask prompt."""
    enhanced_prompt = f"{mask_prompt}, плавно смешай с окружением, согласуй освещение и цвета, фотореалистично"
    return vsegpt_generate(model_key, enhanced_prompt, photo_bytes=photo_bytes)


def _vsegpt_chat_completion(messages, temperature=0.3, max_tokens=500):
    """Make a chat completion call to VseGPT API. Returns (text, error)."""
    payload = json.dumps({
        'model': 'openai/gpt-4o-mini',
        'messages': messages,
        'max_tokens': max_tokens,
        'temperature': temperature
    }).encode('utf-8')

    req = urllib.request.Request(
        'https://api.vsegpt.ru/v1/chat/completions',
        data=payload,
        headers={
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {VSEGPT_KEY}',
            'User-Agent': _UA
        },
        method='POST'
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        err_body = e.read().decode('utf-8') if e.fp else ''
        return None, f'AI ошибка {e.code}: {err_body[:200]}'
    except Exception as e:
        return None, f'Ошибка AI: {str(e)[:100]}'

    choices = result.get('choices', [])
    if not choices:
        err_msg = result.get('error', {}).get('message', '')
        if err_msg:
            return None, f'AI ошибка: {err_msg[:200]}'
        return None, 'AI не вернул ответ. Попробуйте ещё раз.'

    content = (choices[0].get('message', {}).get('content') or '').strip()
    if not content:
        reasoning = (choices[0].get('message', {}).get('reasoning') or '').strip()
        if reasoning:
            lines = [l.strip() for l in reasoning.split('\n') if l.strip()]
            for line in reversed(lines):
                clean = line.strip('"').strip("'").strip()
                if len(clean) > 15 and not clean.startswith(('We ', 'The ', 'According', 'So ', 'Rule')):
                    content = clean
                    break
            if not content and lines:
                content = lines[-1].strip('"').strip("'").strip()

    if not content:
        return None, 'Пустой ответ от AI. Попробуйте ещё раз.'

    return content, None


def openrouter_make_prompt(model_key, user_description, style_preset=None):
    """Generate an image generation prompt based on user description.
    Single-step generation in Russian with strict prompt-engineering instructions.
    """
    if not OPENROUTER_KEY:
        return None, 'OPENROUTER_API_KEY не настроен'

    model_info = MODELS.get(model_key, MODELS[DEFAULT_MODEL])
    style_note = ''
    if style_preset:
        from neuro_config import STYLE_PRESETS
        preset = STYLE_PRESETS.get(style_preset)
        if preset:
            style_note = f'\nСтиль: {preset["ru_prompt"]}'

    system_prompt = (
        'ТЫ — ПРОМПТ-ИНЖЕНЕР ДЛЯ НЕЙРОСЕТЕЙ ГЕНЕРАЦИИ ИЗОБРАЖЕНИЙ.\n'
        f'Модель: {model_info["name"]}\n'
        'Твоя ЕДИНСТВЕННАЯ задача: по описанию пользователя составить промпт для нейросети.\n\n'
        'ВАЖНО: НИКОГДА не отвечай на вопросы пользователя. НИКОГДА не объясняй. НИКОГДА не веди диалог.\n'
        'Даже если пользователь спрашивает «что ты умеешь», «напиши стих», «привет» — '
        'ты всё равно должен выдать промпт для генерации изображения.\n\n'
        'Промпт должен быть на русском языке, 30-300 символов.\n'
        'Опиши: объект, окружение, освещение, цвета, настроение, стиль, ракурс, качество.\n'
        'Не используй кавычки. Только текст промпта, без пояснений.'
        f'{style_note}'
    )

    messages = [
        {'role': 'system', 'content': system_prompt},
        {'role': 'user', 'content': user_description}
    ]

    prompt, err = _vsegpt_chat_completion(messages, temperature=0.5, max_tokens=400)
    if err:
        return None, err
    if not prompt:
        return None, 'AI не смог составить промпт. Попробуйте ещё раз.'

    return prompt, None
