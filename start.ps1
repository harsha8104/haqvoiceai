$ErrorActionPreference = 'Stop'
$project = $PSScriptRoot
$front = Join-Path $project 'frontend'
$back = Join-Path $project 'backend'
$run = Join-Path $project '.runtime'
$venv = Join-Path $project '.venv'
$venvPython = Join-Path $venv 'Scripts/python.exe'
$next = Join-Path $front 'node_modules/next/dist/bin/next'
$node = (Get-Command node.exe).Source
$env:NEXT_TELEMETRY_DISABLED = '1'

function Install-Once {
    if (!(Test-Path -LiteralPath $venvPython)) {
        & python -m venv $venv
        if ($LASTEXITCODE -ne 0) { throw 'Python environment setup failed.' }
    }
    if (!(Test-Path -LiteralPath (Join-Path $venv 'haqvoice-ready'))) {
        & $venvPython -m pip install -r (Join-Path $back 'requirements-core.txt')
        if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed.' }
        New-Item -ItemType File -Path (Join-Path $venv 'haqvoice-ready') | Out-Null
    }
    if (!(Test-Path -LiteralPath $next)) {
        Push-Location -LiteralPath $front
        try {
            & pnpm install --frozen-lockfile
            if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
        } finally { Pop-Location }
    }
}

function Wait-Web($address, $process, $log) {
    for ($attempt = 0; $attempt -lt 120; $attempt++) {
        if ($process.HasExited) { throw "Service stopped. See $log" }
        try {
            $result = Invoke-WebRequest -Uri $address -UseBasicParsing -TimeoutSec 4
            if ($result.StatusCode -eq 200) { return }
        } catch { Start-Sleep -Milliseconds 750 }
    }
    throw "Service did not start. See $log"
}

Install-Once
New-Item -ItemType Directory -Force -Path $run | Out-Null
$backend = $null
$frontend = $null
try {
    $backend = Start-Process -FilePath $venvPython -WorkingDirectory $back -WindowStyle Hidden -PassThru `
        -ArgumentList '-m uvicorn main:app --host 127.0.0.1 --port 8000 --no-access-log' `
        -RedirectStandardOutput (Join-Path $run 'backend.out.log') -RedirectStandardError (Join-Path $run 'backend.err.log')
    Wait-Web 'http://127.0.0.1:8000/api/config' $backend (Join-Path $run 'backend.err.log')
    $frontend = Start-Process -FilePath $node -WorkingDirectory $front -WindowStyle Hidden -PassThru `
        -ArgumentList 'node_modules/next/dist/bin/next dev -H 127.0.0.1' `
        -RedirectStandardOutput (Join-Path $run 'frontend.out.log') -RedirectStandardError (Join-Path $run 'frontend.err.log')
    $address = 'http://127.0.0.1:3000'
    Wait-Web $address $frontend (Join-Path $run 'frontend.err.log')
    Write-Host "HaqVoice AI is running at $address. Press Enter here to stop."
    Start-Process $address
    [void](Read-Host)
} finally {
    foreach ($process in @($frontend, $backend)) {
        if ($process -and !$process.HasExited) { Stop-Process -Id $process.Id -ErrorAction SilentlyContinue }
    }
}
