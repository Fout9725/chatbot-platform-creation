<#
.SYNOPSIS
    Full setup / migration of Chatbot Platform + GEO Factory on Windows.
.DESCRIPTION
    - Checks/installs dependencies (Python, Node.js, PostgreSQL, NSSM, nginx, WireGuard)
    - Creates DB, user, extensions (uuid-ossp, pgcrypto)
    - Applies all migrations (alembic + GEO scripts)
    - Configures .env, nginx, NSSM services, WireGuard tunnel
    - Interactive API configuration: Reddit, YouTube keys via geo-settings API
.PARAMETER Quick
    git pull + pip install + npm build + alembic (fast sync)
.PARAMETER NoNginx
    Skip nginx setup
.PARAMETER NoServices
    Skip NSSM service registration
.PARAMETER NoDb
    Skip database initialization
.PARAMETER NoWireGuard
    Skip WireGuard tunnel setup
.PARAMETER NoApiConfig
    Skip interactive API key configuration
.PARAMETER InstallDeps
    Auto-install missing dependencies via winget
.EXAMPLE
    .\setup\setup.ps1                              # Full setup
    .\setup\setup.ps1 -Quick                       # Quick sync
    .\setup\setup.ps1 -InstallDeps                  # Full + auto-install deps
    .\setup\setup.ps1 -NoDb -NoApiConfig            # Setup without DB or API config
#>

param(
    [switch]$Quick,
    [switch]$NoNginx,
    [switch]$NoServices,
    [switch]$NoDb,
    [switch]$NoWireGuard,
    [switch]$NoApiConfig,
    [switch]$InstallDeps
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$logFile = "$root\setup.log"
$venv = "$root\.venv"
$pythonExe = "$venv\Scripts\python.exe"

function log { $msg = "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] $args"; Write-Host $msg -ForegroundColor Cyan; Add-Content -Path $logFile -Value $msg }
function ok  { Write-Host ("  [OK] " + $args) -ForegroundColor Green }
function warn{ Write-Host ("  [!!] " + $args) -ForegroundColor Yellow }
function fail{ Write-Host ("  [FAIL] " + $args) -ForegroundColor Red; exit 1 }

Set-Location -LiteralPath $root
log "=== Chatbot Platform Setup ==="

# ─────────────────────────────────────────────────────────────────────────────
# 1. QUICK MODE
# ─────────────────────────────────────────────────────────────────────────────
if ($Quick) {
    log "[Quick] Updating code..."
    git pull origin main --rebase
    & $pythonExe -m pip install -r backend/requirements.txt -q
    npm install --omit=dev
    npm run build
    & $pythonExe -m alembic upgrade head
    log "[Quick] Done! Restart services: Restart-Service chatbot-web"
    return
}

# ─────────────────────────────────────────────────────────────────────────────
# 2. PREREQUISITES
# ─────────────────────────────────────────────────────────────────────────────
log "Checking prerequisites..."
$missing = @()

function check-dep($name, $cmd, $versionArg) {
    try {
        $v = & cmd /c "$cmd $versionArg 2>&1" 2>$null | Out-String
        $line = ($v.Trim() -split "`n")[0]
        if ($line) { ok ("{0}: {1}" -f $name, $line) } else { warn "$name not found"; $script:missing += $name }
    } catch { warn "$name not found"; $script:missing += $name }
}

check-dep "Python" "python" "--version"
check-dep "Node.js" "node" "--version"
check-dep "npm" "npm" "--version"
check-dep "PostgreSQL (psql)" "psql" "--version"
check-dep "NSSM" "nssm" "--version"
if (-not $NoNginx) { check-dep "nginx" "nginx" "-v" }
if (-not $NoWireGuard) { check-dep "WireGuard" "wg" "--version" }

# Auto-install if requested
if ($missing.Count -gt 0) {
    if ($InstallDeps) {
        log "Installing missing dependencies via winget..."
        foreach ($dep in $missing) {
            switch -Wildcard ($dep) {
                "Python*"   { & winget install --id Python.Python.3.11 -e --silent 2>&1 | Out-Null }
                "Node.js*"  { & winget install --id OpenJS.NodeJS.LTS -e --silent 2>&1 | Out-Null }
                "PostgreSQL*" { & winget install --id PostgreSQL.PostgreSQL.16 -e --silent 2>&1 | Out-Null }
                "nginx"     { & winget install --id nginx.nginx -e --silent 2>&1 | Out-Null }
                "WireGuard*" { & winget install --id WireGuard.WireGuard -e --silent 2>&1 | Out-Null }
                "NSSM"      { & winget install --id NSSM.NSSM -e --silent 2>&1 | Out-Null }
                default     { warn ("Unknown: {0} - install manually" -f $dep) }
            }
        }
        $missing = @()
        if (-not (python --version 2>&1)) { $missing += "Python" }
        if ($missing.Count -gt 0) { fail ("Still missing: {0}" -f ($missing -join ', ')) }
    } else {
        warn ("Missing: {0}" -f ($missing -join ', '))
        $r = Read-Host "Continue anyway? (y/N)"
        if ($r -ne 'y') { exit 1 }
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# 3. PYTHON VENV
# ─────────────────────────────────────────────────────────────────────────────
if (-not (Test-Path $pythonExe)) {
    log "Creating virtual environment..."
    python -m venv $venv
}
ok "Virtual environment: $venv"

& $pythonExe -m pip install --upgrade pip -q
& $pythonExe -m pip install -r backend/requirements.txt -q
ok "Python packages installed"

# ─────────────────────────────────────────────────────────────────────────────
# 4. FRONTEND (npm + build)
# ─────────────────────────────────────────────────────────────────────────────
if (Test-Path "package.json") {
    if (-not (Test-Path "node_modules\.package-lock.json")) {
        log "Installing npm packages..."
        npm install --omit=dev
    } else {
        ok "npm packages already installed"
    }
    if (-not (Test-Path "dist\index.html")) {
        log "Building frontend..."
        npm run build
    } else {
        ok "Frontend already built (re-run: npm run build)"
    }
} else {
    warn "package.json not found - frontend skipped"
}

# ─────────────────────────────────────────────────────────────────────────────
# 5. ENVIRONMENT (.env)
# ─────────────────────────────────────────────────────────────────────────────
if (-not (Test-Path ".env")) {
    log "Creating .env from .env.example..."
    Copy-Item ".env.example" -Destination ".env"
    warn "=== EDIT .env WITH REAL SECRETS ==="
    warn "    notepad $root\.env"
    $r = Read-Host "Press Enter after editing .env (or type 'skip')"
    if ($r -eq 'skip') { warn "Skipping .env edit - fix later" }
}
# Load variables from .env for DB operations
$envContent = Get-Content "$root\.env" -ErrorAction SilentlyContinue
$envVars = @{}
foreach ($line in $envContent) {
    $idx = $line.IndexOf('=')
    if ($idx -gt 0 -and $line.Length -gt $idx + 1) {
        $key = $line.Substring(0, $idx).Trim()
        $val = $line.Substring($idx + 1).Trim().Trim('"')
        if ($key -match '^[A-Z_]+$') { $envVars[$key] = $val }
    }
}
ok (".env loaded ({0} vars)" -f $envVars.Count)

# ─────────────────────────────────────────────────────────────────────────────
# 6. DATABASE
# ─────────────────────────────────────────────────────────────────────────────
if (-not $NoDb) {
    $dbUrl = $envVars['DATABASE_URL']
    if (-not $dbUrl) { $dbUrl = "postgresql://chatbot:CHANGE_ME@localhost:5432/chatbot_platform" }

    # Simple DATABASE_URL parser
    $dbParts = $dbUrl -replace '^postgresql://' -split '[/:@]'
    if ($dbParts.Count -ge 5) {
        $dbUser = $dbParts[0]; $dbPass = $dbParts[1]; $dbHost = $dbParts[2]
        $dbPort = $dbParts[3]; $dbName = $dbParts[4]
    } else {
        warn ("Cannot parse DATABASE_URL: {0}" -f $dbUrl)
        $dbUser = "chatbot"; $dbPass = "CHANGE_ME"; $dbHost = "localhost"; $dbPort = "5432"; $dbName = "chatbot_platform"
    }

    # Start PostgreSQL service
    $pgSvc = Get-Service -Name "postgresql*" -ErrorAction SilentlyContinue
    if (-not $pgSvc) { $pgSvc = Get-Service -Name "postgres*" -ErrorAction SilentlyContinue }
    if ($pgSvc -and $pgSvc.Status -ne 'Running') {
        log "Starting PostgreSQL service..."
        Start-Service -Name $pgSvc.Name
        Start-Sleep -Seconds 3
        ok "PostgreSQL started"
    }

    $psql = "psql -h $dbHost -p $dbPort -U postgres"

    # Create user
    log ("Ensuring database user '{0}'..." -f $dbUser)
    $userExists = & cmd /c "$psql -tAc ""SELECT 1 FROM pg_roles WHERE rolname='$dbUser'"" 2>nul" 2>&1
    if ($LASTEXITCODE -ne 0 -or $userExists.Trim() -ne '1') {
        log ("Creating user '{0}'..." -f $dbUser)
        & cmd /c "$psql -c ""CREATE USER $dbUser WITH PASSWORD '$dbPass';""" 2>&1 | Out-Null
        ok "User created"
    } else {
        ok "User exists"
    }

    # Create database
    log ("Ensuring database '{0}'..." -f $dbName)
    $dbExists = & cmd /c "$psql -tAc ""SELECT 1 FROM pg_database WHERE datname='$dbName'"" 2>nul" 2>&1
    if ($LASTEXITCODE -ne 0 -or $dbExists.Trim() -ne '1') {
        log ("Creating database '{0}' (owner: {1})..." -f $dbName, $dbUser)
        & cmd /c "$psql -c ""CREATE DATABASE $dbName OWNER $dbUser;""" 2>&1 | Out-Null
        ok "Database created"
    } else {
        ok "Database exists"
    }

    # Create extensions
    $psqlDb = "psql -h $dbHost -p $dbPort -U postgres -d $dbName"
    log "Ensuring PostgreSQL extensions..."
    foreach ($ext in @("uuid-ossp", "pgcrypto")) {
        $extExists = & cmd /c "$psqlDb -tAc ""SELECT 1 FROM pg_extension WHERE extname='$ext'"" 2>nul" 2>&1
        if ($LASTEXITCODE -ne 0 -or $extExists.Trim() -ne '1') {
            & cmd /c "$psqlDb -c ""CREATE EXTENSION IF NOT EXISTS '$ext';""" 2>&1 | Out-Null
            ok ("Extension '{0}' created" -f $ext)
        } else {
            ok ("Extension '{0}' exists" -f $ext)
        }
    }
    & cmd /c "$psqlDb -c ""GRANT ALL ON SCHEMA public TO $dbUser;""" 2>$null

    # Alembic migrations
    log "Running Alembic migrations..."
    & $pythonExe -m alembic upgrade head
    if ($LASTEXITCODE -eq 0) { ok "Alembic migrations applied" } else { warn "Alembic failed - check connection string in .env" }

    # GEO migrations (V*.sql)
    $geoMigrations = Get-ChildItem -Path "$root\db_migrations" -Filter "V*.sql" | Sort-Object Name
    if ($geoMigrations) {
        log ("Applying GEO migrations ({0} files)..." -f $geoMigrations.Count)
        $appliedLog = "$root\db_migrations\.applied.log"
        $applied = @(if (Test-Path $appliedLog) { Get-Content $appliedLog })
        foreach ($mf in $geoMigrations) {
            if ($mf.Name -in $applied) { continue }
            log ("  {0}..." -f $mf.Name)
            & cmd /c "$psqlDb -f ""$($mf.FullName)"" 2>&1" | Out-Null
            if ($LASTEXITCODE -eq 0) { Add-Content -Path $appliedLog -Value $mf.Name; ok ("  {0}" -f $mf.Name) }
            else { warn ("  {0} FAILED - check manually" -f $mf.Name) }
        }
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# 7. NSSM SERVICES
# ─────────────────────────────────────────────────────────────────────────────
if (-not $NoServices) {
    log "Registering NSSM services..."
    New-Item -ItemType Directory -Path "$root\logs" -Force | Out-Null

    function reg-svc($name, $display, $desc, $exe, $args, $dir, [switch]$Recreate) {
        $exists = nssm status $name 2>&1; $code = $LASTEXITCODE
        if ($code -eq 0) {
            if ($Recreate) { nssm stop $name 2>$null; nssm remove $name confirm 2>$null }
            else { ok "$name already registered"; return }
        }
        nssm install $name $exe $args 2>&1 | Out-Null
        nssm set $name AppDirectory $dir 2>&1 | Out-Null
        nssm set $name DisplayName $display 2>&1 | Out-Null
        nssm set $name Description $desc 2>&1 | Out-Null
        nssm set $name AppStdout "$root\logs\$name.log" 2>&1 | Out-Null
        nssm set $name AppStderr "$root\logs\$name.err" 2>&1 | Out-Null
        nssm set $name Start SERVICE_AUTO_START 2>&1 | Out-Null
        nssm set $name AppStopMethodConsole 60000 2>&1 | Out-Null
        nssm set $name AppThrottle 1 2>&1 | Out-Null
        ok "$name registered"
    }

    reg-svc "chatbot-web" "Chatbot Platform - Web Server" "FastAPI uvicorn with 4 workers" $pythonExe '"server_wrapper.py"' $root -Recreate
    reg-svc "chatbot-cron-geo" "Chatbot Platform - GEO Cron" "Periodic GEO tasks (poll+pub_check)" $pythonExe '"run_loop.py"' "$root\backend\geo-cron" -Recreate
    reg-svc "chatbot-cron-geo-poll" "Chatbot Platform - GEO Poll" "GEO sentiment poll loop" $pythonExe '"run_loop.py"' "$root\backend\geo-poll" -Recreate
    reg-svc "chatbot-cron-poll-trigger" "Chatbot Platform - Poll Trigger" "Poll scheduler trigger loop" $pythonExe '"run_loop.py"' "$root\backend\poll-cron-trigger" -Recreate

    $nginxCandidates = @("C:\nginx\nginx.exe", "C:\Program Files\nginx\nginx.exe", "$env:ProgramFiles\nginx\nginx.exe")
    $nginxExe = $null
    foreach ($c in $nginxCandidates) { if (Test-Path $c) { $nginxExe = $c; break } }
    if ($nginxExe) {
        $nginxDir = Split-Path -Parent (Split-Path -Parent $nginxExe)
        reg-svc "chatbot-nginx" "Chatbot Platform - nginx" "nginx reverse proxy" $nginxExe "-p $nginxDir -c conf\nginx.conf" $nginxDir -Recreate
    } else { warn "nginx not found - service skipped" }
}

# ─────────────────────────────────────────────────────────────────────────────
# 8. NGINX CONFIG
# ─────────────────────────────────────────────────────────────────────────────
if (-not $NoNginx) {
    $ourConf = "setup\nginx-service-wrapper.bat"
    if (Test-Path $ourConf) {
        $nginxDir = if (Test-Path "C:\Program Files\nginx") { "C:\Program Files\nginx" } else { "$env:ProgramFiles\nginx" }
        $nginxConf = "$nginxDir\conf\nginx.conf"
        if (-not (Test-Path $nginxConf)) { Copy-Item $ourConf -Destination $nginxConf -Force; ok "nginx.conf deployed" }
        else { ok "nginx.conf exists"; warn "  Review if needed: $ourConf" }
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# 9. WIREGUARD TUNNEL
# ─────────────────────────────────────────────────────────────────────────────
if (-not $NoWireGuard) {
    $wgCfgDir = "$env:ProgramFiles\WireGuard\Data\Configurations"
    $wgCfgFile = "$wgCfgDir\chatbot-tunnel.conf"
    if (-not (Test-Path $wgCfgFile)) {
        $template = Get-ChildItem -Path $root -Filter "*.conf" | Where-Object { $_ -match 'wg|wireguard|tunnel' } | Select-Object -First 1
        if ($template) { warn ("Found WireGuard template: {0} - copy to {1}" -f $template.Name, $wgCfgFile) }
        else { warn "No WireGuard config template found - create $wgCfgFile manually" }
    } else { ok "WireGuard tunnel config exists" }

    $wgSvc = Get-Service -Name "WireGuardTunnel`$chatbot-tunnel" -ErrorAction SilentlyContinue
    if (-not $wgSvc) { warn "WireGuard tunnel service not registered - run: wg-quick up chatbot-tunnel" }
    else { ok ("WireGuard: {0}" -f $wgSvc.Status) }
}

# ─────────────────────────────────────────────────────────────────────────────
# 10. DUCKDNS
# ─────────────────────────────────────────────────────────────────────────────
$duckdnsToken = $envVars['DUCKDNS_TOKEN']
$duckdnsDomain = $envVars['DUCKDNS_DOMAIN']
if ($duckdnsToken -and $duckdnsToken -notlike '*CHANGE*') {
    log ("DuckDNS configured for {0}" -f $duckdnsDomain)
    $taskExists = Get-ScheduledTask -TaskName "DuckDNS Update" -ErrorAction SilentlyContinue
    if (-not $taskExists) {
        log "Creating scheduled task: DuckDNS Update (every 5 min)..."
        $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-File `"$root\setup\duckdns-update.ps1`""
        $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration ([TimeSpan]::MaxValue)
        $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
        Register-ScheduledTask -TaskName "DuckDNS Update" -Action $action -Trigger $trigger -Principal $principal -Force | Out-Null
        ok "DuckDNS scheduled task created"
    } else { ok "DuckDNS scheduled task exists" }
} else { warn "DuckDNS not configured - set DUCKDNS_TOKEN + DUCKDNS_DOMAIN in .env" }

# ─────────────────────────────────────────────────────────────────────────────
# 11. INTERACTIVE API KEY CONFIGURATION
# ─────────────────────────────────────────────────────────────────────────────
if (-not $NoApiConfig) {
    Write-Host ""
    Write-Host "=== Interactive API Key Configuration ===" -ForegroundColor Cyan
    Write-Host "This step will configure ALL external service keys." -ForegroundColor White
    Write-Host "  - Reddit, YouTube, LLM model via GEO Settings API" -ForegroundColor White
    Write-Host "  - VseGPT, YooKassa, Yandex GPT, Telegram via .env" -ForegroundColor White
    Write-Host ""
    $r = Read-Host "Configure API keys now? (y/N)"
    if ($r -eq 'y') {
        # ── 11a. .env-only keys ────────────────────────────────────────────
        Write-Host ""
        Write-Host "[ .env keys ]" -ForegroundColor Yellow
        Write-Host "These are read at server startup from .env file."
        Write-Host "After changing .env, restart the server."
        Write-Host ""

        $envPrompt = @(
            @{key="VSEGPT_API_KEY"; desc="VseGPT / OpenRouter API key (for GEO LLM polling)"; secret=$true},
            @{key="YANDEX_GPT_API_KEY"; desc="Yandex GPT API key"; secret=$true},
            @{key="YANDEX_GPT_FOLDER_ID"; desc="Yandex GPT Folder ID (e.g. b1g...)"; secret=$false},
            @{key="YOOKASSA_SHOP_ID"; desc="YooKassa Shop ID"; secret=$false},
            @{key="YOOKASSA_API_KEY"; desc="YooKassa API key"; secret=$true},
            @{key="YOOKASSA_PAYMENT_URL"; desc="YooKassa payment webhook URL"; secret=$false},
            @{key="NEUROPHOTO_BOT_TOKEN"; desc="Telegram bot token for Neurophoto"; secret=$true},
            @{key="EXPERT_BOT_TOKEN"; desc="Telegram bot token for Expert Bot"; secret=$true},
            @{key="QUALIFIER_BOT_TOKEN"; desc="Telegram bot token for Qualifier Bot"; secret=$true},
            @{key="TELEGRAM_BOT_TOKEN_PROCUREMENT"; desc="Telegram bot token for Procurement Bot"; secret=$true},
            @{key="GEO_JWT_SECRET"; desc="GEO JWT secret (64 hex chars)"; secret=$true},
            @{key="GEO_CRON_KEY"; desc="GEO Cron auth key (64 hex chars)"; secret=$true},
            @{key="GEO_INTERNAL_KEY"; desc="GEO internal request key"; secret=$true},
            @{key="TG_PROXY_URL"; desc="Telegram API proxy URL"; secret=$false},
            @{key="TG_WEBHOOK_SECRET"; desc="Telegram webhook secret token"; secret=$true},
            @{key="CDN_PROJECT_ID"; desc="CDN project ID for image uploads"; secret=$false},
            @{key="QUALIFIER_CHANNEL_LINK"; desc="Qualifier bot channel link"; secret=$false}
        )

        # Read current .env
        $envLines = Get-Content "$root\.env" -ErrorAction SilentlyContinue
        $envLineMap = @{}
        $envLineOrder = @()
        foreach ($line in $envLines) {
            $idx = $line.IndexOf('=')
            if ($idx -gt 0) { $envLineMap[$line.Substring(0, $idx).Trim()] = $line }
            $envLineOrder += $line
        }

        $changed = $false
        foreach ($item in $envPrompt) {
            $current = $envVars[$item.key]
            $displayCurrent = if ($current -and $item.secret) { $current.Substring(0, [Math]::Min(8, $current.Length)) + "..." } else { $current }
            Write-Host ("{0}`n  current: {1}" -f $item.desc, $displayCurrent) -ForegroundColor Gray
            $val = Read-Host ("  {0}" -f $item.key)
            if ($val -and $val -ne '') {
                # Update in memory
                $envVars[$item.key] = $val
                # Update in envLines
                if ($envLineMap.ContainsKey($item.key)) {
                    $envLines = $envLines -replace ('^{0}=.*' -f $item.key), ('{0}={1}' -f $item.key, $val)
                } else {
                    $envLines += ('{0}={1}' -f $item.key, $val)
                }
                $changed = $true
                ok ("{0} updated" -f $item.key)
            } else { warn ("{0} unchanged" -f $item.key) }
        }

        if ($changed) {
            $envLines | Set-Content "$root\.env" -Encoding Default
            ok ".env saved"
        }

        # ── 11b. GEO tenant API keys (via REST API) ──────────────────────────
        Write-Host ""
        Write-Host "[ GEO Tenant API Keys ]" -ForegroundColor Yellow
        Write-Host "These are stored per-tenant in DB and configured via REST API."
        Write-Host "Requires the server to be running on localhost:8000."
        Write-Host ""

        $r2 = Read-Host "Configure GEO API keys (Reddit, YouTube) now? (y/N)"
        if ($r2 -eq 'y') {
            $serverUrl = "http://127.0.0.1:8000"
            # Wait for server
            $ready = $false
            for ($i = 0; $i -lt 12; $i++) {
                try { $health = Invoke-WebRequest -Uri "$serverUrl/api/health" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop; if ($health.StatusCode -eq 200) { $ready = $true; break } } catch {}
                if ($i -eq 0) { log "Waiting for server on $serverUrl (up to 60s)..." }
                Start-Sleep -Seconds 5
            }
            if (-not $ready) { warn "Server not reachable at $serverUrl - skip API config" }
            else {
                ok "Server reachable"

                # Register or login
                $email = Read-Host "  GEO admin email"
                $password = Read-Host "  GEO admin password" -AsSecureString
                $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($password)
                $plainPass = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)

                $body = @{action="login"; email=$email; password=$plainPass} | ConvertTo-Json
                try {
                    $resp = Invoke-RestMethod -Uri "$serverUrl/api/geo-auth?action=login" -Method Post -Body $body -ContentType "application/json" -UseBasicParsing
                    $jwt = $resp.token
                    ok "GEO login successful, JWT obtained"
                } catch {
                    warn "Login failed - try registering new tenant"
                    $company = Read-Host "  Company name"
                    $body = @{action="register"; email=$email; password=$plainPass; company=$company} | ConvertTo-Json
                    try {
                        $resp = Invoke-RestMethod -Uri "$serverUrl/api/geo-auth?action=register" -Method Post -Body $body -ContentType "application/json" -UseBasicParsing
                        $jwt = $resp.token
                        ok "Registration successful, JWT obtained"
                    } catch { warn "Registration failed: {0} - skip API config" -f $_.Exception.Message; $jwt = $null }
                }

                if ($jwt) {
                    $headers = @{"X-Auth-Token"=$jwt; "Content-Type"="application/json"}

                    # Reddit Client ID
                    $currentSettings = Invoke-RestMethod -Uri "$serverUrl/api/geo-settings" -Method Get -Headers $headers -UseBasicParsing
                    $currentReddit = $currentSettings.settings.reddit_client_id
                    Write-Host ("  Current Reddit Client ID: {0}" -f $currentReddit) -ForegroundColor Gray
                    $redditId = Read-Host "  New Reddit Client ID (must start with App_, leave empty to keep)"
                    if ($redditId) { $redditSecret = Read-Host "  New Reddit Client Secret" } else { $redditSecret = "" }

                    # YouTube API Key
                    $currentYt = $currentSettings.settings.youtube_api_key
                    Write-Host ("  Current YouTube API Key: {0}" -f ($currentYt.Substring(0, [Math]::Min(8, $currentYt.Length)) + "..." -replace '^\.\.\.$', '(empty)')) -ForegroundColor Gray
                    $ytKey = Read-Host "  New YouTube API Key (leave empty to keep)"

                    # LLM Model
                    Write-Host "  Available LLM models:" -ForegroundColor Gray
                    $modelList = $currentSettings.settings.available_models | ForEach-Object { $_.id }
                    $modelList | ForEach-Object { Write-Host ("    - {0}" -f $_) -ForegroundColor DarkGray }
                    Write-Host ("  Current model: {0}" -f $currentSettings.settings.poll_llm_model) -ForegroundColor Gray
                    $llmModel = Read-Host "  New model (leave empty to keep)"

                    # Build update payload
                    $updateBody = @{}
                    if ($redditId) { $updateBody['reddit_client_id'] = $redditId }
                    if ($redditSecret) { $updateBody['reddit_client_secret'] = $redditSecret }
                    if ($ytKey) { $updateBody['youtube_api_key'] = $ytKey }
                    if ($llmModel) { $updateBody['poll_llm_model'] = $llmModel }

                    if ($updateBody.Count -gt 0) {
                        try {
                            $updateResp = Invoke-RestMethod -Uri "$serverUrl/api/geo-settings" -Method Put -Body ($updateBody | ConvertTo-Json) -ContentType "application/json" -Headers $headers -UseBasicParsing
                            ok "GEO settings updated via API"
                        } catch { warn ("GEO settings update failed: {0}" -f $_.Exception.Message) }
                    } else { warn "No GEO settings to update" }
                }
            }
        }
    }
}

# ─────────────────────────────────────────────────────────────────────────────
# 12. FINAL SUMMARY
# ─────────────────────────────────────────────────────────────────────────────
log "=== Setup Complete ==="
Write-Host ""
Write-Host "  Setup log: $logFile" -ForegroundColor Green
Write-Host ""
Write-Host "  Next steps:" -ForegroundColor Yellow
Write-Host "  1. Edit .env (if not done): notepad $root\.env" -ForegroundColor White
Write-Host "  2. Apply remaining GEO DB migrations:" -ForegroundColor White
Write-Host "     .venv\Scripts\python.exe -m alembic upgrade head" -ForegroundColor White
Write-Host "  3. Start all services (or reboot):" -ForegroundColor White
Write-Host "     Start-Service chatbot-web" -ForegroundColor White
Write-Host "     Start-Service chatbot-nginx" -ForegroundColor White
Write-Host "  4. Verify: curl http://127.0.0.1:8000/api/health" -ForegroundColor White
Write-Host ""
Write-Host "  Quick sync after git pull: .\setup\setup.ps1 -Quick" -ForegroundColor Cyan
Write-Host ""
