# Registers the two hidden scheduled tasks for VOXWatcher.exe in this folder.
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = Join-Path $dir "VOXWatcher.exe"
$ini = Get-Content (Join-Path $dir "settings.ini")
function Get-Setting($k, $d) { $l = $ini | Where-Object { $_ -match "^\s*$k\s*=" } | Select-Object -First 1; if ($l) { $v = ($l -split "=", 2)[1].Trim(); if ($v) { return $v } }; return $d }
$p = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited
$s = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$jobs = @(
  @{ Name = "VOX Seat Watcher"; Arg = "watch"; Every = [int](Get-Setting "SEAT_EVERY_MIN" 5) },
  @{ Name = "VOX Date Watcher"; Arg = "dates"; Every = [int](Get-Setting "DATES_EVERY_MIN" 2) }
)
foreach ($j in $jobs) {
  $a = New-ScheduledTaskAction -Execute $exe -Argument $j.Arg -WorkingDirectory $dir
  $t = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $j.Every)
  Register-ScheduledTask -TaskName $j.Name -Action $a -Trigger $t -Principal $p -Settings $s -Force | Out-Null
  Write-Host "Installed $($j.Name): every $($j.Every) min, hidden"
}
Write-Host "`nLogs: $dir\watch.log and $dir\dates.log"
