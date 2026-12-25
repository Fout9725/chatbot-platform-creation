# Платформа чат-ботов

Многофункциональная платформа для управления чат-ботами Telegram с веб-интерфейсом, аналитикой и интеграцией AI.

## Архитектура

```
┌──────────┐     ┌──────────┐     ┌──────────┐
│  nginx   │────▶│  FastAPI │────▶│PostgreSQL│
│  (:80)   │     │ (:8000)  │     │  (:5432) │
└──────────┘     └────┬─────┘     └──────────┘
       │              │
  dist/* (SPA)       Redis
```

## Доступ

Сервер доступен в интернете: **http://chatbot-platform.duckdns.org**

DuckDNS обновляется каждые 5 минут (планировщик задач Windows).

## Быстрый старт (на новой машине)

```cmd
# Автоматическая установка (Windows):
.\setup\setup.exe

# Или Docker (любая ОС):
cp .env.example .env   # заполнить секреты
docker-compose up -d   # PostgreSQL + Redis + FastAPI + nginx

# Или по шагам (Windows):
# 1. Клонировать
git clone https://github.com/pr-poehali-dev/chatbot-platform-creation.git
cd chatbot-platform-creation

# 2. Настроить окружение
cp .env.example .env
notepad .env   # Заполнить секреты

# 3. Бэкенд
python -m venv .venv
.venv\Scripts\pip install -r backend/requirements.txt
.venv\Scripts\alembic upgrade head

# 4. Фронтенд
npm install
npm run build    # production

# 5. NSSM службы (Windows)
.\setup\setup.ps1 -NoDb   # регистрация служб без БД

# 6. Запуск вручную (для теста)
python server_wrapper.py    # FastAPI на :8000
```

## Разработка
```bash
npm run dev      # Vite dev-сервер с HMR
npm run lint     # ESLint
npm run preview  # Предпросмотр production-сборки
```

## Разработка

```bash
npm run dev      # Vite dev-сервер с HMR
npm run lint     # ESLint
npm run preview  # Предпросмотр production-сборки
```

## Синхронизация с GitHub

```powershell
.\sync-from-github.ps1     # pull + rebuild + restart
```

## Модули

| Модуль | Описание |
|---|---|
| **GEO Factory** | Маркетинговая платформа: мониторинг брендов, SOV-аналитика, тональность, рекомендации |
| Нейрофото | Telegram-бот генерации изображений |
| Тендеры/Закупки | Telegram-бот мониторинга тендеров |
| Квалифайер | Telegram-бот квалификации лидов |
| Эксперт-распаковщик | Telegram-бот анализа личности |

## GEO Factory

Платформа для мониторинга и управления репутацией бренда:
- **Опросы (Poll):** автоматический сбор упоминаний через VseGPT/LLM по отслеживаемым запросам
- **Аналитика:** SOV (Share of Voice), тональность (sentiment), охват (coverage), тренды
- **Рекомендации:** автоматическая генерация на основе метрик (info_queries_pct, freshness_score, sources_count и др.)
- **Публикации:** отслеживание статуса и проверка опубликованных материалов
- **CRON:** автоматический запуск опросов и проверок по расписанию (настраивается в Settings)

### Переменные окружения GEO

| Переменная | Описание |
|---|---|
| `GEO_JWT_SECRET` | Секрет для JWT-токенов (обязательно, 64 hex-символа) |
| `GEO_CRON_KEY` | Ключ для авторизации CRON-вызовов |
| `GEO_INTERNAL_KEY` | Ключ для internal-запросов между модулями |
| `GEO_RECOMMENDATIONS_URL` | URL модуля рекомендаций (http://127.0.0.1:8000/api/geo-recommendations) |
| `GEO_CRON_URL` | URL cloud function для запуска CRON |

### Миграции GEO

```
alembic upgrade head  # применяет V0087, V0088, V0089, V0090 и др.
```

### NSSM службы Windows

```powershell
# Все службы:
Get-Service "chatbot-*" | Format-Table Name, Status

# Основные:
chatbot-web              # FastAPI (server_wrapper.py, uvicorn 4 workers) — зависит от postgresql-x64-16
chatbot-nginx            # nginx reverse proxy
chatbot-poll-all         # Единый poll-скрипт для всех Telegram-ботов — зависит от chatbot-web
chatbot-cron-geo         # GEO CRON периодический опрос
chatbot-cron-geo-poll    # GEO Poll опрос (geo-poll/run_loop.py)
chatbot-cron-poll-trigger # Триггер опросов (poll-cron-trigger/run_loop.py)

# Зависимости обеспечивают порядок запуска:
# postgresql → chatbot-web → chatbot-poll-all / chatbot-cron-*
# При перезагрузке: запустить Cloudflare tunnel вручную:
# Start-Process "C:\nginx\cloudflared.exe" -Args "tunnel --config $env:USERPROFILE\.cloudflared\config.yml run chatbot-platform"

# Перезапуск после изменений:
Restart-Service chatbot-web; Restart-Service chatbot-poll-all
```

### История изменений

См. [CHANGES_GEO.md](./CHANGES_GEO.md) — полный лог всех доработок GEO Factory.

## Переменные окружения

См. `.env.example` — скопируйте в `.env` и заполните:
- PostgreSQL (обязательно)
- Telegram Bot Tokens (от @BotFather)
- AI API Keys (обязательно для GEO: VSEGPT_API_KEY)
- GEO ключи (см. таблицу выше)

## Лицензия

MIT
