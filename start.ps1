# Chay (hoac chay lai) bot ngam, khong hien cua so
& "$PSScriptRoot\stop.ps1" | Out-Null
$pyw = Join-Path (Split-Path (Get-Command python).Source) 'pythonw.exe'
Start-Process $pyw -ArgumentList '-I', "`"$PSScriptRoot\bot.py`"" -WorkingDirectory $PSScriptRoot
Write-Host "Bot dang chay ngam. Nhat ky: $PSScriptRoot\bot.log"
