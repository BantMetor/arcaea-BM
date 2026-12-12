param(
    [string]$InputApk = (Join-Path ([Environment]::GetFolderPath("Desktop")) "arcaea_7.1.0c.apk"),
    [string]$OutputApk = ""
)

$ErrorActionPreference = "Stop"

$workRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $OutputApk) {
    $OutputApk = Join-Path $workRoot "output\Arcaea-Local-Final.apk"
}

$patcherRoot = Join-Path $workRoot "patcher\arcaea-private-server-patcher-inspect"
$jdkRoot = Join-Path $workRoot "toolchain\jdk-17.0.13+11"
$androidHome = Join-Path $workRoot "toolchain"

$env:JAVA_HOME = $jdkRoot
$env:ANDROID_HOME = $androidHome
$env:ANDROID_SDK_ROOT = $androidHome
$env:JAVA_TOOL_OPTIONS = "-Xmx6g"
$env:Path = @(
    (Join-Path $jdkRoot "bin"),
    (Join-Path $androidHome "build-tools\android-15"),
    (Join-Path $androidHome "platform-tools\platform-tools"),
    $env:Path
) -join ";"

$outputParent = Split-Path -Parent $OutputApk
New-Item -ItemType Directory -Path $outputParent -Force | Out-Null

$runtimeScript = @'
import os
from pathlib import Path

from arcaea_patcher.config import PatchConfig
from arcaea_patcher.core.engine import PatchEngine
from arcaea_patcher.core.toolchain import ApkToolchain

config = PatchConfig(
    input_apk=Path(os.environ["ARCAEA_RUNTIME_INPUT"]),
    output_apk=Path(os.environ["ARCAEA_RUNTIME_OUTPUT"]),
    package_name="moe.ext.arc",
    app_name="Arcaea Local",
)
config.server.api_host = "arcaea.bantmetor.com"
config.server.auth_host = "arcaea.bantmetor.com"
config.server.custom_mappings = {}
config.patch_native_ssl = False
config.patch_java_ssl = True
config.inject_nsc = False
config.feature_config.expose_internal_data = False

engine = PatchEngine(config, ApkToolchain())
if not engine.execute():
    raise SystemExit(1)
'@

$env:ARCAEA_RUNTIME_INPUT = (Resolve-Path -LiteralPath $InputApk).Path
$env:ARCAEA_RUNTIME_OUTPUT = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputApk)

Push-Location $patcherRoot
try {
    $runtimeScript | & (Join-Path $workRoot ".venv\Scripts\python.exe") -
    if ($LASTEXITCODE -ne 0) {
        throw "Runtime APK build failed with exit code $LASTEXITCODE"
    }
} finally {
    Pop-Location
}

if (-not (Test-Path -LiteralPath $OutputApk)) {
    throw "Runtime APK was not created: $OutputApk"
}

$file = Get-Item -LiteralPath $OutputApk
$hash = (Get-FileHash -LiteralPath $OutputApk -Algorithm SHA256).Hash
Write-Host "Runtime APK ready:" -ForegroundColor Green
Write-Host "  Path:   $($file.FullName)"
Write-Host "  Size:   $($file.Length) bytes"
Write-Host "  SHA256: $hash"
