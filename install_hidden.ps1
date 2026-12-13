# Run once in an ADMIN PowerShell:
#   powershell -ExecutionPolicy Bypass -File E:\projectdune\install_hidden.ps1
# Registers both watchers to run in a background session: no window, no taskbar icon,
# and they keep running when you're signed out (PC must be on).
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$p = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited
$s = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -StartWhenAvailable

$jobs = @(
  @{ Name = "VOX Seat Watcher"; Cmd = "run_watch.cmd"; Every = 5 },
  @{ Name = "VOX Date Watcher"; Cmd = "run_dates.cmd"; Every = 2 }
)
foreach ($j in $jobs) {
  $a = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$dir\$($j.Cmd)`"" -WorkingDirectory $dir
  $t = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $j.Every)
  Register-ScheduledTask -TaskName $j.Name -Action $a -Trigger $t -Principal $p -Settings $s -Force | Out-Null
  Write-Host "Installed $($j.Name) (every $($j.Every) min, hidden)"
}
Write-Host "Logs: $dir\watch.log and $dir\dates.log"
