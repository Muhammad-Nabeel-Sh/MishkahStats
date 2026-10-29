# Install Statistics Desktop's R packages from a dated CRAN snapshot.
#
#   Rscript --vanilla scripts/install_r_packages.R <manifest.json> <library dir> <mode> <lock.json>
#
# <mode> is one of
#   write  install, then record every package version in <lock.json>
#   check  install, then fail unless the library matches <lock.json> exactly
#
# The packages are the "packages" list of engine/r/manifest.json; the snapshot
# is its "cran_snapshot.date". Packages come from Posit Package Manager's
# snapshot of CRAN on that date, as pre-built binaries on Windows, macOS and
# Ubuntu, so every platform resolves to the same versions. Used by
# scripts/build_r_bundle.* and by CI, which therefore test the exact library
# the app ships.

args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 4 || !args[[3]] %in% c("write", "check")) {
  stop("usage: install_r_packages.R <manifest.json> <library dir> write|check <lock.json>")
}
manifest_path <- args[[1]]
lib <- normalizePath(args[[2]], winslash = "/", mustWork = FALSE)
mode <- args[[3]]
lock_path <- args[[4]]

dir.create(lib, recursive = TRUE, showWarnings = FALSE)
# Only the target library and R's own base/recommended library: never a user
# or site library, so nothing outside the lock leaks in.
.libPaths(c(lib, .Library))

# jsonlite is itself in the manifest, so read the two fields we need without it.
manifest <- paste(readLines(manifest_path, warn = FALSE), collapse = "\n")
snapshot <- regmatches(manifest, regexpr('"date"\\s*:\\s*"[0-9]{4}-[0-9]{2}-[0-9]{2}"', manifest))
if (!length(snapshot)) stop("manifest has no cran_snapshot.date")
snapshot <- sub('.*"([0-9-]+)"$', "\\1", snapshot)
need <- sub('.*"([^"]+)"$', "\\1",
            regmatches(manifest, gregexpr('"name"\\s*:\\s*"[^"]+"', manifest))[[1]])

repo <- function(date) {
  base <- "https://packagemanager.posit.co/cran"
  if (.Platform$OS.type == "unix" && Sys.info()[["sysname"]] == "Linux") {
    os <- readLines("/etc/os-release", warn = FALSE)
    codename <- sub("^VERSION_CODENAME=", "", grep("^VERSION_CODENAME=", os, value = TRUE))
    # Linux binaries are served per distribution and need R's user agent.
    options(HTTPUserAgent = sprintf("R/%s R (%s)", getRversion(),
                                    paste(getRversion(), R.version$platform, R.version$arch, R.version$os)))
    return(sprintf("%s/__linux__/%s/%s", base, codename, date))
  }
  sprintf("%s/%s", base, date)
}

options(repos = c(CRAN = repo(snapshot)),
        timeout = 900,  # large binaries (stringi, V8, ...) exceed the 60 s default
        Ncpus = max(1L, parallel::detectCores() - 1L),
        install.packages.compile.from.source = "never")
cat(sprintf("Installing %d packages from %s into %s\n", length(need), getOption("repos")[["CRAN"]], lib))

# Resolve the full dependency tree from the snapshot and install whatever is
# absent, so an interrupted earlier run (a dependency that failed to download)
# is completed rather than skipped because its dependents are present.
available <- utils::available.packages()
tree <- unique(c(need, unlist(tools::package_dependencies(
  need, db = available, which = c("Depends", "Imports", "LinkingTo"), recursive = TRUE))))
base_pkgs <- rownames(utils::installed.packages(priority = "base"))
present <- rownames(utils::installed.packages(lib.loc = .libPaths()))
missing <- setdiff(setdiff(tree, base_pkgs), present)
if (length(missing)) install.packages(missing, lib = lib, dependencies = FALSE)
ok <- vapply(need, requireNamespace, logical(1), quietly = TRUE)
if (!all(ok)) stop(paste("packages failed to install:", paste(need[!ok], collapse = ", ")))

ip <- utils::installed.packages(lib.loc = .libPaths(), priority = NULL)
ip <- ip[is.na(ip[, "Priority"]) | ip[, "Priority"] != "base", , drop = FALSE]
# R's own message catalogues ship with R itself and vary by platform build.
ip <- ip[ip[, "Package"] != "translations", , drop = FALSE]
ip <- ip[!duplicated(ip[, "Package"]), , drop = FALSE]  # first hit wins, as for library()
installed <- as.list(stats::setNames(ip[, "Version"], ip[, "Package"]))
installed <- installed[order(names(installed))]

if (mode == "write") {
  lock <- list(r_version = as.character(getRversion()), snapshot = snapshot,
               packages = installed)
  writeLines(jsonlite::toJSON(lock, auto_unbox = TRUE, pretty = TRUE), lock_path)
  cat(sprintf("Wrote %s: R %s, %d packages\n", lock_path, getRversion(), length(installed)))
} else {
  lock <- jsonlite::fromJSON(lock_path, simplifyVector = FALSE)
  problems <- character(0)
  if (!identical(lock$r_version, as.character(getRversion()))) {
    problems <- c(problems, sprintf("R %s, lock expects %s", getRversion(), lock$r_version))
  }
  for (p in union(names(lock$packages), names(installed))) {
    want <- lock$packages[[p]]; have <- installed[[p]]
    if (!identical(want, have)) {
      problems <- c(problems, sprintf("%s: installed %s, lock %s",
                                      p, if (is.null(have)) "none" else have,
                                      if (is.null(want)) "none" else want))
    }
  }
  if (length(problems)) {
    stop(paste(c("R library does not match the lock:", problems), collapse = "\n  "))
  }
  cat(sprintf("R library matches %s (%d packages)\n", lock_path, length(installed)))
}
