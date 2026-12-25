param(
    [switch]$Dev
)

$logFile = "D:\WebApps\chatbot-platform\startup.log"
function log { $msg = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $args"; Write-Host $msg; Add-Content -Path $logFile -Value $msg }

log "=== Startup script started ==="
Start-Sleep -Seconds 10

# 1: Ensure all NSSM services are running
$nssmServices = @(
    @{Name='chatbot-web';              Display='Backend (server_wrapper)'},
    @{Name='chatbot-nginx';            Display='nginx'},
    @{Name='chatbot-cron-geo';         Display='Cron GEO'},
    @{Name='chatbot-cron-geo-poll';    Display='Cron GEO Poll'},
    @{Name='chatbot-cron-poll-trigger'; Display='Cron Poll Trigger'},
    @{Name='chatbot-bot-neurophoto';   Display='Neurophoto Poll Bot'}
)
foreach ($svc in $nssmServices) {
    $s = Get-Service -Name $svc.Name -ErrorAction SilentlyContinue
    if (-not $s) { log "WARNING: Service $($svc.Name) not found"; continue }
    if ($s.Status -eq 'Running') {
        log "$($svc.Display) [$($svc.Name)] OK"
    } elseif ($s.Status -eq 'Paused') {
        log "Resuming $($svc.Display) [$($svc.Name)]..."
        & nssm start $svc.Name 2>&1 | Out-Null
        Start-Sleep -Seconds 3
        $s2 = Get-Service -Name $svc.Name -ErrorAction SilentlyContinue
        if ($s2.Status -eq 'Running') { log "  Resumed OK" } else { log "  WARNING: still $($s2.Status)" }
    } else {
        log "Starting $($svc.Display) [$($svc.Name)] (current: $($s.Status))..."
        Start-Service -Name $svc.Name -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 3
    }
}

# 2: Wait for backend (port 8000)
log "Waiting for backend (port 8000)..."
$backendReady = $false
for ($i = 0; $i -lt 24; $i++) {
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/health" -UseBasicParsing -TimeoutSec 4 -ErrorAction Stop
        if ($r.StatusCode -eq 200) { log "Backend ready after ~$(($i+1)*5)s"; $backendReady = $true; break }
    } catch {}
    if ($i -eq 5) { log "Not ready after 30s, restarting chatbot-web..."; Restart-Service -Name chatbot-web -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 5
}
if (-not $backendReady) { log "ERROR: Backend failed to start after 2 minutes" }

# 3: Ensure WireGuard tunnel is up (service auto-starts, but check anyway)
$wg = Get-Service -Name 'WireGuardTunnel$chatbot-tunnel' -ErrorAction SilentlyContinue
if ($wg) {
    if ($wg.Status -eq 'Running') { log "WireGuard tunnel OK" } else { log "WARNING: WireGuard tunnel is $($wg.Status)" }
} else { log "WARNING: WireGuard service not found" }

# 4: Ensure cloudflared tunnel is up (service auto-starts)
$cf = Get-Service -Name 'cloudflared-tunnel' -ErrorAction SilentlyContinue
if ($cf) {
    if ($cf.Status -eq 'Running') { log "Cloudflare tunnel OK" } else { log "WARNING: Cloudflare tunnel is $($cf.Status)" }
} else { log "WARNING: cloudflared-tunnel service not found" }

# 5: Ensure nginx is responding
$nginxOk = $false
for ($i = 0; $i -lt 12; $i++) {
    try { $r = Invoke-WebRequest -Uri "http://127.0.0.1:8080/" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
        if ($r.StatusCode -eq 200) { log "nginx OK (port 8080)"; $nginxOk = $true; break }
    } catch {}
    Start-Sleep -Seconds 5
}
if (-not $nginxOk) { log "ERROR: nginx not responding on port 8080" }

# 5b: Start Cloudflare quick tunnel for Telegram webhooks
$quickScript = "D:\WebApps\chatbot-platform\start_quick_tunnel_and_set_webhooks.ps1"
if (Test-Path $quickScript) {
    $quickTunnelUrl = Get-Content -Path "C:\nginx\logs\quick_tunnel_url.txt" -ErrorAction SilentlyContinue
    $quickProc = Get-Process -Name cloudflared -ErrorAction SilentlyContinue
    if (-not $quickProc -or -not $quickTunnelUrl) {
        log "Starting Cloudflare quick tunnel..."
        Start-Process -WindowStyle Hidden -FilePath "powershell.exe" -ArgumentList "-ExecutionPolicy Bypass -File `"$quickScript`""
        log "Cloudflare quick tunnel starter launched"
    } else {
        log "Cloudflare quick tunnel already running ($quickTunnelUrl)"
    }
} else {
    log "WARNING: Quick tunnel script not found at $quickScript"
}

# 6: Optional Vite dev server
if ($Dev) {
    $vite = Get-CimInstance Win32_Process -Filter "Name='node.exe'" | Where-Object { $_.CommandLine -like "*vite*" }
    if ($vite) { log "Vite dev server already running" } else {
        log "Starting Vite dev server..."
        Start-Process -WindowStyle Hidden -FilePath "D:\WebApps\chatbot-platform\.venv\Scripts\node.exe" -ArgumentList "node_modules\vite\bin\vite.js", "--host" -WorkingDirectory "D:\WebApps\chatbot-platform"
        log "Vite dev server started"
    }
}

# Final summary
log "=== Final Status ==="
try { $r = Invoke-WebRequest -Uri "http://127.0.0.1:8000/" -UseBasicParsing -TimeoutSec 3; log "  Backend: $($r.StatusCode)" } catch { log "  Backend: FAILED" }
try { $r = Invoke-WebRequest -Uri "http://127.0.0.1:8080/" -UseBasicParsing -TimeoutSec 3; log "  nginx: $($r.StatusCode)" } catch { log "  nginx: FAILED" }
log "=== Startup complete ==="
