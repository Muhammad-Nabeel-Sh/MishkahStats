# Mishkah Stats — user scripting (R console).
#
# Registers a single ``run_script`` action that evaluates user R source in an
# environment with a small SDK, collecting result blocks that the Python runner
# renders through the same contract as Python scripts (results.py blocks).
#
# Params: { source, data_path, datasets: {name: path}, dataset_name,
#           case_settings, save_dir, tmp_dir, seed }
#
# Figures: ggplot objects via ``sd_figure()``; base graphics via
# ``sd_plot({ ... })``. Both render to PNG (base64 -> an "image" block), since
# the bundle ships ggplot2 but not the R plotly package.

.register_actions(list(
  run_script = function(params) {
    source <- as.character(params[["source"]] %||% "")
    save_dir <- as.character(params[["save_dir"]] %||% tempdir())
    seed <- params[["seed"]]

    state <- new.env(parent = emptyenv())
    state$blocks <- list()
    state$saved <- list()
    state$stdout <- ""

    add <- function(block) state$blocks[[length(state$blocks) + 1L]] <- block

    # ── SDK ──────────────────────────────────────────────────────────────
    sd_text <- function(x) add(list(type = "text", content = paste(x, collapse = "\n")))
    sd_info <- function(x) add(list(type = "info", content = paste(x, collapse = "\n")))
    sd_success <- function(x) add(list(type = "success", content = paste(x, collapse = "\n")))
    sd_warning <- function(x) add(list(type = "warning", content = paste(x, collapse = "\n")))
    sd_error <- function(x) add(list(type = "error", content = paste(x, collapse = "\n")))

    sd_table <- function(x, title = "Table") {
      if (is.data.frame(x)) {
        df <- x
      } else if (is.matrix(x)) {
        df <- as.data.frame(x, stringsAsFactors = FALSE)
      } else if (is.list(x) && !is.null(names(x))) {
        df <- as.data.frame(x, stringsAsFactors = FALSE)
      } else {
        df <- data.frame(value = x, stringsAsFactors = FALSE)
      }
      cols <- lapply(names(df), function(nm) {
        v <- df[[nm]]
        if (is.integer(v)) {
          list(name = nm, type = "int")
        } else if (is.numeric(v)) {
          fmt <- if (grepl("^p", nm, ignore.case = TRUE)) ".4f" else ".3f"
          list(name = nm, type = "float", format = fmt)
        } else {
          list(name = nm, type = "str")
        }
      })
      rows <- lapply(seq_len(nrow(df)), function(i) {
        lapply(seq_along(df), function(j) {
          v <- df[[j]][i]
          if (length(v) == 0 || is.na(v)) {
            NULL
          } else if (is.numeric(v)) {
            unname(v)
          } else {
            as.character(v)
          }
        })
      })
      add(list(type = "table", title = title, columns = cols, data = rows,
               footnote = NULL, style = "apa"))
      invisible(NULL)
    }

    sd_figure <- function(plot, title = "Figure", width = 800, height = 500) {
      if (!inherits(plot, "ggplot")) {
        stop("sd_figure() expects a ggplot object; use sd_plot({ ... }) for base graphics.")
      }
      .need("ggplot2")
      f <- tempfile(fileext = ".png")
      ggplot2::ggsave(f, plot = plot, width = width / 110, height = height / 110, dpi = 110)
      b64 <- jsonlite::base64_enc(readBin(f, "raw", n = file.info(f)$size))
      unlink(f)
      add(list(type = "image", title = title, base64 = b64, mime = "image/png"))
      invisible(NULL)
    }

    sd_plot <- function(code, title = "Figure", width = 800, height = 500) {
      f <- tempfile(fileext = ".png")
      grDevices::png(f, width = width, height = height, res = 110)
      ok <- TRUE
      err <- NULL
      tryCatch(
        eval(substitute(code), envir = parent.frame()),
        error = function(e) {
          ok <<- FALSE
          err <<- conditionMessage(e)
        }
      )
      # The PNG device buffers until it is closed, so close before reading.
      if (grDevices::dev.cur() > 1) grDevices::dev.off()
      if (!ok) {
        unlink(f)
        stop(err)
      }
      b64 <- jsonlite::base64_enc(readBin(f, "raw", n = file.info(f)$size))
      unlink(f)
      add(list(type = "image", title = title, base64 = b64, mime = "image/png"))
      invisible(NULL)
    }

    sd_show <- function(x) {
      sd_text(paste(utils::capture.output(print(x)), collapse = "\n"))
    }

    sd_save <- function(name, df = NULL) {
      if (is.null(df) && exists("data", envir = parent.frame())) {
        df <- get("data", envir = parent.frame())
      }
      if (is.null(df) || !is.data.frame(df)) {
        stop("sd_save(name, df): df must be a data.frame")
      }
      dir.create(save_dir, showWarnings = FALSE, recursive = TRUE)
      safe <- gsub("[^A-Za-z0-9_]", "_", as.character(name))
      path <- file.path(save_dir, paste0(safe, ".csv"))
      utils::write.csv(df, path, row.names = FALSE)
      state$saved[[length(state$saved) + 1L]] <-
        list(name = safe, path = path, rows = nrow(df), cols = ncol(df))
      invisible(df)
    }

    # ── evaluation environment ───────────────────────────────────────────
    env <- new.env(parent = globalenv())
    env$data <- NULL
    if (!is.null(params[["data_path"]]) && nzchar(as.character(params[["data_path"]]))) {
      env$data <- utils::read.csv(as.character(params[["data_path"]]),
                                  check.names = FALSE, stringsAsFactors = FALSE)
    }
    env$datasets <- list()
    if (!is.null(params[["datasets"]])) {
      for (nm in names(params[["datasets"]])) {
        env$datasets[[nm]] <- utils::read.csv(as.character(params[["datasets"]][[nm]]),
                                              check.names = FALSE,
                                              stringsAsFactors = FALSE)
      }
    }
    env$params <- params
    env$dataset_name <- params[["dataset_name"]] %||% NULL
    # Select Cases, Weight Cases, Split File and imputation of the active dataset: data holds
    # every row; case_settings$selected is Select Cases' row mask (NULL when it is off).
    env$case_settings <- params[["case_settings"]] %||% list()
    for (fn in c("sd_text", "sd_info", "sd_success", "sd_warning", "sd_error",
                 "sd_table", "sd_figure", "sd_plot", "sd_show", "sd_save")) {
      assign(fn, get(fn), envir = env)
    }

    if (!is.null(seed)) {
      try(set.seed(as.integer(seed)), silent = TRUE)
    }

    error_msg <- NULL
    tb <- NULL
    tryCatch(
      {
        state$stdout <- paste(utils::capture.output(
          eval(parse(text = source), envir = env)
        ), collapse = "\n")
      },
      error = function(e) {
        error_msg <<- conditionMessage(e)
        tb <<- paste(utils::capture.output(traceback()), collapse = "\n")
      }
    )

    list(
      blocks = state$blocks,
      saved = state$saved,
      stdout = state$stdout,
      error = error_msg,
      traceback = tb,
      session = list(language = "r", version = as.character(getRversion()))
    )
  }
))
