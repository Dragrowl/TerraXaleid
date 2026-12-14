# SPDX-License-Identifier: GPL-3.0-or-later
# Builds the release APK and drops it in dist/ under a name that carries nothing but the version.
#
#   powershell -ExecutionPolicy Bypass -File scripts\package-apk.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\package-apk.ps1 -SkipBuild
#
# Naming rule: dist/<artifact>-<versionName>.apk. Build flavour, feature or signing state belong in
# the commit message, the git tag and CHANGELOG - never in the file name: two files that differ only by
# a suffix invite installing the wrong one.

param(
    [switch]$SkipBuild
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$android = Join-Path $root 'android'
# The absolute paths that used to live here were scrubbed before publishing, so resolve them at
# run time: local.properties holds machine-local values and never leaves the machine.
function Resolve-Gradle([string]$AndroidDir) {
    $props = Join-Path $AndroidDir 'local.properties'
    if (Test-Path $props) {
        $line = Get-Content $props | Where-Object { $_ -match '^\s*gradle\.bin\s*=' } | Select-Object -First 1
        if ($line) {
            $p = ($line -split '=', 2)[1].Trim()
            if (Test-Path $p) { return $p }
        }
    }
    if ($env:GRADLE_BIN -and (Test-Path $env:GRADLE_BIN)) { return $env:GRADLE_BIN }
    $cmd = Get-Command gradle -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw "找不到 gradle：把它的完整路径写进 android\local.properties 的 gradle.bin=...，或设置 GRADLE_BIN。"
}

$gradle = Resolve-Gradle $android

if (-not $env:JAVA_HOME -or -not (Test-Path $env:JAVA_HOME)) {
    $jdk = Get-ChildItem 'C:\Program Files\Microsoft\jdk-21*', 'C:\Program Files\Java\jdk-21*' -Directory -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $jdk) { throw "找不到 JDK 21：设置 JAVA_HOME。" }
    $env:JAVA_HOME = $jdk.FullName
}

$buildFile = Join-Path $android 'app\build.gradle.kts'
$versionName = (Select-String -Path $buildFile -Pattern 'versionName\s*=\s*"([^"]+)"').Matches[0].Groups[1].Value
$versionCode = (Select-String -Path $buildFile -Pattern 'versionCode\s*=\s*(\d+)').Matches[0].Groups[1].Value
if (-not $versionName) { throw "cannot read versionName from $buildFile" }

if (-not $SkipBuild) {
    Push-Location $android
    try {
        & $gradle ':app:assembleRelease' --no-daemon --console=plain
        if ($LASTEXITCODE -ne 0) { throw "gradle failed with exit code $LASTEXITCODE" }
    } finally {
        Pop-Location
    }
}

$built = Join-Path $android 'app\build\outputs\apk\release\app-release.apk'
if (-not (Test-Path $built)) { throw "missing build output: $built" }

$dist = Join-Path $root 'dist'
New-Item -ItemType Directory -Force -Path $dist | Out-Null
$target = Join-Path $dist ('TerraXaleid-{0}.apk' -f $versionName)
Copy-Item $built $target -Force

$hash = (Get-FileHash $target -Algorithm SHA256).Hash.ToLower()
$size = (Get-Item $target).Length
"artifact : $target"
"version  : $versionName (versionCode $versionCode)"
"size     : {0:N0} bytes" -f $size
"sha256   : $hash"
