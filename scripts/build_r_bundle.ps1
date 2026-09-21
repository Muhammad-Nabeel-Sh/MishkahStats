<#
.SYNOPSIS
    Build the bundled R runtime for Statistics Desktop.

.DESCRIPTION
    Copies a local R installation into engine/r/<platform>/ and installs the
    pinned packages from engine/r/manifest.json into its library/, producing a
    portable, read-only runtime the engine locates via STATISTICS_R_HOME.

    R itself is NOT downloaded by this script: pass -RHome pointing at an R
    installation whose architecture matches the target (~300 MB after install).

.PARAMETER RHome
    Path to an existing R installation (the folder containing bin/Rscript.exe).

.PARAMETER Platform
    Bundle platform key. Defaults to win-x64.

.PARAMETER CranRepo
    CRAN mirror used to install packages.

.EXAMPLE
    ./scripts/build_r_bundle.ps1 -RHome "C:\Program Files\R\R-4.4.2" -Platform win-x64
#>
param(
    [Parameter(Mandatory = $true)][string]$RHome,
    [string]$Platform = "win-x64",
    [string]$CranRepo = "https://cloud.r-project.org"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$manifestPath = Join-Path $repoRoot "engine/r/manifest.json"
$manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json
$target = Join-Path $repoRoot ("engine/r/" + $Platform)

if (-not (Test-Path (Join-Path $RHome "bin"))) {
    throw "RHome does not look like an R installation (missing bin/): $RHome"
}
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
$rLibs = Join-Path $target "library"

# Strip content that only bloats the bundle.
foreach ($dir in @("doc", "tests", "html", "po")) {
    $p = Join-Path $target $dir
    if (Test-Path $p) { Remove-Item -Recurse -Force $p }
}

$pkgs = ($manifest.packages | ForEach-Object { "`"$($_.name)`"" }) -join ", "
$installScript = @"
.libPaths('$($rLibs -replace '\\','/')')
options(repos = c(CRAN = '$CranRepo'), Ncpus = max(1L, parallel::detectCores() - 1L))
need <- c($pkgs)
missing <- need[!vapply(need, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing)) install.packages(missing, lib = .libPaths()[1])
ok <- vapply(need, requireNamespace, logical(1), quietly = TRUE)
if (!all(ok)) stop(paste('missing packages:', paste(need[!ok], collapse = ', ')))
cat('R bundle ready\n')
"@
$scriptFile = Join-Path $env:TEMP "statsdesktop_install_r_pkgs.R"
Set-Content -Path $scriptFile -Value $installScript -Encoding UTF8

Write-Host "Installing pinned packages (this can take a while)..." -ForegroundColor Cyan
& $rscript --vanilla $scriptFile
if ($LASTEXITCODE -ne 0) { throw "package installation failed" }

$built = (Get-Date).ToUniversalTime().ToString("o")
$manifest.built = $built
$manifest | ConvertTo-Json -Depth 10 | Set-Content -Path $manifestPath -Encoding UTF8
Set-Content -Path (Join-Path $target "VERSION") -Value "built=$built`nplatform=$Platform`nr=$($manifest.r.version)" -Encoding UTF8

Write-Host "Done: $target" -ForegroundColor Green
