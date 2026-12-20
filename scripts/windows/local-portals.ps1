<#
.SYNOPSIS
  Crawl LinkedIn + Glassdoor and the Workday career sites from this PC and push the jobs to GitHub.

.DESCRIPTION
  GitHub's servers get blocked by LinkedIn and Glassdoor, and Workday answers them
  with HTTP 429; a home connection usually is not blocked. Task Scheduler runs this
  script every few hours (see install-task.ps1).

  It works in its OWN copy of the repo (%LOCALAPPDATA%\JobTracker\repo), never in
  your project folder, so your unsaved edits are never committed by mistake.

  Optional Telegram alerts: create %LOCALAPPDATA%\JobTracker\secrets.env with
      TELEGRAM_BOT_TOKEN=123:abc
      TELEGRAM_CHAT_ID=456
#>
param(
    [string]$Sites = "linkedin,glassdoor",
    [string]$CareerAts = "workday",   # career pages GitHub can't crawl; "" = none
    [string]$WorkdayGap = "0.3",      # seconds between Workday requests (GitHub uses 1.0)
    [string]$Root = (Join-Path $env:LOCALAPPDATA "JobTracker"),
    [string]$RepoUrl = "https://github.com/Anshuman122/Job-Tracker.git"
)

$ErrorActionPreference = "Continue"
# Python prints UTF-8 (e.g. the check marks); read it as UTF-8, not the console's old code page.
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
$repo = Join-Path $Root "repo"
$logDir = Join-Path $Root "logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir ("portals-" + (Get-Date -Format "yyyy-MM") + ".log")

function Write-Log([string]$msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $msg
    Add-Content -Path $log -Value $line -Encoding UTF8
    Write-Output $line
}

function Invoke-Git {
    # git writes progress to stderr; keep it in the log without turning it into errors
    $out = & git -C $repo @args 2>&1 | ForEach-Object { "$_" }
    if ($out) { Add-Content -Path $log -Value $out -Encoding UTF8 }
    return $LASTEXITCODE
}

function Invoke-Crawl([switch]$NoNotify) {
    $runs = @()
    if ($Sites) { $runs += , @("--only", "portals", "--sites", $Sites) }
    if ($CareerAts) { $runs += , @("--only", "careers", "--ats", $CareerAts) }
    $env:PYTHONIOENCODING = "utf-8"
    $env:JT_WORKDAY_GAP = $WorkdayGap
    $worst = 0
    Push-Location $repo
    try {
        foreach ($run in $runs) {
            $crawlArgs = @("-m", "crawler", "run") + $run
            if ($NoNotify) { $crawlArgs += "--no-notify" }
            & $py @crawlArgs 2>&1 | ForEach-Object { "$_" } | Add-Content -Path $log -Encoding UTF8
            if ($LASTEXITCODE -ne 0) { $worst = $LASTEXITCODE }
        }
        return $worst
    } finally {
        Pop-Location
    }
}

Write-Log "=== start (sites: $Sites; career pages: $CareerAts) ==="

# 1. Own copy of the repo, reset to the latest main
if (-not (Test-Path (Join-Path $repo ".git"))) {
    Write-Log "Cloning $RepoUrl"
    & git clone -q $RepoUrl $repo 2>&1 | ForEach-Object { "$_" } | Add-Content -Path $log
    if ($LASTEXITCODE -ne 0) { Write-Log "clone failed"; exit 1 }
}
& git -C $repo config user.name "job-tracker-bot (PC)"
& git -C $repo config user.email "41898282+github-actions[bot]@users.noreply.github.com"
if ((Invoke-Git fetch -q origin main) -ne 0) { Write-Log "fetch failed (internet?)"; exit 1 }
Invoke-Git reset -q --hard origin/main | Out-Null

# 2. Python environment inside the copy, reinstalled only when requirements.txt changes
$py = Join-Path $repo ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    $sysPython = (Get-Command python -ErrorAction SilentlyContinue).Source
    if (-not $sysPython) { Write-Log "python not found on PATH"; exit 1 }
    Write-Log "Creating venv with $sysPython"
    & $sysPython -m venv (Join-Path $repo ".venv")
}
$reqHash = (Get-FileHash (Join-Path $repo "requirements.txt")).Hash
$reqStamp = Join-Path $Root "requirements.sha256"
if (-not (Test-Path $reqStamp) -or (Get-Content $reqStamp -Raw).Trim() -ne $reqHash) {
    Write-Log "Installing requirements"
    & $py -m pip install -q --disable-pip-version-check -r (Join-Path $repo "requirements.txt") 2>&1 |
        ForEach-Object { "$_" } | Add-Content -Path $log
    if ($LASTEXITCODE -ne 0) { Write-Log "pip install failed"; exit 1 }
    Set-Content -Path $reqStamp -Value $reqHash
}

# 3. Optional Telegram secrets
$secrets = Join-Path $Root "secrets.env"
if (Test-Path $secrets) {
    Get-Content $secrets | Where-Object { $_ -match "^\s*([A-Z_]+)\s*=\s*(.+?)\s*$" } | ForEach-Object {
        Set-Item -Path ("env:" + $Matches[1]) -Value $Matches[2]
    }
}

# 4. Crawl, then commit + push. If main moved meanwhile, redo on the new main (no repeat alerts).
$code = Invoke-Crawl
Write-Log "crawl exit code $code"
for ($attempt = 1; $attempt -le 3; $attempt++) {
    Invoke-Git add data/ | Out-Null
    & git -C $repo diff --cached --quiet
    if ($LASTEXITCODE -eq 0) { Write-Log "no changes to push"; break }
    Invoke-Git commit -q -m "data: update jobs (PC: $Sites $CareerAts)" | Out-Null
    if ((Invoke-Git push -q origin HEAD:main) -eq 0) { Write-Log "pushed (attempt $attempt)"; break }
    Write-Log "push rejected, redoing on latest main"
    Invoke-Git fetch -q origin main | Out-Null
    Invoke-Git reset -q --hard origin/main | Out-Null
    Invoke-Crawl -NoNotify | Out-Null
    if ($attempt -eq 3) { Write-Log "could not push after 3 attempts"; exit 1 }
}
Write-Log "=== done ==="
exit 0
