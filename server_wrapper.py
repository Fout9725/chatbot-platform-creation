#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FastAPI-сервер-обёртка для Yandex Cloud Functions → HTTP API.
Автоматически сгенерировано установщиком setup.py.

Загружает каждый backend-модуль как Cloud Functions handler(event, context)
и предоставляет HTTP-endpoint для каждого модуля.
Также раздаёт статику фронтенда (собранный Vite-билд).
"""
import importlib.util
import json
import os
import sys
import time
import urllib.request
import traceback
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, Request, Response

from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv



# Определяем корневую директорию проекта
if getattr(sys, 'frozen', False):
    # PyInstaller --onefile: backend в sys._MEIPASS, .env / dist — рядом с exe
    PROJECT_ROOT = Path(sys.argv[0]).resolve().parent
    BACKEND_DIR = Path(sys._MEIPASS) / "backend"
else:
    PROJECT_ROOT = Path(__file__).resolve().parent
    BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "dist"

# Загружаем .env в os.environ (и для main, и для spawned workers)
env_path = PROJECT_ROOT / ".env"
if env_path.exists():
    load_dotenv(str(env_path), override=True)
    # Принудительно копируем ключевые переменные в os.environ (обходим баг spawn-воркеров)
    for _key in ('VSEGPT_API_KEY', 'OPENROUTER_API_KEY', 'QUALIFIER_BOT_TOKEN',
                 'EXPERT_BOT_TOKEN', 'PROCUREMENT_BOT_TOKEN',
                 'DATABASE_URL', 'YANDEX_GPT_FOLDER_ID',
                 'YANDEX_GPT_API_KEY', 'TELEGRAM_BOT_TOKEN',
                 'GEO_JWT_SECRET', 'GEO_INTERNAL_KEY', 'GEO_RECOMMENDATIONS_URL',
                 'GEO_CRON_URL', 'TG_PROXY_URL', 'TG_WEBHOOK_SECRET',
                 'CDN_PROJECT_ID',
                 'NEUROPHOTO_MAX_TOKEN', 'EXPERT_MAX_TOKEN', 'QUALIFIER_MAX_TOKEN',
                 'NEUROPHOTO_VK_TOKEN', 'EXPERT_VK_TOKEN', 'QUALIFIER_VK_TOKEN', 'PROCUREMENT_VK_TOKEN',
                 'NEUROPHOTO_VK_CONFIRMATION', 'EXPERT_VK_CONFIRMATION', 'QUALIFIER_VK_CONFIRMATION', 'PROCUREMENT_VK_CONFIRMATION',
                 'NEUROPHOTO_VK_GROUP_ID', 'EXPERT_VK_GROUP_ID', 'QUALIFIER_VK_GROUP_ID', 'PROCUREMENT_VK_GROUP_ID',
                 'MAX_API_BASE', 'VK_API_VERSION'):
        _val = os.environ.get(_key)
        if _val:
            os.environ[_key] = _val  # гарантируем установку

app = FastAPI(
    title="Chatbot Platform API",
    description="Обёртка для Cloud Functions → HTTP API",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
)

# Security middleware — добавляет заголовки безопасности
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response

# Health-check endpoint
@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "service": "chatbot-platform",
        "version": "1.0.0",
    }

# Serve locally cached images (for VK photo upload)
STATIC_DIR = Path(__file__).parent / "static"
if STATIC_DIR.is_dir():
    app.mount("/cdn-cache", StaticFiles(directory=str(STATIC_DIR)), name="cdn-cache")

# ─── Загрузчик Cloud Functions handlers ──────────────────────────────────────

_handlers: dict[str, Any] = {}


def load_handler(module_name: str) -> Any | None:
    """Загружает handler(event, context) из backend/<module>/index.py."""
    module_path = BACKEND_DIR / module_name / "index.py"
    if not module_path.exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location(module_name, str(module_path))
        mod = importlib.util.module_from_spec(spec)
        # Добавляем backend/ и backend/shared/ в sys.path (один раз каждый)
        # backend/ — для from shared import ...
        # backend/shared/ — для from geo_common import ...
        for p in (str(BACKEND_DIR), str(BACKEND_DIR / "shared")):
            if p not in sys.path:
                sys.path.insert(0, p)
        module_dir = str(module_path.parent)
        if module_dir not in sys.path:
            sys.path.insert(0, module_dir)
        # Clear cached dup submodules (bots share filenames: tg.py, db.py, handlers.py, ai.py)
        # qual_config / neuro_config / exp_config — unique per bot, keep in sys.modules for lazy imports
        for _dup in ('tg', 'db', 'handlers', 'ai', 'config', 'poll_bot', 'upload'):
            sys.modules.pop(_dup, None)
        spec.loader.exec_module(mod)
        # Регистрируем модуль в sys.modules, чтобы к нему можно было обратиться по имени
        # (spec_from_file_location + exec_module не добавляют модуль в sys.modules, в отличие от import)
        sys.modules[module_name] = mod
        # Убираем module_dir из sys.path после загрузки, чтобы не было конфликтов
        # (множество модулей имеют одинаковые имена файлов: db.py, tg.py, handlers.py, ai.py)
        if module_dir in sys.path:
            sys.path.remove(module_dir)
        if hasattr(mod, "handler"):
            _handlers[module_name] = mod.handler
            return mod.handler
    except Exception as e:
        print(f"[server] Failed to load {module_name}: {e}")
    return None


# ─── Загружаем все модули при старте ────────────────────────────────────────

_MODULE_LIST = [
    "admin-auth",
    "assistant",
    "assistants",
    "neurophoto-bot",
    "expert-unpacker-bot",
    "qualifier-bot",
    "procurement-bot",
    "geo-admin",
    "geo-analytics",
    "geo-auth",
    "geo-brands",
    "geo-content",
    "geo-cron",
    "geo-llmstxt",
    "geo-platforms",
    "geo-poll",
    "geo-projects",
    "geo-publications",
    "geo-queries",
    "geo-recommendations",
    "geo-reddit",
    "geo-report",
    "geo-robots",
    "geo-schema",
    "geo-schema-audit",
    "geo-scorer",
    "geo-settings",
    "geo-sources",
    "geo-tracking",
    "img2img-generate",
    "knowledge-base",
    "neurophoto-bot",
    "poll-cron-trigger",
    "procurement-bot",
    "prompt-engineer",
    "qualifier-bot",
    "user-registration",
    "users-sync",
    "yookassa-payment"
]

for _mod_name in _MODULE_LIST:
    load_handler(_mod_name)

# Маппинг UUID Yandex Cloud Functions → имена модулей (для совместимости со старым фронтендом)
_UUID_MODULE_MAP = {
    "0c4d58dc-8846-49a9-a38c-7b6a5a8e124f": "assistant",
}

# ─── Функция-обёртка для вызова handler ─────────────────────────────────────

class SimpleContext:
    """Простая имитация контекста Yandex Cloud Functions."""
    function_name = "local"
    function_version = "1.0"
    request_id = "local-request"

    def __init__(self, request_id: str):
        self.request_id = request_id


def call_handler(handler_func, body_str: str, headers: dict, method: str,
                 query_params: dict) -> dict:
    """Формирует event в формате YCF и вызывает handler."""
    event = {
        "httpMethod": method,
        "headers": {k.lower(): v for k, v in headers.items()},
        "queryStringParameters": query_params,
        "body": body_str or "",
        "isBase64Encoded": False,
        "requestContext": {
            "identity": {
                "sourceIp": headers.get("x-forwarded-for", headers.get("remote-addr", "127.0.0.1"))
            }
        }
    }

    class Ctx:
        function_name = "local"
        function_version = "1.0"
        request_id = headers.get("x-request-id", "local")

    try:
        result = handler_func(event, Ctx())
        if isinstance(result, dict):
            return result
        return {"statusCode": 200, "body": json.dumps({"result": str(result)})}
    except Exception as e:
        traceback.print_exc()
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)[:500]}),
            "headers": {"Content-Type": "application/json"},
        }


# ─── Rate limiting ──────────────────────────────────────────────────────────

_rate_store: dict[str, list[float]] = {}
_rate_check_count = 0
_RATE_LIMIT = int(os.environ.get('RATE_LIMIT_REQ', '60'))
_RATE_WINDOW = int(os.environ.get('RATE_LIMIT_WINDOW', '60'))


def _check_rate_limit(ip: str) -> bool:
    global _rate_check_count, _rate_store
    now = time.time()
    if ip not in _rate_store:
        _rate_store[ip] = []
    _rate_store[ip] = [t for t in _rate_store[ip] if now - t < _RATE_WINDOW]
    if len(_rate_store[ip]) >= _RATE_LIMIT:
        return False
    _rate_store[ip].append(now)
    # Periodic cleanup: remove IPs with no recent traffic (every 10000 checks)
    _rate_check_count += 1
    if _rate_check_count >= 10000:
        _rate_check_count = 0
        _rate_store = {k: v for k, v in _rate_store.items() if v}
    return True


# Deduplicate VK message_event callbacks (VK retries)
_vk_event_cache: dict[str, float] = {}
_VK_EVENT_TTL = 86400  # 24 hours — VK retries the same event_id for extended periods
_RESTART_COOLDOWN = 300  # 5 minutes between restart button uses per user
_RESTART_COOLDOWN_FILE = os.path.join(os.path.dirname(__file__), '.vk_restart_cooldown.json')


def _load_restart_cooldown() -> dict[int, float]:
    try:
        with open(_RESTART_COOLDOWN_FILE, 'r') as f:
            raw = json.load(f)
            return {int(k): v for k, v in raw.items() if time.time() - v < _RESTART_COOLDOWN}
    except (FileNotFoundError, json.JSONDecodeError, ValueError):
        return {}


def _save_restart_cooldown(data: dict[int, float]):
    try:
        with open(_RESTART_COOLDOWN_FILE, 'w') as f:
            json.dump({str(k): v for k, v in data.items()}, f)
    except Exception:
        pass


_user_restart_cooldown: dict[int, float] = _load_restart_cooldown()

# Эти специализированные эндпоинты должны быть ДО универсального /api/{module_name:path}

_MAX_BOT_MODEL = {
    'neurophoto': 'neurophoto-bot',
    'expert': 'expert-unpacker-bot',
    'qualifier': 'qualifier-bot',
    'procurement': 'procurement-bot',
}


@app.api_route("/api/max-webhook/{bot_name:path}", methods=["GET", "POST", "OPTIONS"])
async def max_webhook(bot_name: str, request: Request):
    if request.method == "OPTIONS":
        return JSONResponse(status_code=200, content="ok")
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    if str(BACKEND_DIR / "shared") not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR / "shared"))
    from max_normalizer import normalize_max_update
    from platform_context import set_platform, clear_platform

    mod = _MAX_BOT_MODEL.get(bot_name.strip("/"))
    if not mod or mod not in _handlers:
        return JSONResponse(status_code=404, content={"error": f"Bot '{bot_name}' not registered for MAX"})
    bot_token = os.environ.get(f'{bot_name.upper()}_BOT_TOKEN', '')
    max_token = os.environ.get(f'{bot_name.upper()}_MAX_TOKEN', '')
    try:
        body_bytes = await request.body()
        raw = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
    except json.JSONDecodeError:
        return JSONResponse(status_code=400, content={"error": "invalid JSON"})

    tg_update = normalize_max_update(raw)
    if tg_update.get('_max_confirmation'):
        return Response(content=json.dumps({'ok': True}), media_type='application/json')

    set_platform('max', max_token or bot_token)

    try:
        event = {
            "httpMethod": "POST",
            "headers": {k.lower(): v for k, v in request.headers.items()},
            "queryStringParameters": dict(request.query_params),
            "body": json.dumps(tg_update),
            "isBase64Encoded": False,
            "requestContext": {"identity": {"sourceIp": request.client.host if request.client else "127.0.0.1"}},
        }
        result = _handlers[mod](event, None)
        status = result.get("statusCode", 200) if isinstance(result, dict) else 200
        resp_body = result.get("body", "{}") if isinstance(result, dict) else json.dumps({"ok": True})
        return Response(content=resp_body, status_code=status, media_type="application/json")
    finally:
        clear_platform()


@app.api_route("/api/vk-callback/{bot_name:path}", methods=["GET", "POST", "OPTIONS"])
async def vk_callback(bot_name: str, request: Request):
    global _vk_event_cache
    if request.method == "OPTIONS":
        return JSONResponse(status_code=200, content="ok")
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    if str(BACKEND_DIR / "shared") not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR / "shared"))
    from vk_normalizer import normalize_vk_update
    from platform_context import set_platform, clear_platform

    mod = _MAX_BOT_MODEL.get(bot_name.strip("/"))
    if not mod or mod not in _handlers:
        return JSONResponse(status_code=404, content={"error": f"Bot '{bot_name}' not registered for VK"})
    bot_token = os.environ.get(f'{bot_name.upper()}_BOT_TOKEN', '')
    vk_token = os.environ.get(f'{bot_name.upper()}_VK_TOKEN', '')
    vk_confirmation = os.environ.get(f'{bot_name.upper()}_VK_CONFIRMATION', '')
    vk_group_id = os.environ.get(f'{bot_name.upper()}_VK_GROUP_ID', '')
    try:
        body_bytes = await request.body()
        raw = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
    except json.JSONDecodeError:
        return JSONResponse(status_code=400, content={"error": "invalid JSON"})

    tg_update = normalize_vk_update(raw, confirmation_code=vk_confirmation)
    if tg_update.get('_vk_confirmation'):
        return Response(content=vk_confirmation, media_type='text/plain')

    # Log VK callback events with timing
    t_start = time.time()
    
    # Skip processing for our own actions (message_edit/message_reply from bot edits)
    if raw.get('type') in ('message_edit', 'message_reply'):
        return Response(content='{"status":"ok"}', status_code=200, media_type="application/json")

    # Skip message_new if the message was sent by the community itself (from_id < 0)
    # VK sends message_new for bot's own messages when the bot is a community manager.
    if raw.get('type') == 'message_new':
        obj = raw.get('object', {})
        inner = obj.get('message', obj)
        from_id = inner.get('from_id', 0)
        if from_id < 0:
            print(f"[VK:{bot_name}] skip bot's own message_new from_id={from_id}", flush=True)
            return Response(content='{"status":"ok"}', status_code=200, media_type="application/json")

    cqi = tg_update.get('callback_query') or {}
    msg = tg_update.get('message') or {}
    print(f"[VK:{bot_name}] type={raw.get('type', '?')} cb={bool(cqi)} msg={bool(msg)}"
          f" fid={raw.get('object',{}).get('message',{}).get('from_id', '?')}"
          f" data={cqi.get('data', '')[:80] if cqi else msg.get('text', '')[:80]}"
          f" event_id={cqi.get('id', '')[:40] if cqi else '-'}")

    set_platform('vk', vk_token or bot_token,
                 platform_data={'group_id': vk_group_id, 'confirmation_code': vk_confirmation})

    # Store VK callback query context for answer_callback
    from platform_context import _local
    cqi = tg_update.get('callback_query') or {}
    if cqi:
        _local.vk_cb_event_id = cqi.get('id')
        _local.vk_cb_user_id = cqi.get('from', {}).get('id')
        _local.vk_cb_peer_id = cqi.get('message', {}).get('chat', {}).get('id')

    # Pre-acknowledge VK message_event — currently disabled because VK API
    # returns "invalid event_id" for all events (group token limitation).
    # Without pre-ack, buttons show loading animation for the duration of
    # the handler (<1s for most operations, OK for user experience).
    # Deduplication is handled separately via _vk_event_cache.

    # Deduplicate VK message_event callbacks (VK retries with same event_id)
    # Atomic check-and-set via setdefault to prevent race condition
    if raw.get('type') == 'message_event':
        obj = raw.get('object', {})
        ev_id = obj.get('event_id', '')
        if ev_id:
            now = time.time()
            prev = _vk_event_cache.setdefault(ev_id, now)
            if prev != now:
                # Key already existed — this is a retry
                if now - prev < _VK_EVENT_TTL:
                    print(f"[VK] duplicate event_id={ev_id[:40]}, skipping")
                    return Response(content='{"status":"ok"}', status_code=200, media_type="application/json")
                # TTL expired, update timestamp
                _vk_event_cache[ev_id] = now
            # Periodic cleanup
            if len(_vk_event_cache) > 1000:
                _cutoff = now - _VK_EVENT_TTL
                _vk_event_cache = {k: v for k, v in _vk_event_cache.items() if v > _cutoff}

    # Per-user cooldown for restart events (same user triggering multiple restarts)
    if cqi and cqi.get('data') == 'restart':
        user_id = cqi.get('from', {}).get('id')
        if user_id:
            now = time.time()
            last = _user_restart_cooldown.get(user_id, 0)
            if now - last < _RESTART_COOLDOWN:
                print(f"[VK] restart cooldown for user {user_id}, skipping")
                return Response(content='{"status":"ok"}', status_code=200, media_type="application/json")
            _user_restart_cooldown[user_id] = now
            _save_restart_cooldown(_user_restart_cooldown)

    # Support "restart" callback — synthesize /start message
    if cqi and cqi.get('data') == 'restart':
        try:
            chat_id = cqi.get('message', {}).get('chat', {}).get('id')
            user_id = cqi.get('from', {}).get('id')
            tg_update = {
                'update_id': int(time.time() * 1000),
                'message': {
                    'message_id': 0,
                    'chat': {'id': chat_id, 'type': 'private'},
                    'from': {'id': user_id, 'is_bot': False, 'first_name': '', 'username': ''},
                    'date': int(time.time()),
                    'text': '/start',
                },
            }
        except Exception as e:
            print(f"[VK] restart synthesis error: {e}", flush=True)
    try:
        event = {
            "httpMethod": "POST",
            "headers": {k.lower(): v for k, v in request.headers.items()},
            "queryStringParameters": dict(request.query_params),
            "body": json.dumps(tg_update),
            "isBase64Encoded": False,
            "requestContext": {"identity": {"sourceIp": request.client.host if request.client else "127.0.0.1"}},
        }
        result = _handlers[mod](event, None)
        status = result.get("statusCode", 200) if isinstance(result, dict) else 200
        resp_body = result.get("body", "{}") if isinstance(result, dict) else json.dumps({"ok": True})
        elapsed = time.time() - t_start
        print(f"[VK] handler done in {elapsed:.3f}s status={status}")
        if elapsed > 2:
            print(f"[VK] SLOW! type={raw.get('type', '?')} elapsed={elapsed:.3f}s")
        return Response(content=resp_body, status_code=status, media_type="application/json")
    except Exception as e:
        print(f"[VK] handler error: {e}", flush=True)
        traceback.print_exc(file=sys.stdout)
        return Response(content=json.dumps({"error": str(e)}), status_code=500, media_type="application/json")
    finally:
        clear_platform()


@app.api_route("/api/{module_name:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
async def api_handler(module_name: str, request: Request):
    """Универсальный эндпоинт: /api/<module_name> → handler модуля."""
    # Rate limiting по IP
    client_ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "127.0.0.1").split(",")[0].strip()
    if not _check_rate_limit(client_ip):
        return JSONResponse(status_code=429, content={"error": "rate_limit_exceeded", "message": f"Максимум {_RATE_LIMIT} запросов за {_RATE_WINDOW} сек"})

    # Нормализуем имя модуля (поддерживаем UUID → module name)
    mod = module_name.strip("/").split("/")[0]
    mod = _UUID_MODULE_MAP.get(mod, mod)
    subpath = module_name[len(mod):].rstrip("/")

    if mod not in _handlers:
        # Если модуль не загружен, пробуем загрузить сейчас
        h = load_handler(mod)
        if h is None:
            return JSONResponse(
                status_code=404,
                content={"error": f"Module '{mod}' not found", "available": list(_handlers.keys())}
            )

    handler_func = _handlers[mod]
    body_bytes = await request.body()
    body_str = body_bytes.decode("utf-8") if body_bytes else ""
    headers = dict(request.headers)
    method = request.method

    body_preview = body_str[:200] if body_str else ""
    src_ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?")
    print(f"[API] {method} /api/{mod} from {src_ip} body={body_preview}", flush=True)

    result = call_handler(handler_func, body_str, headers, method, dict(request.query_params))

    status = result.get("statusCode", 200)
    resp_headers = result.get("headers", {})
    resp_body = result.get("body", "{}")

    if isinstance(resp_body, str):
        return Response(content=resp_body, status_code=status, headers=resp_headers)
    return JSONResponse(content=resp_body, status_code=status, headers=resp_headers)


# ─── Раздача статики фронтенда ─────────────────────────────────────────────

if FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        """Раздача SPA-фронтенда. Все пути → index.html (кроме /api/)."""
        if full_path.startswith("api/"):
            # Уже обработано выше
            return JSONResponse(status_code=404, content={"error": "Not found"})
        file_path = FRONTEND_DIR / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        index_path = FRONTEND_DIR / "index.html"
        if index_path.exists():
            return FileResponse(str(index_path))
        return JSONResponse(status_code=404, content={"error": "Not found"})
else:
    @app.get("/")
    async def root():
        return {"status": "ok", "message": "Chatbot Platform API. Frontend not built yet."}


# ─── Точка входа ────────────────────────────────────────────────────────────

def main():
    # Set UTF-8 encoding for stdout to avoid UnicodeEncodeError with non-ASCII
    if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
        except Exception:
            pass

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    workers = int(os.environ.get("UVICORN_WORKERS", "1"))
    log_level = os.environ.get("LOG_LEVEL", "info")

    # В GUI-режиме (--noconsole) sys.stderr = None, логгируем в файл
    log_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {"format": "%(asctime)s %(levelname)s %(message)s", "datefmt": "%Y-%m-%d %H:%M:%S"},
        },
        "handlers": {
            "default": {
                "formatter": "default",
                "class": "logging.FileHandler",
                "filename": str(PROJECT_ROOT / "server.log"),
                "encoding": "utf-8",
            },
        },
        "root": {"level": "INFO", "handlers": ["default"]},
        "loggers": {
            "uvicorn": {"level": "INFO", "handlers": ["default"], "propagate": False},
            "uvicorn.error": {"level": "INFO", "handlers": ["default"], "propagate": False},
        },
    }

    config = uvicorn.Config(
        app, host=host, port=port,
        workers=workers,
        log_level=log_level,
        log_config=log_config,
        reload=False,
        access_log=True,
    )
    server = uvicorn.Server(config)
    server.run()


if __name__ == "__main__":
    main()
