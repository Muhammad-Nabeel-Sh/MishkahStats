# Statistics Desktop — R action dispatcher.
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
    stop("Package 'jsonlite' is required to run the Statistics Desktop R bridge.")
  }
}))

.script_dir <- local({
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

.num <- function(x, default) {
  if (is.null(x) || length(x) == 0) return(default)
  v <- suppressWarnings(as.numeric(x[[1]]))
  if (is.na(v)) default else v
}

.numvec <- function(x) {
  if (is.null(x) || length(x) == 0) return(NULL)
  suppressWarnings(as.numeric(unlist(x, use.names = FALSE)))
}

.colvec <- function(data, name, default = NULL) {
  if (is.null(data)) return(default)
  v <- data[[name]]
  if (is.null(v)) return(default)
  unlist(v, use.names = FALSE)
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
  r <- params$roles[[role]]
  if (is.null(r)) return(character(0))
  unlist(r, use.names = FALSE)
}

# A dataset column keyed by role (single-role inputs).
.vec <- function(params, role) {
  v <- params$data[[role]]
  if (is.null(v)) return(NULL)
  unlist(v, use.names = FALSE)
}

# A data.frame of the named columns present in params$data.
.frame_of <- function(params, names) {
  data <- params$data
  cols <- list()
  for (n in names) {
    v <- data[[n]]
    if (is.null(v)) next
    cols[[n]] <- unlist(v, use.names = FALSE)
  }
  if (!length(cols)) return(data.frame())
  as.data.frame(cols, stringsAsFactors = FALSE, check.names = FALSE)
}

.mk_formula <- function(response, preds) {
  rhs <- if (length(preds)) paste(sprintf("`%s`", preds), collapse = " + ") else "1"
  f <- stats::as.formula(paste(response, "~", rhs))
  environment(f) <- parent.frame()
  f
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

# Auto-source every domain file (alphabetical), skipping the dispatcher.
.domain_files <- function() {
  files <- list.files(.script_dir, pattern = "\\.R$", full.names = TRUE)
  files[basename(files) != "dispatch.R"]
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

.installed_versions <- function() {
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
    "rpact", "gsDesign", "Superpower", "simr", "pmsampsize",
    "clusterPower", "WebPower", "powerSurvEpi", "samplesizeCMH",
    "gtsummary", "tableone", "gt", "flextable", "officer",
    "rmarkdown", "knitr", "patchwork", "ggpubr", "broom"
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

.builtin_action <- function(action) {
  switch(
    action,
    ping = list(pong = TRUE, r = as.character(getRversion())),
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
  builtin <- .builtin_action(action)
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

dispatch_action <- function(action, params) {
  if (!is.null(params) && !is.list(params)) params <- as.list(params)
  .as_envelope(action, .handler(action, params))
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
  envelope <- dispatch_action(payload$action, payload$params)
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
