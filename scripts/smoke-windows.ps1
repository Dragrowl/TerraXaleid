<#
.SYNOPSIS
    Smoke-tests a Windows release build.

.DESCRIPTION
    Starts the single-file build, waits until it has unpacked the embedded engine into
    %LOCALAPPDATA%\TerraXaleid\engine-<FileVersion>, checks the bundled Python + numpy
    are usable and runs "engine_cli.py list" against an empty directory, then closes
    the app. Exits 0 only if every step succeeds.

    The real %LOCALAPPDATA% engine cache is moved aside for the run and put back
    afterwards, so the first-run unpack path is exercised every time without
    leaving the cache broken.

    With -SetupExe it additionally runs the setup build with /VERYSILENT into a
    temporary directory and checks the installed layout, then uninstalls it.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\smoke-windows.ps1
#>
[CmdletBinding()]
param(
    [string]$ExePath,
    [string]$SetupExe,
    [int]$TimeoutSeconds = 180,
    [switch]$KeepCache
)

$ErrorActionPreference = 'Stop'

function Fail([string]$Message) {
    Write-Host "SMOKE: FAIL - $Message" -ForegroundColor Red
    exit 1
}

function Test-EngineDir([string]$EngineDir) {
    $python = Join-Path $EngineDir 'python\python.exe'
    if (-not (Test-Path -LiteralPath $python)) { throw "bundled python missing: $python" }
    $probe = & $python -c "import sys, numpy; print(sys.version.split()[0], numpy.__version__)" 2>&1
    if ($LASTEXITCODE -ne 0) { throw "bundled python probe failed: $probe" }
    Write-Host "python+numpy: $probe"

    $work = Join-Path $env:TEMP ("tx-smoke-w-" + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    try {
        $cli = Join-Path $EngineDir 'engine_cli.py'
        $list = & $python $cli list $work 2>&1
        if ($LASTEXITCODE -ne 0) { throw "engine_cli list failed: $list" }
        $text = ($list | Out-String).Trim()
        try { $parsed = $text | ConvertFrom-Json } catch { throw "engine_cli list did not return JSON: $text" }
        if (-not $parsed.ok -or $parsed.count -ne 0 -or @($parsed.worlds).Count -ne 0) {
            throw "engine_cli list returned unexpected output: $text"
        }
    }
    finally {
        Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
    }
    Write-Host 'engine_cli list: OK'
}

$root = Split-Path -Parent $PSScriptRoot

if (-not $ExePath) {
    $candidates = @(Get-ChildItem -LiteralPath (Join-Path $root 'dist') -Filter '*-win-x64-singlefile.exe' -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending)
    if ($candidates.Count -eq 0) { Fail 'no *-win-x64-singlefile.exe under dist' }
    $ExePath = $candidates[0].FullName
}
if (-not (Test-Path -LiteralPath $ExePath)) { Fail "exe not found: $ExePath" }
$exe = Get-Item -LiteralPath $ExePath
$version = $exe.VersionInfo.FileVersion
if (-not $version) { Fail 'FileVersion is empty' }
Write-Host "exe: $($exe.FullName) ($($exe.Length) bytes) FileVersion=$version"

# ---- single-file: first-run unpack + bundled python -------------------------
$engineDir = Join-Path $env:LOCALAPPDATA ("TerraXaleid\engine-" + $version)
if (-not (Test-Path -LiteralPath $engineDir -PathType Container)) {
    $parent = Split-Path -Parent $engineDir
    if (-not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
}
$backup = $engineDir + '.smoke-bak'
$movedAside = $false
if (Test-Path -LiteralPath $engineDir) {
    if (Test-Path -LiteralPath $backup) { Remove-Item -LiteralPath $backup -Recurse -Force }
    Move-Item -LiteralPath $engineDir -Destination $backup
    $movedAside = $true
}

$work = Join-Path $env:TEMP ("tx-smoke-" + [guid]::NewGuid().ToString('N'))
$appDir = Join-Path $work 'app'
New-Item -ItemType Directory -Force -Path $appDir | Out-Null

# Run from an isolated directory: the app walks up from its exe looking for an
# engine next to (or above) it, and a copy inside the repo would find the
# checkout's engine and skip the unpack path entirely.
$copied = Join-Path $appDir ($exe.Name)
Copy-Item -LiteralPath $exe.FullName -Destination $copied

$proc = $null
$failed = $null
try {
    $proc = Start-Process -FilePath $copied -PassThru -WindowStyle Minimized
    $marker = Join-Path $engineDir 'engine_cli.py'
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    while (-not (Test-Path -LiteralPath $marker)) {
        if ($proc.HasExited) { throw "app exited before unpacking the engine (exit $($proc.ExitCode))" }
        if ((Get-Date) -gt $deadline) { throw "engine not unpacked within $TimeoutSeconds s" }
        Start-Sleep -Milliseconds 500
    }
    Write-Host "engine unpacked in $([Math]::Round($sw.Elapsed.TotalSeconds,1)) s: $engineDir"
    Test-EngineDir -EngineDir $engineDir
}
catch {
    $failed = $_.Exception.Message
}
finally {
    if ($proc -and -not $proc.HasExited) {
        try { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue } catch { }
        try { $proc.WaitForExit(5000) | Out-Null } catch { }
    }
    if (-not $KeepCache) {
        if (Test-Path -LiteralPath $engineDir) {
            try { Remove-Item -LiteralPath $engineDir -Recurse -Force -ErrorAction SilentlyContinue } catch { }
        }
        if ($movedAside -and (Test-Path -LiteralPath $backup)) {
            try { Move-Item -LiteralPath $backup -Destination $engineDir } catch { }
        }
    }
    if (Test-Path -LiteralPath $work) {
        try { Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue } catch { }
    }
}
if ($failed) { Fail $failed }

# ---- setup build: silent install into a temp dir ------------------------------
if ($SetupExe) {
    if (-not (Test-Path -LiteralPath $SetupExe)) { Fail "setup exe not found: $SetupExe" }
    $swork = Join-Path $env:TEMP ("tx-smoke-setup-" + [guid]::NewGuid().ToString('N'))
    $installDir = Join-Path $swork 'installed'
    New-Item -ItemType Directory -Force -Path $swork | Out-Null
    try {
        $sp = Start-Process -FilePath $SetupExe -ArgumentList @(
            '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CURRENTUSER', ('/DIR="' + $installDir + '"')
        ) -PassThru -Wait
        if ($sp.ExitCode -ne 0) { throw "setup exit code $($sp.ExitCode)" }
        $installedExe = Join-Path $installDir 'TerraXaleid.exe'
        if (-not (Test-Path -LiteralPath $installedExe)) { throw "installed exe missing: $installedExe" }
        $installedEngine = Join-Path $installDir 'engine'
        if (-not (Test-Path -LiteralPath (Join-Path $installedEngine 'engine_cli.py'))) {
            throw "installed engine missing: $installedEngine"
        }
        Write-Host "setup installed: $installDir"
        Test-EngineDir -EngineDir $installedEngine
    }
    catch {
        $failed = $_.Exception.Message
    }
    finally {
        $unins = Join-Path $installDir 'unins000.exe'
        if (Test-Path -LiteralPath $unins) {
            try {
                Start-Process -FilePath $unins -ArgumentList @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART') -Wait -PassThru | Out-Null
            } catch { }
        }
        Start-Sleep -Milliseconds 800
        if (Test-Path -LiteralPath $swork) {
            try { Remove-Item -LiteralPath $swork -Recurse -Force -ErrorAction SilentlyContinue } catch { }
        }
    }
    if ($failed) { Fail $failed }
}

Write-Host 'SMOKE: PASS' -ForegroundColor Green
exit 0
