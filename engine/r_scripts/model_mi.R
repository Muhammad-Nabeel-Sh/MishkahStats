# Statistics Desktop - multiple imputation for the model builder.
#
# With missing = "mi", .ms_build keeps rows whose response (and weight, exposure,
# survival status, grouping variables) is observed and leaves missing factors and
# covariates as NA. Here those are imputed m times by chained equations (mice:
# predictive mean matching for numbers, logistic or multinomial regression for
# factors) with the response in the imputation model, the model is fitted to each
# completed data set, and the fits are combined:
#   * coefficients by Rubin's rules, with Barnard & Rubin's (1999) df, as mice::pool;
#   * each term, and all terms together, by the D1 multivariate Wald test
#     (Li, Raghunathan & Rubin 1991; Reiter 2007 small-sample df) via mitml.
# Rows with a missing response are not imputed: they add nothing to the fit once
# the predictors are imputed with the response in the model (von Hippel 2007).

.mi_settings <- function(params) {
  m <- suppressWarnings(as.integer(.num(params[["imputations"]], 20)))
  if (is.na(m) || m < 2L || m > 200L) stop("the number of imputations must be between 2 and 200", call. = FALSE)
  maxit <- suppressWarnings(as.integer(.num(params[["mi_iterations"]], 10)))
  if (is.na(maxit) || maxit < 1L || maxit > 200L) stop("the imputation iterations must be between 1 and 200", call. = FALSE)
  seed <- suppressWarnings(as.integer(.num(params[["mi_seed"]], 1)))
  if (is.na(seed)) stop("the imputation seed must be a whole number", call. = FALSE)
  list(m = m, maxit = maxit, seed = seed)
}

# m completed copies of spec$d. `aux` adds columns used only to predict
# (a survival model's cumulative hazard); `exclude` keeps columns out of the
# imputation model (survival time, cluster ids) while leaving them in the data.
.mi_impute <- function(spec, settings, aux = NULL, exclude = character(0)) {
  .need("mice")
  d <- spec$d
  imp_data <- d[, setdiff(names(d), exclude), drop = FALSE]
  if (!is.null(aux)) imp_data <- cbind(imp_data, as.data.frame(aux))
  method <- mice::make.method(imp_data)
  method[!names(method) %in% spec$imputable] <- ""
  predictors <- mice::make.predictorMatrix(imp_data)
  notes <- character(0)
  imp <- withCallingHandlers(
    tryCatch(
      mice::mice(imp_data, m = settings$m, maxit = settings$maxit, seed = settings$seed, method = method,
                 predictorMatrix = predictors, printFlag = FALSE),
      error = function(e) stop(sprintf("the imputation failed: %s", conditionMessage(e)), call. = FALSE)),
    warning = function(w) {
      notes <<- union(notes, conditionMessage(w))
      invokeRestart("muffleWarning")
    })
  completed <- lapply(seq_len(settings$m), function(i) {
    ci <- mice::complete(imp, i)
    out <- d
    for (nm in intersect(spec$imputable, names(ci))) out[[nm]] <- ci[[nm]]
    out
  })
  left <- spec$imputable[vapply(spec$imputable, function(nm) anyNA(completed[[1L]][[nm]]), logical(1L))]
  if (length(left)) {
    stop(sprintf("the imputation left values of '%s' missing, usually because it is collinear with other variables",
                 .ms_display(left[[1L]], spec)), call. = FALSE)
  }
  logged <- imp$loggedEvents
  if (!is.null(logged) && nrow(logged)) {
    dropped <- unique(as.character(logged$out[nzchar(as.character(logged$out))]))
    if (length(dropped)) {
      notes <- c(notes, sprintf("mice left out of some imputation models, as collinear or constant: %s.",
                                paste(.ms_display(dropped, spec), collapse = ", ")))
    }
  }
  used <- method[nzchar(method)]
  list(data = completed, notes = notes,
       methods = list(variable = .ms_display(names(used), spec), method = unname(used),
                      n_missing = unname(vapply(names(used), function(nm) sum(is.na(d[[nm]])), integer(1L)))),
       n_incomplete_rows = sum(!stats::complete.cases(d[, spec$imputable, drop = FALSE])))
}

# Rubin's rules with Barnard & Rubin's df, as mice::pool computes them.
.mi_rubin <- function(Q, U, dfcom, alpha) {
  m <- nrow(Q)
  qbar <- colMeans(Q)
  ubar <- Reduce(`+`, U) / m
  b <- apply(Q, 2L, stats::var)
  u <- diag(ubar)
  t <- u + (1 + 1 / m) * b
  riv <- (1 + 1 / m) * b / u
  lambda <- (1 + 1 / m) * b / t
  lambda[lambda < 1e-04] <- 1e-04
  dfold <- (m - 1) / lambda^2
  df <- if (is.finite(dfcom)) {
    dfobs <- (dfcom + 1) / (dfcom + 3) * dfcom * (1 - lambda)
    dfold * dfobs / (dfold + dfobs)
  } else {
    dfold
  }
  fmi <- (riv + 2 / (df + 3)) / (riv + 1)
  se <- sqrt(t)
  stat <- qbar / se
  q <- stats::qt(1 - alpha / 2, df)
  list(b = unname(qbar), se = unname(se), df = unname(df), stat = unname(stat),
       p = unname(2 * stats::pt(abs(stat), df, lower.tail = FALSE)),
       low = unname(qbar - q * se), high = unname(qbar + q * se),
       within = unname(u), between = unname(b), riv = unname(riv), lambda = unname(lambda), fmi = unname(fmi))
}

# D1 tests that a term's coefficients are all zero, from each fit's estimates and
# covariance; `assign` maps coefficients to terms (0 for the intercept).
# A one-coefficient term is Rubin's t test squared, with Barnard & Rubin's df.
# Reiter's small-sample df is undefined when k(m - 1) <= 4, so it then falls
# back to Li et al.'s large-sample df.
.mi_term_tests <- function(Q, U, assign, term_labels, dfcom, spec) {
  .need("mitml")
  p <- ncol(Q)
  m <- nrow(Q)
  safe <- sprintf("b%d", seq_len(p))
  qhat <- t(Q)
  rownames(qhat) <- safe
  uhat <- simplify2array(U)
  dimnames(uhat) <- list(safe, safe, NULL)
  rubin <- .mi_rubin(Q, U, dfcom, 0.05)
  one <- function(cols) {
    if (length(cols) == 1L) {
      j <- cols[[1L]]
      return(list(f = rubin$stat[[j]]^2, df1 = 1, df2 = rubin$df[[j]], p = rubin$p[[j]], riv = rubin$riv[[j]]))
    }
    df_com <- if (is.finite(dfcom) && length(cols) * (m - 1L) > 4L) dfcom else NULL
    r <- mitml::testConstraints(qhat = qhat, uhat = uhat, constraints = safe[cols], method = "D1", df.com = df_com)
    tab <- r$test
    list(f = unname(tab[1L, "F.value"]), df1 = unname(tab[1L, "df1"]), df2 = unname(tab[1L, "df2"]),
         p = unname(tab[1L, "P(>F)"]), riv = unname(tab[1L, "RIV"]))
  }
  rows <- list()
  for (k in seq_along(term_labels)) {
    cols <- which(assign == k)
    if (length(cols)) rows[[length(rows) + 1L]] <- c(list(term = .ms_display(term_labels[[k]], spec)), one(cols))
  }
  all_cols <- which(assign > 0L)
  if (length(term_labels) > 1L && length(all_cols)) {
    rows[[length(rows) + 1L]] <- c(list(term = "All terms together"), one(all_cols))
  }
  rows
}

# Fit `fit_fn(data, coding)` to every completed data set and pool. `coef_fn` and
# `vcov_fn` read a fit; `dfcom_fn` gives its complete-data df (Inf for z tests).
# `assign_fn(data)` maps coefficients to terms when model.matrix() cannot (Cox
# models with strata or clusters among their terms).
.mi_fit_pool <- function(spec, imputed, fit_fn, coef_fn, vcov_fn, dfcom_fn, alpha, r2 = FALSE, assign_fn = NULL) {
  fit_all <- function(coding) {
    lapply(seq_along(imputed$data), function(i) {
      tryCatch(fit_fn(imputed$data[[i]], coding), error = function(e) {
        stop(sprintf("the model could not be fitted to imputed data set %d: %s", i, conditionMessage(e)), call. = FALSE)
      })
    })
  }
  extract <- function(fits) {
    Q <- do.call(rbind, lapply(fits, coef_fn))
    if (anyNA(Q)) {
      bad <- colnames(Q)[colSums(is.na(Q)) > 0L]
      stop(sprintf("%s cannot be estimated in at least one imputed data set (aliased); simplify the model terms",
                   .ms_display(bad[[1L]], spec)), call. = FALSE)
    }
    list(Q = Q, U = lapply(fits, vcov_fn))
  }
  fits <- fit_all(spec$contrasts)
  fits_ss <- fit_all(spec$sum_contrasts)
  a <- extract(fits)
  a_ss <- extract(fits_ss)
  dfcom <- dfcom_fn(fits[[1L]])
  pooled <- .mi_rubin(a$Q, a$U, dfcom, alpha)
  labels <- colnames(a$Q)
  labels[labels == "(Intercept)"] <- "Intercept"
  if (is.null(assign_fn)) {
    assign <- attr(stats::model.matrix(fits_ss[[1L]]), "assign")
    term_labels <- attr(stats::terms(fits_ss[[1L]]), "term.labels")
  } else {
    a_info <- assign_fn(imputed$data[[1L]])
    assign <- a_info$assign
    term_labels <- a_info$term_labels
  }
  if (length(assign) != ncol(a_ss$Q)) stop("internal error: coefficients and terms do not line up", call. = FALSE)
  out <- list(coefficients = c(list(term = .ms_display(labels, spec)), pooled),
              tests = .mi_term_tests(a_ss$Q, a_ss$U, assign, term_labels, dfcom, spec),
              dfcom = if (is.finite(dfcom)) dfcom else NULL)
  if (r2) {
    .need("mice")
    out$r2 <- as.list(mice::pool.r.squared(mice::as.mira(fits))[1L, ])
    out$adj_r2 <- as.list(mice::pool.r.squared(mice::as.mira(fits), adjusted = TRUE)[1L, ])
  }
  out$fits <- fits
  out$draws <- a
  out
}

# The part of a result every family shares; `extra` adds family-specific notes.
.mi_result <- function(spec, settings, imputed, pooled, params) {
  ignored <- c(
    if (nzchar(trimws(as.character(params[["emm"]] %||% "")))) "marginal means and pairwise comparisons",
    if (!is.null(spec$blocks)) "hierarchical blocks",
    if (any(vapply(grep("^save_", names(params), value = TRUE), function(k) isTRUE(params[[k]]), logical(1L)))) "saved columns"
  )
  interactions <- any(grepl(":", spec$labels, fixed = TRUE))
  out <- list(m = settings$m, maxit = settings$maxit, seed = settings$seed, methods = imputed$methods,
              n_incomplete_rows = imputed$n_incomplete_rows, notes = imputed$notes,
              coefficients = pooled$coefficients, tests = pooled$tests, dfcom = pooled$dfcom,
              ignored = ignored, interactions = interactions, r2 = pooled$r2, adj_r2 = pooled$adj_r2)
  if (isTRUE(params[["mi_return_draws"]])) {
    out$draws <- list(q = unname(pooled$draws$Q), u = lapply(pooled$draws$U, unname))
  }
  out
}
