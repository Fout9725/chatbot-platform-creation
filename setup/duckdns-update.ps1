# DuckDNS IP-обновление — запускать каждые 5 минут
param(
    [string]$Domain = "chatbot-platform",
    [string]$Token = "b39855dc-d49a-49a9-8e77-e5abbed46650"
)

$url = "https://www.duckdns.org/update?domains=$Domain&token=$Token&ip="
try {
    $response = Invoke-RestMethod -Uri $url -UseBasicParsing -TimeoutSec 10
    if ($response -eq "OK") {
        Write-Host "[$(Get-Date -Format 'HH:mm:ss')] DuckDNS: $Domain обновлён"
    } else {
        Write-Host "[$(Get-Date -Format 'HH:mm:ss')] DuckDNS: $response"
    }
} catch {
    Write-Host "[$(Get-Date -Format 'HH:mm:ss')] DuckDNS ошибка: $_"
}
