param([switch]$Browser)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot '..')
Push-Location $ProjectRoot
try {
    $Python = Join-Path $ProjectRoot '.venv/Scripts/python.exe'
    & $Python -m pytest -q
    if ($LASTEXITCODE) { throw 'Python tests failed.' }
    & $Python -m ruff check backend src tests
    if ($LASTEXITCODE) { throw 'Ruff failed.' }
    npm.cmd run lint --prefix frontend
    if ($LASTEXITCODE) { throw 'Frontend lint failed.' }
    npm.cmd run build --prefix frontend
    if ($LASTEXITCODE) { throw 'Frontend build failed.' }
    if ($Browser) {
        npm.cmd test --prefix frontend
        if ($LASTEXITCODE) { throw 'Browser tests failed.' }
    }
} finally {
    Pop-Location
}
