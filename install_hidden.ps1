# Run once in an ADMIN PowerShell:  powershell -ExecutionPolicy Bypass -File E:\projectdune\install_hidden.ps1
# Registers "VOX Seat Watcher" to run every 5 minutes in a background session:
# no window, no taskbar icon, runs even when signed out (PC must be on).
$a = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c E:\projectdune\run_watch.cmd"
$t = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
$p = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited
$s = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -StartWhenAvailable
Register-ScheduledTask -TaskName "VOX Seat Watcher" -Action $a -Trigger $t -Principal $p -Settings $s -Force
Write-Host "Installed. Next run in ~1 minute. Log: E:\projectdune\watch.log"
