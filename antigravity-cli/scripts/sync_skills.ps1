<#
.SYNOPSIS
    Sync shared skills (repo root skills/) and antigravity-cli skills into ~/.gemini/config/skills.
.EXAMPLE
    .\antigravity-cli\scripts\sync_skills.ps1
    .\antigravity-cli\scripts\sync_skills.ps1 -DryRun
#>
param(
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'

$moduleRoot = Split-Path -Parent $PSScriptRoot
$repoRoot = Split-Path -Parent $moduleRoot
$srcRoots = @(
    (Join-Path $repoRoot 'skills'),
    (Join-Path $moduleRoot 'skills')
)
$dstRoot = Join-Path $env:USERPROFILE '.gemini\config\skills'

$skillDirs = @()
foreach ($root in $srcRoots) {
    if (Test-Path $root) {
        $skillDirs += Get-ChildItem -Path $root -Directory | Where-Object {
            Test-Path (Join-Path $_.FullName 'SKILL.md')
        }
    }
}

if (-not $skillDirs) {
    Write-Host "No skills with SKILL.md found." -ForegroundColor Yellow
    exit 0
}

if (-not $DryRun -and -not (Test-Path $dstRoot)) {
    New-Item -ItemType Directory -Force -Path $dstRoot | Out-Null
}

foreach ($dir in $skillDirs) {
    $target = Join-Path $dstRoot $dir.Name
    if ($DryRun) {
        Write-Host "[DryRun] Would sync $($dir.FullName) -> $target" -ForegroundColor DarkCyan
        continue
    }
    if (Test-Path $target) {
        Remove-Item -Path $target -Recurse -Force
    }
    Copy-Item -Path $dir.FullName -Destination $target -Recurse -Force
    Write-Host "[Synced] $($dir.Name) -> $target" -ForegroundColor Green
}
