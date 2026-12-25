# Setup Scripts

| Файл | Назначение |
|---|---|
| `setup.exe` | **Главный установщик (EXE)** — запускает setup.ps1 без необходимости в PowerShell |
| `setup.ps1` | Исходный PowerShell-скрипт установки (вызывается setup.exe) |
| `setup-duckdns.ps1` | Настройка DuckDNS для динамического DNS |
| `duckdns-update.ps1` | Плановое обновление DuckDNS IP (каждые 5 мин) |
| `nginx-service-wrapper.bat` | Настройки nginx reverse proxy |
| `setup_trigger.py` | Yandex Cloud Timer Trigger для опросов |

## Использование

```cmd
setup.exe                    # Полная установка
setup.exe -Quick             # Быстрая синхронизация
setup.exe -NoDb -NoApiConfig # Установка без БД и API-конфига
setup.exe -InstallDeps       # Полная + авто-установка зависимостей
```

Все параметры из `setup.ps1` передаются напрямую. EXE-обёртка не добавляет логики — только запускает PowerShell скрипт.
