# Tat bot Telegram-Antigravity dang chay ngam
$p = Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" | Where-Object { $_.CommandLine -like '*tele-agy\bot.py*' }
if ($p) { $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; Write-Host "Da tat bot." } else { Write-Host "Bot khong chay." }
