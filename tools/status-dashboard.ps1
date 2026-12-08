# Start the local RenderLab status dashboard on http://127.0.0.1:8790 (this PC only).
# Uses a dedicated venv so the pinned security venv is never modified.
$ErrorActionPreference = 'Stop'
$venv = 'B:\homelab\renderlab-inference\dashboard-venv'
$python = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $python)) {
    py -3.12 -m venv $venv
    & $python -m pip install --quiet 'streamlit==1.40.2'
}
$app = Join-Path $PSScriptRoot 'status_dashboard.py'
& $python -m streamlit run $app --server.address 127.0.0.1 --server.port 8790 --server.headless true --browser.gatherUsageStats false
