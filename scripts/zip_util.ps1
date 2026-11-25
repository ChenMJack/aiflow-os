# Shared Windows archive helper for bundle scripts.
# Windows PowerShell 5.1 Compress-Archive uses ZipArchive and fails for
# archives/entries >2GB ("Stream too long"). Prefer bsdtar (tar.exe, Windows
# 10 1803+), which writes Zip64; keep Compress-Archive as a fallback for small
# archives on hosts without tar.exe.

function New-AiflowZipArchive {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string[]]$Path,
        [Parameter(Mandatory = $true)][string]$DestinationPath,
        [switch]$Force
    )

    $dest = [System.IO.Path]::GetFullPath($DestinationPath)
    if (Test-Path -LiteralPath $dest) {
        if (!$Force) { throw "destination already exists: $dest" }
        Remove-Item -LiteralPath $dest -Force
    }

    $tar = Join-Path $env:SystemRoot "System32\tar.exe"
    if (Test-Path -LiteralPath $tar) {
        $parent = $null
        $leaves = @()
        foreach ($p in $Path) {
            $full = (Resolve-Path -LiteralPath $p).Path
            $par = Split-Path -Parent $full
            if ($null -eq $parent) { $parent = $par }
            elseif ($parent -ne $par) { throw "all paths must share one parent directory" }
            $leaves += (Split-Path -Leaf $full)
        }
        Write-Host ("[zip] tar.exe -> " + $dest) -ForegroundColor DarkGray
        $tarArgs = @("-a", "-c", "-f", $dest, "-C", $parent) + $leaves
        & $tar @tarArgs
        if ($LASTEXITCODE -ne 0) { throw ("tar.exe failed with exit code " + $LASTEXITCODE) }
        return
    }

    # Fallback for hosts without bsdtar. RAG archives >2GB will still fail on PS 5.1.
    Write-Host ("[zip] Compress-Archive fallback -> " + $dest) -ForegroundColor Yellow
    Compress-Archive -Path $Path -DestinationPath $DestinationPath -Force
}