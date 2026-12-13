# SPDX-License-Identifier: GPL-3.0-or-later
# Packs windows\TerraXaleid.App\engine into engine.zip so the single-file build can
# carry the Python engine inside the exe (release has no sibling files).

$ErrorActionPreference = 'Stop'

$app     = Split-Path -Parent $PSScriptRoot
$engine  = Join-Path $app 'windows\TerraXaleid.App\engine'
$zip     = Join-Path $app 'windows\TerraXaleid.App\engine.zip'

if (-not (Test-Path $engine)) { throw "engine dir not found: $engine" }

if (Test-Path $zip) { Remove-Item $zip -Force }

# Compress-Archive keeps relative paths; python\ must stay intact.
Compress-Archive -Path (Join-Path $engine '*') -DestinationPath $zip -CompressionLevel Optimal

$size = [math]::Round((Get-Item $zip).Length / 1MB, 2)
Write-Host "packed engine.zip  $size MB  -> $zip"
