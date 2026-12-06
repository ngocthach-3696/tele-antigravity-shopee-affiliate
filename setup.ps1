# Cai dat bot Telegram -> Antigravity tren may moi.
# Chay: powershell -ExecutionPolicy Bypass -File setup.ps1
# Tuy chon: -Token "<bot token>" -UserId "<telegram user id>" -NoAutostart
# Google Flow (ghep anh): -FlowToolUrl "<link cong cu Vy Pipeline>" -ChromeProfile "<ten profile Chrome>"
#   -PwToken "<token extension Playwright MCP Bridge>" -ModelsProject "<ten du an mau>"  | -SkipFlow de bo qua
param(
    [string]$Token = "",
    [string]$UserId = "",
    [switch]$NoAutostart,
    [string]$FlowToolUrl = "",
    [string]$ChromeProfile = "",
    [string]$PwToken = "",
    [string]$ModelsProject = "",
    [switch]$SkipFlow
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
    Get-Content $envFile -Encoding UTF8 | Where-Object { $_ -match '^\s*([^#=]+)=(.*)$' } | ForEach-Object { $old[$Matches[1].Trim()] = $Matches[2].Trim() }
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

# 7. Google Flow: ghep anh san pham len nguoi mau (skill flow-ghep-anh)
$defaultModels = "D" + [char]0xE1 + "ng m" + [char]0x1EAB + "u"   # "Dang mau" co dau (file .ps1 nay chi dung ASCII)
if (-not $FlowToolUrl) { $FlowToolUrl = $old['FLOW_TOOL_URL'] }
if (-not $ModelsProject) { $ModelsProject = $old['FLOW_MODELS_PROJECT'] }
if (-not $ModelsProject) { $ModelsProject = $defaultModels }
if ($SkipFlow) {
    Write-Host "`nBo qua cai Google Flow (-SkipFlow)."
} else {
    Step "Cai Google Flow (Playwright MCP cho Antigravity)"

    # 7a. Node.js (npx chay Playwright MCP)
    if (-not (Get-Command npx -ErrorAction SilentlyContinue)) {
        Write-Host "Chua co Node.js, dang cai qua winget..."
        winget install --id OpenJS.NodeJS.LTS --exact --silent --accept-source-agreements --accept-package-agreements
        Refresh-Path
    }
    if (-not (Get-Command npx -ErrorAction SilentlyContinue)) { throw "Khong tim thay npx. Cai tay: winget install OpenJS.NodeJS.LTS" }

    # 7b. Chon profile Chrome da dang nhap Google Flow
    $stateFile = "$env:LOCALAPPDATA\Google\Chrome\User Data\Local State"
    if (-not (Test-Path $stateFile)) { throw "Chua co Google Chrome. Cai Chrome, dang nhap Google Flow, roi chay lai." }
    $cache = (Get-Content $stateFile -Raw -Encoding UTF8 | ConvertFrom-Json).profile.info_cache
    $profiles = @($cache.PSObject.Properties | ForEach-Object { [pscustomobject]@{ Dir = $_.Name; Name = $_.Value.name } })
    $prof = $null
    if ($ChromeProfile) {
        $prof = $profiles | Where-Object { $_.Name -eq $ChromeProfile -or $_.Dir -eq $ChromeProfile } | Select-Object -First 1
        if (-not $prof) { throw "Khong tim thay profile Chrome '$ChromeProfile'. Cac profile: " + (($profiles | ForEach-Object { "$($_.Name) [$($_.Dir)]" }) -join '; ') }
    }
    if (-not $prof -and $profiles.Count -eq 1) { $prof = $profiles[0] }
    if (-not $prof) {
        Write-Host "Cac profile Chrome tren may:"
        for ($i = 0; $i -lt $profiles.Count; $i++) { Write-Host "  $($i + 1). $($profiles[$i].Name)  [$($profiles[$i].Dir)]" }
        $n = Read-Host "Chon so cua profile DA DANG NHAP Google Flow"
        $prof = $profiles[[int]$n - 1]
    }
    Write-Host "Profile Chrome: $($prof.Name) [$($prof.Dir)]"

    # 7c. Token cua extension Playwright MCP Bridge (moi profile mot token)
    if (-not $PwToken) {
        Write-Host "Trong profile '$($prof.Name)': cai extension Playwright MCP Bridge:" -ForegroundColor Yellow
        Write-Host "  https://chromewebstore.google.com/detail/mmlmfjhmonkocbjadbfplnigmagldckm"
        Write-Host "  Bam bieu tuong extension de xem dong PLAYWRIGHT_MCP_EXTENSION_TOKEN=..."
        $PwToken = Read-Host "Dan token (hoac ca dong PLAYWRIGHT_MCP_EXTENSION_TOKEN=...)"
    }
    $PwToken = ($PwToken -replace '^\s*PLAYWRIGHT_MCP_EXTENSION_TOKEN\s*=', '').Trim()
    if (-not $PwToken) { throw "Thieu token extension Playwright MCP Bridge." }

    # 7d. Them Playwright MCP vao Antigravity
    & $agy mcp add --env "PLAYWRIGHT_MCP_EXTENSION_TOKEN=$PwToken" playwright -- cmd /c npx -y "@playwright/mcp@latest" --extension --profile-dir-name "$($prof.Dir)"
    if ($LASTEXITCODE -ne 0) { throw "agy mcp add loi." }

    # 7e. Cho phep agy dung MCP playwright khi chay tu bot (khong co nguoi bam duyet)
    $setFile = "$env:USERPROFILE\.gemini\antigravity-cli\settings.json"
    $set = if (Test-Path $setFile) { Get-Content $setFile -Raw -Encoding UTF8 | ConvertFrom-Json } else { [pscustomobject]@{} }
    if (-not $set) { $set = [pscustomobject]@{} }
    if (-not $set.PSObject.Properties['permissions']) { $set | Add-Member permissions ([pscustomobject]@{}) }
    if (-not $set.permissions.PSObject.Properties['allow']) { $set.permissions | Add-Member allow @() }
    $allow = @($set.permissions.allow)
    foreach ($r in 'mcp(playwright)', 'mcp(playwright/*)', 'mcp(playwright:*)') { if ($allow -notcontains $r) { $allow += $r } }
    $set.permissions.allow = $allow
    New-Item -ItemType Directory -Force (Split-Path $setFile) | Out-Null
    [IO.File]::WriteAllText($setFile, ($set | ConvertTo-Json -Depth 10), (New-Object Text.UTF8Encoding $false))
    Write-Host "Da cho phep agy dung MCP playwright: $setFile"

    # 7f. Link cong cu Vy Pipeline (ban sao cua nguoi dung)
    while ($FlowToolUrl -notmatch '^https://flow\.google\.com/project/[^/]+/tool/[^/?#]+') {
        Write-Host "Mo ban sao cong cu Vy Pipeline cua ban tren Google Flow, chep dia chi tren thanh dia chi." -ForegroundColor Yellow
        $FlowToolUrl = (Read-Host "Dan link cong cu (dang https://flow.google.com/project/.../tool/...), bo trong de cau hinh sau").Trim()
        if (-not $FlowToolUrl) { Write-Host "Chua co link: bot se nhac khi ban gui anh."; break }
    }
}

$timeout = if ($old['TIMEOUT_MINUTES']) { $old['TIMEOUT_MINUTES'] } else { '20' }
$lines = @(
    "TELEGRAM_BOT_TOKEN=$Token",
    "ALLOWED_USER_IDS=$UserId",
    "AGY_PATH=$agy",
    "WORKDIR=$Dir\workspace",
    "TIMEOUT_MINUTES=$timeout",
    "FLOW_TOOL_URL=$FlowToolUrl",
    "FLOW_MODELS_PROJECT=$ModelsProject"
)
if ($old['DOWNLOADS_DIR']) { $lines += "DOWNLOADS_DIR=$($old['DOWNLOADS_DIR'])" }
[IO.File]::WriteAllText($envFile, ($lines -join "`r`n") + "`r`n", (New-Object Text.UTF8Encoding $false))
Write-Host "Da luu cau hinh vao .env (file nay KHONG dua len GitHub)."

# 8. Tu chay khi bat may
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

# 9. Chay bot
Step "Chay bot ngam"
& "$Dir\start.ps1"
Write-Host "`nXong! Nhan tin cho @$($me.username) tren Telegram de dung thu." -ForegroundColor Green
Write-Host "LUU Y: moi luc chi chay bot tren MOT may. Truoc khi chuyen may, chay stop.ps1 o may cu."
