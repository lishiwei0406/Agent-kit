<#
.SYNOPSIS
    Install or uninstall agy-kit custom statusLine into Antigravity CLI settings.json.
.EXAMPLE
    .\scripts\install_statusline.ps1
    .\scripts\install_statusline.ps1 -StackWithDefault
    .\scripts\install_statusline.ps1 -Uninstall
#>
param(
    [switch]$StackWithDefault,
    [int]$Padding = 0,
    [switch]$Uninstall
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$statuslineScript = Join-Path $repoRoot 'statusline\statusline.py'
$settingsPath = Join-Path $env:USERPROFILE '.gemini\antigravity-cli\settings.json'

if (-not (Test-Path $statuslineScript)) {
    throw "Statusline script not found: $statuslineScript"
}

$settingsDir = Split-Path -Parent $settingsPath
if (-not (Test-Path $settingsDir)) {
    New-Item -ItemType Directory -Force -Path $settingsDir | Out-Null
}

if (Test-Path $settingsPath) {
    $backupPath = "$settingsPath.bak"
    Copy-Item -Path $settingsPath -Destination $backupPath -Force
    Write-Host "[Backup] Saved original settings to $backupPath" -ForegroundColor DarkGray
    $settings = Get-Content -Path $settingsPath -Raw -Encoding UTF8 | ConvertFrom-Json
} else {
    $settings = [PSCustomObject]@{}
}

if ($Uninstall) {
    $statusLineObj = [PSCustomObject]@{
        type    = ""
        command = ""
        enabled = $false
    }
    Write-Host "[Uninstall] Disabled custom statusLine." -ForegroundColor Yellow
} else {
    $scriptPosix = $statuslineScript -replace '\\', '/'
    $statusLineObj = [PSCustomObject]@{
        type               = "command"
        command            = "python `"$scriptPosix`""
        enabled            = $true
        padding            = $Padding
        stack_with_default = [bool]$StackWithDefault
    }
    Write-Host "[Install] Configured statusLine -> python `"$scriptPosix`"" -ForegroundColor Green
}

if ($settings.PSObject.Properties.Name -contains 'statusLine') {
    $settings.statusLine = $statusLineObj
} else {
    $settings | Add-Member -NotePropertyName 'statusLine' -NotePropertyValue $statusLineObj
}

$json = $settings | ConvertTo-Json -Depth 10
[System.IO.File]::WriteAllText($settingsPath, $json + "`n", [System.Text.UTF8Encoding]::new($false))
Write-Host "[Done] Updated $settingsPath" -ForegroundColor Cyan
