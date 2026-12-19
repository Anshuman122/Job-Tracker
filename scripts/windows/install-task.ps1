<#
.SYNOPSIS
  Register a Windows Task Scheduler task that runs local-portals.ps1 every few hours.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\windows\install-task.ps1
  powershell -ExecutionPolicy Bypass -File scripts\windows\install-task.ps1 -EveryHours 2

  The task runs as you, only while you are logged in (no password stored).
  If the PC was off or asleep at run time, it runs as soon as the PC is back.
  Remove it with uninstall-task.ps1.
#>
param(
    [int]$EveryHours = 3,
    [string]$Root = (Join-Path $env:LOCALAPPDATA "JobTracker"),
    [string]$RepoUrl = "https://github.com/Anshuman122/Job-Tracker.git"
)

$ErrorActionPreference = "Stop"
$taskName = "JobTracker-Portals"
$taskPath = "\JobTracker\"
$repo = Join-Path $Root "repo"

# The task runs the script from its own copy of the repo, so it always uses the
# latest version from GitHub and doesn't depend on where your project folder is.
if (-not (Test-Path (Join-Path $repo ".git"))) {
    New-Item -ItemType Directory -Force -Path $Root | Out-Null
    Write-Host "Cloning $RepoUrl into $repo"
    & git clone -q $RepoUrl $repo
    if ($LASTEXITCODE -ne 0) { throw "git clone failed" }
}
$script = Join-Path $repo "scripts\windows\local-portals.ps1"
if (-not (Test-Path $script)) {
    & git -C $repo pull -q
    if (-not (Test-Path $script)) { throw "$script not found. Push scripts/windows to GitHub first." }
}

$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) `
    -RepetitionInterval (New-TimeSpan -Hours $EveryHours)
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RunOnlyIfNetworkAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 45)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $taskName -TaskPath $taskPath -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal -Force `
    -Description "Job Tracker: crawl LinkedIn + Glassdoor from this PC every $EveryHours h and push to GitHub" | Out-Null

$task = Get-ScheduledTask -TaskName $taskName -TaskPath $taskPath
Write-Host "Task '$taskPath$taskName' installed: every $EveryHours hours, first run in ~2 minutes."
Write-Host "Logs: $(Join-Path $Root 'logs')"
Write-Host "State: $($task.State)"
