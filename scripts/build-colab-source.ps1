param(
    [string]$OutputPath = (Join-Path $PSScriptRoot "..\InspectAI_Colab_Source.zip")
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$outputFullPath = [System.IO.Path]::GetFullPath($OutputPath)
$outputDirectory = Split-Path -Parent $outputFullPath
New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null

$includeFiles = @(
    "00_InspectAI_Complete_Pipeline.ipynb",
    "COLAB_QUICKSTART.md",
    "README.md",
    "pyproject.toml",
    "requirements",
    "src",
    "docs",
    "notebooks\colab"
)

$files = foreach ($item in $includeFiles) {
    $path = Join-Path $projectRoot $item
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Required Colab source path is missing: $item"
    }
    if ((Get-Item -LiteralPath $path).PSIsContainer) {
        Get-ChildItem -LiteralPath $path -File -Recurse |
            Where-Object { $_.FullName -notmatch '[\\/]__pycache__[\\/]' -and $_.Extension -notin '.pyc', '.pyo' }
    } else {
        Get-Item -LiteralPath $path
    }
}

if (Test-Path -LiteralPath $outputFullPath) {
    Remove-Item -LiteralPath $outputFullPath -Force
}

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::Open($outputFullPath, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    foreach ($file in $files | Sort-Object FullName -Unique) {
        $relativePath = [System.IO.Path]::GetRelativePath($projectRoot, $file.FullName).Replace("\", "/")
        if ($relativePath.StartsWith("../") -or $relativePath -eq "..") {
            throw "Refusing to package a file outside the project: $($file.FullName)"
        }
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
            $archive,
            $file.FullName,
            $relativePath,
            [System.IO.Compression.CompressionLevel]::Optimal
        ) | Out-Null
    }
} finally {
    $archive.Dispose()
}

$verify = [System.IO.Compression.ZipFile]::OpenRead($outputFullPath)
try {
    $entries = @($verify.Entries | ForEach-Object FullName)
    foreach ($required in @("requirements/colab.txt", "src/inspection/training.py", "src/inspection/artifacts.py", "src/inspection/dataset.py")) {
        if ($required -notin $entries) {
            throw "Generated ZIP is missing required path: $required"
        }
    }
    Write-Output "Created $outputFullPath"
    Write-Output "Files: $($entries.Count); required Colab paths verified."
} finally {
    $verify.Dispose()
}
