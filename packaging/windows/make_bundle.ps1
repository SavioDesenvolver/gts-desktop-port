# make_bundle.ps1 - assemble a portable Windows folder + zip of the toolkit.
#
#   powershell -ExecutionPolicy Bypass -File packaging\windows\make_bundle.ps1
#   powershell ... -File packaging\windows\make_bundle.ps1 -ToolkitOnly
#
# Output:
#   release\GTS-Port-Windows\            portable folder
#   release\GTS-Port-Windows-<ver>.zip   same thing, zipped
#
# Modes:
#   (default)     panel + game data + exported assets + native game (if built)
#   -SkipGame     everything except game\ (no GTS.exe)
#   -ToolkitOnly  only panel + tools + config + docs.  No game data at all:
#                 this is the mode used for the public GitHub release, because
#                 GTS_Data/ belongs to Pulsar and is not redistributable.

param(
    [string]$Version = "0.1.0",
    [switch]$SkipGame,
    [switch]$ToolkitOnly
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$release = Join-Path $root "release"
$out = Join-Path $release "GTS-Port-Windows"
$exe = Join-Path $root "dist\GTS Desktop.exe"

if (-not (Test-Path $exe)) {
    Write-Host "[*] exe nao encontrado, compilando..."
    & python (Join-Path $root "app\build_exe.py")
    if ($LASTEXITCODE -ne 0) { throw "falha ao compilar o painel" }
}

if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory -Path $out | Out-Null

Write-Host "[*] copiando executavel"
Copy-Item $exe $out

if (-not $ToolkitOnly) {
    Write-Host "[*] copiando dados do jogo"
    robocopy (Join-Path $root "work\Data") (Join-Path $out "work\Data") /E /NFL /NDL /NJH /NJS /NP | Out-Null
}

Write-Host "[*] copiando ferramentas"
robocopy (Join-Path $root "tools") (Join-Path $out "tools") /E /XF *.pyc _probe_* _crop_* /XD __pycache__ /NFL /NDL /NJH /NJS /NP | Out-Null

Write-Host "[*] copiando configuracao"
robocopy (Join-Path $root "config") (Join-Path $out "config") /E /NFL /NDL /NJH /NJS /NP | Out-Null

if (-not $ToolkitOnly -and (Test-Path (Join-Path $root "desktop\Assets\Extracted"))) {
    Write-Host "[*] copiando assets exportados"
    robocopy (Join-Path $root "desktop\Assets\Extracted") (Join-Path $out "assets") /E /NFL /NDL /NJH /NJS /NP | Out-Null
}

$game = Join-Path $root "game"
if (-not $ToolkitOnly -and -not $SkipGame -and (Test-Path (Join-Path $game "GTS.exe"))) {
    Write-Host "[*] copiando o jogo nativo (GTS.exe + GTS_Data)"
    robocopy $game (Join-Path $out "game") /E /XF *.log /NFL /NDL /NJH /NJS /NP | Out-Null
}

foreach ($doc in @("README.md", "LICENSE", "docs")) {
    $p = Join-Path $root $doc
    if (Test-Path $p) { Copy-Item $p $out -Recurse }
}

$zip = Join-Path $release "GTS-Port-Windows-$Version.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Write-Host "[*] compactando"
Compress-Archive -Path (Join-Path $out "*") -DestinationPath $zip -CompressionLevel Optimal

$size = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host "[OK] $zip  ($size MB)"
