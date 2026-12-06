# Cai dat bot Telegram -> Antigravity tren may moi.
# Chay: powershell -ExecutionPolicy Bypass -File setup.ps1
# Tuy chon: -Token "<bot token>" -UserId "<telegram user id>" -NoAutostart
param(
    [string]$Token = "",
    [string]$UserId = "",
    [switch]$NoAutostart
)
$ErrorActionPreference = "Stop"
$Dir = $PSScriptRoot

function Step($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'Machine')
}
function Find-Agy {
    $c = Get-Command agy -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    $hit = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.AntigravityCLI_*\agy.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($hit) { return $hit.FullName }
    return $null
}

# 1. Python
Step "Kiem tra Python"
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "Chua co Python, dang cai qua winget..."
    winget install --id Python.Python.3.12 --exact --silent --accept-source-agreements --accept-package-agreements
    Refresh-Path
}
python --version

# 2. Antigravity CLI
Step "Kiem tra Antigravity CLI (agy)"
$agy = Find-Agy
if (-not $agy) {
    Write-Host "Chua co agy, dang cai qua winget..."
    winget install --id Google.AntigravityCLI --exact --silent --accept-source-agreements --accept-package-agreements
    Refresh-Path
    $agy = Find-Agy
}
if (-not $agy) { throw "Khong tim thay agy sau khi cai. Cai tay: winget install Google.AntigravityCLI" }
& $agy --version

# 3. Dang nhap Antigravity
Step "Kiem tra dang nhap Antigravity"
$test = & $agy -p "Reply with exactly: OK" --print-timeout 2m 2>&1 | Out-String
if ($test -notmatch "OK") {
    Write-Host "Antigravity chua dang nhap. Mot cua so agy se mo ra:" -ForegroundColor Yellow
    Write-Host "  - Chon mau, dong y dieu khoan, dang nhap bang tai khoan Google CA NHAN."
    Write-Host "  - Dang nhap xong thi dong cua so do (Ctrl+C) roi quay lai day."
    Start-Process $agy -Wait
    $test = & $agy -p "Reply with exactly: OK" --print-timeout 2m 2>&1 | Out-String
    if ($test -notmatch "OK") { throw "Van chua goi duoc agy:`n$test" }
}
Write-Host "Antigravity hoat dong."

# 4. Tat bot cu (neu co) de khong tranh tin nhan
& "$Dir\stop.ps1" | Out-Null

# 5. Token bot
Step "Cau hinh bot Telegram"
$envFile = Join-Path $Dir ".env"
$old = @{}
if (Test-Path $envFile) {
    Get-Content $envFile | Where-Object { $_ -match '^\s*([^#=]+)=(.*)$' } | ForEach-Object { $old[$Matches[1].Trim()] = $Matches[2].Trim() }
}
if (-not $Token) { $Token = $old['TELEGRAM_BOT_TOKEN'] }
if (-not $Token) { $Token = Read-Host "Dan token bot (lay tu @BotFather)" }
$Token = $Token.Trim()
try { $me = (Invoke-RestMethod "https://api.telegram.org/bot$Token/getMe").result }
catch { throw "Token khong hop le." }
Write-Host "Bot: @$($me.username)"

# 6. Telegram user id cua chu bot
if (-not $UserId) { $UserId = $old['ALLOWED_USER_IDS'] }
if (-not $UserId) {
    $api = "https://api.telegram.org/bot$Token"
    # bo qua tin cu
    $pending = (Invoke-RestMethod "$api/getUpdates?timeout=0").result
    $offset = 0
    if ($pending.Count -gt 0) { $offset = $pending[-1].update_id + 1 }
    Write-Host "Mo Telegram, nhan 1 tin bat ky cho @$($me.username) trong 2 phut toi..." -ForegroundColor Yellow
    $deadline = (Get-Date).AddMinutes(2)
    while (-not $UserId -and (Get-Date) -lt $deadline) {
        $res = (Invoke-RestMethod "$api/getUpdates?timeout=20&offset=$offset").result
        foreach ($u in $res) {
            $offset = $u.update_id + 1
            $f = $u.message.from
            if ($f) {
                $ans = Read-Host "Nhan tin tu $($f.first_name) (@$($f.username), id $($f.id)). Dung la ban? (y/n)"
                if ($ans -eq 'y') { $UserId = "$($f.id)"; break }
            }
        }
    }
    Invoke-RestMethod "$api/getUpdates?timeout=0&offset=$offset" | Out-Null
    if (-not $UserId) { throw "Khong lay duoc Telegram id. Chay lai voi -UserId <id>." }
}

$timeout = if ($old['TIMEOUT_MINUTES']) { $old['TIMEOUT_MINUTES'] } else { '20' }
@"
TELEGRAM_BOT_TOKEN=$Token
ALLOWED_USER_IDS=$UserId
AGY_PATH=$agy
WORKDIR=$Dir\workspace
TIMEOUT_MINUTES=$timeout
"@ | Out-File $envFile -Encoding ascii
Write-Host "Da luu cau hinh vao .env (file nay KHONG dua len GitHub)."

# 7. Tu chay khi bat may
$lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Tele-Antigravity bot.lnk'
if ($NoAutostart) {
    Remove-Item $lnk -ErrorAction SilentlyContinue
} else {
    Step "Cai tu chay khi bat may"
    $pyw = Join-Path (Split-Path (Get-Command python).Source) 'pythonw.exe'
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    $s.TargetPath = $pyw; $s.Arguments = "-I `"$Dir\bot.py`""; $s.WorkingDirectory = $Dir; $s.Save()
    Write-Host "Da tao: $lnk"
}

# 8. Chay bot
Step "Chay bot ngam"
& "$Dir\start.ps1"
Write-Host "`nXong! Nhan tin cho @$($me.username) tren Telegram de dung thu." -ForegroundColor Green
Write-Host "LUU Y: moi luc chi chay bot tren MOT may. Truoc khi chuyen may, chay stop.ps1 o may cu."
