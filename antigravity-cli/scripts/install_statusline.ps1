<#
.SYNOPSIS
    Install or uninstall agy-kit custom statusLine and terminal title into Antigravity CLI settings.json.
.EXAMPLE
    .\scripts\install_statusline.ps1
    .\scripts\install_statusline.ps1 -StackWithDefault
    .\scripts\install_statusline.ps1 -NoTitle
    .\scripts\install_statusline.ps1 -Uninstall
#>
param(
    [switch]$StackWithDefault,
    [int]$Padding = 0,
    [switch]$NoTitle,
    [switch]$Uninstall
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$statuslineScript = Join-Path $repoRoot 'statusline\statusline.py'
$titleScript = Join-Path $repoRoot 'statusline\title.py'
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
    $titleObj = [PSCustomObject]@{
        type    = ""
        command = ""
        enabled = $false
    }
    Write-Host "[Uninstall] Disabled custom statusLine and title." -ForegroundColor Yellow
} else {
    $scriptPosix = $statuslineScript -replace '\\', '/'
    $cmd = if ($scriptPosix -match '\s') { "python `"$scriptPosix`"" } else { "python $scriptPosix" }
    $statusLineObj = [PSCustomObject]@{
        type               = "command"
        command            = $cmd
        enabled            = $true
        padding            = $Padding
        stack_with_default = [bool]$StackWithDefault
    }
    Write-Host "[Install] Configured statusLine -> $cmd" -ForegroundColor Green

    if (-not $NoTitle -and (Test-Path $titleScript)) {
        $titlePosix = $titleScript -replace '\\', '/'
        $titleCmd = if ($titlePosix -match '\s') { "python `"$titlePosix`"" } else { "python $titlePosix" }
        $titleObj = [PSCustomObject]@{
            type    = "command"
            command = $titleCmd
            enabled = $true
        }
        Write-Host "[Install] Configured title -> $titleCmd" -ForegroundColor Green
    } else {
        $titleObj = $null
    }
}

if ($settings.PSObject.Properties.Name -contains 'statusLine') {
    $settings.statusLine = $statusLineObj
} else {
    $settings | Add-Member -NotePropertyName 'statusLine' -NotePropertyValue $statusLineObj
}

if ($null -ne $titleObj) {
    if ($settings.PSObject.Properties.Name -contains 'title') {
        $settings.title = $titleObj
    } else {
        $settings | Add-Member -NotePropertyName 'title' -NotePropertyValue $titleObj
    }
}

$json = $settings | ConvertTo-Json -Depth 10
[System.IO.File]::WriteAllText($settingsPath, $json + "`n", [System.Text.UTF8Encoding]::new($false))
Write-Host "[Done] Updated $settingsPath" -ForegroundColor Cyan
