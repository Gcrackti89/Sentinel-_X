$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot
try {
    Get-Command python -ErrorAction Stop | Out-Null
    $pythonVersion = & python -c "import sys; print('%d.%d' % sys.version_info[:2])"
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to inspect the Python interpreter."
    }
    if ([version]$pythonVersion -lt [version]"3.11") {
        throw "Python 3.11 or newer is required; found $pythonVersion."
    }

    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create .venv."
    }
    $venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
    & $venvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install SentinelX Python dependencies."
    }
    Write-Host "Host environment is ready. Activate .venv and use SENTINELX_TRANSPORT=mock."
}
finally {
    Pop-Location
}
