param(
    [string]$CloudflaredPath = "C:\nginx\cloudflared.exe",
    [string]$EmptyConfig = "C:\nginx\conf\quick.yml",
    [string]$TunnelUrl = "http://localhost:8000",
    [string]$LogDir = "C:\nginx\logs",
    [string]$BackendUrl = "https://intellect-pro.online/tg-proxy"
)

$logFile = "$LogDir\quick_tunnel.log"
$errFile = "$LogDir\quick_tunnel_err.txt"
$outFile = "$LogDir\quick_tunnel_out.txt"
$urlFile = "$LogDir\quick_tunnel_url.txt"

function log { $msg = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $args"; Write-Host $msg; Add-Content -Path $logFile -Value $msg }

log "Starting quick tunnel..."

# Ensure config exists
if (-not (Test-Path $EmptyConfig)) {
    "# empty" | Set-Content -Path $EmptyConfig -Encoding UTF8
}

# Kill any existing cloudflared
Get-Process -Name cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2

# Remove old output files
Remove-Item -LiteralPath $errFile -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $outFile -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $urlFile -Force -ErrorAction SilentlyContinue

# Start tunnel
$proc = Start-Process -FilePath $CloudflaredPath `
    -ArgumentList "--config $EmptyConfig tunnel --url $TunnelUrl --no-autoupdate" `
    -WindowStyle Hidden `
    -RedirectStandardOutput $outFile `
    -RedirectStandardError $errFile `
    -PassThru

log "Started cloudflared PID=$($proc.Id)"

# Wait for URL in stderr
$url = $null
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 2
    if (Test-Path $errFile) {
        $content = Get-Content -Path $errFile -Raw -ErrorAction SilentlyContinue
        if ($content -match 'https://([a-z0-9-]+)\.trycloudflare\.com') {
            $url = $matches[0]
            break
        }
    }
    $p = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
    if (-not $p) { log "Process died early!"; break }
}

if (-not $url) {
    log "ERROR: Could not get tunnel URL"
    exit 1
}

log "Tunnel URL: $url"
$url | Set-Content -Path $urlFile

# Update webhooks
$bots = @(
    @{name="neurophoto-bot"; token="8257588939:AAF0azI4_oSJYJCDoVA4cXwc70SadfF78tg"},
    @{name="expert-unpacker-bot"; token="8691919773:AAH3EDVMOyfhW2Igl6Ep8AkiEO95KR6IEaQ"},
    @{name="qualifier-bot"; token="8772522482:AAE1v3QcFKJMVLl2CzOtguIlsA4YCTf-Kow"}
)

$ok = $true
foreach ($bot in $bots) {
    $webhookUrl = "$url/api/$($bot.name)"
    $tgUrl = "$BackendUrl/bot$($bot.token)/setWebhook"
    try {
        $body = @{url = $webhookUrl} | ConvertTo-Json
        $r = Invoke-RestMethod -Uri $tgUrl -Method Post -Body $body -ContentType "application/json" -TimeoutSec 15
        if ($r.ok) {
            log "  $($bot.name): OK"
        } else {
            log "  $($bot.name): FAILED - $($r.description)"
            $ok = $false
        }
    } catch {
        log "  $($bot.name): ERROR - $($_.Exception.Message)"
        $ok = $false
    }
}

if ($ok) {
    log "All webhooks set successfully"
} else {
    log "Some webhooks failed"
}

log "Tunnel running on PID $($proc.Id). URL saved to $urlFile"

# Keep running and monitor
while ($true) {
    Start-Sleep -Seconds 30
    $p = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
    if (-not $p) {
        log "Tunnel process died! Restarting..."
        # Run this script again
        & powershell.exe -ExecutionPolicy Bypass -File $PSCommandPath
        break
    }
}
