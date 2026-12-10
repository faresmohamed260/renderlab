# Local RenderLab status dashboard on http://127.0.0.1:8790 (this PC only).
#   .\status-dashboard.ps1          start it (if not already up) in the background, then open it
#   .\status-dashboard.ps1 -Stop    stop the dashboard and its watchdog
# The watchdog runs hidden and detached (closing a terminal or agent session does not stop it). It restarts
# Streamlit whenever it exits or stops answering /_stcore/health. Login start (owner decision
# 2026-12-10, replacing "no startup task" from 2026-12-08): -InstallAutoStart adds a login task; -RemoveAutoStart removes it. Dedicated venv; the pinned security venv is never modified.
param([switch]$Stop, [switch]$Supervise, [switch]$NoBrowser, [switch]$InstallAutoStart, [switch]$RemoveAutoStart)
$ErrorActionPreference = 'Stop'
$port = 8790
$url = "http://127.0.0.1:$port"
$venv = 'B:\homelab\renderlab-inference\dashboard-venv'
$python = Join-Path $venv 'Scripts\python.exe'
$logDir = 'B:\homelab\renderlab-inference\dashboard-logs'
$log = Join-Path $logDir 'dashboard.log'
$app = Join-Path $PSScriptRoot 'status_dashboard.py'

function Test-Up { try { (Invoke-WebRequest "$url/_stcore/health" -UseBasicParsing -TimeoutSec 10).Content -eq 'ok' } catch { $false } }
function Write-Log($m) {
    New-Item -ItemType Directory -Force $logDir | Out-Null
    if ((Test-Path $log) -and (Get-Item $log).Length -gt 1MB) { Move-Item -Force $log "$log.1" }
    Add-Content $log ("{0:u} {1}" -f (Get-Date).ToUniversalTime(), $m)
}
function Get-Ours {
    Get-CimInstance Win32_Process | Where-Object {
        $_.CommandLine -and ($_.CommandLine -like "*status_dashboard.py*--server.port $port*" -or $_.CommandLine -like "*status-dashboard.ps1*-Supervise*")
    }
}
function Stop-Tree([int]$id) {
    Get-CimInstance Win32_Process -Filter "ParentProcessId=$id" | ForEach-Object { Stop-Tree $_.ProcessId }
    try { Stop-Process -Id $id -Force -ErrorAction Stop } catch {}
}

$taskName = 'RenderLab status dashboard'
if ($InstallAutoStart) {
    # Owner decision 2026-12-10: start the dashboard at login (this user only, no admin, no window, no browser tab).
    $pwsh = (Get-Process -Id $PID).Path
    $action = New-ScheduledTaskAction -Execute 'conhost.exe' -WorkingDirectory $PSScriptRoot `
        -Argument "--headless `"$pwsh`" -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -NoBrowser"
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew
    $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal `
        -Description 'Starts the local RenderLab status dashboard (http://127.0.0.1:8790) at login. Remove: status-dashboard.ps1 -RemoveAutoStart' -Force | Out-Null
    Write-Log "auto-start installed"
    "Auto-start installed: the dashboard starts when you log in."
    return
}
if ($RemoveAutoStart) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Log "auto-start removed"
    "Auto-start removed."
    return
}

if ($Stop) {
    $ours = @(Get-Ours | Where-Object ProcessId -ne $PID)
    $ours | Where-Object { $_.CommandLine -like '*-Supervise*' } | ForEach-Object { Stop-Tree $_.ProcessId }
    Get-Ours | Where-Object ProcessId -ne $PID | ForEach-Object { Stop-Tree $_.ProcessId }
    Write-Log "stopped by request"
    "Dashboard stopped."
    return
}

if ($Supervise) {
    $mutex = [Threading.Mutex]::new($false, 'Local\RenderLabStatusDashboard')
    if (-not $mutex.WaitOne(0)) { return }   # another watchdog is already running
    if (-not (Test-Path $python)) {
        py -3.12 -m venv $venv
        & $python -m pip install --quiet 'streamlit==1.40.2'
    }
    $env:PYTHONIOENCODING = 'utf-8'
    $proc = $null; $fails = 0
    while ($true) {
        if (-not $proc -or $proc.HasExited) {
            if ($proc) { Write-Log "streamlit exited (code $($proc.ExitCode)); restarting" }
            # Free the port if an orphaned instance still holds it.
            Get-Ours | Where-Object { $_.CommandLine -like '*status_dashboard.py*' } | ForEach-Object { Stop-Tree $_.ProcessId }
            $proc = Start-Process -FilePath $python -WindowStyle Hidden -PassThru -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err" -ArgumentList @(
                '-m', 'streamlit', 'run', "`"$app`"", '--server.address', '127.0.0.1', '--server.port', "$port",
                '--server.headless', 'true', '--browser.gatherUsageStats', 'false', '--server.runOnSave', 'false',
                '--client.toolbarMode', 'minimal')
            Write-Log "streamlit started (pid $($proc.Id))"
            $fails = 0
            Start-Sleep 20
            continue
        }
        if (Test-Up) { $fails = 0 } else {
            $fails++
            Write-Log "health check failed ($fails/3)"
            if ($fails -ge 3) { Write-Log "not answering; restarting"; Stop-Tree $proc.Id; $proc = $null; continue }
        }
        Start-Sleep 30
    }
}

# Default: make sure the watchdog is running (detached via WMI so it is not tied to this window), then open the page.
if (-not (Get-Ours | Where-Object { $_.CommandLine -like '*-Supervise*' })) {
    if (Test-Up) {   # an older, unsupervised instance: replace it so it is watched from now on
        Get-Ours | ForEach-Object { Stop-Tree $_.ProcessId }
        Start-Sleep 2
    }
    $pwsh = (Get-Process -Id $PID).Path
    # conhost --headless: no window at all (a plain hidden start is handed to Windows Terminal, which shows one).
    $cmd = "conhost.exe --headless `"$pwsh`" -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Supervise"
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd; CurrentDirectory = $PSScriptRoot }
    if ($r.ReturnValue -ne 0) { throw "Could not start the dashboard watchdog (code $($r.ReturnValue))" }
    Write-Log "watchdog started (pid $($r.ProcessId))"
}
$deadline = (Get-Date).AddSeconds(90)
while (-not (Test-Up) -and (Get-Date) -lt $deadline) { Start-Sleep 2 }
if (Test-Up) { "Dashboard running at $url (watched; restarts itself if it stops)." } else { "Dashboard did not answer yet; see $log" }
if (-not $NoBrowser) { Start-Process $url }
