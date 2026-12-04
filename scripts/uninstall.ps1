# aiflow uninstall (C3): remove MCP entry + aiflow-installed CC skills.
# Default is dry-run; pass -Yes to apply. Optional -RemoveToolDir is guarded.
param(
    [switch]$Yes,
    [switch]$DryRun,
    [switch]$Force,
    [string]$Aiflow = "",
    [string]$RemoveToolDir = ""
)
$ErrorActionPreference = "Stop"

if ($Yes -and $DryRun) {
    Write-Host "ERROR: -Yes and -DryRun are mutually exclusive" -ForegroundColor Red
    exit 2
}
$apply = $Yes

if (!$Aiflow) {
    $cmd = Get-Command aiflow -ErrorAction SilentlyContinue
    if ($cmd) {
        $Aiflow = $cmd.Source
    } elseif (Test-Path ".\runtime\aiflow.cmd") {
        $Aiflow = (Resolve-Path ".\runtime\aiflow.cmd").Path
    } elseif (Test-Path ".\runtime\aiflow") {
        $Aiflow = (Resolve-Path ".\runtime\aiflow").Path
    } else {
        Write-Host "ERROR: aiflow executable not found; pass -Aiflow <path>" -ForegroundColor Red
        exit 1
    }
}

if ($RemoveToolDir) {
    if (![System.IO.Path]::IsPathRooted($RemoveToolDir)) {
        Write-Host "refusing: -RemoveToolDir must be an absolute path: $RemoveToolDir" -ForegroundColor Red
        exit 2
    }
    if (!(Test-Path $RemoveToolDir -PathType Container)) {
        Write-Host "ERROR: -RemoveToolDir is not a directory: $RemoveToolDir" -ForegroundColor Red
        exit 2
    }
    $RemoveToolDir = (Resolve-Path $RemoveToolDir).Path
    if ($RemoveToolDir -eq ([System.IO.Path]::GetPathRoot($RemoveToolDir)) -or $RemoveToolDir -eq $HOME) {
        Write-Host "refusing unsafe -RemoveToolDir: $RemoveToolDir" -ForegroundColor Red
        exit 2
    }
    $pyproject = Join-Path $RemoveToolDir "pyproject.toml"
    $isAiflow = (Test-Path $pyproject) -and
        (Select-String -Path $pyproject -Pattern '^\s*name\s*=\s*"aiflow"' -Quiet) -and
        (Test-Path (Join-Path $RemoveToolDir "aiflow"))
    if (!$isAiflow) {
        Write-Host "refusing: not an aiflow tool directory: $RemoveToolDir" -ForegroundColor Red
        exit 2
    }
}

if ($apply) {
    Write-Host "[uninstall] mode: APPLY" -ForegroundColor Cyan
    $dryFlag = @()
} else {
    Write-Host "[uninstall] mode: dry-run (use -Yes to apply)" -ForegroundColor Cyan
    $dryFlag = @("--dry-run")
}

Write-Host "[uninstall] removing aiflow MCP entry from ~/.claude.json" -ForegroundColor Yellow
& $Aiflow setup --uninstall-mcp @dryFlag
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[uninstall] removing aiflow-installed CC skills" -ForegroundColor Yellow
$skillArgs = @("--uninstall-cc-skills") + $dryFlag
if ($Force) { $skillArgs += "--force" }
& $Aiflow setup @skillArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($RemoveToolDir) {
    if ($apply) {
        Write-Host "[uninstall] removing tool dir: $RemoveToolDir" -ForegroundColor Yellow
        Remove-Item -Recurse -Force $RemoveToolDir
    } else {
        Write-Host "[uninstall] would remove tool dir: $RemoveToolDir" -ForegroundColor Yellow
    }
}

Write-Host "[uninstall] data cleanup is intentionally manual:" -ForegroundColor Cyan
Write-Host "  aiflow company show --profile <p>"
Write-Host "  aiflow company purge --data-root <p>"
Write-Host "  aiflow clean --purge --global-cache --yes"
Write-Host "[uninstall] done." -ForegroundColor Green