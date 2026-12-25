# Настройка DuckDNS — запустить после получения токена
param(
    [string]$Domain = "chatbot-platform",
    [string]$Token = $(Read-Host "Введите токен DuckDNS")
)

$script = "D:\WebApps\chatbot-platform\duckdns-update.ps1"
$taskName = "DuckDNS Update"

# Обновить токен в скрипте
(Get-Content $script) -replace '(?<=Token = ").*(?=")', $Token | Set-Content $script

# Создать задачу в планировщике (каждые 5 минут)
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -File `"$script`""
$trigger = New-ScheduledTaskTrigger -RepetitionInterval (New-TimeSpan -Minutes 5) -At (Get-Date).AddMinutes(1) -RepetitionDuration ([TimeSpan]::MaxValue)
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Force

# Проверить
Start-ScheduledTask -TaskName $taskName
Write-Host "DuckDNS настроен. Поддомен: $Domain.duckdns.org" -ForegroundColor Green
