# Mishkah Stats — R action dispatcher.
#
# Reads a JSON request from stdin:  {"action": "...", "params": {...}}
# Writes a JSON envelope to stdout: {"ok": bool, "action": "...", "result": ...,
#                                    "warnings": [...], "errors": [...], "session": {...}}
#
# Domain handlers live in sibling ``*.R`` files and register themselves with
# ``.register_actions(list(name = function(params) ...))``. Every file in this
# directory except ``dispatch.R`` is auto-sourced, so adding a domain is one
# new file. Packages are loaded lazily so ``ping``/``version``/``packages``
# work even when the bundled library is incomplete.

suppressWarnings(suppressMessages({
  if (!requireNamespace("jsonlite", quietly = TRUE)) {
    stop("Package 'jsonlite' is required to run the Mishkah Stats R bridge.")
  }
}))

.script_dir <- local({
  # A script that sources this file from elsewhere names the app's R folder.
  given <- getOption("mishkah.r_scripts", getOption("statsdesktop.r_scripts"))  # old name still read
  if (!is.null(given)) return(normalizePath(given, mustWork = TRUE))
  args <- commandArgs(trailingOnly = FALSE)
  file_arg <- grep("^--file=", args, value = TRUE)
  if (length(file_arg)) {
    dirname(normalizePath(sub("^--file=", "", file_arg[[1]]), mustWork = FALSE))
  } else {
    getwd()
  }
})

# ── shared helpers (available to every domain file) ─────────────────────────

`%||%` <- function(a, b) if (is.null(a)) b else a

.need <- function(pkg) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    stop(sprintf(
      "R package '%s' is not installed in the bundled runtime. See engine/r/manifest.json.",
      pkg
    ))
  }
}

# Seed R's generator from the "seed" option (default 20261009, the app's usual
# seed) so bootstrap and posterior draws repeat exactly; returns the seed so
# the output can report it.
.use_seed <- function(params, default = 20261009L) {
  seed <- suppressWarnings(as.integer(.num(params[["seed"]], default)))
  if (is.na(seed)) stop("the random seed must be a whole number", call. = FALSE)
  set.seed(seed)
  seed
}

.num <- function(x, default) {
  if (is.null(x) || length(x) == 0) return(default)
  v <- suppressWarnings(as.numeric(x[[1]]))
  if (is.na(v)) default else v
}

.numvec <- function(x) {
  x <- .as_column(x)
  if (is.null(x)) return(NULL)
  suppressWarnings(as.numeric(x))
}

# Coerce a JSON column (list of scalars, possibly containing null) into a
# vector that preserves length (null -> NA). Plain vectors pass through.
.as_column <- function(v) {
  if (is.null(v)) return(NULL)
  if (!is.list(v)) return(v)
  n <- length(v)
  if (n == 0) return(v)
  out <- vector("list", n)
  for (i in seq_len(n)) {
    xi <- v[[i]]
    out[[i]] <- if (is.null(xi) || length(xi) == 0) NA else xi[[1]]
  }
  is_na <- vapply(out, function(x) length(x) == 1 && is.na(x), logical(1))
  non_na <- out[!is_na]
  if (length(non_na) > 0 && all(vapply(non_na, is.numeric, logical(1)))) {
    return(vapply(out, function(x) if (length(x) == 1 && is.na(x)) NA_real_ else as.numeric(x), numeric(1)))
  }
  vapply(out, function(x) if (length(x) == 1 && is.na(x)) NA_character_ else as.character(x), character(1))
}

# A two-category outcome coded 0/1 (NA kept), whether the column holds numbers
# (0/1, 1/2, ...) or text ("Yes"/"No"). Levels sort numerically for numeric
# columns and in C-locale order otherwise, so the event (the second level) is
# the same one the Python implementations pick with np.unique(...)[1].
.binary_outcome <- function(v, what = "the outcome") {
  v <- .as_column(v)
  if (is.null(v) || !length(v)) stop(sprintf("select %s", what))
  ok <- !is.na(v)
  lv <- if (is.numeric(v)) sort(unique(v[ok])) else sort(unique(as.character(v[ok])), method = "radix")
  if (length(lv) != 2) {
    stop(sprintf("%s must have exactly two categories (found %d)", what, length(lv)))
  }
  y <- rep(NA_real_, length(v))
  y[ok] <- as.numeric(as.character(v[ok]) == as.character(lv[[2]]))
  list(y = y, levels = lv)
}

.colvec <- function(data, name, default = NULL) {
  if (is.null(data)) return(default)
  v <- .as_column(data[[name]])
  if (is.null(v)) return(default)
  v
}

.safe <- function(x) {
  if (is.null(x) || length(x) == 0) return(NA_real_)
  v <- suppressWarnings(as.numeric(x))
  if (length(v) == 0) return(NA_real_)
  v[[1]]
}

.safe_vec <- function(x) {
  if (is.null(x) || length(x) == 0) return(numeric(0))
  suppressWarnings(as.numeric(unlist(x, use.names = FALSE)))
}

# Role → selected column name(s) for R-backed tests registered via r_runner.
.role_names <- function(params, role) {
  r <- params[["roles"]][[role]]
  if (is.null(r)) return(character(0))
  unlist(r, use.names = FALSE)
}

# A dataset column keyed by role (single-role inputs).
.vec <- function(params, role) {
  .as_column(params[["data"]][[role]])
}

# A data.frame of the named columns present in params[["data."]]
.frame_of <- function(params, names) {
  data <- params[["data"]]
  cols <- list()
  for (n in names) {
    v <- .as_column(data[[n]])
    if (is.null(v)) next
    cols[[n]] <- v
  }
  if (!length(cols)) return(data.frame())
  as.data.frame(cols, stringsAsFactors = FALSE, check.names = FALSE)
}

# Column names come from the dataset, which may be someone else's, and R evaluates
# the formulas built from them. Every column reaches a formula through .bq(), so
# no name can leave its quotes. Refused rather than escaped: packages deparse and
# re-read formulas internally, which could undo an escape.
.bq <- function(names) {
  names <- as.character(names)
  bad <- grepl("[`\\\\]", names)
  if (any(bad)) {
    stop(sprintf(paste0("the column name '%s' contains a backtick or backslash, ",
                        "which a model formula cannot use. Rename the column."),
                 names[bad][[1L]]), call. = FALSE)
  }
  sprintf("`%s`", names)
}

# `response` is a column name, or a quoted call for a fixed left-hand side such as
# quote(Surv(.time, .status)); it is never text to be read as code.
.mk_formula <- function(response, preds) {
  rhs <- if (length(preds)) paste(.bq(preds), collapse = " + ") else "1"
  lhs <- if (is.language(response)) paste(deparse(response), collapse = " ") else .bq(response)
  f <- stats::as.formula(paste(lhs, "~", rhs))
  environment(f) <- parent.frame()
  f
}

# Some packages read names back out of a formula without quoting them, which would run
# a column called file.create("x") however it was quoted. Those fits get internal names
# instead (.v1., .v2., as in model_spec.R), mapped back for display.
.internal_names <- function(names) {
  stats::setNames(sprintf(".v%d.", seq_along(names)), names)
}

.restore_names <- function(x, map) {
  hits <- gregexpr("\\.v[0-9]+\\.", x)
  regmatches(x, hits) <- lapply(regmatches(x, hits), function(tokens) {
    known <- match(tokens, map)
    ifelse(is.na(known), tokens, names(map)[known])
  })
  x
}

.with_names_in_errors <- function(map, expr) {
  tryCatch(expr, error = function(e) stop(.restore_names(conditionMessage(e), map), call. = FALSE))
}

# ── action registry (populated by domain files) ─────────────────────────────

R_ACTIONS <- new.env(parent = emptyenv())

.register_actions <- function(actions) {
  stopifnot(is.list(actions), !is.null(names(actions)))
  for (nm in names(actions)) {
    assign(nm, actions[[nm]], envir = R_ACTIONS)
  }
  invisible(NULL)
}

.registered_actions <- function() {
  sort(ls(envir = R_ACTIONS))
}

# Auto-source every domain file (alphabetical), skipping the dispatcher and
# the persistent worker entrypoint.
.domain_files <- function() {
  files <- list.files(.script_dir, pattern = "\\.R$", full.names = TRUE)
  files[!basename(files) %in% c("dispatch.R", "worker.R")]
}

for (.domain_file in .domain_files()) {
  source(.domain_file, local = FALSE)
}

# ── envelope ────────────────────────────────────────────────────────────────

.as_envelope <- function(action, expr) {
  warnings <- character(0)
  session <- list(
    r_version = as.character(getRversion()),
    platform = R.version$platform,
    packages = .installed_versions()
  )
  result <- tryCatch(
    withCallingHandlers(
      expr,
      warning = function(w) {
        warnings <<- c(warnings, conditionMessage(w))
        invokeRestart("muffleWarning")
      }
    ),
    error = function(e) {
      structure(list(message = conditionMessage(e)), class = "r_action_error")
    }
  )
  if (inherits(result, "r_action_error")) {
    list(
      ok = FALSE, action = action,
      errors = list(result$message),
      warnings = warnings, session = session
    )
  } else {
    list(
      ok = TRUE, action = action, result = result,
      warnings = warnings, session = session
    )
  }
}

# installed.packages() scans every library folder, so the answer is computed
# once per R process (the bundled library is read-only).
.installed_versions_cache <- NULL

.installed_versions <- function() {
  if (is.null(.installed_versions_cache)) {
    .installed_versions_cache <<- .scan_installed_versions()
  }
  .installed_versions_cache
}

.scan_installed_versions <- function() {
  wanted <- c(
    "jsonlite", "metafor", "meta", "netmeta", "mada",
    "dosresmeta", "robvis", "clubSandwich",
    "estmeansd", "metadat", "sessioninfo",
    # Later-phase domains (present only when the bundle includes them).
    "survival", "survminer", "cmprsk", "riskRegression", "survRM2",
    "timeROC", "rms", "glmnet", "dcurves", "pROC", "prodlim",
    "lme4", "nlme", "glmmTMB", "geepack", "ordinal", "emmeans",
    "performance", "DHARMa", "mice", "naniar", "broom.mixed",
    "psych", "lavaan", "semTools", "mirt", "ltm", "eRm", "difR", "lordif",
    "MatchIt", "WeightIt", "cobalt", "survey", "sandwich", "lmtest",
    "mediation", "CMAverse", "dagitty", "ggdag", "estimatr",
    "rpact", "gsDesign", "Superpower", "simr", "pmsampsize", "pmvalsampsize",
    "clusterPower", "WebPower", "powerSurvEpi", "samplesizeCMH", "swdpwr",
    "BayesFactor", "hypergeo", "elliptic", "contfrac", "deSolve",
    # Extended nonparametrics / association / agreement / equivalence / trend.
    "SHT", "PMCMRplus", "onewaytests", "kSamples", "DescTools", "polycor",
    "randtests", "trend", "tseries", "circular", "irrCAC", "irr", "TOSTER",
    "Hotelling", "coin", "lawstat", "Exact", "BWStest", "SuppDists", "nortest",
    "twosamples", "NSM3",
    # Correlation, regression & diagnostics migrations.
    "ppcor", "energy", "gsl", "quantreg", "betareg", "pscl", "AER",
    "robustbase", "lmtest", "strucchange", "outliers", "EnvStats", "fBasics",
    "moments", "goftest", "nnet", "Barnard", "exact2x2", "tidyr",
    "gtsummary", "gt", "flextable", "officer",
    "rmarkdown", "knitr", "patchwork", "ggpubr", "broom", "broom.helpers",
    "lmerTest", "pbkrtest", "car", "mmrm",
    "marginaleffects", "effectsize", "interactions",
    "psych", "lavaan", "semTools", "mirt", "ltm", "eRm",
    "difR", "lordif", "GPArotation", "semPlot",
    "MatchIt", "WeightIt", "cobalt", "mediation", "causalweight",
    "dagitty", "ggdag", "estimatr", "survey", "sandwich"
  )
  ip <- tryCatch(utils::installed.packages()[, "Version", drop = TRUE],
                 error = function(e) character(0))
  out <- list()
  for (nm in wanted) {
    if (nm %in% names(ip) && !is.na(ip[[nm]])) {
      out[[nm]] <- unname(as.character(ip[[nm]]))
    }
  }
  out
}

# ── dispatch ────────────────────────────────────────────────────────────────

.builtin_action <- function(action, params = list()) {
  switch(
    action,
    ping = list(pong = TRUE, r = as.character(getRversion())),
    # Diagnostics: a computation of known length (capped at 60 s), used by the
    # tests that cancel a running job.
    sleep = {
      Sys.sleep(min(max(.num(params[["seconds"]], 1), 0), 60))
      list(slept = TRUE)
    },
    version = list(version = as.character(getRversion())),
    session = list(
      r_version = as.character(getRversion()),
      platform = R.version$platform,
      packages = .installed_versions()
    ),
    packages = list(packages = .installed_versions()),
    actions = list(actions = .registered_actions()),
    NULL
  )
}

.handler <- function(action, params) {
  builtin <- .builtin_action(action, params)
  if (!is.null(builtin)) return(builtin)
  if (!exists(action, envir = R_ACTIONS, inherits = FALSE)) {
    return(list(.error = sprintf(
      "unknown action: %s (registered: %s)",
      action, paste(.registered_actions(), collapse = ", ")
    )))
  }
  fn <- get(action, envir = R_ACTIONS)
  fn(params)
}

# Large dataset columns arrive as binary blocks in a temporary file written by
# r_bridge._pack_columns: 8-byte little-endian doubles ("f64") or 4-byte level
# codes plus the level list ("codes", -1 = missing). Rebuild them as ordinary
# vectors in params[["data"]], in the original column order, so handlers see the
# same values the JSON path would give them.
.decode_binary_columns <- function(params) {
  spec <- params[["data_binary"]]
  if (is.null(spec)) return(params)
  con <- file(spec$path, open = "rb")
  on.exit(close(con), add = TRUE)
  cache <- new.env(parent = emptyenv())
  read_block <- function(i) {
    key <- as.character(i)
    if (!is.null(cache[[key]])) return(cache[[key]])
    b <- spec$blocks[[i]]
    n <- as.integer(b$length)
    seek(con, where = as.numeric(b$offset), origin = "start")
    v <- if (identical(b$kind, "f64")) {
      x <- readBin(con, what = "double", n = n, size = 8, endian = "little")
      x[is.nan(x)] <- NA_real_
      x
    } else {
      codes <- readBin(con, what = "integer", n = n, size = 4, endian = "little")
      lv <- vapply(b$levels, as.character, character(1))
      out <- rep(NA_character_, n)
      ok <- codes >= 0L
      out[ok] <- lv[codes[ok] + 1L]
      out
    }
    if (length(v) != n) stop("binary column data is truncated")
    assign(key, v, envir = cache)
    v
  }
  data <- if (is.null(params[["data"]])) list() else params[["data"]]
  for (col in spec$columns) {
    data[[col$key]] <- read_block(as.integer(col$block) + 1L)  # 0-based in Python
  }
  order <- vapply(spec$order, as.character, character(1))
  params[["data"]] <- data[order[order %in% names(data)]]
  params[["data_binary"]] <- NULL
  params
}

# Large numeric results (raw values for plots, fitted values, ...) go back as
# binary blocks in a temporary file instead of JSON: writing 1M doubles as JSON
# takes R ~5 s, writeBin 0.01 s. Only plain double vectors are converted
# (integers, factors, dates, matrices and data frames keep their JSON form);
# r_bridge._unpack_result_vectors restores them, NA -> None as with JSON.
.BINARY_RESULT_MIN <- 2000L

.pack_large_vectors <- function(envelope) {
  if (!isTRUE(envelope$ok) || is.null(envelope$result)) return(envelope)
  path <- NULL
  con <- NULL
  offset <- 0
  walk <- function(x) {
    if (is.double(x) && is.null(dim(x)) && !is.object(x) && length(x) >= .BINARY_RESULT_MIN) {
      if (is.null(con)) {
        path <<- tempfile("sd-result-", fileext = ".bin")
        con <<- file(path, open = "wb")
      }
      writeBin(as.vector(x), con, size = 8, endian = "little")
      marker <- list(`__sd_binary__` = list(offset = offset, length = length(x)))
      offset <<- offset + 8 * length(x)
      return(marker)
    }
    if (is.list(x) && !is.data.frame(x) && !is.object(x)) {
      for (i in seq_along(x)) x[i] <- list(walk(x[[i]]))
    }
    x
  }
  envelope$result <- walk(envelope$result)
  if (!is.null(con)) {
    close(con)
    envelope$binary_path <- normalizePath(path, winslash = "/")
  }
  envelope
}

dispatch_action <- function(action, params) {
  if (!is.null(params) && !is.list(params)) params <- as.list(params)
  # Some packages (performance, lme4, ...) print messages to stdout, which
  # would corrupt the JSON envelope. Capture and discard stray stdout.
  envelope <- NULL
  utils::capture.output(
    envelope <- .as_envelope(action, .handler(action, .decode_binary_columns(params)))
  )
  envelope
}

# ── stdout entrypoint ───────────────────────────────────────────────────────

dispatch_stdin_entry <- function() {
  input <- paste(readLines(file("stdin"), warn = FALSE), collapse = "\n")
  if (!nzchar(input)) {
    cat(jsonlite::toJSON(
      list(ok = FALSE, action = NA, errors = list("empty request")),
      auto_unbox = TRUE, null = "null", na = "null"
    ))
    return(invisible(NULL))
  }
  payload <- jsonlite::fromJSON(input, simplifyVector = FALSE)
  envelope <- .pack_large_vectors(dispatch_action(payload$action, payload$params))
  cat(jsonlite::toJSON(
    envelope,
    auto_unbox = TRUE, null = "null", na = "null", digits = NA
  ))
}

# Auto-read stdin only when run directly as this file (not when sourced by a
# generated reproducible script or by test code).
.direct_run <- local({
  args <- commandArgs(trailingOnly = FALSE)
  fa <- grep("^--file=", args, value = TRUE)
  length(fa) > 0 && basename(sub("^--file=", "", fa[[1]])) == "dispatch.R"
})

if (.direct_run) {
  dispatch_stdin_entry()
}
