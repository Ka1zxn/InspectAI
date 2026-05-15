param([ValidateSet('api','web')][string]$Service='api')
$ErrorActionPreference='Stop'
$ProjectRoot=Resolve-Path (Join-Path $PSScriptRoot '..')
$previousPythonPath = $env:PYTHONPATH
Push-Location $ProjectRoot
try {
    if($Service -eq 'api'){
        $Python=Join-Path $ProjectRoot '.venv/Scripts/python.exe'
        if(!(Test-Path $Python)){throw "Project environment not found at $Python"}
        $env:PYTHONPATH=Join-Path $ProjectRoot 'src'
        & $Python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8002 --app-dir src --no-access-log
    } else {
        npm.cmd run dev --prefix frontend -- --host 127.0.0.1 --port 5174
    }
    if ($LASTEXITCODE -ne 0) { throw "InspectAI $Service exited with code $LASTEXITCODE" }
} finally {
    $env:PYTHONPATH = $previousPythonPath
    Pop-Location
}
