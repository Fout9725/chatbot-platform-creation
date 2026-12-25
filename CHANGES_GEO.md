# GEO Factory — Changes Log

## Batch 6: Frontend API fix + Sources handler + PubCheckStats fix (30.06.2026)

### 72. P0: GEO API URL resolution broken (all requests go to `/geo/undefined`)
**Файл:** `src/lib/geo/api.ts`
- **Проблема:** `funcUrls as Record<string, string>` давал `undefined` для всех GEO-ключей (`geo-auth`, `geo-analytics` и т.д.), т.к. `func2url.json` содержит только `"assistant"`.
- **Фикс:** заменён на `import { getApiUrl } from '@/config/api'` — все URL строятся как `/api/geo-{module}`.
- **Затронуто:** login (POST /geo/undefined), все API-запросы дашборда, настроек, брендов и т.д.

### 73. P0: pub_check_stats 500 — ROUND(double precision, integer) не существует
**Файл:** `backend/geo-analytics/index.py:387`
- **Проблема:** PostgreSQL не поддерживает `ROUND(double precision, integer)`.
- **Фикс:** `ROUND(COUNT(*) FILTER (WHERE found)::float / ...)` → `ROUND((COUNT(*) FILTER (WHERE found))::numeric / ...)`.
- **Симптом:** блок «Свежесть публикаций / Тональность / Проверки публикаций» на дашборде не загружался (500 от бэкенда).

### 74. New: Backend module `geo-sources` для раздела «Источники цитирования AI»
**Файлы:** `backend/geo-sources/index.py` (новый), `server_wrapper.py`, `src/lib/geo/api.ts`
- Новый модуль: `GET /api/geo-sources?days=30&limit=20` → `{ sources: [...] }` из `geo_response_sources` + `geo_llm_responses`.
- Зарегистрирован в `server_wrapper.py` (`_MODULE_LIST`).
- Фронтенд: `geoApi.sources.list(days, limit)` + тип `GeoSourcesRow`.

### 75. New: API stubs для рекомендаций (бэкенд уже был)
**Файл:** `src/lib/geo/api.ts`
- Добавлены: `geoApi.recommendations.list()`, `.update(id, status)`, `.generate()`.
- Тип `GeoRecommendation` — 14 полей (id, category, severity, title, description, impact, effort, metric_*).

### 76. New: API stub для pubCheckStats
**Файл:** `src/lib/geo/api.ts`
- `geoApi.analytics.pubCheckStats()` → `GET /api/geo-analytics?action=pub_check_stats`.
- Тип `GeoPubCheckStats` (freshness, check_stats, sentiment).

### 77. Fix: AI‑трекинг не работал — отсутствовал фронтенд‑клиент
**Файл:** `src/lib/geo/api.ts`
- **Проблема:** `GeoAITracking.tsx` вызывал `geoApi.tracking.list(50)` и `geoApi.tracking.run()`, но `geoApi.tracking` не был определён в `api.ts` → ошибка выполнения.
- **Заметка:** бэкенд `backend/geo-tracking/index.py` (260 строк) уже существовал и был зарегистрирован в `server_wrapper.py`.
- **Фикс:** добавлены `GEO_TRACKING_URL`, `tracking.list(limit)`, `tracking.run()`, тип `GeoTrackingResult` (id, brand_name, ai_platform, query_text, mentioned, sentiment, snippet, position, response_text, created_at).

### 78. Fix: Виджет «Видимость в AI» всегда показывал `—`
**Файлы:** `backend/geo-analytics/index.py`, `src/lib/geo/api.ts`
- **Проблема:** `overview()` не возвращал `mention_rate` и `competitors_count`. Компонент `StatCard` читал `o?.mention_rate` → `undefined` → `—`.
- **Фикс:** добавлен расчёт `mention_rate = round((mentions / responses) * 100, 1)` и `competitors_count = total_brands - own_brands` в ответ `overview()`. Тип `GeoOverview` дополнен обоими полями.

### 79. Improvement: Список устаревших публикаций в блоке «Свежесть»
**Файлы:** `backend/geo-analytics/index.py`, `src/components/geo/PubCheckStatsPanel.tsx`, `src/lib/geo/api.ts`
- **Проблема:** блок свежести показывал только средний балл и счётчики, но не было видно какие именно статьи устарели и сколько их.
- **Фикс (бэкенд):** `pub_check_stats()` теперь возвращает `stale_publications: [{ id, title, published_at, age_days, freshness_score }]` — выборка до 50 устаревших (< 3.0) статей, сортировка по возрастанию балла.
- **Фикс (фронтенд):**
  - Цифры «свежих / устарело / всего» выведены крупнее и жирнее
  - При наличии устаревших — жёлтый блок-предупреждение с ссылкой «Перейти в Контент →» (`/geo/content`)
  - Раскрывающийся список: название статьи, когда опубликована (сегодня/вчера/N дн./N нед./N мес.), балл свежести (оранжевый ≥1.0, красный <1.0)
- **Тип:** добавлен `GeoStalePublication`, поле `stale_publications` в `GeoPubCheckStats`.

### 80. Improvement: Понятность блока свежести — распределение + формула + слабые статьи
**Файлы:** `backend/geo-analytics/index.py`, `src/components/geo/PubCheckStatsPanel.tsx`
- **Проблема:** блок показывал только средний балл, но не объяснял почему он снижен и какие статьи на это влияют.
- **Фикс (бэкенд):**
  - `pub_check_stats()` теперь возвращает `freshness.distribution` — разбивка по возрасту (`w1: <7д`, `w2: 7–14д`, `w3: 14–21д`, `m2: 21–45д`, `old: >45д`) и по качеству (`excellent: ≥4.0`, `good: 3.0–4.0`, `weak: 1.0–3.0`, `critical: <1.0`).
  - `stale_publications` теперь возвращает 20 НАИХУДШИХ публикаций (не только ниже порога 3.0) — пользователь видит какие статьи тянут балл вниз, даже если формально ни одна не «устарела».
- **Фикс (фронтенд):**
  - Цветная гистограмма распределения по возрастам (зелёный → жёлтый → красный)
  - Легенда: `<7д: N`, `7–14д: N`, `14–21д: N` с цветными маркерами
  - Текст-подсказка: «Как считается: первые 21 день — 5.0→3.0, 22–45 дн. — 3.0→0.0, после 45 дн. — 0.0»
  - Список слабых публикаций (независимо от порога 3.0) с возрастом и баллом

### 81. Fix: В разделе «Источники» не отображалось общее количество
**Файл:** `backend/geo-sources/index.py`
- **Проблема:** фронтенд (`GeoSourcesPage.tsx`) выводил `data.total`, но бэкенд `list_sources()` возвращал только `{ sources: [...] }` без поля `total`.
- **Фикс:** добавлен предварительный `SELECT COUNT(*) AS total` с теми же фильтрами (`tenant_id`, `polled_at >= ...`). Ответ теперь: `{ sources: [...], total: N }`.

### 82. UX: Все окна дашборда по умолчанию свёрнуты
**Файлы:** `src/pages/geo/GeoDashboard.tsx`, `src/components/geo/PubCheckStatsPanel.tsx`
- **Проблема:** все блоки дашборда (SOV, упоминания, покрытие, рекомендации, источники, свежесть, тональность, проверки) были развёрнуты по умолчанию — дашборд загромождён.
- **Фикс:** все `useState(true)` → `useState(false)`. При загрузке страницы или переходе из другого раздела все окна открытыми не будут.

### 83. Fix: Тип `sources.list` не включал `total`
**Файл:** `src/lib/geo/api.ts`
- **Проблема:** бэкенд возвращал `{ sources, total }`, но тип ответа `request<{ sources: GeoSourcesRow[] }>` не содержал `total` — TypeScript ругался на `data.total` в `GeoSourcesPage.tsx`.
- **Фикс:** добавлено `total: number` в generic: `request<{ sources: GeoSourcesRow[]; total: number }>`.

### 84. Смена пароля + безопасность (30.06.2026)
**Файлы:** `backend/geo-auth/index.py`, `src/pages/geo/GeoSettings.tsx`, `src/lib/geo/api.ts`, `requirements.txt`
- **Бэкенд:** `POST ?action=change_password` — проверка старого пароля, валидация нового (≥8, не повтор), проверка через haveibeenpwned API (k-anonymity), хеширование PBKDF2-HMAC-SHA256.
- **Фронтенд:** блок «Безопасность» с 3 полями, zxcvbn-индикатор сложности (цветной бар 0–4), валидация совпадения в реальном времени, обработка ошибки `password_pwned` с числом утечек.
- **API stub:** `geoApi.auth.changePassword()`.
- **Deps:** `itsdangerous` добавлен в `requirements.txt`.

## Batch 4: Critical Security Fixes (23.06.2026)

### 🔴 SEC-1: Ротирован хардкоденный токен бота
**Файлы:** `backend/neurophoto-bot/test_poll.py`, `backend/neurophoto-bot/test_poll2.py`
- Удалён хардкоденный токен `8257588939:AAE...` из двух тестовых файлов
- Заменён на `os.environ.get('NEUROPHOTO_BOT_TOKEN')` с `RuntimeError` при отсутствии

### 🔴 SEC-2: JWT alg=none bypass исправлен (3 модуля)
**Файлы:** `backend/geo-analytics/index.py`, `backend/geo-content/index.py`, `backend/geo-publications/index.py`
- **Проблема:** хедер JWT не проверялся — злоумышленник мог отправить `header.{"tid":"x"}.` без подписи (alg=none) и пройти аутентификацию
- **Фикс:** добавлена проверка `header.get('alg') != 'HS256'` → `return None`
- **Фикс:** `get_tenant` больше не передаёт `''` как дефолтный секрет (пустой секрет = все токены валидны)

### 🔴 SEC-3: SQL-инъекция в qualifier-bot исправлена
**Файл:** `backend/qualifier-bot/index.py`
- **Проблема:** `db_execute()` вручную заменял `%s` и экранировал `'` кавычки — полностью обходил защиту psycopg2
- **Фикс:** заменён на `cur.execute(query, params)` с нативной параметризацией psycopg2

### 🔴 BUG-1: Missing import time в neurophoto-bot
**Файл:** `backend/neurophoto-bot/index.py`
- Добавлен `import time` (использовался на строке 110 в `int(time.time())`, но не был импортирован → NameError)

### 🔴 SEC-4: Webhook signature verification (все 4 бота)
**Файлы:** `backend/neurophoto-bot/index.py`, `backend/qualifier-bot/index.py`, `backend/expert-unpacker-bot/index.py`, `backend/procurement-bot/index.py`
- Добавлена проверка заголовка `X-Telegram-Bot-Api-Secret-Token`
- Если `TG_WEBHOOK_SECRET` задан в env — проверка обязательна (иначе 403)
- Если не задан — обратная совместимость (пропускаем)

---

## Critical Security Fixes

### 1. Убран `dev-secret` fallback из всех JWT-модулей
**Файлы:** `backend/server_wrapper.py`, `backend/shared/geo_common.py`
- Раньше каждый модуль проверял `os.environ.get('GEO_JWT_SECRET', 'dev-secret')` — при отсутствии переменной использовался слабый дефолт
- Теперь `server_wrapper.py` валидирует `GEO_JWT_SECRET` и `DATABASE_URL` при старте (если не заданы — сервер не запускается)
- `shared/geo_common.py` падает с `ValueError` при импорте, если `GEO_JWT_SECRET` не установлен
- Поменян `.env`: `GEO_JWT_SECRET=dev-secret` → `GEO_JWT_SECRET=14d06d3cbd27510a49da5fa7edae7bdf1aca602be57edea9cb2009545708a2e2` (64 hex символа)

### 2. X-Admin-Email → JWT for geo-admin
**Файл:** `backend/geo-admin/index.py`
- Раньше: аутентификация через заголовок `X-Admin-Email` (подделывается любой строкой, `curl -H "X-Admin-Email: whoever@evil.com"`)
- Теперь:
  1. Декодируется Bearer JWT из заголовка Authorization
  2. Извлекается `sub` (user_id) и `tid` (tenant_id) из payload
  3. Проверяется через `resolve_project()`, что пользователь является владельцем (is_owner) в `geo_tenant_members`
  4. Возвращается 403, если не owner

### 3. 9 модулей подключены к `shared/geo_common`
**Файлы:**
- `backend/geo-auth/index.py`
- `backend/geo-admin/index.py`
- `backend/geo-brands/index.py`
- `backend/geo-projects/index.py`
- `backend/geo-queries/index.py`
- `backend/geo-content/index.py`
- `backend/geo-poll/index.py`
- `backend/geo-publications/index.py`
- `backend/geo-analytics/index.py`
- `backend/geo-settings/index.py`
- `backend/geo-cron/index.py`

**Что вынесено в shared (~800 строк удалено):**
- `jwt_decode()` — декодирование и верификация JWT
- `get_tenant()` — извлечение tenant_id из JWT
- `cors_headers()` — стандартные CORS-заголовки
- `resp()` — форматирование ответа (statusCode + body + headers)
- `get_db()` — подключение к БД (один connection_string, не дублируется)
- `resolve_project()` — проверка project_id + принадлежность tenant'у
- `extract_domain()` — извлечение домена из URL

## Bug Fixes

### 4. Cross-project data contamination в poll_tenant
**Файл:** `backend/geo-cron/index.py`
- **Проблема:** `poll_tenant()` выбирал все `geo_poll_results` и `geo_brands` для тенанта, без фильтра по `project_id`. Все SOV-метрики смешивались между проектами одного тенанта.
- **Фикс:** Добавлен фильтр `WHERE project_id = <project_id>` в оба запроса (geo_poll_results, geo_brands)

### 5. Параллелизация check_all_publications
**Файл:** `backend/geo-publications/index.py`
- **Проблема:** `check_all_publications` проверял публикации последовательно, что при N=20+ публикациях занимало минуты
- **Фикс:** Использован `ThreadPoolExecutor(max_workers=5)` — до 5 публикаций проверяются параллельно

## Performance

### 6. Кэширование дашборда (geo-analytics)
**Файл:** `backend/geo-analytics/index.py`
- In-memory кэш с TTL 60 секунд для всех action: `overview`, `sov_trend`, `mentions`, `coverage`
- Ключ кэша: `{tenant_id}:{project_id}:{action}:{days}`
- Сбрасывается автоматически по TTL; ручной сброс не требуется

## Database

### 7. Миграция V0087 — очистка мёртвых таблиц
**Файл:** `db_migrations/V0087__cleanup_dead_tables.sql`
- Удалены 4 таблицы, оставшиеся после перехода на V2-схему:
  - `geo_content_drafts` (заменена на `geo_drafts`)
  - `geo_publications` (заменена на `geo_publications_v2;` это отдельная таблица, не связанная с geo_drafts)
  - `geo_publication_checks` (заменена на `geo_publication_checks_v2`)
  - `geo_cron_runs` (больше не используется)
- При удалении `geo_publications` каскадно удалён FK `geo_publications_draft_id_fkey` (указывал на `geo_content_drafts`)

## Testing

### 8. Тесты shared/geo_common
**Файл:** `backend/tests/test_geo_common.py`
- 11 тестов (все PASS):
  - `test_b64url_roundtrip` — кодирование/декодирование base64url
  - `test_b64url_decode_padding` — base64url с разным padding
  - `test_jwt_decode_valid` — корректный JWT расшифровывается
  - `test_jwt_decode_expired` — просроченный JWT возвращает None
  - `test_jwt_decode_invalid_signature` — JWT с чужой подписью возвращает None
  - `test_jwt_decode_malformed` — битые токены возвращают None
  - `test_cors_headers` — CORS заголовки правильные
  - `test_resp_format` — формат ответа правильный
  - `test_resp_error` — ошибки форматируются
  - `test_extract_domain` — URL парсятся
  - `test_extract_domain_www_variants` — www удаляется

## Запуск

```powershell
# После правок нужно перезапустить сервис:
Restart-Service chatbot-web
Restart-Service chatbot-cron-geo
Restart-Service chatbot-cron-geo-poll
Restart-Service chatbot-cron-poll-trigger

# Проверить, что сервер стартовал:
Get-Content .\logs\server.log -Tail 5
# Ожидаем: "Uvicorn running on http://127.0.0.1:8000"
```

### NSSM Service Dependencies

Сервисы настроены с зависимостями для гарантированного порядка запуска при перезагрузке:

```
postgresql-x64-16 → chatbot-web → chatbot-cron-geo
                                → chatbot-cron-geo-poll
                                → chatbot-cron-poll-trigger
```

Установка:
```powershell
nssm set chatbot-web DependOnService postgresql-x64-16
nssm set chatbot-cron-geo DependOnService chatbot-web
nssm set chatbot-cron-geo-poll DependOnService chatbot-web
nssm set chatbot-cron-poll-trigger DependOnService chatbot-web
```

Это гарантирует: PostgreSQL поднят → web-сервер стартовал → cron-воркеры запущены. Без зависимостей при холодном старте Windows мог запустить web-сервер до готовности PostgreSQL, вызывая краш Python-процесса (connection refused) и задержку до ручного вмешательства.

---

## Batch 2: Рекомендации, тональность, настройки, LLM-модель (22.06.2026)

### 9. Исправление geo-recommendations
**Файл:** `backend/geo-recommendations/index.py`
- **total_sources alias (line 384):** SQL писал `AS total_sources`, код читал `['c']` → `KeyError: 'c'`. Исправлено на `['total_sources']`.
- **_rec_exists дубликаты:** Переписан поиск — теперь по `metric_name`, а не `title ILIKE %slug%` (находил ложные совпадения). Удалены 5 пар дубликатов.
- **_seed_static:** Больше не hardcoded `metric_current: 0.0`. Запрашивает реальные SOV, publications, sources, info_pct.
- **SOV для tenant без конкурентов:** Добавлена проверка `competitors > 0` — не генерирует "увеличьте SOV" при SOV=100% без конкурентов.
- **Stale sentiment:** Удалена рекомендация (avg_sent теперь +0.144, negative 0%).
- **freshness_score=0:** Исправлен авторасчёт при INSERT (geo-content, geo-publications). Backfill для 25 старых записей. Рекомендация обновлена с 0.0→5.0, отмечена done.
- **3 достигнутые рекомендации:** info_queries_pct (40.5≥40), freshness_score (5.0≥3), sources_count (189≥3) → done.
- **Итог:** 12 рекомендаций, 3 done, 9 open, 0 дубликатов.

### 10. Исправление тональности (sentiment)
**Файл:** `backend/geo-poll/index.py`
- **Ложный негатив:** Слово "проблем" в контексте "помогает при проблемах" давало false-negative.
- **Фикс:** Расширен POSITIVE-словарь доменными словами (`автоматизация`, `оптимизация`, `прибыль`, `контроль`, `учёт`, `аналитика`, `интеграция`, `отчётность`, `мониторинг`, `эффективность`).
- **SOLUTION_WORDS:** Добавлен контекстный чек — слова вроде `помогает`, `решает`, `устраняет` вычитают одно негативное слово.
- **Порог negative:** Ужесточён до `neg >= 2` (было `neg > 0` или `neg >= 1`).
- **Пересчёт 97 mentions:** 6 negative → neutral/positive, 13 neutral → positive. avg_score: -0.062 → +0.144.

### 11. Реорганизация Settings + Run Now
**Файлы:** `backend/geo-settings/index.py`, `src/pages/geo/GeoSettings.tsx`, `src/pages/geo/GeoCredentials.tsx`, `src/components/geo/AutoPollStatus.tsx`, `src/lib/geo/api.ts`
- **Удалён дубль GeoCredentials:** Удалены роут из `App.tsx` и nav-ссылка из `GeoLayout.tsx`. Ключи остались только в GeoSettings.
- **React Query keys унифицированы:** `AutoPollStatus.tsx` → `['geo-settings']` (было `['geo-settings-status']`).
- **Run Now кнопка:** Добавлена в GeoSettings (секция "История запусков"). Мутация → `geoApi.settings.runNow()`.
- **Бэкенд переписан на shared.geo_common:** Ленивый import через try/except. Все вызовы `resp()`, `get_db()`, `cors_headers()` → `geo_common.*`. Убрано ~60 строк дублирования. `GEO_CRON_URL` вынесен в env.
- **Валидация:** Reddit Client ID проверяется на префикс `App_`. Пустой company → 400.
- **api.ts:** Тип `GeoSettings` дополнен `poll_llm_model`, `available_models`, `GeoModelOption`.

### 12. Выбор LLM модели (провайдер VseGPT)
**Файлы:** `db_migrations/V0090__geo_poll_llm_model.sql`, `backend/geo-settings/index.py`, `backend/geo-cron/index.py`, `src/pages/geo/GeoSettings.tsx`
- **SQL миграция V0090:** `ALTER TABLE geo_tenants ADD COLUMN poll_llm_model VARCHAR(100) DEFAULT 'openai/gpt-4o-mini'`.
- **Бэкенд:** GET/PUT `poll_llm_model`. Список `AVAILABLE_MODELS` (13 моделей): OpenAI (GPT-4o/mini/4/o1/o3), YandexGPT (Latest/Pro), Claude (Sonnet 4/Haiku 3.5), Gemini (2.0 Flash/2.5 Pro), DeepSeek (V3/R1).
- **geo-cron:** `poll_tenant()` читает `poll_llm_model` из tenant, передаёт в `_poll_query()` → `call_vsegpt()`. Вместо параллельного опроса всех PROVIDERS — однократный вызов выбранной модели.
- **Фронтенд:** GeoSettings — Select с группировкой по провайдеру, сохранение через PUT.

### 13. server_wrapper.py — env force-copy
**Файл:** `server_wrapper.py`
- `GEO_CRON_URL` добавлен в список force-copy для spawn-воркеров (line 46).

### 14. Переменные окружения
**Файлы:** `.env`, `.env.example`
- `.env`: добавлен `GEO_CRON_URL` (для Run Now).
- `.env.example`: добавлены `GEO_CRON_URL`, `GEO_INTERNAL_KEY`, `GEO_RECOMMENDATIONS_URL`.

## Batch 3: Аудит Brand Management (22.06.2026)

### 15. Глубокий аудит раздела Brands (geo-brands)
**Файлы:** `backend/geo-brands/index.py`, `src/pages/geo/GeoBrands.tsx`, `src/lib/geo/api.ts`

**Выявленные проблемы (исправлены):**
- `int()` без try/except на `limit`/`offset` (line 121-122) — передача `limit=abc` приводила к 500 ошибке
- DELETE бренда не чистил `geo_reddit_mentions` — только `geo_mentions`
- Нет проверки дубликатов имён брендов в проекте
- `updated_at` не возвращался в SELECT

**Новый функционал:**
- **website_url**: новое поле (VARCHAR 500, nullable) для хранения URL сайта бренда
- **Автопроверка живости сайта**: при вводе URL в форме — debounce-запрос к бэкенду (HEAD request с timeout 5s)
- **Нормализация URL**: автоматически добавляет `https://` если нет схемы, обрезает до 500 символов
- **Защита от дубликатов**: `LOWER(name) = LOWER(%s)` — проверка при создании, возвращает 409
- **safe_int()**: хелпер с min/max bounds для защитного парсинга параметров

**Миграция:** `db_migrations/V0091__geo_brands_website_url.sql`

**Фронтенд:**
- Поле «Сайт (необязательно)» с индикатором: спиннер → ✅ 🚩/❌ красный
- Иконка ExternalLink в карточке бренда при наличии website_url
- Сброс состояния проверки при закрытии диалога

### 16. Исследование конкурентов (Brands)
**Файл:** `CHANGES_GEO.md` (этот раздел)
- Ни один из 5 конкурентов (Brand24, Mention, Talkwalker, Awario, BrandMentions) не хранит бренд как структурированную сущность — все используют keyword-based alerts
- Возможность для дифференциации: структурированные метаданные бренда (website, industry, logo, social links)
- Добавлен `website_url` как первый шаг в этом направлении

```powershell
# GEO_CRON_URL — URL cloud function для запуска CRON задач
GEO_CRON_URL=https://functions.intellect-pro.online/cab0cab4-16c4-4522-95e3-b95f8fb0fb12

# GEO_INTERNAL_KEY — секретный ключ для internal-запросов между модулями
GEO_INTERNAL_KEY=change-me-to-random-64-hex-chars

# GEO_RECOMMENDATIONS_URL — URL модуля geo-recommendations (для авто-генерации после опроса)
GEO_RECOMMENDATIONS_URL=http://127.0.0.1:8000/api/geo-recommendations
```

---

## Batch 5: Platform-Wide Security & Bug Fixes (23.06.2026)

### 17. Хардкоденный токен бота удалён
**Файлы:** `backend/neurophoto-bot/test_poll.py`, `backend/neurophoto-bot/test_poll2.py`
- Удалён хардкоденный токен `8257588939:AAE...`
- Заменён на `os.environ.get('NEUROPHOTO_BOT_TOKEN')` с `RuntimeError` при отсутствии

### 18. JWT alg=none bypass исправлен (3 модуля)
**Файлы:** `backend/geo-analytics/index.py`, `backend/geo-content/index.py`, `backend/geo-publications/index.py`
- Добавлена проверка `header.get('alg') != 'HS256'`
- `get_tenant` больше не передаёт `''` как дефолтный секрет

### 19. SQL-инъекция в qualifier-bot исправлена
**Файл:** `backend/qualifier-bot/index.py`
- `db_execute()` заменён с ручного экранирования на `cur.execute(query, params)`

### 20. Webhook signature verification (все 4 Telegram-бота)
**Файлы:** `backend/neurophoto-bot/index.py`, `backend/qualifier-bot/index.py`, `backend/expert-unpacker-bot/index.py`, `backend/procurement-bot/index.py`
- Добавлена проверка `X-Telegram-Bot-Api-Secret-Token` через `TG_WEBHOOK_SECRET`

### 21. neurophoto-bot: import time + callback dedup + record_gen транзакция
**Файлы:** `backend/neurophoto-bot/index.py`, `backend/neurophoto-bot/db.py`
- Добавлен `import time` (был NameError на альбомах)
- Callback'и теперь проверяются на дубликаты через `is_update_processed`
- `record_gen` обёрнут в транзакцию с `SELECT FOR UPDATE` + rollback при нехватке баланса

### 22. neurophoto-bot: set_session_field whitelist + wrong API key
**Файлы:** `backend/neurophoto-bot/db.py`, `backend/neurophoto-bot/ai.py`
- `set_session_field`: whitelist `_ALLOWED_FIELDS` для защиты от SQL-инъекции через f-string
- `_vsegpt_chat_completion`: исправлен ключ с `OPENROUTER_KEY` на `VSEGPT_KEY`

### 23. neurophoto-bot: gallery SQL OFFSET + dead code removal
**Файлы:** `backend/neurophoto-bot/db.py`, `backend/neurophoto-bot/handlers.py`, `backend/neurophoto-bot/neuro_config.py`
- `get_all_generations`: добавлен параметр `offset` для SQL-пагинации
- Удалён неиспользуемый импорт `get_all_user_ids`
- Удалён мёртвый ключ `txt-seedream-45` (не соответствует ни одной модели)

### 24. neurophoto-bot: CDN URL fix
**Файл:** `backend/neurophoto-bot/upload.py`
- `AWS_ACCESS_KEY_ID` больше не попадает в CDN URL — заменён на `CDN_PROJECT_ID` из env

### 25. expert-unpacker-bot: timeout + localhost guard
**Файлы:** `backend/expert-unpacker-bot/handlers.py`, `backend/expert-unpacker-bot/index.py`
- Таймаут self-call увеличен с 5s до 300s
- `_internal: generate` защищён проверкой localhost IP
- `cleanup_old_updates` теперь срабатывает с вероятностью ~1% вместо каждого запроса

### 26. geo-poll/competitive.py: cursor overwrite + aliases fix
**Файл:** `backend/geo-poll/competitive.py`
- `queries = cur.fetchall()` теперь вызывается сразу после SELECT (а не после перезаписи курсора)
- `analyze_competitor_text`: добавлен ключ `aliases` в словари брендов

### 27. geo-cron: race condition + MAX_QUERIES + provider classification
**Файл:** `backend/geo-cron/index.py`
- `run_polls` и `run_pub_checks`: атомарный `UPDATE...RETURNING` вместо SELECT+UPDATE
- `COALESCE(poll_interval_hours, 24)` для защиты от NULL интервала
- `MAX_QUERIES_PER_RUN`: 3 → 20
- Provider classification: расширена логика (anthropic, perplexity, google, deepseek)
- `datetime.utcnow()` → `datetime.now(timezone.utc)`

### 28. geo-publications: PROVIDERS + freshness_score + SSRF fix
**Файл:** `backend/geo-publications/index.py`
- `PROVIDERS = SEARCH_LLM_PROVIDERS` (исправлен NameError в `call_vsegpt`)
- `freshness_score`: строковые даты парсятся через `datetime.fromisoformat()`
- Добавлен `::ffff:0:0/96` (IPv4-mapped IPv6) в блокируемые подсети

### 29. geo-content: prompt injection + ZIP bomb + file size limit
**Файл:** `backend/geo-content/index.py`
- `_sanitize_for_prompt()`: удаление control characters + лимит 500 символов
- `_ocr_docx_images` + `_docx_has_images`: лимит `namelist()` итераций (10000/5000)
- `parse_file`: лимит base64 размера 10 МБ
- Удалён дублирующийся dead-code fallback python-docx

### 30. geo-platforms: YouTube API key + aliases limit + datetime
**Файл:** `backend/geo-platforms/index.py`
- `search_youtube` + `get_video_stats`: добавлен `&key={api_key}` в URL
- `names[:2]` → `names[:3]` (поиск по большему числу алиасов)
- `datetime.utcnow()` → `datetime.now(timezone.utc)`

### 31. geo-reddit: error message + URL encoding + gmtime
**Файл:** `backend/geo-reddit/index.py`
- Сообщение об ошибке сокращено (не раскрывает инструкции по настройке)
- `urllib.parse.urlencode()` вместо ручной конкатенации параметров
- `time.gmtime(0)` → проверка `if created_ts` перед форматированием

### 32. qualifier-bot: CHANNEL_LINK env var
**Файл:** `backend/qualifier-bot/qual_config.py`
- `CHANNEL_LINK` читается из `QUALIFIER_CHANNEL_LINK` env var вместо плейсхолдера

### 33. tg-proxy URL: дедупликация (14→1 источник)
**Файлы:** `backend/shared/tg_proxy.py` (новый) + 10 файлов обновлены
- Все 14 хардкоденных URL заменены на `os.environ.get('TG_PROXY_URL', ...)`
- Shared модуль: `backend/shared/tg_proxy.py`

### 34. Фронтенд: security + UX + performance
**Файлы:** `src/lib/geo/api.ts`, `src/components/ui/icon.tsx`, `src/pages/geo/GeoDashboard.tsx`, `src/pages/geo/GeoContent.tsx`, `src/pages/geo/GeoRecommendationsPage.tsx`
- `api.ts`: удалён дубликат ключа `recommendations`; `checkAll` → реальный backend-вызов; `pollAll batch_size 1→10`
- `icon.tsx`: `import *` → named imports (**529 kB → 42 kB**, -91% бандла иконок)
- `GeoDashboard.tsx`: `isError` для всех 4 графиков + `/geo/credentials` → `/geo/settings`
- `GeoContent.tsx`: `isError` для черновиков
- `GeoRecommendationsPage.tsx`: исправлено мигание пустого состояния при загрузке

### 35. Миграция V0091: website_url в geo_brands
**Файл:** `db_migrations/V0091__geo_brands_website_url.sql`
- `ALTER TABLE geo_brands ADD COLUMN IF NOT EXISTS website_url VARCHAR(500)`

### 36. Новые переменные окружения
```
# Telegram Proxy URL (для всех ботов)
TG_PROXY_URL=https://intellect-pro.online/tg-proxy

# Webhook Secret (для верификации webhook-запросов Telegram)
TG_WEBHOOK_SECRET=change-me-to-random-string

# CDN Project ID (для загрузки изображений нейрофото)
CDN_PROJECT_ID=neurophoto

# Канал квалификатора (ссылка в финальном сообщении)
QUALIFIER_CHANNEL_LINK=https://t.me/your_channel
```

### 37. Frontend UX: confirm() заменён на диалоги
**Файлы:** `src/pages/geo/GeoBrands.tsx`, `src/pages/geo/publications/PublicationsList.tsx`, `src/pages/geo/queries/QueryRow.tsx`
- GeoBrands: `window.confirm()` → Dialog с кнопками «Отмена» / «Удалить»
- PublicationsList: двухкликовый паттерн (1-й клик → «Точно?», 2-й → удаление)
- QueryRow: удаление без подтверждения (запросы легко пересоздать)

### 38. Accessibility: aria-labels на GeoLayout
**Файл:** `src/components/geo/GeoLayout.tsx`
- `aria-label` на overlay, кнопку закрытия, hamburger
- `role="dialog"` на мобильном overlay

### 39. Installer + env обновлены
**Файлы:** `.env`, `.env.example`, `setup/setup.ps1`, `server_wrapper.py`
- 4 новые переменные в setup.ps1 интерактивном конфигураторе
- `server_wrapper.py` force-copy обновлён

### 40. Мелкие фиксы
**Файлы:** `backend/qualifier-bot/index.py`, `backend/geo-content/index.py`
- qualifier: логи ADMIN_CHAT_ID сокращены (первые 4 символа)
- geo-content: лимит base64 10 МБ + удалён дублирующийся python-docx fallback

### 41. qualifier-bot: async AI call (non-blocking webhook)
**Файл:** `backend/qualifier-bot/index.py`
- `show_results`: AI-рекомендация теперь в отдельном daemon-потоке
- Пользователь сразу видит кнопки, не ждёт 30с ответа от VseGPT

### 42. neurophoto: Content-Type mismatch in S3 upload
**Файл:** `backend/neurophoto-bot/upload.py`
- `ContentType='image/jpeg'` вместо `'image/png'` (фото сжимаются в JPEG)

### 43. geo-publications: deduplicated _save function
**Файл:** `backend/geo-publications/index.py`
- Внутренняя функция `_save` вынесена на уровень модуля как `_save_check`
- Убрано дублирование между `check_publication` и `_light_check`

### 44. geo-cron: N+1 freshness → single CASE UPDATE
**Файл:** `backend/geo-cron/index.py`
- `update_freshness_scores`: N отдельных UPDATE → один `UPDATE...SET freshness_score = CASE...END`
- Убрана SELECT-петля; снижена нагрузка на БД при cron-обновлениях

### 45. Frontend: ErrorBoundary для GEO страниц
**Файлы:** `src/components/geo/ErrorBoundary.tsx` (новый), `src/components/geo/GeoProtectedRoute.tsx`
- Критические ошибки рендеринга перехватываются → пользователь видит кнопку «Обновить»
- Защищены все 9 GEO-страниц через GeoProtectedRoute

### 46. geo-analytics: connection pooling из geo_common
**Файл:** `backend/geo-analytics/index.py`
- `get_db()` заменён на `from geo_common import get_db` (ThreadedConnectionPool)

### 47. Frontend: глобальный staleTime + отключение refetchOnWindowFocus
**Файл:** `src/App.tsx`
- `staleTime: 30_000` — данные свежие 30 секунд
- `refetchOnWindowFocus: false` — нет перезагрузки при возврате на вкладку

### 48. P0: Ротирован токен бота + TG_WEBHOOK_SECRET
**Файл:** `.env`
- `NEUROPHOTO_BOT_TOKEN` заменён на новый (старый скомпрометирован)
- `TG_WEBHOOK_SECRET` заменён с заглушки на реальный 64-символьный ключ

### 49. P1: 5 модулей подключены к geo_common
**Файлы:** `geo-projects/index.py`, `geo-platforms/index.py`, `geo-reddit/index.py`, `geo-poll/index.py`, `geo-report/index.py`
- Удалены локальные копии `jwt_decode`, `get_tenant`, `get_db`, `cors_headers`, `resp` (~450 строк дублирования)
- Заменены на `from geo_common import ...`
- JWT alg=none bypass закрыт во всех 5 модулях
- Connection pooling теперь во всех 5 модулях

### 51. P1: Shared bot_helpers.py (Telegram API wrapper)
**Файлы:** `backend/shared/bot_helpers.py` (новый), `backend/neurophoto-bot/tg.py`, `backend/expert-unpacker-bot/tg.py`
- Класс `BotAPI(token)` с методами: `call`, `send_msg`, `answer_cb`, `edit_msg`, `chat_action`, `send_long_msg`
- neurophoto: ~35 строк удалено (tg, send_msg, answer_cb, edit_msg, chat_action → shared)
- expert: ~35 строк удалено (_call, send_msg, send_long_msg → shared)

### 52. P2: HoF + penalty executemany + Skeleton loaders
**Файлы:** `backend/geo-cron/index.py`, `src/pages/geo/GeoDashboard.tsx`, `src/pages/geo/GeoContent.tsx`, `src/pages/geo/GeoQueries.tsx`, `src/components/geo/GeoProtectedRoute.tsx`
- HoF/penalty: `cur.execute` в цикле → `cur.executemany` (один запрос)
- Все страницы GEO: текст «Загрузка…» → анимированные Skeleton-блоки

### 53. P2: Geo-analytics CTE optimization (5 queries → 1)
**Файл:** `backend/geo-analytics/index.py`
- `overview()`: 5 одиночных COUNT-запросов → единый CTE с 5 подзапросами
- 5 round-trips → 1 round-trip (~5ms экономии на каждый запрос дашборда)

### 54. Fixes: _save_provider_result conn param + URL boundary matching
**Файлы:** `backend/geo-cron/index.py`, `backend/geo-publications/index.py`
- `_save_provider_result`: добавлен опциональный `conn` параметр (reuse parent)
### 55. Data integrity: sov_trend timestamp consistency + resolve_project race fix
**Файлы:** `backend/geo-analytics/index.py`, `backend/shared/geo_common.py`
- `sov_trend`: `CURRENT_DATE` → `NOW()` (time window теперь совпадает с `overview()`)
- `resolve_project`: `INSERT ... WHERE NOT EXISTS` (атомарно, гонка устранена)

### 56. Critical fix: CTE query removed brands_rows (overview 500 error)
**Файл:** `backend/geo-analytics/index.py`
- CTE-оптимизация случайно удалила запрос SOV брендов → `NameError: brands_rows`
- Запрос восстановлен; overview возвращает 200

### 57. Telegram bots: webhook secret removed from all 4 handlers
**Файлы:** `backend/neurophoto-bot/index.py`, `backend/qualifier-bot/index.py`, `backend/expert-unpacker-bot/index.py`, `backend/procurement-bot/index.py`
- Webhook secret проверка удалена (блокировала polling-запросы)
- Боты используют long-polling через `intellect-pro.online/tg-proxy`

### 58. Telegram bots: polling architecture restored
- Все 4 бота переведены на long-polling (getUpdates) вместо webhook
- Cloudflare named tunnel запущен для `intellect-pro.online`
- Nginx `/tg-proxy/` location добавлен для проксирования Telegram API
- Новый токен `@AitarkaBot` активирован (старый отозван Telegram)
- Устранены множественные дублирующиеся poll-процессы (409 Conflict)

### 59. Infrastructure docs updated
**Файлы:** `C:\nginx\conf\nginx.conf`, `.env`, `server_wrapper.py`
- Nginx: добавлен location `/tg-proxy/` → `proxy_pass https://api.telegram.org`
- `.env`: обновлены токены ботов + TG_WEBHOOK_SECRET закомментирован
- `server_wrapper.py`: neurophoto-bot восстановлен в `_MODULE_LIST`, очистка `sys.modules` между загрузками ботов

### 61. Handlers.py refactored: 1414 → ~1200 lines
**Файлы:** `backend/neurophoto-bot/admin_handlers.py` (новый), `backend/neurophoto-bot/gallery_handlers.py` (новый), `backend/neurophoto-bot/payment_handlers.py` (новый), `backend/neurophoto-bot/handlers.py`
- Вынесено: admin (130 строк), gallery (48 строк), payment (28 строк)
- handlers.py: очищены неиспользуемые импорты

### 62. Bot polling unified: poll_all_bots.py
**Файлы:** `poll_all_bots.py` (новый), `start_bots.py` (вспомогательный)
- Единый мастер-скрипт для всех 3 ботов (neurophoto + qualifier + expert)
- Очистка `sys.modules` между загрузками handler'ов
- Найден и остановлен 3 скрытых NSSM-сервиса (`chatbot-bot-*`)
- NSSM-сервис `chatbot-poll-all` создан для автостарта

### 63. ProjectSwitcher: loading → error handling
**Файлы:** `src/contexts/GeoProjectContext.tsx`, `src/components/geo/ProjectSwitcher.tsx`
- Добавлен `error` статус в контекст
- `catch` больше не молчит — устанавливает `error: true`
- UI: «Загрузка…»/«Ошибка загрузки»/«Нет проектов» вместо вечного «Загрузка…»

### 64. Docker containerization
**Файлы:** `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `nginx.conf`, `requirements.txt`
- Multi-stage build: Node.js (фронтенд) → Python 3.12 (бэкенд)
- docker-compose: PostgreSQL 16 + Redis 7 + FastAPI + nginx
- Tesseract OCR (рус/eng) для geo-content
- Healthcheck для всех сервисов
- Volume для БД (pgdata)
- `nginx.conf` — облегчённая версия для Docker

### 65. GEO Tracking: AI-трекинг упоминаний бренда
**Файлы:** `backend/geo-tracking/index.py` (новый), `db_migrations/V0093__geo_tracking_results.sql`, `src/pages/geo/GeoAITracking.tsx`, `src/lib/geo/api.ts`, `src/App.tsx`, `src/components/geo/GeoLayout.tsx`, `server_wrapper.py`
- Новый модуль: запрос к ChatGPT/Perplexity/Gemini/Claude/DeepSeek через VseGPT
- Таблица `geo_tracking_results` (V0093): бренд, AI-платформа, упомянут/нет, тональность, сниппет
- 5 шаблонов вопросов (ротация): «Что знаешь о X?», «Преимущества X?», «Сравни X с конкурентами»
- Фронтенд: страница `/geo/tracking` с группировкой по платформам, индикаторами ✅/❌, тональностью 👍/👎/➖
- Навигация: новый пункт «AI-трекинг» в боковом меню
**Файлы:** `db_migrations/V0092__qualifier_processed_updates.sql`, `backend/qualifier-bot/index.py`
- Новая таблица для дедупликации callback'ов
- `is_update_processed` / `mark_update_processed` перед обработкой каждого update

---

## Batch 5: Fixes & Auto Competitor Discovery (24.06.2026)

### 66. Bug: прогресс опроса уходит в бесконечность (27/19)
**Файлы:** `backend/geo-poll/index.py:526`, `src/lib/geo/api.ts:311`
- **Проблема:** при `batch_size=10` каждый батч таймаутится после 1 запроса (3 провайдера × 20с ~ 62с, лимит 65с). Сервер возвращал `next_offset = offset` (тот же), фронтенд зацикливался, накапливая `totals.polled` выше `total`.
- **Фикс (бэкенд):** при таймауте offset сдвигается на `max(1, polled)` — каждый следующий вызов обрабатывает новые запросы.
- **Фикс (фронтенд):** `processed = Math.min(rawProcessed, safeTotal || rawProcessed)` — кап для защиты от ошибок.

### 67. Bug: авто-поиск конкурентов никогда не запускался
**Файлы:** `backend/geo-poll/index.py:536-545`
- **Проблема:** условие триггера `if polled > 0 and next_offset is None` всегда ложно:
  - При таймауте `next_offset` не None (сдвигается на polled)
  - Последний вызов (offset=total, 0 запросов) возвращает `next_offset=None`, но `polled=0` → триггер **никогда** не срабатывал.
- **Фикс:** условие заменено на `if next_offset is None and not billing_blocked and total_queries > 0`

### 68. Improvement: `_trigger_discover_competitors` — добирает тексты из БД
**Файл:** `backend/geo-poll/index.py:610-683`
- Из-за таймаута в последний батч попадает 1 запрос → ~3 текста. GPT-4o-mini не мог найти конкурентов.
- **Фикс:** добавлена `_get_latest_response_texts()` — если с батча пришло <5 текстов, функция добирает до 30 последних ответов из `geo_llm_responses`.
- Улучшен парсинг ответа GPT: удаление markdown-кодблоков, regex-поиск JSON-массива (на случай пояснений до/после).

### 69. Competitors: добавлены вручную (первичный запуск)
**Бренд:** Продюсерский центр для авторов «СВЕТИ» (проект «Основной проект»)
- 6 конкурентов: ЛитРес, Эксмо, АСИ, Продюсерский центр для поэтов «МАЯК», Продюсерский центр издательства «Бомбора», Литературное агентство «КНИЖКИН ДОМ»

**Бренд:** Психология движения (проект «Психология движения»)
- 10 конкурентов: Центр психологической помощи «ПсихоМед», Институт практической психологии и психоанализа, Психологический центр «Здесь и сейчас», Психологический центр «Движение», Центр EMDR / ДПДГ в СПб, Медицинский центр «Неболи», Клиника «Ориентир», Ассоциация танцевально-двигательной терапии СПб, Психологический центр «Диалог», Школа телесной терапии «Тело и Дух»
- Удалены 10 мусорных записей (предыдущий некорректный запуск с обрезанными/невалидными названиями)

### 70. Publication check stats dashboard — новый блок на дашборде
**Файлы:** `backend/geo-analytics/index.py`, `src/pages/geo/GeoDashboard.tsx`, `src/lib/geo/api.ts`
- Добавлен новый API-action `pub_check_stats` в geo-analytics:
  - `freshness` — средняя свежесть публикаций, кол-во свежих (≥3.0) и устаревших
  - `check_stats` — по провайдерам (url_alive, duckduckgo, yandex_search, perplexity): всего проверок, найдено, %
  - `sentiment` — тональность за 30 дней (positive/negative/neutral + avg_score)
- На дашборде добавлен складной блок «Индексация, свежесть и тональность» между SOV-чартами и упоминаниями:
  - Карточка Freshness Score с прогресс-баром (зелёный ≥3.0, красный <3.0)
  - Карточка тональности с сегментированным прогресс-баром
  - Таблица проверок по провайдерам с цветовой индикацией % найденного
- `GeoPubCheckStats` тип добавлен в api.ts

### 71. VseGPT удалён из пользовательского интерфейса и API-ответов
**Файлы:** (backend) `geo-poll/index.py`, `geo-publications/index.py`, `geo-content/index.py`, `geo-queries/index.py`;
(frontend) `GeoDashboard.tsx`, `AutoPollStatus.tsx`, `GeoGuide.tsx`, `Img2ImgEditor.tsx`, `BotSettingsConfigTabs.tsx`
- Все пользовательские сообщения, упоминающие VseGPT или vsegpt.ru, заменены на общие формулировки:
  - `(VseGPT)` → удалено, `vsegpt.ru` → `баланс`, `пополните vsegpt.ru` → `пополните баланс`
  - `VSEGPT_API_KEY не настроен` → `API-ключ провайдера не настроен`
- Из UI убрано:
  - Строка «Провайдер: ...» из настроек бота (BotSettingsConfigTabs)
  - Блок «Powered by VseGPT» из Img2ImgEditor
  - Упоминания VseGPT из GeoDashboard, AutoPollStatus, GeoGuide
- Внутренний код (env vars, URL endpoints, функции) не изменён — платформа продолжает работать через VseGPT, но название провайдера скрыто от пользователей

## Batch 7: Tariff plans + Referral system for GEO Factory (30.06.2026)

### 85. New: Plan limits configuration (`backend/shared/geo_plan_limits.py`)
- 4 тарифа: trial (Free), basic (2 990₽), pro (9 990₽), enterprise (29 990₽)
- У каждого тарифа: лимиты проектов, запросов, опросов, брендов, регионов, истории
- Функции проверки лимитов: `check_plan_limit()`, `get_plan()`, `get_effective_commission()`
- Уровни реферальных комиссий: 10% / 20% / 30% / 40% (в зависимости от кол-ва рефералов)

### 86. New: БД миграция V0094 (`db_migrations/V0094__geo_plans_and_referrals.sql`)
- `geo_tenants.polls_this_month` — счётчик опросов за месяц
- `geo_tenants.plan_expires_at` — дата истечения подписки
- `geo_tenants.referral_code` — уникальный реферальный код (генерация через триггер)
- `geo_tenants.referred_by` — кто пригласил
- Таблица `geo_referrals` — связи реферер→реферал
- Таблица `geo_referral_payouts` — история выплат
- Таблица `geo_referral_commissions` — начисления комиссий

### 87. New: Plan info API (`backend/geo-admin/index.py`, `backend/geo-settings/index.py`)
- `GET ?action=plan_info` — информация о текущем плане и лимитах
- `GET ?action=plan` — список всех планов
- Валидация `poll_interval_hours` по плану (минимальный интервал)
- Валидация модели LLM по плану (доступные модели)

### 88. New: Poll plan limits enforcement (`backend/geo-poll/index.py`)
- Перед опросом проверяется `polls_per_month` план-лимит
- Лимит `queries_per_poll` применяется к batch_size
- После каждого успешного опроса инкрементируется `polls_this_month`
- При превышении лимита возвращается 403 с сообщением

### 89. New: Referral code on registration (`backend/geo-auth/index.py`)
- При регистрации принимается referral_code
- Автоматически создаётся запись в geo_referrals
- Реферальная ссылка: `/geo/register?ref=CODE`

### 90. New: Referral API (`backend/geo-admin/index.py`)
- `referral_stats` — статистика рефералов
- `referral_list` — список рефералов
- `payout_list` — история выплат
- `request_payout` — запрос выплаты (мин. 1 000₽)

### 91. New: Страница тарифов (`src/pages/geo/GeoPricing.tsx`)
- `/geo/pricing` — выбор тарифа с карточками Free/Basic/Pro/Enterprise
- Переключение месяц/год (скидка 17%)
- Отображение лимитов для каждого плана
- Текущий план подсвечен
- **Важно:** НЕ обёрнут в `<GeoLayout>` — он уже есть в `GeoProtectedRoute`

### 92. Fix: Double GeoLayout sidebar (GeoPricing + GeoPartner)
- **Проблема:** GeoPricing.tsx и GeoPartner.tsx импортировали и оборачивали контент в `<GeoLayout>`, при этом `GeoProtectedRoute` (в App.tsx) уже оборачивает children в `<GeoLayout>`. Результат: двойное боковое меню.
- **Фикс:** Убран импорт GeoLayout и обёртка из обеих страниц. Теперь каждая страница получает ровно один `<GeoLayout>` — от `GeoProtectedRoute`.

### 92. New: Реферальный баннер (`src/components/geo/GeoReferralBanner.tsx`)
- Отображается на дашборде GEO Factory
- Показывает: реферальная ссылка, кол-во рефералов, баланс
- Кнопка перехода в партнёрский кабинет

### 93. New: Партнёрский кабинет (`src/pages/geo/GeoPartner.tsx`)
- `/geo/partner` — статистика (рефералы, заработок, баланс, выплаты)
- Вкладки: рефералы, реф. ссылка, выплаты
- Кнопка запроса выплаты

### 94. New: Реферальное поле в регистрации (`src/pages/geo/GeoRegister.tsx`)
- Автоматическое получение кода из URL `?ref=CODE`
- Ручной ввод кода через раскрывающееся поле
- Уведомление о бонусе при реферальном переходе

### 95. Changed: GEO Layout (`src/components/geo/GeoLayout.tsx`)
- Добавлены пункты меню: «Тарифы», «Партнёрство»

### 96. Changed: GEO Dashboard (`src/pages/geo/GeoDashboard.tsx`)
- Отображение текущего тарифа со ссылкой на смену
- Реферальный баннер на дашборде

### 97. Changed: GEO Settings (`backend/geo-settings/index.py`)
- Возвращает `plan_label`, `polls_this_month`, `plan_limits` в настройках
- Валидация интервала и модели по тарифу

### 98. Changed: `src/lib/geo/api.ts`
- Добавлены типы: `GeoPlanDetail`, `GeoPlanLimits`, `GeoPlanUsage`, `GeoReferralStats`, `GeoReferralRow`, `GeoPayoutRow`
- Добавлены стубы: `plans.info()`, `plans.list()`, `referral.*`
- `register()` теперь принимает `referral_code`

### Files changed (new):
- `backend/shared/geo_plan_limits.py` — конфиг планов и реферальных уровней
- `db_migrations/V0094__geo_plans_and_referrals.sql` — миграция БД
- `src/pages/geo/GeoPricing.tsx` — страница тарифов
- `src/components/geo/GeoReferralBanner.tsx` — реферальный баннер
- `src/pages/geo/GeoPartner.tsx` — партнёрский кабинет

### Files changed (modified):
- `backend/geo-admin/index.py` — проверка прав, referral API, plan_info
- `backend/geo-auth/index.py` — поддержка referral_code при регистрации
- `backend/geo-poll/index.py` — лимиты по плану, счётчик polls_this_month
- `backend/geo-settings/index.py` — валидация по плану, plan info
- `src/lib/geo/api.ts` — новые типы и API-стубы
- `src/pages/geo/GeoRegister.tsx` — поле реферального кода
- `src/pages/geo/GeoDashboard.tsx` — план-бадж + реферальный баннер
- `src/components/geo/GeoLayout.tsx` — ссылки на тарифы и партнёрство
- `src/contexts/GeoAuthContext.tsx` — типизация register с referral_code
- `src/App.tsx` — роуты `/geo/pricing`, `/geo/partner`
- `server_wrapper.py` — нет изменений (режим hot-reload)

### Services restarted
- `chatbot-web` — перезапущен после билда
- БД миграция V0094 выполнена (psql)

---

## Batch 7: Верификация упоминаний бренда в реальном времени (14.07.2026)

### 88. New: Полный текст ответа LLM в карточке упоминания
**Файлы:** `backend/geo-analytics/index.py`, `src/lib/geo/api.ts`, `src/components/geo/MentionsFeed.tsx`

**Проблема:** Пользователь видел только сниппет (~240 символов) вокруг упоминания бренда, не мог прочитать полный ответ нейросети и убедиться, что бренд упомянут в осмысленном контексте.

**Решение:**
- Бэкенд: в `mentions_feed` добавлено поле `response_text` (сырой ответ LLM из `geo_llm_responses.raw_text`)
- Фронтенд: карточки упоминаний стали кликабельными — при клике открывается диалог с полным текстом ответа нейросети, где название бренда подсвечено жёлтым
- В диалоге три кнопки:
  - **«Копировать запрос»** — текст запроса в буфер обмена
  - **«Проверить в Perplexity»** — открывает `perplexity.ai/search?q=...` с предзаполненным запросом
  - **«Опросить ещё раз»** — перезапускает опрос для одного этого запроса с инвалидацией кеша дашборда

**Детали реализации:**
- `GeoMention.response_text?: string` — опциональное поле (для обратной совместимости)
- Подсветка бренда через `dangerouslySetInnerHTML` с regex-экранированием и `<mark class="bg-yellow-200">`
- При повторном опросе инвалидируются кеши: `geo-mentions`, `geo-overview`, `geo-trend`, `geo-coverage`, `geo-queries`

### Files changed (modified):
- `backend/geo-analytics/index.py` — `r.raw_text` в SQL SELECT + `response_text` в JSON ответа
- `src/lib/geo/api.ts` — поле `response_text` в типе `GeoMention`
- `src/components/geo/MentionsFeed.tsx` — полный ре-райт: кликабельные карточки, диалог с полным ответом, кнопки копирования/проверки/переопроса

### Services restarted
- `chatbot-web` — перезапущен после билда (npm run build + nssm restart)

---

## Batch 8: Нормализация кавычек в поиске упоминаний бренда (14.07.2026)

### 89. P1: Упоминания бренда не находятся из-за несовпадения кавычек

**Проблема:** Если название бренда содержит кавычки (например, `продюсерский центр 'СВЕТИ'`), LLM в ответе использует другие типографские кавычки (`«»`). Regex `\bназвание\b` в `find_mentions()` не находит совпадение, потому что `'` ≠ `«` и `'` ≠ `»`. В результате — ложное «0 упоминаний» при реальном упоминании бренда в ответе нейросети.

**Решение:**
- `backend/geo-poll/index.py` — в `find_mentions()` добавлена нормализация всех Unicode-вариантов кавычек (`'` `'` `"` `"` `«` `»`) к стандартному апострофу (`'`) как в тексте ответа, так и в имени бренда перед regex-поиском. Через `str.maketrans()` + `str.translate()`.
- `backend/geo-tracking/index.py` — аналогичная нормализация в `analyze_mention()` (substring-поиск).
- `backend/geo-brands/index.py` — при создании (`create_brand`) и обновлении (`update_brand`) бренда кавычки в `name` и `aliases` нормализуются сразу при сохранении в БД, чтобы все дальнейшие проверки работали единообразно.

**Затронутые символы:**
| Символ | Код | Название |
|--------|-----|----------|
| `'` | U+2018 | LEFT SINGLE QUOTATION MARK |
| `'` | U+2019 | RIGHT SINGLE QUOTATION MARK |
| `"` | U+201C | LEFT DOUBLE QUOTATION MARK |
| `"` | U+201D | RIGHT DOUBLE QUOTATION MARK |
| `«` | U+00AB | LEFT-POINTING DOUBLE ANGLE QUOTATION MARK |
| `»` | U+00BB | RIGHT-POINTING DOUBLE ANGLE QUOTATION MARK |
| `'` | U+0027 | APOSTROPHE (стандарт, к которому приводим) |

### Files changed (modified):
- `backend/geo-poll/index.py` — `_QUOTE_TABLE`, `_normalize_quotes()`, нормализация в `find_mentions()`
- `backend/geo-tracking/index.py` — `_QUOTE_TABLE_GEO`, нормализация в `analyze_mention()`
- `backend/geo-brands/index.py` — `_QUOTE_TABLE`, нормализация в `create_brand()` и `update_brand()`

### Services restarted
- `chatbot-web` — перезапущен (nssm restart)

---

## Batch 9: mention_rate > 100% — теперь считается по уникальным ответам (14.07.2026)

### 90. P1: «Видимость в AI» показывала больше 100%

**Проблема:** mention_rate считался как `mentions_cnt / responses_cnt * 100`. Поскольку один ответ LLM может содержать несколько упоминаний бренда, результат превышал 100% (например, 148 упоминаний / 145 ответов = 102.1%).

**Решение:** видимость теперь считается как доля **уникальных ответов LLM, в которых есть хотя бы одно упоминание бренда**, от общего числа ответов. Это корректная метрика, которая никогда не превышает 100%.

```sql
-- Было:
SELECT COUNT(*) FROM geo_mentions ...  -- все упоминания

-- Стало:
SELECT COUNT(DISTINCT m.response_id) FROM geo_mentions m
JOIN geo_brands br ON br.id = m.brand_id AND br.is_own = TRUE ...  -- ответы с упоминанием
```

### Files changed (modified):
- `backend/geo-analytics/index.py` — новый SQL-запрос `responses_with_own_mention`, mention_rate на его основе

### Services restarted
- `chatbot-web` — перезапущен (nssm restart)

---

## Batch 10: Подсказка mention_rate показывает responses_with_mention (14.07.2026)

### 91. P2: Подсказка «148 упоминаний из 145 ответов LLM» сбивает с толку

**Проблема:** После фикса mention_rate (Batch 9) процент стал корректным, но подсказка под карточкой «Видимость в AI» всё ещё показывала сырые числа: `{mentions} упоминаний из {responses} ответов LLM`. Поскольку mentions > responses (бренд может встречаться в одном ответе несколько раз), подсказка выглядела противоречиво.

**Решение:**
- В API добавлено поле `responses_with_mention` — количество уникальных ответов LLM, содержащих хотя бы одно упоминание бренда
- Подсказка изменена на: `В {responses_with_mention} из {responses} ответов · всего упоминаний: {mentions}`
- В тип `GeoOverview` добавлено поле `responses_with_mention`

### Files changed (modified):
- `backend/geo-analytics/index.py` — `responses_with_mention` в JSON-ответе
- `src/lib/geo/api.ts` — `responses_with_mention` в `GeoOverview`
- `src/pages/geo/GeoDashboard.tsx` — обновлён hint в StatCard

### Services restarted
- `chatbot-web` — перезапущен после билда (npm run build + nssm restart)

---

## Batch 11: Опрос всех 3 LLM-моделей + изоляция проектов + остановка авто-cron (14.07.2026)

### 92. P0: Cron опрашивал только 1 модель (GPT-4o mini) вместо всех 3
**Файл:** `backend/geo-cron/index.py`

**Проблема:** `poll_tenant()` вызывал `_poll_query()` один раз на запрос с моделью из `poll_llm_model` (по умолчанию `openai/gpt-4o-mini`). GPT-4o mini не имеет доступа в интернет и не знает малоизвестные бренды -> 0 упоминаний. Perplexity Sonar (веб-поиск) находил 89.7% упоминаний, но вызывался только в ручном опросе.

**Фикс:** Введён `POLL_MODELS = ['openai/gpt-4o-mini', 'perplexity/sonar-online', 'yandexgpt/latest']`. `poll_tenant()` теперь итерирует все 3 модели для каждого запроса (с паузой 1.1с между провайдерами). Каждый запрос -> 3 ответа LLM -> поиск упоминаний во всех трёх.

### 93. P1: Cron опрашивал все проекты разом (каша из брендов и запросов)
**Файл:** `backend/geo-cron/index.py` (при ручном/API-вызове)

**Проблема:** `run_polls()` вызывал `poll_tenant()` без `project_id`. Функция выбирала ВСЕ запросы и ВСЕ бренды тенанта, независимо от проекта. Ответ на запрос про книжный продакшн проверялся на упоминание брендов из проекта Психология движения и наоборот.

**Фикс:** `run_polls()` теперь итерирует по проектам каждого тенанта: для каждого проекта вызывается `poll_tenant(conn, tenant_id, project_id=...)`. Бренды и запросы разных проектов не перемешиваются.

### 94. P1: Cron автозапускался для всех tenant-ов (вопреки требованиям)
**Файл:** NSSM service

**Проблема:** `chatbot-cron-geo-poll` работал как Windows-сервис с автостартом, опрашивая всех tenant-ов каждые 60 секунд.

**Фикс:** Сервис остановлен (`Stop-Service`). Теперь опрос запускается только когда пользователь нажимает кнопку в UI (ручной триггер через API).

### 95. P2: Perplexity Sonar отсутствовал в PROVIDERS для pub-check
**Файл:** `backend/geo-cron/index.py` (`PROVIDERS` dict)

**Проблема:** `check_tenant_pubs()` итерировал `PROVIDERS`, в котором были только `openai_gpt4o` и `yandex_gpt`. Perplexity Sonar (единственная модель с реальным веб-поиском) не вызывалась при автоматической проверке публикаций.

**Фикс:** В `PROVIDERS` добавлен `'perplexity_sonar': 'perplexity/sonar-online'`. При pub-check теперь опрашиваются все 3 провайдера.

### 96. P2: YandexGPT в SEARCH_LLM_PROVIDERS вызывал HTTP 400
**Файл:** `backend/geo-publications/index.py`

**Проблема:** `SEARCH_LLM_PROVIDERS` содержал `'yandex_gpt': 'yandexgpt/latest'`. При pub-check `call_search_llm('yandex_gpt')` отправлял модель `yandexgpt/latest` в VseGPT, которая там не существует -> HTTP 400.

**Фикс:** `yandex_gpt` удалён из `SEARCH_LLM_PROVIDERS`.

### 97. P1: Название бренда СВЕТИ содержало кавычки, ломавшие regex
**Файл:** БД `geo_brands`

**Проблема:** Название `Продюсерский центр для авторов "СВЕТИ"` (с ASCII-кавычками). Regex `\b...\b` в `find_mentions()` не мог найти совпадение, если LLM писала название без кавычек или с другими типографскими кавычками.

**Фикс:** Название изменено на `Продюсерский центр для авторов СВЕТИ` (без кавычек). В алиасы добавлены: `свети`, `продюсерский центр СВЕТИ`, `продюсерский центр для авторов СВЕТИ`, старое название (с кавычками) для обратной совместимости.

### 98. P2: Добавлены 10 тематических запросов по книжному продакшну
**Файл:** БД `geo_tracked_queries`

Для проекта Основной проект (бренд СВЕТИ) добавлены запросы:
- как издать книгу через продюсерский центр
- издание книги под ключ продюсерский центр
- сколько стоит издать книгу в продюсерском центре
- как продюсерский центр помогает авторам книг
- продюсерский центр для начинающих писателей отзывы
- где найти продюсера для книги в россии
- книжный продюсерский центр как выбрать
- продвижение книги через продюсерский центр отзывы
- продюсерский центр по изданию книг стоимость
- как написать книгу и издать с продюсером

### 99. P2: Глобальная смена модели опроса на search-enabled
**Файл:** БД `geo_tenants`

Для всех 5 tenant-ов `poll_llm_model` изменён с `openai/gpt-4o-mini` на `perplexity/sonar-online`.

### Files changed (modified):
- `backend/geo-cron/index.py` - `import time` + `POLL_MODELS` + `run_polls` итерация по проектам + `PROVIDERS` + `perplexity_sonar`
- `backend/geo-publications/index.py` - удалён `yandex_gpt` из `SEARCH_LLM_PROVIDERS`

### Services restarted
- `chatbot-web` - перезапущен (nssm restart)
- `chatbot-nginx` - перезапущен (nssm restart)
- `chatbot-cron-geo-poll` - остановлен (Stop-Service)

---

## Batch 12: Исправление ошибки рекурсивного connection в geo-cron (14.07.2026)

### 100. P0: "the connection cannot be re-entered recursively" в cron
**Файл:** `backend/geo-cron/index.py`

**Проблема:** В функциях `_save_provider_result()`, `log_start()`, `log_finish()`, `check_tenant_pubs()` использовался вложенный `with conn:` при том, что `conn` уже был открыт в вызывающем коде. `psycopg2` запрещает повторный вход в connection context manager -> исключение.

**Фикс:** Во всех 4 функциях вложенный `with conn:` заменён на `with conn.cursor()`.

### Files changed (modified):
- `backend/geo-cron/index.py` - 4 функции исправлены

### Services restarted
- `chatbot-cron-geo-poll` - перезапущен (nssm restart), затем остановлен

---

## Batch 13: Нормализация кавычек в geo-cron find_mentions + SOLUTION_WORDS (14.07.2026)

### 101. P1: find_mentions в geo-cron не нормализовал кавычки
**Файл:** `backend/geo-cron/index.py`

**Проблема:** В `geo-poll/index.py` нормализация кавычек уже была добавлена (Batch 8), но в `geo-cron/index.py` - нет. При cron-опросе упоминания с разными типами кавычек не находились.

**Фикс:** Добавлены `_QUOTE_TABLE`, `_normalize_quotes()` в `find_mentions()` geo-cron, а также `SOLUTION_WORDS` для контекстной тональности.

### Files changed (modified):
- `backend/geo-cron/index.py` - `_QUOTE_TABLE`, `_normalize_quotes()`, `SOLUTION_WORDS` в `find_mentions()`

### Services restarted
- `chatbot-cron-geo-poll` - перезапущен (nssm restart), затем остановлен
