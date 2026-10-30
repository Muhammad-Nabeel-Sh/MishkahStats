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

# The dependency tree of the manifest's packages, resolved in the snapshot, is
# what the app needs and what the lock records. Every package in it is brought
# to the snapshot's version: missing ones are installed (which also completes
# an earlier interrupted run), and ones at another version are reinstalled.
# That includes R's recommended packages (MASS, Matrix, nlme, survival, ...),
# whose versions otherwise depend on how R itself was installed.
# Binaries on Windows and macOS; on Linux the package manager serves binaries
# through the source URL. The index also merges CRAN's "<R version>/Recommended"
# folder (MASS, Matrix, survival, ...), which holds sources only: point those
# entries back at the main index, which has them as binaries too.
pkg_type <- if (.Platform$pkgType == "source") "source" else .Platform$pkgType
index <- function(type) {
  a <- utils::available.packages(type = type)
  a[, "Repository"] <- sub("/[0-9.]+/Recommended$", "", a[, "Repository"])
  a
}
binary_index <- index(pkg_type)
available <- binary_index
# A package with no binary build in the snapshot for this platform (e.g. lordif
# on macOS) is installed from source; the snapshot pins the same version.
from_source <- character(0)
if (pkg_type != "source") {
  source_index <- index("source")
  from_source <- setdiff(rownames(source_index), rownames(binary_index))
  cols <- intersect(colnames(binary_index), colnames(source_index))
  available <- rbind(binary_index[, cols, drop = FALSE],
                     source_index[from_source, cols, drop = FALSE])
}
base_pkgs <- rownames(utils::installed.packages(priority = "base"))
tree <- unique(c(need, unlist(tools::package_dependencies(
  need, db = available, which = c("Depends", "Imports", "LinkingTo"), recursive = TRUE))))
tree <- sort(setdiff(tree, base_pkgs))
unknown <- setdiff(tree, rownames(available))
if (length(unknown)) stop(paste("not in the snapshot:", paste(unknown, collapse = ", ")))

installed_versions <- function() {
  ip <- utils::installed.packages(lib.loc = .libPaths())
  ip <- ip[!duplicated(ip[, "Package"]), , drop = FALSE]  # first hit wins, as for library()
  stats::setNames(ip[, "Version"], ip[, "Package"])
}
stale_packages <- function() {
  have <- installed_versions()
  tree[is.na(have[tree]) | have[tree] != available[tree, "Version"]]
}
# A failed download is only a warning to install.packages(), and the package
# manager occasionally redirects while it prepares a binary, so retry and then
# insist that every package is at the snapshot's version.
for (attempt in 1:3) {
  stale <- stale_packages()
  if (!length(stale)) break
  if (attempt > 1) {
    cat(sprintf("Retrying %d package(s): %s\n", length(stale), paste(stale, collapse = ", ")))
    Sys.sleep(10)
  }
  binaries <- setdiff(stale, from_source)
  sources <- intersect(stale, from_source)
  if (length(binaries)) {
    install.packages(binaries, lib = lib, dependencies = FALSE, type = pkg_type,
                     available = binary_index)
  }
  if (length(sources)) {  # after the binaries they may depend on
    cat(sprintf("No %s build in the snapshot; installing from source: %s\n",
                pkg_type, paste(sources, collapse = ", ")))
    install.packages(sources, lib = lib, dependencies = FALSE, type = "source",
                     available = source_index)
  }
}
stale <- stale_packages()
if (length(stale)) {
  stop(paste("could not install the snapshot version of:", paste(stale, collapse = ", ")))
}

# Load every needed package and report why any of them fails.
load_errors <- character(0)
for (p in need) {
  err <- tryCatch({ loadNamespace(p); NULL }, error = function(e) conditionMessage(e))
  if (!is.null(err)) load_errors <- c(load_errors, sprintf("%s: %s", p, err))
}
if (length(load_errors)) {
  stop(paste(c("packages failed to load:", load_errors), collapse = "\n  "))
}

have <- installed_versions()
installed <- as.list(have[tree])
names(installed) <- tree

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
