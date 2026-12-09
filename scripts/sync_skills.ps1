<#
.SYNOPSIS
    Sync skills from this repository into Antigravity global skills directory (~/.gemini/config/skills).
.EXAMPLE
    .\scripts\sync_skills.ps1
    .\scripts\sync_skills.ps1 -DryRun
#>
param(
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$srcRoot = Join-Path $repoRoot 'skills'
$dstRoot = Join-Path $env:USERPROFILE '.gemini\config\skills'

if (-not (Test-Path $srcRoot)) {
    throw "Skills directory not found: $srcRoot"
}

$skillDirs = Get-ChildItem -Path $srcRoot -Directory | Where-Object {
    Test-Path (Join-Path $_.FullName 'SKILL.md')
}

if (-not $skillDirs) {
    Write-Host "No skills with SKILL.md found under $srcRoot" -ForegroundColor Yellow
    exit 0
}

if (-not $DryRun -and -not (Test-Path $dstRoot)) {
    New-Item -ItemType Directory -Force -Path $dstRoot | Out-Null
}

foreach ($dir in $skillDirs) {
    $target = Join-Path $dstRoot $dir.Name
    if ($DryRun) {
        Write-Host "[DryRun] Would sync $($dir.Name) -> $target" -ForegroundColor DarkCyan
        continue
    }
    if (Test-Path $target) {
        Remove-Item -Path $target -Recurse -Force
    }
    Copy-Item -Path $dir.FullName -Destination $target -Recurse -Force
    Write-Host "[Synced] $($dir.Name) -> $target" -ForegroundColor Green
}
