#requires -RunAsAdministrator
<#+
.SYNOPSIS
Installs ARPOO as an observe-mode task that starts at Windows boot.

.DESCRIPTION
ARPOO is intentionally installed in observe mode. It uses GlobalMemoryStatusEx to
measure memory and commit headroom and does not modify Windows page-file settings.
+#>
[CmdletBinding()]
param(
    [string]$PythonCommand = "python"
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$installRoot = Join-Path $env:ProgramFiles "ARPOO"
$dataRoot = Join-Path $env:ProgramData "ARPOO"
$configRoot = Join-Path $dataRoot "config"
$configPath = Join-Path $configRoot "config.json"
$runnerPath = Join-Path $installRoot "run-arpoo.cmd"

& $PythonCommand --version | Out-Null
New-Item -ItemType Directory -Force -Path $installRoot, $dataRoot, $configRoot | Out-Null
Copy-Item -Path (Join-Path $repoRoot "src") -Destination $installRoot -Recurse -Force
Copy-Item -Path (Join-Path $repoRoot "docs") -Destination $installRoot -Recurse -Force

if (-not (Test-Path $configPath)) {
    Copy-Item -Path (Join-Path $repoRoot "config\arpoo.windows.json") -Destination $configPath
    Write-Host "Created $configPath in observe mode."
} else {
    Write-Host "Preserved existing $configPath."
}

@"
@echo off
set PYTHONPATH=$installRoot\src
`"$PythonCommand`" -m arpoo --config `"$configPath`"
"@ | Set-Content -Path $runnerPath -Encoding ASCII

$taskName = "ARPOO Augmented RAM Paging Orchestrator"
$taskAction = "cmd.exe /c `"`"$runnerPath`"`""
& schtasks.exe /Create /TN $taskName /SC ONSTART /RU SYSTEM /RL HIGHEST /TR $taskAction /F | Out-Host
& schtasks.exe /Run /TN $taskName | Out-Host
Write-Host "ARPOO was registered to start at boot in observe mode."
