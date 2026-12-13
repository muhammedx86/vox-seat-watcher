$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = Join-Path $dir "Kestrel.exe"
$ini = Get-Content (Join-Path $dir "settings.ini")
function Get-Setting($k, $d) { $l = $ini | Where-Object { $_ -match "^\s*$k\s*=" } | Select-Object -First 1; if ($l) { $v = ($l -split "=", 2)[1].Trim(); if ($v) { return $v } }; return $d }
$p = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType S4U -RunLevel Limited
$s = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$jobs = @(
  @{ Name = "Osprey"; Arg = "watch"; Every = [int](Get-Setting "SEAT_EVERY_MIN" 5) },
  @{ Name = "Wren";   Arg = "dates"; Every = [int](Get-Setting "DATES_EVERY_MIN" 2) }
)
foreach ($j in $jobs) {
  $a = New-ScheduledTaskAction -Execute $exe -Argument $j.Arg -WorkingDirectory $dir
  $t = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $j.Every)
  Register-ScheduledTask -TaskName $j.Name -Action $a -Trigger $t -Principal $p -Settings $s -Force | Out-Null
  Write-Host "Installed $($j.Name) ($($j.Arg), every $($j.Every) min)"
}
$ha = New-ScheduledTaskAction -Execute $exe -Argument "hello" -WorkingDirectory $dir
Register-ScheduledTask -TaskName "Heron" -Action $ha -Trigger (New-ScheduledTaskTrigger -AtStartup) -Principal $p -Settings $s -Force | Out-Null
Write-Host "Installed Heron (connected alert at startup)"
Write-Host "`nChecking connection..."
Start-Process -FilePath $exe -ArgumentList "hello" -WorkingDirectory $dir -Wait
Write-Host ""
Get-Content (Join-Path $dir "TOPICS.txt")
Write-Host "`nLogs: watch.log, dates.log, hello.log"
