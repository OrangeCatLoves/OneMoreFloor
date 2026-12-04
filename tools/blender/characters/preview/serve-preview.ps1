param([int]$Port = 8766)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$previewRoot = Join-Path $repoRoot 'art-source/characters/preview'
$pythonExe = 'C:/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe'
if (-not (Test-Path (Join-Path $previewRoot 'female.glb')) -and -not (Test-Path (Join-Path $previewRoot 'hero/F1.glb'))) { throw 'Export the cast or rebuild F1, then run package-v2.mjs first. See art-source/characters/README.md.' }
$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if (-not $listener) {
    Start-Process -FilePath $pythonExe -ArgumentList @('-m','http.server',"$Port",'--bind','127.0.0.1') -WorkingDirectory $previewRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $previewRoot 'server.log') -RedirectStandardError (Join-Path $previewRoot 'server-error.log') | Out-Null
}
Write-Output "http://127.0.0.1:$Port/"
