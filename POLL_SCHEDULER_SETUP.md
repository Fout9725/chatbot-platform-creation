# Настройка автоматической отправки опросов

## Проблема
Опросы должны отправляться автоматически в запланированное время без ручного управления.

## Решение
Используем встроенные **Yandex Cloud Timer Triggers** для автоматического вызова воркера каждую минуту.

---

## 🚀 АВТОМАТИЧЕСКАЯ НАСТРОЙКА (РЕКОМЕНДУЕТСЯ)

### Вариант 1: Bash-скрипт (Linux/MacOS)
```bash
chmod +x setup_trigger.sh
./setup_trigger.sh
```

### Вариант 2: Python-скрипт (любая ОС)
```bash
python3 setup_trigger.py
```

**Что делает скрипт:**
- ✅ Проверяет установку Yandex CLI
- ✅ Получает нужные ID автоматически  
- ✅ Создаёт сервисный аккаунт (если нужно)
- ✅ Создаёт Timer Trigger с правильными настройками
- ✅ Проверяет существующие триггеры

**Требования:**
- Установленный Yandex CLI (`yc`)
- Выполненная авторизация (`yc init`)

---

## ⚙️ РУЧНАЯ НАСТРОЙКА

### 1. Установите Yandex CLI (если ещё не установлен)
```bash
curl -sSL https://storage.yandexcloud.net/yandexcloud-yc/install.sh | bash
source ~/.bashrc
yc init
```

### 2. Создайте Timer Trigger

```bash
# Получите SERVICE_ACCOUNT_ID
yc iam service-account list

# Создайте триггер с webhook (не требует function ID)
yc serverless trigger create timer \
  --name poll-scheduler-timer \
  --cron-expression '*/1 * * * ? *' \
  --invoke-function-service-account-id <YOUR_SERVICE_ACCOUNT_ID> \
  --invoke-http \
  --http-method POST \
  --http-url "https://functions.intellect-pro.online/6937f818-f5ef-4075-afb4-48594cb1a442" \
  --description "Автоматическая отправка запланированных опросов каждую минуту"
```

### 3. Проверьте что триггер создан
```bash
yc serverless trigger list
```

---

## 🖥️ НАСТРОЙКА ЧЕРЕЗ ВЕБ-КОНСОЛЬ

1. Откройте [Yandex Cloud Console](https://console.cloud.yandex.ru)
2. Перейдите в **Cloud Functions → Триггеры**
3. Нажмите **Создать триггер**
4. Выберите тип: **Timer (Таймер)**
5. Укажите:
   - **Имя**: `poll-scheduler-timer`
   - **Cron-выражение**: `*/1 * * * ? *` (каждую минуту)
   - **Вызываемый ресурс**: HTTP-запрос
   - **HTTP-метод**: POST
   - **URL**: `https://functions.intellect-pro.online/6937f818-f5ef-4075-afb4-48594cb1a442`
   - **Сервисный аккаунт**: Выберите из списка (нужна роль `functions.functionInvoker`)
6. Нажмите **Создать**

---

## ✅ ПРОВЕРКА РАБОТЫ

После создания триггера опросы будут отправляться автоматически каждую минуту.

### Проверить логи через CLI:
```bash
yc serverless function logs poll-scheduler-worker --follow
```

### Проверить логи через веб-консоль:
**Cloud Functions → poll-scheduler-worker → Логи**

### Проверить базу данных:
```sql
SELECT id, poll_question, scheduled_time, status, sent_at 
FROM scheduled_polls 
WHERE status = 'sent' 
ORDER BY sent_at DESC 
LIMIT 10;
```

---

## 🔧 ТЕХНИЧЕСКИЕ ДЕТАЛИ

- **Worker URL**: `https://functions.intellect-pro.online/6937f818-f5ef-4075-afb4-48594cb1a442`
- **Trigger Cron**: `*/1 * * * ? *` - каждую минуту
- **Логика**: Worker проверяет базу данных на наличие опросов со `status='pending'` и `scheduled_time <= NOW()`
- **SQL-запрос**: `SELECT ... FROM scheduled_polls WHERE status = 'pending' AND scheduled_time <= NOW()::timestamp`

---

## 🌐 АЛЬТЕРНАТИВА: ВНЕШНИЙ CRON-СЕРВИС

Если не хотите использовать Yandex Cloud Triggers, используйте внешний cron-сервис:

**Рекомендуемые сервисы:**
- [cron-job.org](https://cron-job.org) - бесплатно, минимальный интервал 1 минута
- [EasyCron](https://www.easycron.com) - бесплатно до 1000 задач/месяц
- [UptimeRobot](https://uptimerobot.com) - мониторинг + вызов URL

**Настройка:**
- **URL для вызова**: `https://functions.intellect-pro.online/3f3ec925-eb26-4cb8-b957-7c54490ccc71`
- **Метод**: POST
- **Частота**: Каждую минуту (`* * * * *`)
- **Этот URL** вызывает воркер автоматически

---

## 🎯 ИТОГ

После выполнения любого из вышеперечисленных способов:

✅ Опросы отправляются **полностью автоматически**  
✅ **Без твоего участия**  
✅ **Точно в запланированное время** (± 1 минута)  
✅ Система работает **24/7**

---

**Выбери один из способов и запусти!** Рекомендую использовать автоматический скрипт - он делает всё за 30 секунд.
