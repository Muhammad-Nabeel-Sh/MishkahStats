<#
.SYNOPSIS
    Build the bundled R runtime for Statistics Desktop.

.DESCRIPTION
    Copies a local R installation into engine/r/<platform>/ and installs the
    packages from engine/r/manifest.json into its library/, producing a
    portable, read-only runtime the engine locates via STATISTICS_R_HOME.

    Packages come from the dated CRAN snapshot in the manifest
    (cran_snapshot.date) through scripts/install_r_packages.R, and the result
    is verified against engine/r/r-lock.json: the build fails unless every
    package version matches the lock, so a rebuilt bundle is identical to the
    one the tests and the validation dossier ran on. With -WriteLock the lock
    is regenerated from the new library instead (use after changing the
    snapshot date or the package list).

    R itself is NOT downloaded by this script: pass -RHome pointing at an R
    installation of the version in the lock (r_version), matching the target
    architecture.

.PARAMETER RHome
    Path to an existing R installation (the folder containing bin/Rscript.exe).

.PARAMETER Platform
    Bundle platform key. Defaults to win-x64.

.PARAMETER WriteLock
    Regenerate engine/r/r-lock.json from the built library instead of checking it.

.EXAMPLE
    ./scripts/build_r_bundle.ps1 -RHome "C:\Program Files\R\R-4.6.1" -Platform win-x64
#>
param(
    [Parameter(Mandatory = $true)][string]$RHome,
    [string]$Platform = "win-x64",
    [switch]$WriteLock
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$manifestPath = Join-Path $repoRoot "engine/r/manifest.json"
$lockPath = Join-Path $repoRoot "engine/r/r-lock.json"
$target = Join-Path $repoRoot ("engine/r/" + $Platform)

if (-not (Test-Path (Join-Path $RHome "bin"))) {
    throw "RHome does not look like an R installation (missing bin/): $RHome"
}
$mode = if ($WriteLock -or -not (Test-Path $lockPath)) { "write" } else { "check" }

if (Test-Path $target) {
    Remove-Item -Recurse -Force $target
}
New-Item -ItemType Directory -Path $target | Out-Null

Write-Host "Copying R runtime -> $target" -ForegroundColor Cyan
Copy-Item -Recurse -Force (Join-Path $RHome "*") $target

$rscript = if ($Platform -like "win*") {
    Join-Path $target "bin/Rscript.exe"
} else {
    Join-Path $target "bin/Rscript"
}
$library = Join-Path $target "library"

# Strip content that only bloats the bundle.
foreach ($dir in @("doc", "tests", "html", "po")) {
    $p = Join-Path $target $dir
    if (Test-Path $p) { Remove-Item -Recurse -Force $p }
}

Write-Host "Installing packages from the CRAN snapshot ($mode lock)..." -ForegroundColor Cyan
& $rscript --vanilla (Join-Path $PSScriptRoot "install_r_packages.R") $manifestPath $library $mode $lockPath
if ($LASTEXITCODE -ne 0) { throw "package installation failed" }

if ($mode -eq "write") {
    & python (Join-Path $PSScriptRoot "sync_r_manifest.py")
    if ($LASTEXITCODE -ne 0) { throw "updating the manifest from the lock failed" }
}

$built = (Get-Date).ToUniversalTime().ToString("o")
$lock = Get-Content $lockPath -Raw | ConvertFrom-Json
Set-Content -Path (Join-Path $target "VERSION") -Encoding UTF8 -Value (
    "built=$built`nplatform=$Platform`nr=$($lock.r_version)`nsnapshot=$($lock.snapshot)")

Write-Host "Done: $target" -ForegroundColor Green
