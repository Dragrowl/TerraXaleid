# SPDX-License-Identifier: GPL-3.0-or-later
<#
.SYNOPSIS
    Builds the two Windows release artifacts: the per-user installer and the
    single-file executable.

.DESCRIPTION
    Release form (0.1.0-rc.18 onward): the Windows side publishes exactly two
    files per release.

      dist\TerraXaleid-<ver>-win-x64-setup.exe        Inno Setup installer
      dist\TerraXaleid-<ver>-win-x64-singlefile.exe   self-contained single file

    The multi-file zip and the standalone zip are no longer produced: the
    single-file exe already runs without installing or extracting anything, so
    the zips only added confusion. Everything this script writes goes to dist/,
    which is git-ignored.

.PARAMETER Version
    Overrides the version taken from TerraXaleid.App.csproj.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\build-windows.ps1
#>
param(
    [string]$Version = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    # 0) 内置 CPython（发布物要带，仓库不存）
    $pyUrl = 'https://www.python.org/ftp/python/3.12.7/python-3.12.7-embed-amd64.zip'
    $pyDir = 'windows\TerraXaleid.App\engine\python'
    if (-not (Test-Path (Join-Path $pyDir 'python.exe'))) {
        $zip = Join-Path $env:TEMP 'terraxaleid-py-embed.zip'
        if (-not (Test-Path $zip)) {
            Write-Host 'fetching embedded python ...'
            Invoke-WebRequest -Uri $pyUrl -OutFile $zip
        }
        Expand-Archive -Path $zip -DestinationPath $pyDir -Force
        Write-Host 'embedded python ready'
    }

    $proj = 'windows\TerraXaleid.App\TerraXaleid.App.csproj'
    if (-not $Version) {
        $m = Select-String -Path $proj -Pattern '<Version>([^<]+)</Version>'
        if (-not $m) { throw "no <Version> in $proj" }
        $Version = $m.Matches[0].Groups[1].Value
    }
    Write-Host "version: $Version"

    # 1) installer payload (framework-dependent, multi-file, lands in dist\windows)
    $appDir = "dist\windows\TerraXaleid-$Version"
    if (Test-Path $appDir) { Remove-Item $appDir -Recurse -Force }
    dotnet publish $proj -c Release -r win-x64 --self-contained false `
        -p:PublishSingleFile=false -p:Version=$Version -o $appDir
    if ($LASTEXITCODE -ne 0) { throw 'dotnet publish (installer payload) failed' }

    # 2) single-file exe (self-contained, no runtime needed on the target machine)
    $singleDir = 'dist\publish-single'
    if (Test-Path $singleDir) { Remove-Item $singleDir -Recurse -Force }
    dotnet publish $proj -c Release -r win-x64 --self-contained true `
        -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true `
        -p:EnableCompressionInSingleFile=true -p:Version=$Version -o $singleDir
    if ($LASTEXITCODE -ne 0) { throw 'dotnet publish (single file) failed' }

    $singleExe = "dist\TerraXaleid-$Version-win-x64-singlefile.exe"
    Copy-Item (Join-Path $singleDir 'TerraXaleid.exe') $singleExe -Force

    # 3) installer
    $iscc = @(
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
    ) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    if (-not $iscc) { throw 'ISCC.exe not found (Inno Setup 6)' }
    & $iscc 'windows\installer\TerraXaleid.iss'
    if ($LASTEXITCODE -ne 0) { throw 'ISCC failed' }

    # 4) report
    Get-Item "dist\TerraXaleid-$Version-win-x64-setup.exe", $singleExe |
        Select-Object Name, Length | Format-Table -AutoSize
    Write-Host 'RESULT: OK'
}
finally {
    Pop-Location
}
