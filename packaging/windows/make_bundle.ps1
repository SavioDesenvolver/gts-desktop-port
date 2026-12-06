# make_bundle.ps1 - assemble a portable Windows folder + zip of the toolkit.
#
#   powershell -ExecutionPolicy Bypass -File packaging\windows\make_bundle.ps1
#
# Output:
#   release\GTS-Port-Windows\            portable folder
#   release\GTS-Port-Windows-<ver>.zip   same thing, zipped
#
# The folder contains the control panel (exe), the game data it patches, the
# extracted desktop assets and the docs.  If  game\GTS.exe  exists (i.e. the
# native build was made by tools\11_build_native.py), the playable game is
# included too; use -SkipGame to build a toolkit-only bundle.

param(
    [string]$Version = "1.0",
    [switch]$SkipGame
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

Write-Host "[*] copiando dados do jogo"
robocopy (Join-Path $root "work\Data") (Join-Path $out "work\Data") /E /NFL /NDL /NJH /NJS /NP | Out-Null

Write-Host "[*] copiando configuracao"
robocopy (Join-Path $root "config") (Join-Path $out "config") /E /NFL /NDL /NJH /NJS /NP | Out-Null

if (Test-Path (Join-Path $root "desktop\Assets\Extracted")) {
    Write-Host "[*] copiando assets exportados"
    robocopy (Join-Path $root "desktop\Assets\Extracted") (Join-Path $out "assets") /E /NFL /NDL /NJH /NJS /NP | Out-Null
}

$game = Join-Path $root "game"
if (-not $SkipGame -and (Test-Path (Join-Path $game "GTS.exe"))) {
    Write-Host "[*] copiando o jogo nativo (GTS.exe + GTS_Data)"
    robocopy $game (Join-Path $out "game") /E /XF *.log /NFL /NDL /NJH /NJS /NP | Out-Null
}

foreach ($doc in @("README.md", "docs")) {
    $p = Join-Path $root $doc
    if (Test-Path $p) { Copy-Item $p $out -Recurse }
}

Get-ChildItem $out -Recurse -Filter "*.orig" | ForEach-Object {
    # keep backups: they are what "Restaurar original" uses
}

$zip = Join-Path $release "GTS-Port-Windows-$Version.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Write-Host "[*] compactando"
Compress-Archive -Path (Join-Path $out "*") -DestinationPath $zip -CompressionLevel Optimal

$size = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host "[OK] $zip  ($size MB)"
