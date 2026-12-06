# Tat bot Telegram-Antigravity dang chay ngam (bot.py trong thu muc nay)
$bot = Join-Path $PSScriptRoot 'bot.py'
$p = Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains($bot) }
if ($p) { $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; Write-Host "Da tat bot." } else { Write-Host "Bot khong chay." }
