# Statistics Desktop — persistent R worker.
#
# Loads the dispatcher and every domain file once, then serves requests until
# stdin closes. Protocol (one JSON document per line, UTF-8):
#
#   engine -> worker   {"action": "...", "params": {...}}\n
#   worker -> engine   \x1eSDREADY\n                       once, after start-up
#                      \x1eSDRESP <envelope JSON>\n          one per request
#
# The \x1e prefix lets the engine skip anything else a package prints to
# stdout. Between requests the worker restores options(), closes graphics
# devices and clears the RNG state, so a request sees the same environment a
# fresh `Rscript dispatch.R` would. The engine recycles workers after a fixed
# number of requests to bound anything that still leaks (memory, globals).

local({
  args <- commandArgs(trailingOnly = FALSE)
  file_arg <- grep("^--file=", args, value = TRUE)
  here <- dirname(normalizePath(sub("^--file=", "", file_arg[[1]]), mustWork = FALSE))
  # dispatch.R only auto-reads stdin when it is the --file itself, so sourcing
  # it here just defines the registry, helpers and dispatch_action().
  sys.source(file.path(here, "dispatch.R"), envir = globalenv())
})

.worker_reset <- function() {
  options(.worker_options)
  grDevices::graphics.off()
  if (exists(".Random.seed", envir = globalenv(), inherits = FALSE)) {
    rm(".Random.seed", envir = globalenv())
  }
  extra <- setdiff(ls(globalenv(), all.names = TRUE), .worker_globals)
  if (length(extra)) rm(list = extra, envir = globalenv())
}

.worker_send <- function(prefix, body = NULL) {
  cat("\x1e", prefix, if (!is.null(body)) " ", body, "\n", sep = "")
  flush(stdout())
}

.worker_loop <- function() {
  con <- file("stdin", open = "r", encoding = "UTF-8")
  on.exit(close(con))
  .worker_send("SDREADY")
  repeat {
    line <- readLines(con, n = 1L, warn = FALSE)
    if (!length(line)) break
    if (!nzchar(line)) next
    envelope <- tryCatch({
      payload <- jsonlite::fromJSON(line, simplifyVector = FALSE)
      .pack_large_vectors(dispatch_action(payload$action, payload$params))
    }, error = function(e) {
      list(ok = FALSE, action = NA, errors = list(conditionMessage(e)), warnings = list())
    })
    body <- tryCatch(
      jsonlite::toJSON(envelope, auto_unbox = TRUE, null = "null", na = "null", digits = NA),
      error = function(e) jsonlite::toJSON(
        list(ok = FALSE, action = NA, errors = list(paste("could not encode result:", conditionMessage(e)))),
        auto_unbox = TRUE
      )
    )
    .worker_send("SDRESP", gsub("\n", " ", body, fixed = TRUE))
    .worker_reset()
  }
}

# Snapshot the clean state last, so the worker's own functions are part of it.
.worker_options <- options()
.worker_globals <- c(ls(globalenv(), all.names = TRUE), ".worker_options", ".worker_globals")
.worker_loop()
