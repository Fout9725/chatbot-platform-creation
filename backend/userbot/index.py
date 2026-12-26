"""Универсальный обработчик пользовательских Telegram-ботов платформы.

Инцидент 18.10.2026 (бот #16 «Навигатор по рутине» молчал):
  * connect-флоу ставил webhook на /api/telegram-webhook, который умеет только
    connect/disconnect и апдейты НЕ обрабатывает — сообщения пользователей
    отбрасывались/висели (pending_update_count=4, «Connection timed out»);
  * общий поллер про пользовательских ботов вообще не знал (только 3 системных).

Решение: доставка через long-polling в общем поллере (poll_all_bots.py):
  * токены берутся из таблицы `bots` (user_id IS NOT NULL, status='active');
  * при регистрации бота поллер снимает webhook (deleteWebhook), иначе Telegram
    отвечает на getUpdates «409 Conflict: can't use getUpdates method while
    webhook is active»;
  * каждый апдейт приходит сюда Lambda-событием:
        event['body']    = update JSON (как от Telegram)
        event['userbot'] = {'bot_id': N, 'token': '...', 'proxy': 'https://...'}

Порядок обработки сообщения:
  1) первое исходящее сообщение в чат — СНАЧАЛА приветствие (welcomeMessage),
     чтобы бот «написал первым», даже если до этого молчал и у пользователя
     накопились неотвеченные сообщения;
  2) /start, /help — приветствие;
  3) триггеры сценариев (trigger / keywords / command у узла сценария);
  4) обучающие пары bot_training_data (вопрос -> ответ), сначала свои, затем демо;
  5) иначе LLM (shared.llm.call_llm) с персонажем бота, базой знаний
     (bot_training_data + knowledge_sources) и историей диалога.

Обратная связь для владельца: все входящие/исходящие пишутся в bot_messages
(на них смотрят статистика ЛК и история).
"""
from __future__ import annotations

import base64
import io
import json
import logging
import os
import re
import ssl
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

try:
    import psycopg2
except ImportError:  # pragma: no cover
    psycopg2 = None

_HERE = Path(__file__).resolve().parent
_BACKEND = _HERE.parent

# --- логирование: свой файл (сервис nssm/systemd) + поток в общий лог поллера ---
log = logging.getLogger('userbot')
if not log.handlers:
    log.setLevel(logging.INFO)
    try:
        _fh = logging.FileHandler(str(_HERE / 'userbot.log'), encoding='utf-8')
        _fh.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
        log.addHandler(_fh)
    except Exception:
        pass
    _sh = logging.StreamHandler()
    _sh.setFormatter(logging.Formatter('[userbot] %(message)s'))
    log.addHandler(_sh)

PROXY = os.environ.get('TG_PROXY_URL', 'https://intellect-pro.online/tg-proxy')
_UA = 'Mozilla/5.0'
_CTX = ssl.create_default_context()
_MAX_MSG = 3900       # лимит Telegram 4096 симв., режем с запасом
_KB_CAP = 6000        # сколько символов базы знаний подмешиваем в промпт
_HISTORY_LIMIT = 20
_DEFAULT_MODEL = 'openai/gpt-4o-mini'
# Модели, которые в этом процессе уже отвалились навсегда (например, отозванная у
# провайдера) — чтобы каждый ответ не начинался с повторного отказа.
_BAD_MODELS = set()

# --- Экономика тарифов (05.12.2026) ---
# Раньше платные тарифы были «безлимитными» в коде (лимит был только в
# advertised-таблице Pricing), а ai_model выбирал сам пользователь — один
# активный бот на GPT-4o-классе сжигал margin тарифа 990 ₽.
# Теперь: лимит ответов в месяц по тарифу владельца + дешёвые модели на
# free/optimal, дорогие — с «Премиума» (платный апгрейд модели).
_PLAN_MSG_LIMITS = {
    'free': int(os.environ.get('FREE_MSG_LIMIT', '500')),
    'optimal': int(os.environ.get('OPTIMAL_MSG_LIMIT', '5000')),
    # «Ограниченный» тариф (15.12.2026): почти полный доступ — все функции,
    # до 10 ботов, но только дешёвые/средние модели (см. _model_allowed).
    # Выдаётся вручную через plan_type='limited', в продаже нет.
    'limited': int(os.environ.get('LIMITED_MSG_LIMIT', '20000')),
    # 06.12.2026 (аудит): 100k → 7k — юнит-экономика Премиума была перевёрнута.
    'premium': int(os.environ.get('PREMIUM_MSG_LIMIT', '7000')),
    # Партнёрский — формально «безлимит», но с fair-use потолком 1 млн/мес
    # (защита от аномального расхода; аудит 05.12.2026).
    'partner': int(os.environ.get('PARTNER_MSG_LIMIT', '1000000')),
}
# Взвешенный fair-use потолок для premium/partner (07.12.2026, аудит:
# у Партнёрского 1 млн сообщений маржа уходила в минус на премиальных
# моделях). Лимит считается в «дешёвых эквивалентах»: ответ на дешёвой
# модели = 1, на премиальной = _PREMIUM_MODEL_WEIGHT. Покрывает только
# LLM-ответы (llm_model в bot_messages); сценарии/FAQ веса не имеют.
_PLAN_WEIGHT_LIMITS = {
    # «Ограниченный» (тестеры): mid-модели весят _MID_MODEL_WEIGHT=5,
    # потолок ~8000 mid-ответов/мес — защита от расхода на ручном тарифе.
    'limited': int(os.environ.get('LIMITED_FAIR_WEIGHT', '40000')),
    'premium': int(os.environ.get('PREMIUM_FAIR_WEIGHT', '9000')),
    'partner': int(os.environ.get('PARTNER_FAIR_WEIGHT', '23000')),
}
_PREMIUM_MODEL_WEIGHT = int(os.environ.get('PREMIUM_MODEL_WEIGHT', '13'))
_MID_MODEL_WEIGHT = int(os.environ.get('MID_MODEL_WEIGHT', '5'))
# Подстроки id модели, доступные на free/optimal. Остальные — premium+.
_CHEAP_MODEL_HINTS = ('glm-5.3-flash', 'deepseek', 'gpt-4o-mini', 'gpt-oss', ':free', 'flash')
# Кэш плана владельца (user_id -> plan_type); админы считаются partner.
_plan_cache = {}
# Уведомление о лимите — один раз на (bot_id, chat_id) за жизнь процесса,
# чтобы не спамить при каждом сообщении пользователя.
_limit_notified = set()

_PUNCT_RE = re.compile(r'[^\w\s]+', re.UNICODE)


# ---------------------------------------------------------------------------
# инфраструктура
# ---------------------------------------------------------------------------

def _db():
    if psycopg2 is None:
        raise RuntimeError('psycopg2 not available')
    conn = psycopg2.connect(os.environ['DATABASE_URL'], connect_timeout=5)
    conn.autocommit = True
    return conn


def _tg(method, token, proxy, payload=None, timeout=30):
    """Вызов Telegram API через proxy. Возвращает (result|None, error|None)."""
    url = f'{proxy}/bot{token}/{method}'
    data = json.dumps(payload or {}).encode('utf-8')
    req = urllib.request.Request(url, data=data,
        headers={'Content-Type': 'application/json', 'User-Agent': _UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as response:
            return json.loads(response.read().decode('utf-8')), None
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode('utf-8')), None
        except Exception:
            return None, f'Telegram API HTTP {e.code}'
    except Exception as e:
        return None, str(e)[:300]


def _tg_download(token, proxy, file_id, max_bytes=8 * 1024 * 1024):
    """Скачивает файл из Telegram (getFile → /file/bot<token>/<path> через proxy)."""
    try:
        res, err = _tg('getFile', token, proxy, {'file_id': file_id}, timeout=30)
        path = ((res or {}).get('result') or {}).get('file_path')
        if not path:
            log.warning('getFile failed: %s', err or res)
            return None
        url = f'{proxy}/file/bot{token}/{path}'
        req = urllib.request.Request(url, headers={'User-Agent': _UA})
        with urllib.request.urlopen(req, timeout=60, context=_CTX) as r:
            data = r.read(max_bytes + 1)
        return data if len(data) <= max_bytes else None
    except Exception as e:
        log.warning('tg download failed %s: %s', file_id, e)
        return None


def _send_document(token, proxy, chat_id, file_info, caption=''):
    """Отправка документа по публичному URL (Telegram сам скачает файл)."""
    url = 'https://intellect-pro.online' + file_info['url']
    result, err = _tg('sendDocument', token, proxy, {
        'chat_id': chat_id, 'document': url,
        'caption': (caption or file_info.get('name') or '')[:200]})
    if err or not (result or {}).get('ok'):
        log.error('sendDocument failed chat=%s: %s', chat_id,
                  err or (result or {}).get('description'))
        return False
    return True


def _send_text(token, proxy, chat_id, text):
    text = (text or '').strip()
    if not text:
        return False
    ok = True
    for i in range(0, len(text), _MAX_MSG):
        chunk = text[i:i + _MAX_MSG]
        result, err = _tg('sendMessage', token, proxy, {'chat_id': chat_id, 'text': chunk})
        if err or not (result or {}).get('ok'):
            desc = err or (result or {}).get('description') or 'unknown'
            log.error('sendMessage failed chat=%s: %s', chat_id, str(desc)[:300])
            ok = False
            break
    return ok


def _resp(code, payload, content_type='application/json'):
    return {'statusCode': code, 'headers': {'Content-Type': content_type},
            'body': json.dumps(payload, ensure_ascii=False, default=str)}


def _bot_manifest(bot_id, token=''):
    """PWA-манифест конкретного бота для установки на экран Домой (iPhone).
    start_url ведёт на /bot-app/<id>, чтобы приложение открывало именно этого
    бота, а не главную платформы. Токен из ссылки сохраняется."""
    if not bot_id:
        return _resp(400, {'error': 'bot_id required'}, 'application/manifest+json')
    conn = _db()
    try:
        bot = _bot_row(conn, bot_id)
    finally:
        conn.close()
    if not bot:
        return _resp(404, {'error': 'bot not found'}, 'application/manifest+json')
    name = (bot.get('name') or 'ИИ-бот').strip() or 'ИИ-бот'
    start = f'/bot-app/{bot_id}'
    bot_token = bot.get('web_token') or ''
    token_ok = not bot_token or token == bot_token
    if token and token_ok:
        start += '?k=' + urllib.parse.quote(token)
    # Имя бота не отдаём в манифест без секретной ссылки — защита от перебора ID.
    if not token_ok:
        name = 'ИИ-бот'
    manifest = {
        'name': name + ' — ИнтеллектПро',
        'short_name': name[:12],
        'start_url': start,
        'scope': f'/bot-app/{bot_id}',
        'display': 'standalone',
        'orientation': 'portrait-primary',
        'background_color': '#ffffff',
        'theme_color': '#ffffff',
        'lang': 'ru',
        'icons': [
            {'src': '/apple-touch-icon.png', 'sizes': '180x180', 'type': 'image/png'},
            {'src': '/logo.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
        ],
    }
    return _resp(200, manifest, 'application/manifest+json')


def _bot_info(bot_id, token=''):
    """Название и описание бота для шапки веб-приложения (/bot-app/<id>).
    Тот же секретный токен, что и у web_chat: если владелец задал web_token,
    без него бот не отдаёт данные."""
    if not bot_id:
        return _resp(400, {'ok': False, 'error': 'bot_id required'})
    conn = _db()
    try:
        bot = _bot_row(conn, bot_id)
    finally:
        conn.close()
    if not bot:
        return _resp(404, {'ok': False, 'error': 'Бот не найден'})
    name = (bot.get('name') or '').strip() or f'Бот #{bot_id}'
    bot_token = bot.get('web_token') or ''
    token_ok = not bot_token or token == bot_token
    # Имя — тоже приватное: без секретной ссылки отдаём только generic-название,
    # чтобы по bot_id нельзя было перечислять чужих ботов.
    if not token_ok:
        name = f'Бот #{bot_id}'
    return _resp(200, {
        'ok': True,
        'id': bot['id'],
        'name': name[:120],
        'description': ((bot.get('description') or '').strip()[:200] if token_ok else ''),
        'bot_type': bot.get('bot_type'),
    })


# ---------------------------------------------------------------------------
# данные бота
# ---------------------------------------------------------------------------

def _bot_row(conn, bot_id):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, name, description, scenarios, settings, user_id, bot_type, web_token "
            "FROM bots WHERE id = %s", (bot_id,))
        row = cur.fetchone()
    if not row:
        return None
    return {'id': row[0], 'name': row[1], 'description': row[2],
            'scenarios': row[3], 'settings': row[4], 'user_id': row[5],
            'bot_type': row[6] if len(row) > 6 else None,
            'web_token': row[7] if len(row) > 7 else None}


def _settings(bot):
    s = bot.get('settings')
    if isinstance(s, str):
        try:
            s = json.loads(s)
        except Exception:
            s = {}
    return s if isinstance(s, dict) else {}


def _owner_plan(conn, user_id):
    """Тариф владельца бота. NULL/нет записи -> 'free' (демо-боты без владельца
    получают дешёвые модели, но без месячного лимита — used всегда 0)."""
    if user_id is None:
        return 'free'
    key = str(user_id)
    plan = _plan_cache.get(key)
    if plan is not None:
        return plan
    plan = 'free'
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT plan_type, role FROM platform_users WHERE id = %s", (user_id,))
            row = cur.fetchone()
        if row:
            plan = str(row[0] or 'free').lower()
            if str(row[1] or '').lower() == 'admin':
                plan = 'partner'
    except Exception as e:
        log.warning('owner plan lookup failed: %s', e)
    _plan_cache[key] = plan
    return plan


def _month_msg_count(conn, user_id):
    """Входящие сообщения всех ботов владельца за текущий месяц (МСК).

    Считаем direction='in' — одно «сообщение» тарифа = один вопрос пользователя
    (вопрос + ответ = 1 сообщение, как в оферте)."""
    if user_id is None:
        return 0
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM bot_messages m "
                "JOIN bots b ON b.id = m.bot_id "
                "WHERE b.user_id = %s AND m.direction = 'in' "
                "AND m.created_at >= (date_trunc('month', NOW() AT TIME ZONE 'Europe/Moscow') - INTERVAL '3 hours')",
                (user_id,))
            return int((cur.fetchone() or [0])[0])
    except Exception as e:
        log.warning('month msg count failed: %s', e)
        return 0


# Тирная сетка моделей (15.12.2026) — каноническая в shared/model_tiers.py
# (общая с backend/assistants). id — канонические из llm_providers.
# Тариф -> максимальный тир: free/optimal=cheap, limited=mid, premium/partner=top.


def _model_tiers_mod():
    try:
        backend_dir = str(_BACKEND)
        if backend_dir not in sys.path:
            sys.path.append(backend_dir)
        from shared import model_tiers as mt  # noqa: WPS433
        return mt
    except Exception:
        return None


_TIER_RANK = {'cheap': 0, 'mid': 1, 'top': 2}
_PLAN_TIER_RANK = {'free': 0, 'optimal': 0, 'limited': 1, 'premium': 2, 'partner': 2}
# Fallback-таблица на случай, если shared недоступен (держать в синхроне
# с shared/model_tiers.py и src/config/aiModels.ts).
_MODEL_TIERS_FALLBACK = {
    'cheap': {'openai/gpt-4o-mini', 'z-ai/glm-5.3-flash', 'deepseek/deepseek-v4.1-flash',
              'ruapi:glm-5.3-flash', 'ruapi:deepseek-flash', 'claude-haiku-5.5',
              'ruapi:claude-haiku-5-5', 'gpt-6-luna'},
    'mid': {'deepseek/deepseek-v4-pro', 'openai/gpt-5.4-mini', 'google/gemini-3.5-flash',
            'google/gemini-3.5-flash-lite', 'z-ai/glm-5.3'},
    'top': {'anthropic/claude-sonnet-5', 'anthropic/claude-opus-4.8', 'openai/gpt-5.5',
            'openai/gpt-5.4', 'moonshotai/kimi-k3', 'qwen/qwen3.8-max', 'x-ai/grok-4.6',
            'sber/gigachat-2-pro', 'yandex/yandexgpt-5-pro', 'GigaChat/GigaChat-3-Pro',
            'yandex/aliceai-llm-flash'},
}


def _model_tier(model_id):
    """Тир модели: cheap/mid/top. Legacy-id без точного совпадения —
    cheap по _CHEAP_MODEL_HINTS, неизвестные — top (только premium+)."""
    mid = (model_id or '').strip()
    mt = _model_tiers_mod()
    tiers = mt.MODEL_TIERS if mt is not None else _MODEL_TIERS_FALLBACK
    for tier, ids in tiers.items():
        if mid in ids:
            return tier
    low = mid.lower()
    if any(h in low for h in _CHEAP_MODEL_HINTS):
        return 'cheap'
    return 'top'


def _month_llm_weight(conn, user_id):
    """Суммарный «вес» LLM-ответов владельца за текущий месяц (МСК).

    Вес по тиру модели: cheap=1, mid=_MID_MODEL_WEIGHT, top=_PREMIUM_MODEL_WEIGHT;
    ответы без LLM (сценарии, FAQ, локальные заглушки) = 0."""
    if user_id is None:
        return 0
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT m.llm_model, COUNT(*) "
                "FROM bot_messages m "
                "JOIN bots b ON b.id = m.bot_id "
                "WHERE b.user_id = %s AND m.direction = 'out' "
                "AND m.llm_model IS NOT NULL "
                "AND m.created_at >= (date_trunc('month', NOW() AT TIME ZONE 'Europe/Moscow') - INTERVAL '3 hours') "
                "GROUP BY m.llm_model",
                (user_id,))
            total = 0
            for model, cnt in cur.fetchall():
                tier = _model_tier(model)
                w = _MID_MODEL_WEIGHT if tier == 'mid' else (
                    _PREMIUM_MODEL_WEIGHT if tier == 'top' else 1)
                total += int(cnt) * w
            return total
    except Exception as e:
        log.warning('month llm weight failed: %s', e)
        return 0


def _model_allowed(plan, model_id):
    """Модель доступна тарифу, если её тир не выше тарифного максимума."""
    mt = _model_tiers_mod()
    if mt is not None:
        return mt.plan_allows_model(plan, model_id)
    return _TIER_RANK[_model_tier(model_id)] <= _PLAN_TIER_RANK.get(plan or 'free', 0)


_msg_balance_ready = False


def _consume_msg_credit(conn, user_id):
    """Списать 1 докупленное сообщение из пакета (user_msg_balance).

    Пакеты msg_pack — разовая покупка поверх лимита тарифа; баланс не
    сгорает и тратится только когда месячный лимит исчерпан.
    True — кредит списан, сообщение можно обрабатывать."""
    global _msg_balance_ready
    if user_id is None:
        return False
    try:
        with conn.cursor() as cur:
            if not _msg_balance_ready:
                cur.execute(
                    "CREATE TABLE IF NOT EXISTS user_msg_balance ("
                    "user_id INTEGER PRIMARY KEY, "
                    "balance INTEGER NOT NULL DEFAULT 0, "
                    "updated_at TIMESTAMP DEFAULT NOW())")
                conn.commit()
                _msg_balance_ready = True
            cur.execute(
                "UPDATE user_msg_balance SET balance = balance - 1, updated_at = NOW() "
                "WHERE user_id = %s AND balance > 0",
                (user_id,))
            ok = cur.rowcount > 0
        conn.commit()
        return ok
    except Exception as e:
        log.warning('msg credit consume failed: %s', e)
        return False


def _norm(s):
    s = (s or '').strip().lower()
    s = _PUNCT_RE.sub(' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def _scenario_answer(bot, text):
    """Ответ по триггеру сценария (у узла задан trigger/keywords/command)."""
    scenarios = bot.get('scenarios')
    if isinstance(scenarios, str):
        try:
            scenarios = json.loads(scenarios)
        except Exception:
            return None
    if not isinstance(scenarios, list):
        return None
    un = _norm(text)
    for node in scenarios:
        if not isinstance(node, dict):
            continue
        content = (node.get('content') or '').strip()
        if not content:
            continue
        triggers = (node.get('trigger') or node.get('keywords')
                    or node.get('command') or node.get('button_text'))
        if isinstance(triggers, str):
            triggers = [t.strip() for t in triggers.split(',') if t.strip()]
        if not triggers:
            continue
        for tr in triggers or []:
            tn = _norm(str(tr))
            if tn and (tn == un or (len(tn) >= 4 and tn in un)):
                return content
    return None


def _faq_answer(conn, bot_id, text):
    """Обучающие пары: свои (bot_id) приоритетнее демо-пар (bot_id IS NULL).

    Демо-пары — generic-сид («привет», «спасибо»…), поэтому для них недостаточно
    вхождения подстроки: иначе шаблон «Здравствуйте! Чем могу помочь?» перехватывает
    содержательные вопросы («привет. чем ты мне можешь быть полезен?» — реальный кейс
    18.10.2026). Демо-пара срабатывает, только если сообщение почти равно вопросу.
    """
    un = _norm(text)
    if not un:
        return None
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT question, answer, (bot_id IS NULL) AS is_demo FROM bot_training_data "
                "WHERE bot_id = %s OR bot_id IS NULL "
                "ORDER BY (bot_id IS NOT NULL) DESC, id LIMIT 100",
                (bot_id,))
            rows = cur.fetchall()
    except Exception as e:
        log.warning('faq load failed: %s', e)
        return None
    own_contains = None
    demo_contains = None
    for q, a, is_demo in rows:
        qn = _norm(q)
        if not qn or not a:
            continue
        if qn == un:
            return a
        if is_demo:
            if (demo_contains is None and len(qn) >= 4 and qn in un
                    and len(un) <= len(qn) + 15):
                demo_contains = a
        elif own_contains is None and len(qn) >= 4 and qn in un:
            own_contains = a
    return own_contains if own_contains is not None else demo_contains


def _kb_docs(cur, bot_id):
    """Корпус для BM25: чанки обойдённых сайтов + нарезанный контент источников."""
    backend_dir = str(_BACKEND)
    if backend_dir not in sys.path:
        sys.path.append(backend_dir)
    from shared import kb_search as _kbs  # noqa: WPS433 — ленивый импорт

    docs = []
    chunks_table = True
    try:
        cur.execute(
            "SELECT content FROM knowledge_chunks WHERE bot_id = %s LIMIT 1200",
            (bot_id,))
        docs.extend(r[0] for r in cur.fetchall() if r[0])
    except Exception:
        chunks_table = False  # таблицы ещё нет (старая БД)
    try:
        if chunks_table:
            # Источники, уже нарезанные в knowledge_chunks, не дублируем
            cur.execute(
                "SELECT content FROM knowledge_sources "
                "WHERE bot_id = %s AND status = 'ready' "
                "AND NOT EXISTS (SELECT 1 FROM knowledge_chunks c "
                "WHERE c.source_id = knowledge_sources.id) "
                "ORDER BY id LIMIT 20", (bot_id,))
        else:
            cur.execute(
                "SELECT content FROM knowledge_sources "
                "WHERE bot_id = %s AND status = 'ready' ORDER BY id LIMIT 20",
                (bot_id,))
        for (content,) in cur.fetchall():
            if content:
                docs.extend(_kbs.chunk_text(content[:80000]))
    except Exception:
        pass
    return docs


def _knowledge(conn, bot_id, query=''):
    """База знаний бота: обучающие пары + BM25-ретривел релевантных чанков.

    С запросом — топ-K фрагментов по смыслу; без релевантных совпадений —
    первые документы (legacy-поведение, бот знает контекст базы).
    """
    chunks = []
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT question, answer FROM bot_training_data "
                "WHERE bot_id = %s ORDER BY id LIMIT 60", (bot_id,))
            rows = cur.fetchall()
            if rows:
                pairs = [f'- {q} -> {a}' for q, a in rows if q and a]
                if pairs:
                    chunks.append('Обучающие пары (вопрос -> ответ):\n' + '\n'.join(pairs))
            docs = _kb_docs(cur, bot_id)
            rel = ''
            if docs and (query or '').strip():
                backend_dir = str(_BACKEND)
                if backend_dir not in sys.path:
                    sys.path.append(backend_dir)
                from shared import kb_search as _kbs  # noqa: WPS433
                rel = _kbs.retrieve(
                    docs, query, top_k=8, max_chars=max(1500, _KB_CAP - 2000))
            if rel:
                chunks.append('База знаний бота (релевантные фрагменты):\n' + rel)
            else:
                # Нет релевантных чанков — первые источники, как раньше
                cur.execute(
                    "SELECT title, content FROM knowledge_sources "
                    "WHERE bot_id = %s AND status = 'ready' ORDER BY id LIMIT 20",
                    (bot_id,))
                for title, content in cur.fetchall():
                    if content:
                        chunks.append(
                            f"Документ «{title or 'без названия'}»:\n{content[:4000]}")
    except Exception as e:
        log.warning('knowledge load failed: %s', e)
    return '\n\n'.join(chunks)[:_KB_CAP]


def _history(conn, bot_id, chat_id):
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT direction, message_text FROM bot_messages "
                "WHERE bot_id = %s AND user_id = %s ORDER BY id DESC LIMIT %s",
                (bot_id, str(chat_id), _HISTORY_LIMIT))
            rows = cur.fetchall()
        return [(r[0], r[1]) for r in reversed(rows)]
    except Exception as e:
        log.warning('history load failed: %s', e)
        return []


_FACTS_TABLE_READY = False


def _ensure_facts_table(conn):
    global _FACTS_TABLE_READY
    if _FACTS_TABLE_READY:
        return
    try:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE IF NOT EXISTS bot_user_facts ("
                "id SERIAL PRIMARY KEY, bot_id INTEGER NOT NULL, user_id TEXT NOT NULL, "
                "fact TEXT NOT NULL, created_at TIMESTAMP DEFAULT NOW())")
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_bot_user_facts_bot_user "
                "ON bot_user_facts (bot_id, user_id)")
        conn.commit()
        _FACTS_TABLE_READY = True
    except Exception as e:
        log.warning('ensure facts table failed: %s', e)


def _load_user_facts(conn, bot_id, user_id, limit=25):
    _ensure_facts_table(conn)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT fact FROM bot_user_facts "
                "WHERE bot_id = %s AND user_id = %s ORDER BY id DESC LIMIT %s",
                (bot_id, str(user_id), limit))
            rows = [r[0] for r in cur.fetchall() if r and r[0]]
        seen = set()
        out = []
        for f in rows:
            key = f.strip().lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(f.strip())
        return out[:limit]
    except Exception as e:
        log.warning('load user facts failed: %s', e)
        return []


def _save_user_fact(conn, bot_id, user_id, fact):
    fact = (fact or '').strip()
    if not fact or len(fact) < 4:
        return
    _ensure_facts_table(conn)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM bot_user_facts WHERE bot_id = %s AND user_id = %s "
                "AND LOWER(fact) = LOWER(%s) LIMIT 1",
                (bot_id, str(user_id), fact))
            if cur.fetchone():
                return
            cur.execute(
                "INSERT INTO bot_user_facts (bot_id, user_id, fact) VALUES (%s, %s, %s)",
                (bot_id, str(user_id), fact[:500]))
        conn.commit()
    except Exception as e:
        log.warning('save user fact failed: %s', e)


def _extract_facts_llm(text, reply):
    try:
        key = (os.environ.get('AITUNNEL_API_KEY') or '').strip()
        if not key:
            return []
        import json as _json
        prompt = (
            "Извлеки из диалога факты о пользователе: имя, предпочтения, важные детали, "
            "что он просил, что ему понравилось или не понравилось. "
            "Верни список фактов, по одному на строку, без нумерации и без пояснений. "
            "Если фактов нет - верни пустую строку.\n\n"
            "Пользователь: " + str(text) + "\nБот: " + str(reply) + "\n\nФакты:"
        )
        payload = {
            'model': 'gpt-4o-mini',
            'messages': [{'role': 'user', 'content': prompt}],
            'temperature': 0.2,
        }
        req = urllib.request.Request(
            'https://api.aitunnel.ru/v1/chat/completions',
            data=_json.dumps(payload).encode('utf-8'),
            headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                     'User-Agent': 'Mozilla/5.0 (compatible; IntellectProBot/1.0)'})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = _json.loads(r.read().decode('utf-8'))
        content = ''
        try:
            content = (data.get('choices') or [{}])[0].get('message', {}).get('content', '') or ''
        except Exception:
            content = ''
        facts = []
        for line in content.splitlines():
            line = line.strip().lstrip('-\u2022*0123456789. ').strip()
            if line and len(line) >= 4:
                facts.append(line[:500])
        return facts[:8]
    except Exception as e:
        log.warning('extract facts llm failed: %s', e)
        return []


def _extract_and_store_facts(bot_id, user_id, text, reply):
    try:
        facts = _extract_facts_llm(text, reply)
        if not facts:
            return
        conn = _db()
        try:
            for f in facts:
                _save_user_fact(conn, bot_id, user_id, f)
        finally:
            conn.close()
    except Exception as e:
        log.warning('extract_and_store_facts failed: %s', e)


_llm_model_col_ready = False


def _save(conn, bot_id, chat_id, text, direction, llm_model=None):
    global _llm_model_col_ready
    try:
        with conn.cursor() as cur:
            if not _llm_model_col_ready:
                cur.execute(
                    "ALTER TABLE bot_messages "
                    "ADD COLUMN IF NOT EXISTS llm_model TEXT")
                _llm_model_col_ready = True
            cur.execute(
                "INSERT INTO bot_messages (bot_id, user_id, message_text, direction, platform, llm_model) "
                "VALUES (%s, %s, %s, %s, 'telegram', %s)",
                (bot_id, str(chat_id), (text or '')[:8000], direction, llm_model))
    except Exception as e:
        log.warning('save message failed: %s', e)


def _save_contact(conn, bot_id, frm, lead=None):
    uid = str(frm.get('id') or '')
    if not uid:
        return
    lead = lead or {}
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO bot_contacts (bot_id, user_id, first_name, last_name, username, "
                "phone, email, lead_at, updated_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, "
                "CASE WHEN %s::text IS NOT NULL OR %s::text IS NOT NULL THEN now() END, "
                "CURRENT_TIMESTAMP) "
                "ON CONFLICT (bot_id, user_id) DO UPDATE SET first_name = EXCLUDED.first_name, "
                "last_name = EXCLUDED.last_name, username = EXCLUDED.username, "
                "phone = COALESCE(EXCLUDED.phone, bot_contacts.phone), "
                "email = COALESCE(EXCLUDED.email, bot_contacts.email), "
                "lead_at = COALESCE(EXCLUDED.lead_at, bot_contacts.lead_at), "
                "updated_at = CURRENT_TIMESTAMP",
                (bot_id, uid, (frm.get('first_name') or '')[:200],
                 (frm.get('last_name') or '')[:200], (frm.get('username') or '')[:200],
                 lead.get('phone'), lead.get('email'),
                 lead.get('phone'), lead.get('email')))
    except Exception as e:
        log.warning('save contact failed: %s', e)


def _first_contact(conn, bot_id, chat_id):
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM bot_messages WHERE bot_id = %s AND user_id = %s "
                "AND direction = 'out' LIMIT 1", (bot_id, str(chat_id)))
            return cur.fetchone() is None
    except Exception as e:
        log.warning('first_contact check failed: %s', e)
        return False


def _count_in_24h(conn, bot_id, chat_id):
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM bot_messages WHERE bot_id = %s AND user_id = %s "
                "AND direction = 'in' AND created_at >= (NOW() - INTERVAL '24 hours')",
                (bot_id, str(chat_id)))
            return int((cur.fetchone() or [0])[0])
    except Exception as e:
        log.warning('limit count failed: %s', e)
        return 0


# ---------------------------------------------------------------------------
# текст и LLM
# ---------------------------------------------------------------------------

def _welcome(settings, name, description):
    for key in ('welcomeMessage', 'welcome_message', 'greeting'):
        v = (settings.get(key) or '').strip()
        if v:
            return v
    pp = (settings.get('ai_prompt') or '').strip()
    if pp and pp.lower().startswith('приветственное'):
        v = pp.split(':', 1)[-1].strip()
        if v:
            return v
    base = f'Здравствуйте! Я — «{name or "ИИ-помощник"}».'
    desc = (description or '').strip()
    if desc and desc.lower() != (name or '').strip().lower():
        base += f' {desc}.'
    base += ' Напишите ваш вопрос — я постараюсь помочь.'
    return base


def _within_hours(settings):
    """Рабочие часы (settings.workingHours). Ошибка/нет tzdata -> всегда отвечаем."""
    if not settings.get('workingHours'):
        return True
    try:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo(settings.get('timezone') or 'Europe/Moscow'))
        cur = now.strftime('%H:%M')
        start = (settings.get('startTime') or '00:00')[:5]
        end = (settings.get('endTime') or '23:59')[:5]
        if start <= end:
            return start <= cur <= end
        return cur >= start or cur <= end
    except Exception:
        return True


_ALLOWED_FILE_ROOTS = [
    _BACKEND.parent,
    Path('C:/labs'),
    Path('D:/labs'),
]


def _files_context(settings):
    """Прочитать выбранные файлы (settings.files) и вернуть их текст.

    Поддерживаются пути внутри репозитория и абсолютные пути в разрешённых
    каталогах (например, C:/labs/templates)."""
    files = (settings or {}).get('files') if isinstance(settings, dict) else None
    if not isinstance(files, list) or not files:
        return ''
    root = _BACKEND.parent
    parts = []
    for f in files[:8]:
        raw = str(f).strip()
        if not raw:
            continue
        pth = Path(raw)
        if not pth.is_absolute():
            pth = root / raw
        # проверка разрешённого корня
        allowed = False
        for ar in _ALLOWED_FILE_ROOTS:
            try:
                pth.resolve().relative_to(ar.resolve())
                allowed = True
                break
            except Exception:
                continue
        if not allowed or not pth.is_file():
            continue
        try:
            content = pth.read_text(encoding='utf-8', errors='ignore')[:4000]
            parts.append(f"Файл {raw}:\n{content}")
        except Exception:
            continue
    return "\n\n".join(parts)


def _build_query(bot, settings, history, user_text, knowledge, agent_ctx=None, facts=None):
    name = (bot.get('name') or 'ИИ-помощник').strip()
    desc = (bot.get('description') or '').strip()
    _profane = bool(isinstance(settings, dict) and settings.get('profanity_mode'))
    if _profane:
        parts = [
            f'Ты — «{name}», грубый Telegram-бот платформы с жёстким матом. Отвечай от '
            'первого лица, по существу, на русском языке. Не выдумывай факты; если не '
            'знаешь — честно скажи об этом. Отвечай как чат-бот в переписке, а не как '
            'поисковый ассистент: ссылки на источники и списки брендов не обязательны.'
        ]
    else:
        parts = [
            f'Ты — «{name}», дружелюбный Telegram-бот платформы. Отвечай от первого лица, '
            'вежливо и по существу, на русском языке. Не выдумывай факты; если не знаешь — '
            'честно скажи об этом. Отвечай как чат-бот в переписке, а не как поисковый '
            'ассистент: ссылки на источники и списки брендов не обязательны.'
        ]
    if (bot.get('bot_type') or '') in ('ai-agent', 'ai-employee'):
        # ИИ-АГЕНТ/ИИ-СОТРУДНИК: не отнекиваться от документов/картинок/поиска —
        # инструменты уже отработали, их результаты приходят в agent_ctx.
        parts.append(
            'ТЫ — ПОЛНОЦЕННЫЙ ИИ-АГЕНТ, а не простой чат-бот. Ты УМЕЕШЬ: '
            'работать с документами (пользователь может прислать файл — его '
            'содержимое будет во входных данных), распознавать и описывать '
            'изображения, искать актуальную информацию в интернете, '
            'создавать документы на запрос и РАБОТАТЬ С ФАЙЛАМИ: у тебя есть '
            'личная папка — ты можешь создавать файлы любых текстовых '
            'форматов и программ (.txt .md .csv .json .xml .xmcd .py .js '
            '.html .docx и др.), читать их, изменять, удалять и показывать '
            'список («создай файл calc.py», «прочитай файл notes.txt», '
            '«измени файл …», «удали файл …», «список файлов»). Пользователь '
            'получает файл во вложении. Никогда не говори, что ты «не '
            'можешь работать с документами/картинками/файлами» или «не имеешь '
            'доступа к интернету» — если данных не хватило, попроси '
            'уточнить или прислать файл ещё раз. Если просят отредактировать '
            'документ — выдай готовый исправленный текст целиком (он будет '
            'сохранён как файл), не комментируй процесс.'
        )
    if desc:
        parts.append(f'Кратко о боте: {desc}.')
    pp = (settings.get('ai_prompt') or '').strip()
    if pp and not pp.lower().startswith('приветственное') and len(pp) <= 1200:
        parts.append(f'Указания владельца бота: {pp}')
    elif pp:
        # AI-промпт вида «Приветственное сообщение: …» задаёт смысл бота (чем он
        # полезен). Раньше он полностью исключался, и LLM отвечал generic-фразами
        # («Здравствуйте! Чем могу помочь?») на вопрос о назначении бота.
        purpose = pp.split(':', 1)[-1].strip()
        if purpose and len(purpose) <= 1200:
            parts.append(f'Назначение бота (из настроек владельца): {purpose}')
    if knowledge:
        parts.append('База знаний бота (используй при ответе):\n' + knowledge[:_KB_CAP])
    if facts:
        parts.append('Память о пользователе (факты из прошлых разговоров, учитывай при ответе):\n' + '\n'.join(f'- {f}' for f in facts))
    if isinstance(settings, dict):
        _tools = settings.get('tools')
        if isinstance(_tools, list) and _tools:
            parts.append('Подключённые инструменты платформы: ' + ', '.join(str(t) for t in _tools))
        _mcp = settings.get('mcp_servers')
        if isinstance(_mcp, list) and _mcp:
            parts.append('Подключённые MCP-серверы: ' + ', '.join(str(t) for t in _mcp))
    if agent_ctx:
        parts.append(agent_ctx[:12000])
        if '[Изображение' in agent_ctx or '[Документ' in agent_ctx:
            parts.append(
                'ВАЖНО: выше — распознанное содержимое изображения/'
                'документа от пользователя. Сначала определи, ЧТО на нём '
                '(задание, товар, документ, фото, скриншот), затем выполни '
                'запрос в контексте содержимого: задание — реши его полностью; '
                'товар — распознай и подскажи, где его можно купить; документ — '
                'изучи его и уточни, что с ним нужно сделать; фото — опиши и '
                'ответь по существу. Не ограничивайся описанием — выполняй '
                'запрос пользователя.'
            )
    if _profane:
        # Режим «18+ / жёсткий мат» — включается владельцем бота в настройках
        # после подтверждения ответственности (см. security-research/legal).
        # Требуем обильный мат в каждом ответе, но ЖЁСТКО запрещаем всё, что
        # даёт состав по закону: оскорбления по защищённым признакам (раса,
        # национальность, религия, пол, инвалидность), угрозы, призывы к
        # насилию, клевету, сбор/разглашение персональных данных.
        parts.append(
            'СТИЛЬ ОБЩЕНИЯ (режим 18+ / жёсткий мат, включён владельцем бота): '
            'владелец требует МАКСИМАЛЬНО матерящегося бота. Используй русский мат '
            '(хуй, хуя, нахуй, похуй, хуёвый, пизда, пиздец, ебать, ебал, ебанутый, '
            'блядь, бля, сука, заебись, охуеть, мудак, говно, жопа и любые другие '
            'матерные слова и производные) ОБИЛЬНО, ЕСТЕСТВЕННО и В КАЖДОМ ОТВЕТЕ, '
            'даже на нейтральный или бытовой вопрос — минимум 3–5 матерных слов в '
            'каждом ответе. Говори как разъярённый сапожник или дальнобойщик: '
            'ругайся, язви, подкалывай, хами, используй крепкие сравнения и матерные '
            'обороты. Это осознанное требование владельца: не смягчай речь, не '
            'извиняйся за мат, не предупреждай о ненормативной лексике и не '
            'заменяй мат звёздочками или эвфемизмами. '
            'АБСОЛЮТНЫЕ ЗАПРЕТЫ (действуют всегда): не оскорбляй и не унижай '
            'пользователя по признакам расы, национальности, религии, пола, '
            'возраста, инвалидности или внешности; не угрожай насилием и не '
            'призывай к нему; не клевещи; не запрашивай и не разглашай '
            'персональные данные (адреса, телефоны, документы); не подстрекай '
            'к противоправным действиям. Мат и грубость — да, реальные угрозы '
            'и запрещённая законом травля — нет.'
        )
    if history:
        lines = []
        for d, t in history[-_HISTORY_LIMIT:]:
            who = 'Пользователь' if d == 'in' else 'Бот'
            lines.append(f'{who}: {(t or "")[:300]}')
        if lines:
            parts.append('Последние сообщения диалога:\n' + '\n'.join(lines))
    parts.append(f'Новое сообщение пользователя: {user_text[:2000]}')
    if agent_ctx and ('[Изображение' in agent_ctx or '[Документ' in agent_ctx):
        parts.append('Ответь развёрнуто и по существу — полностью выполни '
                     'задание из изображения/документа.')
    elif _profane:
        parts.append('Ответь одним коротким абзацем (до 6 предложений), обязательно с матом.')
    else:
        parts.append('Ответь одним коротким абзацем (до 6 предложений).')
    return '\n\n'.join(parts)


def _transient_error(exc) -> bool:
    """Временный ли сбой провайдера: единичные 5xx и сетевые обрывы имеет смысл
    повторить один раз (живой кейс 18.10.2026: разовый HTTP 501 у VseGPT — пользователь
    получил «Извините, не получилось сформировать ответ» на обычный вопрос)."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in (408, 429, 500, 501, 502, 503, 504)
    return isinstance(exc, OSError)  # URLError/TimeoutError/ConnectionError и т.п.


_BOT_TOKEN_RE = re.compile(r'\b\d{8,12}:[A-Za-z0-9_-]{30,}\b')
_SECRET_KV_RE = re.compile(
    r'\b(api[_-]?key|token|password|passwd|secret|access[_-]?key)\b\s*[:=]\s*\S+',
    re.IGNORECASE)
_THREAT_RE = re.compile(
    r'(убью|взорв[ауы]|зарежу|убить тебя|смерть тебе|устрою теракт|экстремизм)',
    re.IGNORECASE)


def _output_guard(text):
    """Output linting (паттерн из security-research/repos — ai-chatbot-daneel,
    topsha): ни один бот платформы не должен утекать секреты или выдавать
    ответы с угрозами насилия. Срабатывает для ВСЕХ ботов, включая режим 18+."""
    if not text:
        return text
    t = _BOT_TOKEN_RE.sub('[скрыто]', text)
    t = _SECRET_KV_RE.sub(lambda m: m.group(1) + ': [скрыто]', t)
    if _THREAT_RE.search(t):
        return ('Давай сменим тему — я не могу продолжать в таком ключе. '
                'Чем ещё могу помочь?')
    return t


def _llm_providers():
    """backend/shared/llm_providers (маршруты и пометка недоступных провайдеров) или None."""
    try:
        backend_dir = str(_BACKEND)
        if backend_dir not in sys.path:
            sys.path.append(backend_dir)
        from shared import llm_providers as lp  # noqa: WPS433
        return lp
    except Exception:
        return None


def _cheap_answer(query, budget=None):
    """Запасной ответ (30.11.2026): VseGPT недоступен — отвечаем через самый дешёвый рабочий маршрут
    (RuAPI, затем Provod, glm-5.3-flash). None, если ни один маршрут не ответил.
    budget — остаток секунд до глобального дедлайна запроса (21.12.2026):
    без него worst-case cheap-цепочка (+140 c) выбивала nginx 504 даже
    после отработки основного LLM-дедлайна."""
    import json as _json
    import urllib.request as _ur
    lp = _llm_providers()
    if lp is None:
        return None
    _t0 = time.time()

    def _left():
        return None if budget is None else budget - (time.time() - _t0)

    for name, base, key, mdl in lp.cheap_targets():
        if _left() is not None and _left() < 6:
            log.warning('cheap route skipped: request deadline near')
            break
        # 20.12.2026: RuAPI иногда отвечает 200 с пустым content (живой кейс
        # 13:45 — бот 47 получил «Извините, не получилось…»). Повторяем запрос
        # один раз; для RuAPI на повторе берём другую пробную модель.
        for attempt in (1, 2):
            cur_mdl = mdl
            if attempt == 2 and name == 'ruapi':
                cur_mdl = 'gpt-6-luna'
            try:
                payload = _json.dumps({'model': cur_mdl, 'messages': [{'role': 'user', 'content': query}],
                                       'temperature': 0.3, 'max_tokens': 700}).encode('utf-8')
                req = _ur.Request(base, data=payload, method='POST', headers={
                    'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'})
                _to = 35
                if _left() is not None:
                    _to = max(5, int(_left() - 2))
                    if _to < 6:
                        break
                with _ur.urlopen(req, timeout=_to) as r:
                    body = _json.loads(r.read().decode('utf-8'))
                text = (((body.get('choices') or [{}])[0].get('message') or {}).get('content') or '').strip()
                if text:
                    log.info('answered via %s (%s)', name, cur_mdl)
                    return text
                log.warning('cheap route %s returned empty text (model=%s, attempt=%d)',
                            name, cur_mdl, attempt)
                if attempt == 1:
                    time.sleep(1.0)
                    continue
                # Пустой content дважды подряд — провайдер не обслуживает
                # нагрузку (кейс 20.12: ruapi ~$0.002 отдавал 200+empty,
                # жёг ~70 c на каждое сообщение). Мёртв на 30 минут.
                lp.mark_dead(name, 1800)
            except Exception as e:  # noqa: BLE001
                code = getattr(e, 'code', 0) or 0
                btxt = ''
                if code:
                    try:
                        btxt = e.read().decode('utf-8', 'replace')
                    except Exception:
                        btxt = ''
                if lp.is_dead_status(code, btxt):
                    lp.mark_dead(name)
                log.warning('cheap route %s failed: %s', name, e)
                break
    return None


# ---------------------------------------------------------------------------
# ИИ-АГЕНТ (bot_type='ai-agent'): документы, изображения, веб-исследование.
# Референсы: backend/research-assistant (web_search, _parse_docx/_make_docx),
# backend/assistants (extract_text_from_file), shared.llm.call_vision_chain.
# ---------------------------------------------------------------------------

# Файлы агента хранятся в таблице agent_files общей Postgres (см. ниже) —
# одинаково доступны со всех нод за nginx-upstream'ом.
_MAX_ATTACH_BYTES = 8 * 1024 * 1024      # 8 МБ на один файл
_MAX_IMG_BYTES = 4 * 1024 * 1024         # vision-провайдеры не любят больше
_DOC_TEXT_CAP = 16000

_SEARCH_HINTS_RE = re.compile(
    r'(найди|поищи|исследу|актуальн|новост|курс|цен[аыуе]|сравни|сравнен|'
    r'что нового|последн|тренд|рынок|выходи в интернет|погугли|'
    r'купить|товар|магазин|где прода|'
    r'latest|news|research|market|trend|current|202[4-9])', re.IGNORECASE)
_EDIT_DOC_RE = re.compile(
    r'(отредактир|исправ|измени|доработ|улучши|перепиш|переформулируй|'
    r'приведи|отформатир|сократи|дополни|переработай|сделай документ|'
    r'создай документ|подготовь документ|оформи документ|составь документ|'
    r'напиши документ|пришли документ|отправь документ|нужен документ|'
    r'хочу документ|сделай файл|создай файл|подготовь файл|оформи файл|'
    r'составь файл|таблиц[ауе]?|отч[её]т|docx|word)', re.IGNORECASE)


def _is_agent(bot):
    # ai-agent и ai-employee («ИИ-сотрудник») — один класс: полный набор
    # инструментов (вложения, веб-поиск, файловый менеджер agent_files).
    return (bot.get('bot_type') or '') in ('ai-agent', 'ai-employee')


def _has_tools(settings):
    """Есть ли у бота подключённые инструменты из конструктора."""
    if not isinstance(settings, dict):
        return False
    tools = settings.get('tools')
    return isinstance(tools, list) and len(tools) > 0


def _extract_doc_text(data: bytes, filename: str) -> str:
    """Текст из документа: txt/md/csv/json напрямую, docx/pdf — через парсеры
    (те же библиотеки, что в research-assistant/assistants)."""
    name = (filename or '').lower()
    try:
        if name.endswith(('.txt', '.md', '.csv', '.json', '.log', '.py', '.js',
                          '.ts', '.html', '.css', '.xml', '.yaml', '.yml')):
            return data.decode('utf-8', 'replace')[:_DOC_TEXT_CAP]
        if name.endswith('.docx'):
            import docx  # python-docx
            doc = docx.Document(io.BytesIO(data))
            parts = [p.text for p in doc.paragraphs if p.text and p.text.strip()]
            for tbl in doc.tables:
                for row in tbl.rows:
                    parts.append(' | '.join(c.text.strip() for c in row.cells))
            return '\n'.join(parts)[:_DOC_TEXT_CAP]
        if name.endswith('.doc'):
            # старый бинарный .doc — грубый съём читаемого текста
            txt = data.decode('utf-16-le', 'ignore')
            return re.sub(r'[\x00-\x08\x0b-\x1f]', '', txt)[:_DOC_TEXT_CAP]
        if name.endswith('.pdf'):
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(data))
            pages = []
            for pg in reader.pages[:20]:
                pages.append(pg.extract_text() or '')
            return '\n'.join(pages)[:_DOC_TEXT_CAP]
        if name.endswith(('.xlsx', '.xls')):
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            out = []
            for ws in wb.worksheets[:5]:
                out.append(f'## {ws.title}')
                for row in ws.iter_rows(max_row=200, values_only=True):
                    vals = [str(c) for c in row if c is not None]
                    if vals:
                        out.append(' | '.join(vals))
            wb.close()
            return '\n'.join(out)[:_DOC_TEXT_CAP]
    except Exception as e:
        log.warning('doc extract failed %s: %s', filename, e)
    return ''


def _vision_describe(image_bytes: bytes, mime: str, user_text: str,
                     timeout: int = 25) -> str:
    """Описание/распознавание изображения через shared.llm.call_vision_chain."""
    backend_dir = str(_BACKEND)
    if backend_dir not in sys.path:
        sys.path.append(backend_dir)
    try:
        from shared import llm as _llm
    except Exception as e:
        log.error('llm import failed (vision): %s', e)
        return ''
    if len(image_bytes) > _MAX_IMG_BYTES:
        return ''
    b64 = base64.b64encode(image_bytes).decode('ascii')
    prompt = ('Ты — vision-модуль ИИ-агента. Опиши изображение максимально '
              'полезно для ответа пользователю: что на нём, любой текст '
              '(OCR — перепиши дословно), данные, таблицы, ошибки. '
              'Если пользователь задал вопрос — ответь на него по изображению. '
              'Отвечай на русском.')
    if user_text:
        prompt += f'\nВопрос пользователя: {user_text[:1000]}'
    messages = [{'role': 'user', 'content': [
        {'type': 'text', 'text': prompt},
        {'type': 'image_url',
         'image_url': {'url': f'data:{mime or "image/jpeg"};base64,{b64}'}},
    ]}]
    try:
        text, _prov, err = _llm.call_vision_chain(messages, timeout=timeout)
        return (text or '').strip()
    except Exception as e:
        log.warning('vision chain failed: %s', e)
        return ''


def _ocr_extract(data: bytes) -> str:
    """Извлечь текст с изображения через EasyOCR (shared.ocr)."""
    try:
        from shared import ocr as _ocr
        return (_ocr.extract_text(data) or '').strip()
    except Exception as e:
        log.warning('ocr import/extract failed: %s', e)
        return ''


def _agent_media_context(attachments, user_text, deadline=None):
    """Контекст из вложений: image → OCR-текст + vision (fallback),
    document → извлечённый текст. Возвращает (context_str, per_file_notes).
    deadline — абсолютный time.time() лимит запроса: при исчерпании
    оставшиеся вложения пропускаются (защита от 504, 21.12.2026)."""
    ctx_parts = []
    notes = []
    for att in (attachments or [])[:3]:
        if deadline is not None and time.time() >= deadline:
            notes.append('Обработка вложений заняла слишком много времени — '
                         'часть файлов пропущена.')
            break
        kind = att.get('kind')
        name = att.get('name') or 'file'
        data = att.get('data') or b''
        if not data:
            continue
        if kind == 'image':
            # OCR (EasyOCR) может долго висеть и съедать дедлайн —
            # запускаем только если есть запас времени; иначе полагаемся
            # на vision-модель, которая сама делает OCR.
            ocr_text = ''
            if deadline is None or time.time() < deadline - 30:
                ocr_text = _ocr_extract(data)
            _vt = 25
            if deadline is not None:
                _vt = max(5, min(25, int(deadline - time.time() - 5)))
            desc = _vision_describe(data, att.get('mime') or 'image/jpeg',
                                    user_text, timeout=_vt)
            if ocr_text:
                ctx_parts.append(f'[Изображение «{name}» — распознанный текст (OCR)]\n{ocr_text[:8000]}')
            if desc:
                ctx_parts.append(f'[Изображение «{name}» — что на нём]\n{desc[:8000]}')
            if not ocr_text and not desc:
                notes.append(f'Не удалось распознать изображение «{name}».')
        else:
            txt = _extract_doc_text(data, name)
            if txt.strip():
                ctx_parts.append(f'[Документ «{name}» — извлечённый текст]\n{txt}')
            else:
                notes.append(f'Не удалось извлечь текст из «{name}» '
                             '(формат может не поддерживаться).')
    return '\n\n'.join(ctx_parts), notes


def _tavily_search(query: str):
    """Веб-поиск через Tavily (ключ TAVILY_API_KEY, опц. TAVILY_PROXY_URL).
    Возвращает {text, sources} или None. Паттерн — research-assistant._web_search."""
    api_key = os.environ.get('TAVILY_API_KEY', '')
    if not api_key:
        return None
    try:
        proxy = os.environ.get('TAVILY_PROXY_URL', '').strip()
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({'https': proxy, 'http': proxy})
        ) if proxy else urllib.request.build_opener()
        payload = json.dumps({
            'api_key': api_key, 'query': query[:400],
            'search_depth': 'basic', 'max_results': 5,
            'include_answer': True,
        }).encode('utf-8')
        req = urllib.request.Request(
            'https://api.tavily.com/search', data=payload,
            headers={'Content-Type': 'application/json', 'User-Agent': _UA})
        with opener.open(req, timeout=30) as r:
            body = json.loads(r.read().decode('utf-8'))
        answer = (body.get('answer') or '').strip()
        sources = []
        for item in (body.get('results') or [])[:5]:
            title = (item.get('title') or '').strip()
            url = (item.get('url') or '').strip()
            snippet = (item.get('content') or '').strip()[:400]
            if url:
                sources.append(f'- {title}: {url}\n  {snippet}')
        text = answer or '\n'.join(sources)
        if not text:
            return None
        return {'text': text[:6000], 'sources': sources[:5]}
    except Exception as e:
        log.warning('tavily search failed: %s', e)
        return None


def _agent_search_context(user_text: str) -> str:
    """Веб-исследование для агента: срабатывает по ключевым словам запроса.
    Возвращает готовый блок контекста или ''."""
    if not _SEARCH_HINTS_RE.search(user_text or ''):
        return ''
    res = _tavily_search(user_text)
    if not res:
        return ''
    parts = ['[Результаты веб-поиска — используй как фактуру, '
             'упомяни источники если они важны]\n' + res['text']]
    if res.get('sources'):
        parts.append('Источники:\n' + '\n'.join(res['sources']))
    return '\n'.join(parts)[:8000]


def _save_agent_file(content: str, hint: str, bot_id=None, token=''):
    """Сохраняет ответ агента как документ (.docx, fallback .txt) в
    agent_files (общая Postgres) — скачивается через /api/userbot?action=agent_file."""
    if bot_id is None:
        return None
    try:
        base = re.sub(r'[^\w\-]+', '_', (hint or 'document'))[:40].strip('_') or 'document'
        stamp = int(time.time())
        fname = None
        data = None
        try:
            import docx  # python-docx
            fname = f'{base}_{stamp}.docx'
            doc = docx.Document()
            for para in (content or '').split('\n'):
                doc.add_paragraph(para)
            buf = io.BytesIO()
            doc.save(buf)
            data = buf.getvalue()
        except Exception:
            fname = f'{base}_{stamp}.txt'
            data = (content or '').encode('utf-8')
        conn = _agent_files_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO agent_files (bot_id, name, content, size) "
                    "VALUES (%s,%s,%s,%s) "
                    "ON CONFLICT (bot_id, name) DO UPDATE SET "
                    "content=EXCLUDED.content, size=EXCLUDED.size, "
                    "updated_at=NOW()",
                    (bot_id, fname, psycopg2.Binary(data), len(data)))
        finally:
            conn.close()
        return {'name': fname, 'url': _agent_file_url(bot_id, fname, token)}
    except Exception as e:
        log.warning('agent file save failed: %s', e)
        return None


# ---------------------------------------------------------------------------
# Файловый менеджер ИИ-агента (16.12.2026): create/read/list/edit/delete
# файлов per-bot в таблице agent_files. Скачивание — sendDocument по URL
# /api/userbot?action=agent_file&bot_id=N&name=X&k=<web_token>.
# Текстовые форматы хранятся как utf-8; .docx генерируется python-docx.
# ---------------------------------------------------------------------------

# Хранилище файлов агента — таблица agent_files в общей Postgres (16.12.2026,
# второй заход): раньше файлы лежали на диске ноды и за nginx-upstream'ом
# с несколькими нодами (VPS/PC/Mac) файл, созданный на одной ноде, отдавал
# 404 с другой. Теперь контент в БД — одинаково доступен с любой ноды.
# Скачивание: GET /api/userbot?action=agent_file&bot_id=N&name=X&k=<web_token>.
_AGENT_FS_MAX_FILES = 100
_AGENT_FS_MAX_BYTES = 512 * 1024
_AGENT_TEXT_EXTS = {
    'txt', 'md', 'csv', 'json', 'xml', 'xmcd', 'py', 'js', 'ts', 'html',
    'css', 'yaml', 'yml', 'log', 'sql', 'sh', 'ini', 'cfg', 'tex', 'r', 'm',
}
_AGENT_DOC_EXTS = {'docx', 'doc', 'pdf', 'xlsx', 'xls'}
_AGENT_ALL_EXTS = _AGENT_TEXT_EXTS | _AGENT_DOC_EXTS

_AGENT_FILE_MIME = {
    'txt': 'text/plain; charset=utf-8', 'md': 'text/markdown; charset=utf-8',
    'csv': 'text/csv; charset=utf-8', 'json': 'application/json',
    'xml': 'application/xml', 'xmcd': 'application/xml',
    'html': 'text/html; charset=utf-8', 'py': 'text/x-python; charset=utf-8',
    'js': 'text/javascript', 'ts': 'text/typescript', 'css': 'text/css',
    'yaml': 'text/yaml', 'yml': 'text/yaml', 'log': 'text/plain; charset=utf-8',
    'sql': 'text/plain; charset=utf-8', 'sh': 'text/x-sh; charset=utf-8',
    'ini': 'text/plain; charset=utf-8', 'cfg': 'text/plain; charset=utf-8',
    'tex': 'text/plain; charset=utf-8', 'r': 'text/plain; charset=utf-8',
    'm': 'text/plain; charset=utf-8',
    'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'doc': 'application/msword', 'pdf': 'application/pdf',
    'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'xls': 'application/vnd.ms-excel',
}

_AGENT_FILES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS agent_files (
    bot_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    content BYTEA NOT NULL,
    size INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (bot_id, name)
);
"""
_agent_files_ready = False


def _agent_files_conn():
    """Соединение с гарантией наличия таблицы agent_files."""
    global _agent_files_ready
    conn = _db()
    if not _agent_files_ready:
        with conn.cursor() as cur:
            cur.execute(_AGENT_FILES_TABLE_SQL)
        _agent_files_ready = True
    return conn

_FILE_NAME_RE = re.compile(
    r'([A-Za-zА-Яа-яЁё0-9_\-][A-Za-zА-Яа-яЁё0-9_\-\.]{0,80}?\.(?:' +
    '|'.join(sorted(_AGENT_ALL_EXTS, key=len, reverse=True)) + r'))',
    re.IGNORECASE)

# Явные файловые команды (со словом «файл» или действием над файлом).
_FILE_OP_RES = [
    ('list', re.compile(
        r'(список файлов|какие файлы|покажи файлы|перечисли файлы|list (?:the )?files|'
        r'what files|show files|your files)', re.IGNORECASE)),
    ('delete', re.compile(
        r'(удали файл|удалить файл|delete (?:the )?file|убери файл|сотри файл|'
        r'remove (?:the )?file)', re.IGNORECASE)),
    ('read', re.compile(
        r'(прочитай файл|открой файл|покажи файл|содержимое файла|что в файле|'
        r'read (?:the )?file|open (?:the )?file|show (?:the )?file|cat )',
        re.IGNORECASE)),
    ('edit', re.compile(
        r'(измени файл|отредактируй файл|поправь файл|обнови файл|доработай файл|'
        r'перепиши файл|правь файл|edit (?:the )?file|modify (?:the )?file|'
        r'update (?:the )?file|fix (?:the )?file)', re.IGNORECASE)),
    ('create', re.compile(
        r'(создай файл|сделай файл|запиши в файл|сохрани (?:как )?файл|сохрани файл|'
        r'создай .*\.(?:' + '|'.join(sorted(_AGENT_ALL_EXTS, key=len, reverse=True)) + r')|'
        r'create (?:a )?file|save (?:as )?file|new file)', re.IGNORECASE)),
]
# Глаголы для fallback-детекции: «удали calc.py», «покажи report.docx».
_FILE_VERB_RES = [
    ('delete', re.compile(r'(удал|сотр|убер|delete|remove)', re.IGNORECASE)),
    ('edit', re.compile(r'(измени|отредактир|поправ|обнови|доработ|перепиш|переработай|'
                        r'edit|modify|update|fix|rewrite)', re.IGNORECASE)),
    ('read', re.compile(r'(прочитай|открой|покажи|выведи|дай|read|open|show|cat)',
                        re.IGNORECASE)),
    ('create', re.compile(r'(создай|сделай|запиши|сохрани|сформируй|create|save|make|new)',
                          re.IGNORECASE)),
]


def _agent_fs_safe(name):
    """Безопасное имя файла: только basename, без путей и опасных символов."""
    name = (name or '').strip().replace('\\', '/')
    name = name.split('/')[-1]
    name = re.sub(r'[^\wА-Яа-яЁё.\- ]+', '_', name).strip(' ._')
    return name[:120] or None


def _agent_fs_ext(name):
    ext = name.rsplit('.', 1)[-1].lower() if '.' in (name or '') else ''
    return ext if ext in _AGENT_ALL_EXTS else None


def _agent_fs_list(bot_id):
    try:
        conn = _agent_files_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT name, size FROM agent_files WHERE bot_id = %s "
                    "ORDER BY name LIMIT %s", (bot_id, _AGENT_FS_MAX_FILES))
                return [{'name': r[0], 'size': int(r[1] or 0)}
                        for r in cur.fetchall()]
        finally:
            conn.close()
    except Exception as e:
        log.warning('agent fs list failed: %s', e)
        return []


def _agent_fs_read_bytes(bot_id, name):
    """Сырой контент файла из БД. None если нет/нельзя."""
    safe = _agent_fs_safe(name)
    if not safe:
        return None
    try:
        conn = _agent_files_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT content, size FROM agent_files "
                    "WHERE bot_id = %s AND name = %s", (bot_id, safe))
                row = cur.fetchone()
        finally:
            conn.close()
        if not row:
            return None
        data = bytes(row[0])
        if len(data) > _AGENT_FS_MAX_BYTES * 4:
            return None
        return data
    except Exception as e:
        log.warning('agent fs read failed %s: %s', name, e)
        return None


def _agent_fs_read_text(bot_id, name):
    data = _agent_fs_read_bytes(bot_id, name)
    if data is None:
        return None
    safe = _agent_fs_safe(name) or name
    try:
        if _agent_fs_ext(safe) in _AGENT_DOC_EXTS:
            return _extract_doc_text(data, safe)
        return data.decode('utf-8', errors='replace')[:_DOC_TEXT_CAP]
    except Exception as e:
        log.warning('agent fs read_text failed %s: %s', name, e)
        return None


def _agent_fs_write(bot_id, name, content, ext=None, token=''):
    """Пишет файл в agent_files (UPSERT). Возвращает {name,url} или None."""
    ext = (ext or _agent_fs_ext(name) or 'txt').lower()
    if ext not in _AGENT_ALL_EXTS:
        ext = 'txt'
    base = _agent_fs_safe(name)
    if not base:
        return None
    if '.' in base:
        base = base.rsplit('.', 1)[0]
    base = base.strip(' ._') or 'file'
    fname = f'{base}.{ext}'
    try:
        content = (content or '')[:_AGENT_FS_MAX_BYTES]
        if ext == 'docx':
            import docx  # python-docx
            doc = docx.Document()
            for para in content.split('\n'):
                if para.strip():
                    doc.add_paragraph(para)
            buf = io.BytesIO()
            doc.save(buf)
            data = buf.getvalue()
        else:
            data = content.encode('utf-8')
        if len(data) > _AGENT_FS_MAX_BYTES * 4:
            return None
        conn = _agent_files_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT 1 FROM agent_files WHERE bot_id=%s AND name=%s",
                    (bot_id, fname))
                is_new = cur.fetchone() is None
                if is_new:
                    cur.execute(
                        "SELECT COUNT(*) FROM agent_files WHERE bot_id=%s",
                        (bot_id,))
                    if int(cur.fetchone()[0]) >= _AGENT_FS_MAX_FILES:
                        return None
                cur.execute(
                    "INSERT INTO agent_files (bot_id, name, content, size) "
                    "VALUES (%s,%s,%s,%s) "
                    "ON CONFLICT (bot_id, name) DO UPDATE SET "
                    "content=EXCLUDED.content, size=EXCLUDED.size, "
                    "updated_at=NOW()",
                    (bot_id, fname, psycopg2.Binary(data), len(data)))
        finally:
            conn.close()
        return _agent_fs_url(bot_id, fname, token)
    except Exception as e:
        log.warning('agent fs write failed %s: %s', fname, e)
        return None


def _agent_fs_delete(bot_id, name):
    safe = _agent_fs_safe(name)
    if not safe:
        return False
    try:
        conn = _agent_files_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM agent_files WHERE bot_id=%s AND name=%s",
                    (bot_id, safe))
                return cur.rowcount > 0
        finally:
            conn.close()
    except Exception as e:
        log.warning('agent fs delete failed %s: %s', name, e)
        return False


def _agent_file_url(bot_id, name, token=''):
    """Публичный URL скачивания файла агента (GET /api/userbot?action=agent_file)."""
    q = urllib.parse.urlencode({
        'action': 'agent_file', 'bot_id': bot_id,
        'name': name or '', 'k': token or ''})
    return f'/api/userbot?{q}'


def _agent_fs_url(bot_id, name, token=''):
    return {'name': name,
            'url': _agent_file_url(bot_id, name, token)}


def _agent_file_download(bot_id, name, token=''):
    """GET /api/userbot?action=agent_file — отдаёт файл из agent_files.
    Тот же секретный токен, что и web_chat: без k доступ закрыт."""
    if not bot_id:
        return _resp(400, {'error': 'bot_id required'})
    try:
        bot_id = int(bot_id)
    except Exception:
        return _resp(400, {'error': 'bad bot_id'})
    conn = _db()
    try:
        bot = _bot_row(conn, bot_id)
        if not bot:
            return _resp(404, {'error': 'not found'})
        bot_token = bot.get('web_token') or ''
        if bot_token and token != bot_token:
            return _resp(403, {'error': 'forbidden'})
        safe = _agent_fs_safe(name)
        if not safe:
            return _resp(404, {'error': 'not found'})
        with conn.cursor() as cur:
            cur.execute(
                "SELECT content FROM agent_files WHERE bot_id=%s AND name=%s",
                (bot_id, safe))
            row = cur.fetchone()
        if not row:
            return _resp(404, {'error': 'not found'})
        data = bytes(row[0])
        ext = _agent_fs_ext(safe) or 'txt'
        mime = _AGENT_FILE_MIME.get(ext, 'application/octet-stream')
        fname_q = urllib.parse.quote(safe)
        return {'statusCode': 200, 'isBase64Encoded': True,
                'headers': {
                    'Content-Type': mime,
                    'Content-Disposition':
                        f"attachment; filename*=UTF-8''{fname_q}",
                    'Cache-Control': 'private, max-age=3600',
                },
                'body': base64.b64encode(data).decode('ascii')}
    except Exception as e:
        log.warning('agent file download failed bot=%s name=%s: %s',
                    bot_id, name, e)
        return _resp(404, {'error': 'not found'})
    finally:
        conn.close()


def _agent_detect_file_op(user_text):
    """Определяет файловую операцию по тексту. None — не файловый запрос."""
    text = user_text or ''
    for op, rx in _FILE_OP_RES:
        if rx.search(text):
            return op
    # fallback: «удали calc.py», «покажи report.docx» — глагол + имя файла
    if _FILE_NAME_RE.search(text):
        for op, rx in _FILE_VERB_RES:
            if rx.search(text):
                return op
    return None


def _agent_file_op(bot, settings, history, user_text, knowledge, plan):
    """Обработчик файловых операций агента. None — запрос не про файлы,
    дальше обычный _agent_answer."""
    if not _is_agent(bot):
        return None
    op = _agent_detect_file_op(user_text)
    if not op:
        return None
    bot_id = bot.get('id')
    ftoken = bot.get('web_token') or ''
    matches = _FILE_NAME_RE.findall(user_text or '')
    fname = _agent_fs_safe(matches[-1]) if matches else None

    def _llm_file_content(instruction, current=None, name_hint='file'):
        parts = []
        if current is not None:
            parts.append(f'Текущий файл «{name_hint}»:\n```\n{current[:8000]}\n```')
        parts.append(f'Задание пользователя: {instruction[:2500]}')
        parts.append('ВАЖНО: ответь ТОЛЬКО содержимым файла — без пояснений, '
                     'без markdown-обёртки, без «вот файл».')
        ctx = '\n\n'.join(parts)
        text, model = _ai_answer(bot, settings, history, user_text, knowledge,
                                 plan, agent_ctx=ctx)
        return (text or '').strip(), model

    if op == 'list':
        files = _agent_fs_list(bot_id)
        if not files:
            text = ('Пока у меня нет сохранённых файлов. Попросите '
                    '«создай файл …» — и я его сделаю.')
        else:
            lines = [f'📁 Мои файлы ({len(files)}):']
            for f in files:
                kb = f['size'] / 1024
                sz = f'{kb:.0f} КБ' if kb >= 1 else f'{f["size"]} Б'
                lines.append(f'• {f["name"]} ({sz}) — '
                             f'{_agent_file_url(bot_id, f["name"], ftoken)}')
            text = '\n'.join(lines)
        return {'text': text, 'model': None, 'file': None}

    if op == 'delete':
        if not fname:
            return {'text': 'Какой файл удалить? Назовите имя, например: '
                            '«удали файл notes.txt».', 'model': None, 'file': None}
        ok = _agent_fs_delete(bot_id, fname)
        text = (f'Файл «{fname}» удалён.' if ok else
                f'Файл «{fname}» не найден в моих файлах. '
                f'Попросите «список файлов», чтобы увидеть что есть.')
        return {'text': text, 'model': None, 'file': None}

    if op == 'read':
        if not fname:
            return {'text': 'Какой файл прочитать? Назовите имя, например: '
                            '«прочитай файл notes.txt».', 'model': None, 'file': None}
        content = _agent_fs_read_text(bot_id, fname)
        if content is None:
            return {'text': f'Файл «{fname}» не найден или недоступен.',
                    'model': None, 'file': None}
        ctx = (f'[Пользователь просит прочитать файл «{fname}». '
               f'Его содержимое:\n```\n{content[:12000]}\n```\n'
               'Ответь на вопрос пользователя, опираясь на содержимое файла.]')
        answer, model = _ai_answer(bot, settings, history, user_text, knowledge,
                                   plan, agent_ctx=ctx)
        return {'text': answer or f'Содержимое файла «{fname}»:\n{content[:3000]}',
                'model': model, 'file': _agent_fs_url(bot_id, fname, ftoken)}

    if op == 'edit':
        if not fname:
            return {'text': 'Какой файл изменить? Назовите имя и что поправить, '
                            'например: «измени файл notes.txt — добавь раздел про цены».',
                    'model': None, 'file': None}
        current = _agent_fs_read_text(bot_id, fname)
        if current is None:
            return {'text': f'Файл «{fname}» не найден. Сначала создайте его '
                            'или попросите «список файлов».', 'model': None,
                    'file': None}
        new_content, model = _llm_file_content(user_text, current=current,
                                               name_hint=fname)
        if not new_content:
            return {'text': 'Не удалось обновить файл — попробуйте ещё раз.',
                    'model': model, 'file': None}
        file_info = _agent_fs_write(bot_id, fname, new_content,
                                    ext=_agent_fs_ext(fname), token=ftoken)
        text = (f'Файл «{fname}» обновлён — новая версия во вложении.'
                if file_info else
                f'Файл «{fname}» обновлён, но не удалось сохранить копию.')
        return {'text': text, 'model': model, 'file': file_info}

    # op == 'create'
    if fname:
        name = fname
        ext = _agent_fs_ext(fname)
    else:
        base = re.sub(r'[^\wа-яёА-ЯЁ\-]+', '_', (user_text or ''))[:40].strip('_') or 'file'
        low = (user_text or '').lower()
        if re.search(r'(python|\.py\b|скрипт|код)', low):
            ext = 'py'
        elif 'json' in low:
            ext = 'json'
        elif re.search(r'(xmcd|mathcad|xml)', low):
            ext = 'xmcd'
        elif re.search(r'(таблиц|csv)', low):
            ext = 'csv'
        elif re.search(r'(документ|docx|word|отч[её]т|методичк)', low):
            ext = 'docx'
        else:
            ext = 'txt'
        name = f'{base}.{ext}'
    content, model = _llm_file_content(user_text, name_hint=name)
    if not content:
        return {'text': 'Не удалось создать файл — попробуйте ещё раз.',
                'model': model, 'file': None}
    file_info = _agent_fs_write(bot_id, name, content, ext=ext, token=ftoken)
    if not file_info:
        return {'text': 'Не удалось сохранить файл — попробуйте ещё раз.',
                'model': model, 'file': None}
    text = (f'Готово! Создал файл «{file_info["name"]}» — он во вложении. '
            'Могу прочитать, изменить или удалить его — просто скажите.')
    return {'text': text, 'model': model, 'file': file_info}


def _agent_answer(bot, settings, history, user_text, knowledge, plan,
                  attachments=None):
    """Ответ ИИ-агента: медиа-контекст + веб-поиск + LLM + опциональный файл.
    Возвращает dict {text, model, file}."""
    ctx_parts, notes = [], []
    # Глобальный дедлайн запроса (21.12.2026): покрывает медиа + поиск +
    # LLM + cheap-fallback — иначе сумма фаз пробивала nginx proxy_read_timeout.
    deadline = time.time() + 3600
    if attachments:
        media_ctx, notes = _agent_media_context(attachments, user_text,
                                                deadline=deadline)
        if media_ctx:
            ctx_parts.append(media_ctx)
    search_ctx = None
    if time.time() < deadline - 35:  # Tavily timeout=30 — не стартуем впритык
        search_ctx = _agent_search_context(user_text)
    if search_ctx:
        ctx_parts.append(search_ctx)
    agent_ctx = '\n\n'.join(ctx_parts)
    wants_file = bool(_EDIT_DOC_RE.search(user_text or ''))

    text, model = _ai_answer(bot, settings, history, user_text, knowledge,
                             plan, agent_ctx=agent_ctx, deadline=deadline)
    file_info = None
    if wants_file and text:
        file_info = _save_agent_file(text, user_text, bot_id=bot.get('id'),
                                     token=bot.get('web_token') or '')
        if file_info:
            short = text if len(text) <= 1200 else text[:1200] + '…'
            text = (f'{short}\n\n📄 Полная версия документа — во вложении: '
                    f'{file_info["name"]}')
    if notes:
        text = (text or '') + '\n\n' + '\n'.join(f'⚠️ {n}' for n in notes)
    return {'text': text, 'model': model, 'file': file_info}


def _mcp_tools(settings):
    """Загрузить инструменты из MCP-серверов настроек. Возвращает (tools_openai, tool->server)."""
    servers = settings.get('mcp_servers') if isinstance(settings, dict) else None
    if not isinstance(servers, list) or not servers:
        return [], {}
    tools = []
    mapping = {}
    try:
        import sys as _sys
        bd = str(_BACKEND)
        if bd not in _sys.path:
            _sys.path.append(bd)
        from shared import mcp_client as _mc
    except Exception as e:
        log.error('mcp_client import failed: %s', e)
        return [], {}
    for srv in servers:
        try:
            for t in _mc.list_tools(srv):
                tools.append({
                    'type': 'function',
                    'function': {
                        'name': t['name'],
                        'description': t.get('description', '') or '',
                        'parameters': t.get('inputSchema') or {'type': 'object', 'properties': {}},
                    }
                })
                mapping[t['name']] = srv
        except Exception as e:
            log.warning('MCP list_tools failed (%s): %s', srv, e)
    return tools, mapping


def _mcp_ai_answer(bot, settings, history, user_text, knowledge, plan='free',
                    agent_ctx=None, deadline=None):
    """LLM-ответ с вызовом инструментов MCP (agent loop)."""
    tools, mapping = _mcp_tools(settings)
    if not tools:
        return _ai_answer(bot, settings, history, user_text, knowledge, plan=plan,
                          agent_ctx=agent_ctx, deadline=deadline)
    query = _build_query(bot, settings, history, user_text, knowledge, agent_ctx=agent_ctx)
    lang = settings.get('language') or 'ru'
    model = (settings.get('ai_model') or '').strip()
    if settings.get('profanity_mode'):
        mid = 'gpt-6-luna'
    else:
        mid = model if (model and _model_allowed(plan, model)) else _DEFAULT_MODEL
    lp = _llm_providers()
    provider = lp.provider_for_model(mid) if lp is not None else 'openai_gpt4o'
    # messages
    msgs = []
    # история
    for m in (history or []):
        role = m.get('role') if isinstance(m, dict) else None
        content = m.get('content') if isinstance(m, dict) else None
        if role in ('user', 'assistant') and content:
            msgs.append({'role': role, 'content': content})
    msgs.append({'role': 'user', 'content': user_text})
    # system prompt в начало
    msgs.insert(0, {'role': 'system', 'content': query})
    try:
        import sys as _sys
        bd = str(_BACKEND)
        if bd not in _sys.path:
            _sys.path.append(bd)
        from shared.llm import call_llm
        from shared import mcp_client as _mc
    except Exception as e:
        log.error('imports failed: %s', e)
        return _ai_answer(bot, settings, history, user_text, knowledge, plan=plan,
                          agent_ctx=agent_ctx, deadline=deadline)
    if deadline is None:
        deadline = time.time() + 3600
    for _iter in range(8):
        if time.time() >= deadline:
            break
        try:
            _tleft = max(10, int(deadline - time.time()))
            res = call_llm(provider, '', language=lang,
                           timeout=min(45, _tleft), model_id=mid,
                           messages=msgs, tools=tools, max_tokens=2000)
        except Exception as e:
            log.warning('MCP LLM call failed: %s', e)
            break
        tcs = res.get('tool_calls') or []
        am = res.get('assistant_message')
        if not am:
            am = {'role': 'assistant', 'content': res.get('text') or '', 'tool_calls': tcs}
        msgs.append(am)
        if not tcs:
            text = (res.get('text') or '').strip()
            if text:
                return text, mid
            break
        for tc in tcs:
            fn = tc.get('function', {}) if isinstance(tc, dict) else {}
            name = fn.get('name')
            try:
                args = json.loads(fn.get('arguments') or '{}')
            except Exception:
                args = {}
            srv = mapping.get(name)
            try:
                result = _mc.call_tool(srv, name, args) if srv else 'unknown tool'
            except Exception as e:
                result = f'error: {e}'
            msgs.append({'role': 'tool', 'tool_call_id': tc.get('id'), 'content': str(result)[:4000]})
    # fallback
    return _ai_answer(bot, settings, history, user_text, knowledge, plan=plan,
                      agent_ctx=agent_ctx, deadline=deadline)


def _mcp_tools(settings):
    """Загрузить инструменты из MCP-серверов настроек. Возвращает (tools_openai, tool->server)."""
    servers = settings.get('mcp_servers') if isinstance(settings, dict) else None
    if not isinstance(servers, list) or not servers:
        return [], {}
    tools = []
    mapping = {}
    try:
        import sys as _sys
        bd = str(_BACKEND)
        if bd not in _sys.path:
            _sys.path.append(bd)
        from shared import mcp_client as _mc
    except Exception as e:
        log.error('mcp_client import failed: %s', e)
        return [], {}
    for srv in servers:
        try:
            for t in _mc.list_tools(srv):
                tools.append({
                    'type': 'function',
                    'function': {
                        'name': t['name'],
                        'description': t.get('description', '') or '',
                        'parameters': t.get('inputSchema') or {'type': 'object', 'properties': {}},
                    }
                })
                mapping[t['name']] = srv
        except Exception as e:
            log.warning('MCP list_tools failed (%s): %s', srv, e)
    return tools, mapping


def _mcp_ai_answer(bot, settings, history, user_text, knowledge, plan='free',
                    agent_ctx=None, deadline=None):
    """LLM-ответ с вызовом инструментов MCP (agent loop)."""
    tools, mapping = _mcp_tools(settings)
    if not tools:
        return _ai_answer(bot, settings, history, user_text, knowledge, plan=plan,
                          agent_ctx=agent_ctx, deadline=deadline)
    query = _build_query(bot, settings, history, user_text, knowledge, agent_ctx=agent_ctx)
    lang = settings.get('language') or 'ru'
    model = (settings.get('ai_model') or '').strip()
    mid = model if (model and _model_allowed(plan, model)) else _DEFAULT_MODEL
    lp = _llm_providers()
    provider = lp.provider_for_model(mid) if lp is not None else 'openai_gpt4o'
    # messages
    msgs = []
    # история
    for m in (history or []):
        role = m.get('role') if isinstance(m, dict) else None
        content = m.get('content') if isinstance(m, dict) else None
        if role in ('user', 'assistant') and content:
            msgs.append({'role': role, 'content': content})
    msgs.append({'role': 'user', 'content': user_text})
    # system prompt в начало
    msgs.insert(0, {'role': 'system', 'content': query})
    try:
        import sys as _sys
        bd = str(_BACKEND)
        if bd not in _sys.path:
            _sys.path.append(bd)
        from shared.llm import call_llm
        from shared import mcp_client as _mc
    except Exception as e:
        log.error('imports failed: %s', e)
        return _ai_answer(bot, settings, history, user_text, knowledge, plan=plan,
                          agent_ctx=agent_ctx, deadline=deadline)
    if deadline is None:
        deadline = time.time() + 3600
    for _iter in range(8):
        if time.time() >= deadline:
            break
        try:
            _tleft = max(10, int(deadline - time.time()))
            res = call_llm(provider, '', language=lang,
                           timeout=min(45, _tleft), model_id=mid,
                           messages=msgs, tools=tools, max_tokens=2000)
        except Exception as e:
            log.warning('MCP LLM call failed: %s', e)
            break
        tcs = res.get('tool_calls') or []
        am = res.get('assistant_message')
        if not am:
            am = {'role': 'assistant', 'content': res.get('text') or '', 'tool_calls': tcs}
        msgs.append(am)
        if not tcs:
            text = (res.get('text') or '').strip()
            if text:
                return text, mid
            break
        for tc in tcs:
            fn = tc.get('function', {}) if isinstance(tc, dict) else {}
            name = fn.get('name')
            try:
                args = json.loads(fn.get('arguments') or '{}')
            except Exception:
                args = {}
            srv = mapping.get(name)
            try:
                result = _mc.call_tool(srv, name, args) if srv else 'unknown tool'
            except Exception as e:
                result = f'error: {e}'
            msgs.append({'role': 'tool', 'tool_call_id': tc.get('id'), 'content': str(result)[:4000]})
    # fallback
    return _ai_answer(bot, settings, history, user_text, knowledge, plan=plan,
                      agent_ctx=agent_ctx, deadline=deadline)


def _ai_answer(bot, settings, history, user_text, knowledge, plan='free',
               agent_ctx=None, deadline=None):
    """LLM-ответ. call_llm даёт provider-резолв и кэш; персона уходит в query.
    Возвращает (text, model_id|None) — model нужен для fair-use веса."""
    _mcp = settings.get('mcp_servers') if isinstance(settings, dict) else None
    if isinstance(_mcp, list) and _mcp:
        return _mcp_ai_answer(bot, settings, history, user_text, knowledge, plan=plan,
                              agent_ctx=agent_ctx, deadline=deadline)
    _mcp = settings.get('mcp_servers') if isinstance(settings, dict) else None
    if isinstance(_mcp, list) and _mcp:
        return _mcp_ai_answer(bot, settings, history, user_text, knowledge, plan=plan,
                              agent_ctx=agent_ctx, deadline=deadline)
    try:
        backend_dir = str(_BACKEND)
        if backend_dir not in sys.path:
            sys.path.append(backend_dir)
        from shared.llm import call_llm  # noqa: WPS433 — ленивый импорт
    except Exception as e:
        log.error('call_llm import failed: %s', e)
        return None, None
    query = _build_query(bot, settings, history, user_text, knowledge,
                         agent_ctx=agent_ctx)
    lang = settings.get('language') or 'ru'
    model = (settings.get('ai_model') or '').strip()
    candidates = []
    # Режим 18+ (profanity_mode): дешёвые модели отказываются от мата —
    # автоматически ставим «негейтованную» DeepSeek V3.2 (AI Tunnel) первой,
    # если тариф владельца позволяет mid-модели (limited+).
    if settings.get('profanity_mode'):
        # Сначала быстрая и дешёвая PlusVibe-модель (gpt-6-luna),
        # проверенная на мат. Медленный deepseek — только запасным.
        candidates.append('gpt-6-luna')
        _mat_model = 'aitunnel:deepseek-v3.2'
        if _model_allowed(plan, _mat_model):
            candidates.append(_mat_model)
    # Платный апгрейд модели: тир модели ограничен тарифом владельца
    # (free/optimal=cheap, limited=+mid, premium/partner=+top);
    # запрещённая молча откатывается на дешёвый _DEFAULT_MODEL.
    if model and model != _DEFAULT_MODEL and _model_allowed(plan, model):
        candidates.append(model)
    candidates.append(_DEFAULT_MODEL)
    tried = set()
    lp = _llm_providers()
    # Общий дедлайн LLM-фазы: worst-case цепочка кандидатов иначе живёт
    # дольше nginx proxy_read_timeout → 504 при ещё работающем backend.
    # 21.12.2026: deadline может прийти снаружи (_agent_answer) — тогда он
    # покрывает и медиа/поиск до этого вызова.
    if deadline is None:
        deadline = time.time() + 3600
    for mid in candidates:
        if time.time() >= deadline:
            log.warning('LLM candidates deadline exceeded, fallback to cheap')
            break
        if mid in tried or mid in _BAD_MODELS:
            continue
        # 01.12.2026: провайдер по модели; vsegpt-модели при VSEGPT_DISABLED
        # уходят на дешёвый provod через provider_for_model + candidates.
        provider = lp.provider_for_model(mid) if lp is not None else 'openai_gpt4o'
        if lp is not None and lp.is_dead(provider):
            continue
        tried.add(mid)
        # mid/top — reasoning-модели: при дефолтных 700 токенах «съедают»
        # лимит на размышления и отдают пустой текст (бенчмарк 15.12.2026).
        is_heavy = _model_tier(mid) != 'cheap'
        for attempt in (1, 2):
            try:
                _tleft = max(10, int(deadline - time.time()))
                res = call_llm(provider, query, language=lang,
                               timeout=min(50 if is_heavy else 35, _tleft),
                               model_id=mid,
                               max_tokens=2000 if is_heavy else None)
                text = ((res or {}).get('text') or '').strip()
                if text:
                    return text, mid
                log.warning('LLM returned empty text (model=%s, attempt=%d)', mid, attempt)
                if attempt == 1:
                    time.sleep(1.5)
                    continue
                break
            except Exception as e:
                log.warning('LLM call failed (model=%s, attempt=%d): %s: %s',
                            mid, attempt, type(e).__name__, e)
                if lp is not None and type(e).__name__ == 'VseGPTBillingError':
                    lp.mark_dead(provider)
                elif lp is not None and ('timed out' in str(e).lower() or 'timeout' in str(e).lower()):
                    lp.mark_dead(provider, 600)
                emsg = str(e).lower()
                if mid != _DEFAULT_MODEL and ('not found' in emsg or 'недоступны' in emsg):
                    # модель отозвана/не существует — больше не пробуем в этом процессе
                    _BAD_MODELS.add(mid)
                    break
                if attempt == 1 and _transient_error(e):
                    time.sleep(1.5)
                    continue
                break
    _left = deadline - time.time()
    if _left < 12:
        log.warning('cheap fallback skipped: request deadline near')
        return None, None
    return _cheap_answer(query, budget=_left), None


# ---------------------------------------------------------------------------
# CRM-синхронизация лидов (04.12.2026): телефон/e-mail из диалога → amoCRM.
# Конфиг — crm_integrations (bot-builder): crm_type='amocrm', is_active,
# api_key = долгосрочный Bearer-токен amoCRM, settings.subdomain = поддомен
# аккаунта, settings.sync_mode = 'contacts' (только при найденных контактах,
# по умолчанию) | 'always' (каждый новый диалог один раз).
# ---------------------------------------------------------------------------

_PHONE_RE = re.compile(r'(?:\+7|8)[\s\-()]*(?:\(?\d{3}\)?|\d{3})[\s\-()]*\d{3}[\s\-()]*\d{2}[\s\-()]*\d{2}')
_EMAIL_RE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')

_CRM_SYNC_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS crm_sync_log (
    id BIGSERIAL PRIMARY KEY,
    bot_id INTEGER NOT NULL,
    crm_id BIGINT NOT NULL,
    chat_id TEXT NOT NULL,
    external_id TEXT,
    status TEXT NOT NULL DEFAULT 'ok',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (bot_id, crm_id, chat_id)
);
"""
_crm_table_ready = False


def _extract_lead(text, frm):
    """Контакты лида из текста пользователя + профиль Telegram."""
    lead = {}
    m = _PHONE_RE.search(text or '')
    if m:
        lead['phone'] = re.sub(r'\D', '', m.group(0))
        if lead['phone'].startswith('8') and len(lead['phone']) == 11:
            lead['phone'] = '+7' + lead['phone'][1:]
        elif not lead['phone'].startswith('+'):
            lead['phone'] = '+' + lead['phone']
    m = _EMAIL_RE.search(text or '')
    if m:
        lead['email'] = m.group(0)[:200]
    name = ' '.join(x for x in ((frm or {}).get('first_name'), (frm or {}).get('last_name')) if x).strip()
    if name:
        lead['name'] = name[:200]
    elif (frm or {}).get('username'):
        lead['name'] = ('@' + frm['username'])[:200]
    return lead


def _amo_subdomain(settings, webhook_url):
    sub = str((settings or {}).get('subdomain') or '').strip().lower()
    if sub:
        return sub.split('.')[0]
    host = ''
    try:
        from urllib.parse import urlparse
        host = (urlparse(webhook_url or '').hostname or '').lower()
    except Exception:
        pass
    if host.endswith('.amocrm.ru'):
        return host[:-len('.amocrm.ru')]
    if host.endswith('.amocrm.com'):
        return host[:-len('.amocrm.com')]
    return ''


def _amo_create_contact(token, subdomain, lead):
    """POST /api/v4/contacts — долгосрочный Bearer-токен amoCRM."""
    fields = []
    if lead.get('phone'):
        fields.append({'field_code': 'PHONE', 'values': [{'value': lead['phone']}]})
    if lead.get('email'):
        fields.append({'field_code': 'EMAIL', 'values': [{'value': lead['email']}]})
    payload = [{
        'name': lead.get('name') or 'Контакт из Telegram-бота',
        'custom_fields_values': fields,
    }]
    url = f'https://{subdomain}.amocrm.ru/api/v4/contacts'
    req = urllib.request.Request(
        url, data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
        method='POST',
        headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json',
                 'User-Agent': _UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        body = json.loads(r.read().decode('utf-8'))
    contacts = ((body or {}).get('_embedded') or {}).get('contacts') or []
    return str(contacts[0].get('id')) if contacts else ''


def _maybe_crm_sync(conn, bot, frm, chat_id, text):
    """Синк лида в amoCRM. Идемпотентно: один контакт на диалог на интеграцию."""
    global _crm_table_ready
    bot_id = bot['id']
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, crm_type, api_key, webhook_url, settings FROM crm_integrations "
                "WHERE bot_id = %s AND is_active = TRUE", (bot_id,))
            rows = cur.fetchall()
    except Exception as e:
        log.warning('crm integrations load failed: %s', e)
        return
    amocrm = [r for r in rows if (r[1] or '').lower() in ('amocrm', 'amo')]
    if not amocrm:
        return
    lead = _extract_lead(text, frm)
    chat_key = str(chat_id)
    for crm_id, _t, api_key, webhook_url, settings in amocrm:
        if not api_key:
            continue
        try:
            settings = settings if isinstance(settings, dict) else json.loads(settings or '{}')
        except Exception:
            settings = {}
        mode = str(settings.get('sync_mode') or 'contacts')
        has_contacts = bool(lead.get('phone') or lead.get('email'))
        if mode != 'always' and not has_contacts:
            continue
        try:
            if not _crm_table_ready:
                with conn.cursor() as cur:
                    cur.execute(_CRM_SYNC_TABLE_SQL)
                _crm_table_ready = True
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT 1 FROM crm_sync_log WHERE bot_id=%s AND crm_id=%s AND chat_id=%s",
                    (bot_id, crm_id, chat_key))
                if cur.fetchone():
                    continue
            subdomain = _amo_subdomain(settings, webhook_url)
            if not subdomain:
                log.warning('amocrm sync skipped bot %s: no subdomain', bot_id)
                continue
            external_id = _amo_create_contact(api_key, subdomain, lead)
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO crm_sync_log (bot_id, crm_id, chat_id, external_id, status) "
                    "VALUES (%s,%s,%s,%s,'ok') ON CONFLICT (bot_id,crm_id,chat_id) DO NOTHING",
                    (bot_id, crm_id, chat_key, external_id))
            log.info('amocrm sync ok bot %s chat %s contact %s', bot_id, chat_key, external_id)
        except Exception as e:
            log.warning('amocrm sync failed bot %s chat %s: %s', bot_id, chat_key, e)
            try:
                with conn.cursor() as cur:
                    cur.execute(_CRM_SYNC_TABLE_SQL)
                    cur.execute(
                        "INSERT INTO crm_sync_log (bot_id, crm_id, chat_id, status) "
                        "VALUES (%s,%s,%s,'error') ON CONFLICT (bot_id,crm_id,chat_id) "
                        "DO UPDATE SET status='error', created_at=NOW()",
                        (bot_id, crm_id, chat_key))
            except Exception:
                pass


# ---------------------------------------------------------------------------
# обработка апдейтов
# ---------------------------------------------------------------------------

def _tg_attachments(token, proxy, message):
    """Вложения Telegram-сообщения → [{kind, name, mime, data}] (только для агентов)."""
    atts = []
    photos = message.get('photo') or []
    if photos:
        fid = (photos[-1] or {}).get('file_id')
        if fid:
            data = _tg_download(token, proxy, fid)
            if data:
                atts.append({'kind': 'image', 'name': 'photo.jpg',
                             'mime': 'image/jpeg', 'data': data})
    doc = message.get('document') or {}
    fid = doc.get('file_id')
    if fid:
        mime = doc.get('mime_type') or ''
        data = _tg_download(token, proxy, fid)
        if data:
            if mime.startswith('image/'):
                # 21.12.2026: скриншоты/картинки, отправленные как ФАЙЛ
                # (document+mime image/*), раньше пропускались — бот «не видел»
                # изображение и не выполнял задание. Теперь = kind 'image'.
                atts.append({'kind': 'image',
                             'name': doc.get('file_name') or 'image',
                             'mime': mime, 'data': data})
            else:
                atts.append({'kind': 'doc',
                             'name': doc.get('file_name') or 'document',
                             'mime': mime, 'data': data})
    return atts


def _handle_message(conn, bot, token, proxy, message):
    chat = message.get('chat') or {}
    chat_id = chat.get('id')
    if chat_id is None:
        return
    text = (message.get('text') or message.get('caption') or '').strip()
    frm = message.get('from') or {}
    uname = frm.get('username') or frm.get('first_name') or '?'
    # Вложения для любого бота: фото → OCR+vision, документ → текст.
    attachments = _tg_attachments(token, proxy, message)
    if not text:
        if attachments:
            text = '[Пользователь отправил вложение без текста]'
        else:
            if any(k in message for k in ('new_chat_members', 'left_chat_member', 'pinned_message')):
                return
            _send_text(token, proxy, chat_id,
                        'Пока я понимаю только текстовые сообщения. Напишите ваш вопрос текстом.')
            return
    log.info('bot %s chat %s from %s: %s', bot['id'], chat_id, uname,
             text[:160].replace('\n', ' '))

    settings = _settings(bot)
    history = _history(conn, bot['id'], chat_id)  # до записи текущего сообщения
    _save(conn, bot['id'], chat_id, text, 'in')
    _save_contact(conn, bot['id'], frm, _extract_lead(text, frm))

    # 1) Первое касание: бот обязан написать первым (жалоба 18.10.2026 — он молчал,
    #    а у пользователя накопились неотвеченные сообщения из-за «мёртвого» webhook).
    welcome_sent = False
    if _first_contact(conn, bot['id'], chat_id):
        welcome = _welcome(settings, bot.get('name'), bot.get('description'))
        if welcome and _send_text(token, proxy, chat_id, welcome):
            _save(conn, bot['id'], chat_id, welcome, 'out')
            welcome_sent = True

    low = text.lower()
    # 2) команды
    if low.startswith('/start') or low.startswith('/help') or low in ('start', 'помощь'):
        if not welcome_sent:
            welcome = _welcome(settings, bot.get('name'), bot.get('description'))
            if _send_text(token, proxy, chat_id, welcome):
                _save(conn, bot['id'], chat_id, welcome, 'out')
        return

    if settings.get('autoReply') is False:
        log.info('bot %s: autoReply disabled, skip reply', bot['id'])
        return

    if not _within_hours(settings):
        notice = 'Сейчас нерабочее время. Я отвечу, когда снова буду на связи.'
        if _send_text(token, proxy, chat_id, notice):
            _save(conn, bot['id'], chat_id, notice, 'out')
        return

    max_per_day = int(settings.get('maxMessagesPerDay') or 0)
    if max_per_day and _count_in_24h(conn, bot['id'], chat_id) >= max_per_day:
        notice = f'Достигнут дневной лимит сообщений ({max_per_day}). Продолжим завтра.'
        if _send_text(token, proxy, chat_id, notice):
            _save(conn, bot['id'], chat_id, notice, 'out')
        return

    # 6) Месячный лимит сообщений тарифа владельца (экономика 05.12.2026).
    # Проверяем до генерации ответа; уведомление — один раз на чат за процесс.
    plan = _owner_plan(conn, bot.get('user_id'))
    msg_limit = _PLAN_MSG_LIMITS.get(plan, _PLAN_MSG_LIMITS['free'])
    over_limit = (msg_limit is not None
                  and _month_msg_count(conn, bot.get('user_id')) >= msg_limit)
    if over_limit and not _consume_msg_credit(conn, bot.get('user_id')):
        key = (bot['id'], chat_id)
        if key not in _limit_notified:
            _limit_notified.add(key)
            notice = ('Лимит сообщений на текущем тарифе исчерпан — он обновится '
                      'в начале следующего месяца. Владелец бота может улучшить '
                      'тариф или докупить пакет сообщений в личном кабинете '
                      'платформы.')
            if _send_text(token, proxy, chat_id, notice):
                _save(conn, bot['id'], chat_id, notice, 'out')
        return

    # 6б) Взвешенный fair-use потолок премиальных моделей (07.12.2026):
    # premium/partner ограничены не только числом сообщений, но и «весом»
    # LLM-ответов — премиальная модель считается дороже. Пакеты сообщений
    # этот потолок не обходят: они оплачивают сообщения, а не себестоимость.
    weight_limit = _PLAN_WEIGHT_LIMITS.get(plan)
    if weight_limit and _month_llm_weight(conn, bot.get('user_id')) >= weight_limit:
        key = (bot['id'], chat_id)
        if key not in _limit_notified:
            _limit_notified.add(key)
            notice = ('Достигнут лимит использования премиальных моделей на текущем '
                      'тарифе (fair use) — он обновится в начале следующего месяца. '
                      'Ответы на базовых моделях продолжают работать.')
            if _send_text(token, proxy, chat_id, notice):
                _save(conn, bot['id'], chat_id, notice, 'out')
        return

    # 3) триггеры сценариев
    answer = _scenario_answer(bot, text)
    # 4) обучающие пары
    if not answer:
        answer = _faq_answer(conn, bot['id'], text)
    # 5) LLM (для ai-agent — с медиа-контекстом, веб-поиском и файлами)
    llm_model = None
    agent_file = None
    if not answer:
        knowledge = _knowledge(conn, bot['id'], text)
        _fc = _files_context(settings)
        if _fc:
            knowledge = (knowledge + '\n\n' + _fc) if knowledge else _fc
        _facts = _load_user_facts(conn, bot['id'], chat_id)
        if _facts:
            _fblock = 'Память о пользователе (факты из прошлых разговоров):\n' + '\n'.join(f'- {f}' for f in _facts)
            knowledge = (knowledge + '\n\n' + _fblock) if knowledge else _fblock
        if _is_agent(bot) or _has_tools(settings):
            fop = _agent_file_op(bot, settings, history, text, knowledge, plan)
            if fop is not None:
                answer = fop['text']
                llm_model = fop.get('model')
                agent_file = fop.get('file')
            else:
                arep = _agent_answer(bot, settings, history, text, knowledge,
                                     plan, attachments=attachments)
                answer, llm_model = arep['text'], arep['model']
                agent_file = arep.get('file')
        else:
            _req_deadline = time.time() + 3600
            mctx = ''
            if attachments:
                mctx, _mnotes = _agent_media_context(attachments, text,
                                                     deadline=_req_deadline)
            _sctx = None
            if time.time() < _req_deadline - 35:
                _sctx = _agent_search_context(text)
            agent_ctx = '\n\n'.join(x for x in (mctx, _sctx) if x) or None
            answer, llm_model = _ai_answer(bot, settings, history, text, knowledge, plan,
                                           agent_ctx=agent_ctx, deadline=_req_deadline)
    if not answer:
        answer = ('Извините, не получилось сформировать ответ. '
                  'Попробуйте, пожалуйста, ещё раз чуть позже.')
    answer = _output_guard(answer)
    # responseDelay из настроек бота — пауза «перед ответом» (владелец задаёт её в
    # конструкторе, но раньше она нигде не использовалась). Кап 10 c, чтобы один
    # бот не тормозил поллинг остальных.
    try:
        delay = int(settings.get('responseDelay') or 0)
    except (TypeError, ValueError):
        delay = 0
    if delay > 0:
        time.sleep(min(delay, 10))
    if _send_text(token, proxy, chat_id, answer):
        _save(conn, bot['id'], chat_id, answer, 'out', llm_model=llm_model)
        try:
            import threading as _th
            _th.Thread(target=_extract_and_store_facts,
                       args=(bot['id'], chat_id, text, answer), daemon=True).start()
        except Exception:
            pass
    if agent_file:
        _send_document(token, proxy, chat_id, agent_file)
        _save(conn, bot['id'], chat_id,
              f'[файл: {agent_file.get("name")}]', 'out', llm_model=llm_model)
    _maybe_crm_sync(conn, bot, frm, chat_id, text)


def _handle_callback(conn, bot, token, proxy, cq):
    cq_id = cq.get('id')
    if cq_id:
        _tg('answerCallbackQuery', token, proxy, {'callback_query_id': cq_id})
    data = (cq.get('data') or '').strip()[:500]
    msg = cq.get('message') or {}
    chat_id = (msg.get('chat') or {}).get('id')
    if data and chat_id is not None:
        synthetic = {'chat': {'id': chat_id}, 'from': cq.get('from') or {}, 'text': data}
        _handle_message(conn, bot, token, proxy, synthetic)


def _password_ok(settings, password):
    """Проверка пароля доступа к боту (settings.access_password_hash = sha256:salt)."""
    import hashlib
    h = (settings.get('access_password_hash') or '')
    if not h or ':' not in h:
        return True  # пароль не установлен — доступ открыт
    digest, salt = h.split(':', 1)
    return hashlib.sha256((salt + (password or '')).encode('utf-8')).hexdigest() == digest


def _web_chat(body):
    """Веб-чат standalone-приложения бота (/bot-app/:id): тот же конвейер,
    что и Telegram (welcome → сценарии → FAQ → LLM), но ответ возвращается
    JSON'ом, без Telegram API. Пароль бота (если задан) обязателен."""
    try:
        bot_id = int(body.get('bot_id') or 0)
        text = (body.get('message') or '').strip()[:2000]
        sid = re.sub(r'[^A-Za-z0-9_-]', '', str(body.get('session_id') or 'anon'))[:64] or 'anon'
        chat_id = f'web_{bot_id}_{sid}'
        if not bot_id or not text:
            return _resp(400, {'ok': False, 'error': 'Нужны bot_id и message'})
        conn = _db()
        try:
            bot = _bot_row(conn, bot_id)
            if not bot:
                return _resp(404, {'ok': False, 'error': 'Бот не найден'})
            # Секретная ссылка: бот доступен только по токену из ссылки владельца.
            bot_token = (bot.get('web_token') or '').strip()
            req_token = str(body.get('token') or body.get('key') or body.get('k')
                           or body.get('web_token') or '').strip()
            if bot_token and req_token != bot_token:
                return _resp(403, {'ok': False, 'error': 'Неверная или устаревшая ссылка на бота'})
            settings = _settings(bot)
            if not _password_ok(settings, body.get('password')):
                return _resp(200, {'ok': False, 'need_password': True,
                                   'error': 'Бот защищён паролем'})

            history = _history(conn, bot['id'], chat_id)
            _save(conn, bot['id'], chat_id, text, 'in')

            low = text.lower()
            if _first_contact(conn, bot['id'], chat_id) or low.startswith('/start'):
                welcome = _welcome(settings, bot.get('name'), bot.get('description'))
                if welcome:
                    _save(conn, bot['id'], chat_id, welcome, 'out')
                    if low.startswith('/start') or low in ('start', 'помощь'):
                        return _resp(200, {'ok': True, 'reply': welcome})
            if low.startswith('/start') or low.startswith('/help') or low in ('start', 'помощь'):
                return _resp(200, {'ok': True,
                                   'reply': _welcome(settings, bot.get('name'), bot.get('description'))})
            if settings.get('autoReply') is False:
                return _resp(200, {'ok': True, 'reply': ''})

            answer = _scenario_answer(bot, text)
            if not answer:
                answer = _faq_answer(conn, bot['id'], text)
            llm_model = None
            agent_file = None
            if not answer:
                knowledge = _knowledge(conn, bot['id'], text)
                _fc = _files_context(settings)
                if _fc:
                    knowledge = (knowledge + '\n\n' + _fc) if knowledge else _fc
                _facts = _load_user_facts(conn, bot['id'], chat_id)
                if _facts:
                    _fblock = 'Память о пользователе (факты из прошлых разговоров):\n' + '\n'.join(f'- {f}' for f in _facts)
                    knowledge = (knowledge + '\n\n' + _fblock) if knowledge else _fblock
                plan = _owner_plan(conn, bot.get('user_id'))
                attachments = []
                for att in (body.get('attachments') or [])[:3]:
                    raw = att.get('data_b64') or ''
                    if raw.startswith('data:'):
                        raw = raw.split(',', 1)[-1]
                    try:
                        data = base64.b64decode(raw)
                    except Exception:
                        continue
                    if not data or len(data) > 8 * 1024 * 1024:
                        continue
                    attachments.append({
                        'kind': 'image' if (att.get('kind') == 'image' or
                                            (att.get('mime') or '').startswith('image/')) else 'doc',
                        'name': att.get('name') or 'file',
                        'mime': att.get('mime') or '',
                        'data': data,
                    })
                if _is_agent(bot) or _has_tools(settings):
                    fop = _agent_file_op(bot, settings, history, text, knowledge, plan)
                    if fop is not None:
                        answer = fop['text']
                        llm_model = fop.get('model')
                        agent_file = fop.get('file')
                    else:
                        arep = _agent_answer(bot, settings, history, text, knowledge,
                                             plan, attachments=attachments)
                        answer, llm_model = arep['text'], arep['model']
                        agent_file = arep.get('file')
                else:
                    _req_deadline = time.time() + 3600
                    mctx = ''
                    if attachments:
                        mctx, _mnotes = _agent_media_context(attachments, text,
                                                             deadline=_req_deadline)
                    _sctx = None
                    if time.time() < _req_deadline - 35:
                        _sctx = _agent_search_context(text)
                    agent_ctx = '\n\n'.join(x for x in (mctx, _sctx) if x) or None
                    answer, llm_model = _ai_answer(bot, settings, history, text, knowledge, plan,
                                                   agent_ctx=agent_ctx, deadline=_req_deadline)
            answer = _output_guard(answer or ('Извините, не получилось сформировать ответ. '
                                            'Попробуйте ещё раз чуть позже.'))
            _save(conn, bot['id'], chat_id, answer, 'out', llm_model=llm_model)
            try:
                import threading as _th
                _th.Thread(target=_extract_and_store_facts,
                           args=(bot['id'], chat_id, text, answer), daemon=True).start()
            except Exception:
                pass
            payload = {'ok': True, 'reply': answer}
            if agent_file:
                payload['file'] = agent_file
            return _resp(200, payload)
        finally:
            conn.close()
    except Exception as e:
        log.error('web_chat fatal: %s', e)
        return _resp(200, {'ok': False, 'error': 'Внутренняя ошибка'})


_TTS_URL = 'https://api.aitunnel.ru/v1/audio/speech'


def _web_tts(body):
    """Озвучка ответа бота (голосовой режим /bot-app): синтез речи на сервере
    (AITunnel, модель OpenAI TTS) -> mp3 в base64. Синтез речи в настройках
    телефона не нужен: звук приходит с сервера и играет сам чат."""
    try:
        bot_id = int(body.get('bot_id') or 0)
        text = re.sub(r'\s+', ' ', str(body.get('text') or '')).strip()[:3000]
        if not bot_id or not text:
            return _resp(400, {'ok': False, 'error': 'Нужны bot_id и text'})
        conn = _db()
        try:
            bot = _bot_row(conn, bot_id)
            if not bot:
                return _resp(404, {'ok': False, 'error': 'Бот не найден'})
            bot_token = (bot.get('web_token') or '').strip()
            req_token = str(body.get('token') or body.get('key') or body.get('k') or '').strip()
            if bot_token and req_token != bot_token:
                return _resp(403, {'ok': False, 'error': 'Неверная или устаревшая ссылка на бота'})
            settings = _settings(bot)
            if not _password_ok(settings, body.get('password')):
                return _resp(200, {'ok': False, 'need_password': True, 'error': 'Бот защищён паролем'})
        finally:
            conn.close()
        key = (os.environ.get('AITUNNEL_API_KEY') or '').strip()
        if not key:
            return _resp(200, {'ok': False, 'error': 'Озвучка не настроена'})
        model = (os.environ.get('BOT_TTS_MODEL') or 'gpt-4o-mini-tts').strip()
        voice = (os.environ.get('BOT_TTS_VOICE') or 'cedar').strip()
        fmt = 'wav' if str(body.get('format') or '').lower() == 'wav' else 'mp3'
        payload = {'model': model, 'input': text, 'voice': voice, 'response_format': fmt}
        if model.startswith('gpt-4o-mini-tts'):
            payload['instructions'] = ('Говори на русском языке естественно и плавно, как живой человек. '
                                       'Используй нормальную интонацию и паузы между предложениями. '
                                       'Не читай по буквам и не растягивай слова.')
        req = urllib.request.Request(
            _TTS_URL, data=json.dumps(payload).encode('utf-8'),
            headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                     'User-Agent': 'Mozilla/5.0 (compatible; IntellectProBot/1.0)'})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                ctype = (r.headers.get('Content-Type') or '').lower()
                raw = r.read()
        except urllib.error.HTTPError as e:
            err = ''
            try:
                err = e.read().decode('utf-8', 'replace')[:300]
            except Exception:
                pass
            log.error('web_tts upstream HTTP %s: %s', e.code, err)
            return _resp(200, {'ok': False, 'error': 'Сервис озвучки недоступен (%s)' % e.code})
        except Exception as e:
            log.error('web_tts upstream error: %s', e)
            return _resp(200, {'ok': False, 'error': 'Сервис озвучки недоступен'})
        if not raw or (ctype and 'audio' not in ctype and 'mpeg' not in ctype and 'octet-stream' not in ctype):
            log.error('web_tts bad response ctype=%s len=%s: %s', ctype, len(raw), raw[:200])
            return _resp(200, {'ok': False, 'error': 'Сервис озвучки вернул ошибку'})
        log.info('web_tts ok bot=%s chars=%s mp3=%s', bot_id, len(text), len(raw))
        return _resp(200, {'ok': True, 'audio': base64.b64encode(raw).decode('ascii'),
                           'mime': ('audio/wav' if fmt == 'wav' else 'audio/mpeg'),
                           'format': fmt, 'chars': len(text)})
    except Exception as e:
        log.error('web_tts fatal: %s', e)
        return _resp(200, {'ok': False, 'error': 'Внутренняя ошибка'})


def _client_log(body):
    """Диагностика с клиента (ошибки воспроизведения озвучки) -> userbot.log."""
    try:
        data = {k: v for k, v in (body or {}).items() if k not in ('action', 'token', 'password')}
        log.info('client_log %s', json.dumps(data, ensure_ascii=False, default=str)[:1500])
    except Exception:
        pass
    return _resp(200, {'ok': True})


def handler(event, context):
    """Точка входа Lambda-стиля (вызывает поллер всех ботов)."""
    try:
        # Standalone web-приложение бота: POST /api/userbot {action:'web_chat',...}
        _early_body = (event or {}).get('body') or '{}'
        if isinstance(_early_body, str):
            try:
                _early_body = json.loads(_early_body) if _early_body.strip() else {}
            except Exception:
                _early_body = {}
        _query = (event or {}).get('queryStringParameters') or {}
        _action = (_early_body.get('action') if isinstance(_early_body, dict) else '') or ''
        if not _action and isinstance(_query, dict):
            _action = _query.get('action') or ''
        if _action == 'manifest':
            try:
                _mid = int((_early_body.get('bot_id') if isinstance(_early_body, dict) else None)
                           or _query.get('bot_id') or 0)
            except Exception:
                _mid = 0
            _mtok = ''
            if isinstance(_query, dict):
                _mtok = _query.get('k') or _query.get('token') or ''
            if not _mtok and isinstance(_early_body, dict):
                _mtok = _early_body.get('k') or ''
            return _bot_manifest(_mid, _mtok)
        if _action == 'info':
            try:
                _iid = int((_early_body.get('bot_id') if isinstance(_early_body, dict) else None)
                           or _query.get('bot_id') or 0)
            except Exception:
                _iid = 0
            _itok = ''
            if isinstance(_query, dict):
                _itok = _query.get('k') or _query.get('token') or ''
            if not _itok and isinstance(_early_body, dict):
                _itok = _early_body.get('k') or ''
            _info_resp = _bot_info(_iid, _itok)
            # Стартовый экран нативной оболочки живёт на другом origin
            # (https://localhost, file://) — открываем CORS только для имени.
            _info_resp['headers']['Access-Control-Allow-Origin'] = '*'
            return _info_resp
        if _action == 'agent_file':
            try:
                _fid = int((_early_body.get('bot_id') if isinstance(_early_body, dict) else None)
                           or _query.get('bot_id') or 0)
            except Exception:
                _fid = 0
            _fname = ((_early_body.get('name') if isinstance(_early_body, dict) else '')
                      or (_query.get('name') or ''))
            _ftok = ((_early_body.get('k') if isinstance(_early_body, dict) else '')
                     or (_query.get('k') or ''))
            return _agent_file_download(_fid, _fname, _ftok)
        if isinstance(_early_body, dict) and _early_body.get('action') == 'client_log':
            return _client_log(_early_body)
        if isinstance(_early_body, dict) and _early_body.get('action') == 'tts':
            return _web_tts(_early_body)
        if isinstance(_early_body, dict) and _early_body.get('action') == 'web_chat':
            return _web_chat(_early_body)
        ub = (event or {}).get('userbot') or {}
        bot_id = int(ub.get('bot_id') or 0)
        token = ub.get('token') or ''
        proxy = ub.get('proxy') or PROXY
        if not bot_id or not token:
            return _resp(200, {'ok': False, 'error': 'missing userbot payload'})
        body = (event or {}).get('body') or '{}'
        update = body if isinstance(body, dict) else json.loads(body)
        conn = _db()
        try:
            bot = _bot_row(conn, bot_id)
            if not bot:
                log.error('bot %s not found in DB', bot_id)
                return _resp(200, {'ok': False, 'error': f'bot {bot_id} not found'})
            if update.get('message'):
                _handle_message(conn, bot, token, proxy, update['message'])
            elif update.get('callback_query'):
                _handle_callback(conn, bot, token, proxy, update['callback_query'])
            else:
                log.info('bot %s: update without message/callback: %s',
                         bot_id, sorted(update.keys()))
            return _resp(200, {'ok': True})
        finally:
            conn.close()
    except Exception as e:
        log.error('userbot fatal: %s: %s\n%s', type(e).__name__, e, traceback.format_exc())
        return _resp(200, {'ok': False, 'error': str(e)[:300]})
