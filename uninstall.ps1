# Go bot: tat bot va bo tu chay khi bat may (khong xoa thu muc, khong go agy)
& "$PSScriptRoot\stop.ps1"
$lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Tele-Antigravity bot.lnk'
if (Test-Path $lnk) { Remove-Item $lnk; Write-Host "Da bo tu chay khi bat may." }
