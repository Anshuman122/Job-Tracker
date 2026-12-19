<#
.SYNOPSIS
  Remove the Job Tracker Task Scheduler task. Add -DeleteData to also delete
  %LOCALAPPDATA%\JobTracker (the task's repo copy, venv and logs).
#>
param([switch]$DeleteData)

$task = Get-ScheduledTask -TaskName "JobTracker-Portals" -TaskPath "\JobTracker\" -ErrorAction SilentlyContinue
if ($task) {
    Unregister-ScheduledTask -TaskName "JobTracker-Portals" -TaskPath "\JobTracker\" -Confirm:$false
    Write-Host "Task removed."
} else {
    Write-Host "Task was not installed."
}
if ($DeleteData) {
    $root = Join-Path $env:LOCALAPPDATA "JobTracker"
    if (Test-Path $root) {
        Remove-Item -Recurse -Force $root -Confirm:$false
        Write-Host "Deleted $root"
    }
}
