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

# How the imputation model carries the analysis model's interactions. Imputing
# under main effects only biases an interaction with an incomplete variable toward
# zero (von Hippel 2009; Bartlett et al. 2015). If every such interaction involves
# one completely observed factor, each of its groups is imputed separately, which
# keeps every interaction with it. Otherwise Linear and logistic models are imputed
# compatibly with the model itself (substantive-model-compatible imputation,
# Goldstein, Carpenter & Browne 2014, through jomo::jomo.lm / jomo.glm); passive
# product terms do not remove the bias, so they are not used.
.mi_interaction_plan <- function(spec, d, params, smc = NULL) {
  if (identical(as.character(params[["mi_interactions"]] %||% "auto"), "main")) return(NULL)
  ints <- grep(":", spec$labels, fixed = TRUE, value = TRUE)
  if (!length(ints)) return(NULL)
  incomplete <- spec$imputable[vapply(spec$imputable, function(t) t %in% names(d) && anyNA(d[[t]]), logical(1L))]
  parts <- lapply(strsplit(ints, ":", fixed = TRUE), trimws)
  parts <- parts[vapply(parts, function(p) any(p %in% incomplete), logical(1L))]
  if (!length(parts)) return(NULL)
  factor_tokens <- unname(unlist(spec$map[spec$factors]))
  complete_factors <- setdiff(intersect(factor_tokens, names(d)), incomplete)
  for (g in complete_factors) {
    if (all(vapply(parts, function(p) g %in% p, logical(1L)))) {
      sizes <- table(d[[g]])
      if (all(sizes >= 10L)) return(list(type = "groups", by = g))
    }
  }
  if (!is.null(smc)) return(list(type = "smc"))
  list(type = "none")
}

# Substantive-model-compatible imputation by jomo: m completed copies of spec$d.
.mi_impute_smc <- function(spec, settings, smc) {
  .need("jomo")
  d <- spec$d
  vars <- unique(c(".y.", trimws(unlist(strsplit(spec$labels, ":", fixed = TRUE)))))
  vars <- intersect(vars, names(d))
  jd <- d[, vars, drop = FALSE]
  for (nm in names(jd)) if (is.character(jd[[nm]])) jd[[nm]] <- factor(jd[[nm]])
  f <- stats::as.formula(paste(".y. ~", paste(spec$labels, collapse = " + ")))
  set.seed(settings$seed)
  nburn <- max(200L, 50L * settings$maxit)
  notes <- character(0)
  out <- withCallingHandlers(
    tryCatch(
      if (identical(smc$kind, "glm")) {
        jd[[".y."]] <- factor(jd[[".y."]])
        jomo::jomo.glm(f, data = jd, family = "binomial", nburn = nburn, nbetween = 100L,
                       nimp = settings$m, output = 0)
      } else {
        jomo::jomo.lm(f, data = jd, nburn = nburn, nbetween = 100L, nimp = settings$m, output = 0)
      },
      error = function(e) stop(sprintf("the imputation failed: %s", conditionMessage(e)), call. = FALSE)),
    message = function(m) invokeRestart("muffleMessage"),
    warning = function(w) {
      notes <<- union(notes, conditionMessage(w))
      invokeRestart("muffleWarning")
    })
  if (is.null(out)) stop("the imputation failed", call. = FALSE)
  completed <- lapply(seq_len(settings$m), function(i) {
    ci <- out[out$Imputation == i, , drop = FALSE]
    res <- d
    for (nm in intersect(spec$imputable, names(ci))) {
      v <- ci[[nm]]
      res[[nm]] <- if (is.factor(d[[nm]])) factor(as.character(v), levels = levels(d[[nm]])) else
        if (is.numeric(d[[nm]])) as.numeric(as.character(v)) else as.character(v)
    }
    res
  })
  imputed_vars <- spec$imputable[vapply(spec$imputable, function(t) anyNA(d[[t]]), logical(1L))]
  list(data = completed, notes = notes,
       methods = list(variable = .ms_display(imputed_vars, spec),
                      method = rep("smc", length(imputed_vars)),
                      n_missing = unname(vapply(imputed_vars, function(nm) sum(is.na(d[[nm]])), integer(1L)))),
       n_incomplete_rows = sum(!stats::complete.cases(d[, spec$imputable, drop = FALSE])),
       interactions = "smc")
}

# m completed copies of spec$d. `aux` adds columns used only to predict
# (a survival model's cumulative hazard); `exclude` keeps columns out of the
# imputation model (survival time, cluster ids) while leaving them in the data.
.mi_impute <- function(spec, settings, aux = NULL, exclude = character(0), shift = NULL, multilevel = NULL,
                       params = list(), smc = NULL) {
  .need("mice")
  d <- spec$d
  plan <- if (is.null(multilevel)) .mi_interaction_plan(spec, d, params, if (is.null(shift)) smc else NULL) else NULL
  if (!is.null(plan) && identical(plan$type, "groups")) {
    return(.mi_impute_by_group(spec, settings, aux, exclude, shift, plan, params))
  }
  if (!is.null(plan) && identical(plan$type, "smc")) return(.mi_impute_smc(spec, settings, smc))
  imp_data <- d[, setdiff(names(d), exclude), drop = FALSE]
  if (!is.null(aux)) imp_data <- cbind(imp_data, as.data.frame(aux))
  method <- mice::make.method(imp_data)
  method[!names(method) %in% spec$imputable] <- ""
  predictors <- mice::make.predictorMatrix(imp_data)
  if (!is.null(multilevel)) {
    # Two-level imputation (clustered data): each incomplete variable gets a
    # random intercept for the cluster, so the imputations keep the variance
    # between clusters. Continuous: Schafer & Yucel's 2l.pan; binary: 2l.bin.
    .need("pan")
    imp_data[[multilevel]] <- as.integer(factor(as.character(imp_data[[multilevel]])))
    for (tok in intersect(spec$imputable, names(imp_data))) {
      v <- imp_data[[tok]]
      if (!anyNA(v)) next
      if (is.numeric(v)) {
        method[[tok]] <- "2l.pan"
      } else if (nlevels(factor(v)) == 2L) {
        method[[tok]] <- "2l.bin"
        imp_data[[tok]] <- factor(v)
      } else {
        stop(sprintf(paste0("'%s' has more than two categories; two-level imputation is available for numeric and ",
                            "two-category variables"), .ms_display(tok, spec)), call. = FALSE)
      }
    }
    predictors[, multilevel] <- 0L
    predictors[nzchar(method), multilevel] <- -2L
    predictors[multilevel, ] <- 0L
  }
  # Delta adjustment (van Buuren 2018, section 9.2): each imputed value of one
  # variable is shifted by delta after it is drawn, inside the chained equations.
  post <- mice::make.post(imp_data)
  if (!is.null(shift)) post[[shift$token]] <- sprintf("imp[[j]][, i] <- imp[[j]][, i] + %s", format(shift$delta, digits = 17))
  notes <- character(0)
  imp <- withCallingHandlers(
    tryCatch(
      mice::mice(imp_data, m = settings$m, maxit = settings$maxit, seed = settings$seed, method = method,
                 predictorMatrix = predictors, post = post, printFlag = FALSE),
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
  list(data = completed, notes = notes, interactions = "none",
       methods = list(variable = .ms_display(names(used), spec), method = unname(used),
                      n_missing = unname(vapply(names(used), function(nm) sum(is.na(d[[nm]])), integer(1L)))),
       n_incomplete_rows = sum(!stats::complete.cases(d[, spec$imputable, drop = FALSE])))
}

# Imputation within each group of a completely observed factor: every interaction
# with that factor is then carried by the imputations. The groups' completed rows
# are put back in their original order.
.mi_impute_by_group <- function(spec, settings, aux, exclude, shift, plan, params) {
  d <- spec$d
  g <- d[[plan$by]]
  lv <- unique(as.character(g))
  parts <- lapply(lv, function(level) {
    rows <- which(as.character(g) == level)
    sub <- spec
    sub$d <- d[rows, , drop = FALSE]
    sub$imputable <- spec$imputable[vapply(spec$imputable, function(t) length(unique(stats::na.omit(sub$d[[t]]))) > 1L ||
                                             !anyNA(sub$d[[t]]), logical(1L))]
    sub$labels <- setdiff(spec$labels, grep(":", spec$labels, fixed = TRUE, value = TRUE))
    sub_aux <- if (is.null(aux)) NULL else lapply(aux, function(v) v[rows])
    one <- .mi_impute(sub, settings, aux = sub_aux, exclude = union(exclude, plan$by), shift = shift,
                      params = list(mi_interactions = "main"))
    list(rows = rows, imp = one)
  })
  completed <- lapply(seq_len(settings$m), function(i) {
    out <- d
    for (pt in parts) out[pt$rows, ] <- pt$imp$data[[i]]
    out
  })
  methods <- parts[[1L]]$imp$methods
  methods$n_missing <- unname(vapply(methods$variable, function(v) {
    tok <- spec$map[[v]] %||% v
    sum(is.na(d[[tok]]))
  }, integer(1L)))
  list(data = completed, notes = unique(unlist(lapply(parts, function(pt) pt$imp$notes))), methods = methods,
       n_incomplete_rows = sum(!stats::complete.cases(d[, spec$imputable, drop = FALSE])),
       interactions = "groups", by = .ms_display(plan$by, spec))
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

# D1 test (Li, Raghunathan & Rubin 1991; Reiter 2007 df) of coefficients `cols`.
.mi_d1 <- function(Q, U, cols, dfcom) {
  .need("mitml")
  rubin <- .mi_rubin(Q, U, dfcom, 0.05)
  if (length(cols) == 1L) {
    j <- cols[[1L]]
    return(list(f = rubin$stat[[j]]^2, df1 = 1, df2 = rubin$df[[j]], p = rubin$p[[j]], riv = rubin$riv[[j]]))
  }
  safe <- sprintf("b%d", seq_len(ncol(Q)))
  qhat <- t(Q)
  rownames(qhat) <- safe
  uhat <- simplify2array(U)
  dimnames(uhat) <- list(safe, safe, NULL)
  df_com <- if (is.finite(dfcom) && length(cols) * (nrow(Q) - 1L) > 4L) dfcom else NULL
  r <- mitml::testConstraints(qhat = qhat, uhat = uhat, constraints = safe[cols], method = "D1", df.com = df_com)
  tab <- r$test
  list(f = unname(tab[1L, "F.value"]), df1 = unname(tab[1L, "df1"]), df2 = unname(tab[1L, "df2"]),
       p = unname(tab[1L, "P(>F)"]), riv = unname(tab[1L, "RIV"]))
}

# Hierarchical blocks under multiple imputation: each cumulative model is fitted to
# every imputed data set; R^2 is pooled by Harel's (2009) Fisher-z method
# (mice::pool.r.squared) and the terms a block adds are tested jointly by D1 in
# that block's model. Delta R^2 is the difference of the pooled R^2 values.
.mi_blocks <- function(spec, imputed, fit_fn) {
  .need("mice")
  rows <- list()
  prev_terms <- character(0)
  prev_r2 <- 0
  labels <- character(0)
  for (k in seq_along(spec$blocks)) {
    labels <- unique(c(labels, spec$blocks[[k]]))
    env <- environment()
    f <- .ms_formula(labels, spec$intercept, env)
    fits <- lapply(imputed$data, function(dat) fit_fn(f, dat, spec$sum_contrasts))
    Q <- do.call(rbind, lapply(fits, stats::coef))
    U <- lapply(fits, stats::vcov)
    assign <- attr(stats::model.matrix(fits[[1L]]), "assign")
    tl <- attr(stats::terms(fits[[1L]]), "term.labels")
    new <- which(!tl %in% prev_terms)
    test <- .mi_d1(Q, U, which(assign %in% new), stats::df.residual(fits[[1L]]))
    r2 <- if (spec$intercept) mice::pool.r.squared(mice::as.mira(fits))[1L, ] else NULL
    est <- if (is.null(r2)) NA_real_ else unname(r2[["est"]])
    rows[[k]] <- c(list(block = k, added = paste(.ms_display(tl[new], spec), collapse = ", "),
                        r2 = est, r2_lo = if (is.null(r2)) NA_real_ else unname(r2[["lo 95"]]),
                        r2_hi = if (is.null(r2)) NA_real_ else unname(r2[["hi 95"]]),
                        delta_r2 = est - prev_r2), test)
    prev_terms <- tl
    prev_r2 <- if (is.finite(est)) est else 0
  }
  rows
}

# Assumption checks under multiple imputation: there is no pooled form of a
# residual test, so each is run on every imputed fit and summarised by its median
# and range (van Buuren 2018, section 5.2 recommends inspecting each data set).
.mi_lm_diagnostics <- function(fits) {
  one <- function(fit) {
    r <- stats::residuals(fit)
    sw <- if (length(r) >= 3L && length(r) <= 5000L) stats::shapiro.test(r)$p.value else NA_real_
    bp <- tryCatch({
      .need("lmtest")
      unname(lmtest::bptest(fit)$p.value)
    }, error = function(e) NA_real_)
    lev <- stats::hatvalues(fit)
    cook <- stats::cooks.distance(fit)
    c(sw = sw, bp = bp, max_cook = max(cook, na.rm = TRUE), n_cook = sum(cook > 4 / length(r), na.rm = TRUE),
      max_lev = max(lev, na.rm = TRUE))
  }
  v <- do.call(rbind, lapply(fits, one))
  summ <- function(x) list(median = stats::median(x, na.rm = TRUE), min = min(x, na.rm = TRUE), max = max(x, na.rm = TRUE))
  list(shapiro_p = summ(v[, "sw"]), bp_p = summ(v[, "bp"]), max_cook = summ(v[, "max_cook"]),
       n_cook = summ(v[, "n_cook"]), max_leverage = summ(v[, "max_lev"]),
       m_shapiro = sum(v[, "sw"] < 0.05, na.rm = TRUE), m_bp = sum(v[, "bp"] < 0.05, na.rm = TRUE),
       m = nrow(v))
}

# The part of a result every family shares; `extra` adds family-specific notes.
.mi_result <- function(spec, settings, imputed, pooled, params) {
  ignored <- c(
    if (!is.null(spec$blocks)) "hierarchical blocks",
    if (any(vapply(grep("^save_", names(params), value = TRUE), function(k) isTRUE(params[[k]]), logical(1L)))) "saved columns"
  )
  interactions <- any(grepl(":", spec$labels, fixed = TRUE))
  out <- list(m = settings$m, maxit = settings$maxit, seed = settings$seed, methods = imputed$methods,
              interaction_handling = imputed$interactions %||% "none", imputed_by = imputed$by,
              n_incomplete_rows = imputed$n_incomplete_rows, notes = imputed$notes,
              coefficients = pooled$coefficients, tests = pooled$tests, dfcom = pooled$dfcom,
              ignored = ignored, interactions = interactions, r2 = pooled$r2, adj_r2 = pooled$adj_r2)
  if (isTRUE(params[["mi_return_draws"]])) {
    out$draws <- list(q = unname(pooled$draws$Q), u = lapply(pooled$draws$U, unname))
  }
  out
}

# ── marginal means and contrasts under multiple imputation ──────────────────
# Each is a linear function of the coefficients, so it is computed in every
# imputed data set and pooled by Rubin's rules like a coefficient, with its own
# Barnard-Rubin df. Means are pooled on the model's linear-predictor scale and
# then back-transformed (probabilities, rates). Tukey and Scheffe adjustments
# have no pooled form, so pairwise p values are then Holm-adjusted instead.

.mi_pool_grid <- function(grids, dfcom, alpha) {
  Q <- do.call(rbind, lapply(grids, function(g) as.numeric(stats::predict(g, type = "link"))))
  U <- lapply(grids, function(g) as.matrix(stats::vcov(g)))
  .mi_rubin(Q, U, dfcom, alpha)
}

.mi_adjust <- function(p, method, groups) {
  method <- if (method %in% c("tukey", "scheffe")) "holm" else method
  out <- p
  for (g in unique(groups)) {
    idx <- which(groups == g)
    out[idx] <- if (method == "sidak") 1 - (1 - p[idx])^length(idx) else stats::p.adjust(p[idx], method = method)
  }
  out
}

.mi_emmeans <- function(fits, data, spec, params, alpha, dfcom, inv_link = NULL, vcov_fn = NULL) {
  text <- trimws(as.character(params[["emm"]] %||% ""))
  planned_text <- trimws(as.character(params[["planned"]] %||% ""))
  if (!nzchar(text) && !nzchar(planned_text)) return(NULL)
  .need("emmeans")
  adjust <- as.character(params[["adjust"]] %||% "tukey")
  emm_of <- function(i, toks, by = NULL) {
    suppressMessages(if (is.null(vcov_fn)) {
      emmeans::emmeans(fits[[i]], specs = toks, by = by, data = data[[i]])
    } else {
      emmeans::emmeans(fits[[i]], specs = toks, by = by, data = data[[i]], vcov. = vcov_fn(fits[[i]]))
    })
  }
  m <- length(fits)
  out <- list()
  if (nzchar(text)) {
    out$emmeans <- lapply(.lm_emm_specs(text, spec), function(e) {
      toks <- unlist(spec$map[e$main], use.names = FALSE)
      by <- if (length(e$by)) unlist(spec$map[e$by], use.names = FALSE) else NULL
      grids <- lapply(seq_len(m), emm_of, toks = toks, by = by)
      pooled <- .mi_pool_grid(grids, dfcom, alpha)
      grid <- grids[[1L]]@grid
      back <- if (is.null(inv_link)) identity else inv_link
      res <- list(spec = e$text, main = e$main, by = e$by,
                  cell = do.call(paste, c(lapply(c(toks, by), function(t) as.character(grid[[t]])), sep = " / ")),
                  emmean = back(pooled$b), se = pooled$se, df = pooled$df, low = back(pooled$low),
                  high = back(pooled$high), scale = if (is.null(inv_link)) "response" else "back-transformed",
                  fmi = pooled$fmi)
      if (adjust != "skip" && length(pooled$b) > 1L) {
        pairs <- lapply(grids, function(g) emmeans::contrast(g, "pairwise", adjust = "none"))
        pp <- .mi_pool_grid(pairs, dfcom, alpha)
        pg <- pairs[[1L]]@grid
        label <- as.character(pg$contrast)
        for (nm in c(e$main, e$by)) label <- gsub(spec$map[[nm]], paste0(nm, " "), label, fixed = TRUE)
        within <- if (length(by)) do.call(paste, c(lapply(by, function(t) as.character(pg[[t]])), sep = ", ")) else rep("", length(label))
        res$pairs <- list(contrast = label, within = if (length(by)) within else NULL, estimate = pp$b, se = pp$se,
                          df = pp$df, stat = pp$stat, p = .mi_adjust(pp$p, adjust, within), low = pp$low, high = pp$high,
                          adjust = if (adjust %in% c("tukey", "scheffe")) "holm" else adjust,
                          replaced = adjust %in% c("tukey", "scheffe"))
      }
      res
    })
  }
  if (nzchar(planned_text)) {
    specs <- .ms_planned_specs(planned_text, spec, data[[1L]])
    keys <- vapply(specs, function(s) paste(s$main, collapse = ":"), "")
    padj <- as.character(params[["planned_adjust"]] %||% "none")
    out$planned <- lapply(unique(keys), function(key) {
      group <- specs[keys == key]
      toks <- group[[1L]]$toks
      method <- stats::setNames(lapply(group, `[[`, "weights"), vapply(group, `[[`, "", "label"))
      grids <- lapply(seq_len(m), function(i) emmeans::contrast(emm_of(i, toks), method = method, adjust = "none"))
      pp <- .mi_pool_grid(grids, dfcom, alpha)
      w <- do.call(rbind, lapply(group, `[[`, "weights"))
      cross <- w %*% t(w)
      g1 <- emm_of(1L, toks)
      list(factor = paste(group[[1L]]$main, collapse = " × "),
           cells = do.call(paste, c(lapply(toks, function(t) as.character(g1@grid[[t]])), sep = " / ")),
           label = names(method), weights = vapply(group, function(s) paste(format(s$weights, trim = TRUE), collapse = " "), ""),
           estimate = pp$b, se = pp$se, df = pp$df, stat = pp$stat, p = .mi_adjust(pp$p, padj, rep("", length(pp$p))),
           low = pp$low, high = pp$high, orthogonal = nrow(w) < 2L || all(abs(cross[upper.tri(cross)]) < 1e-10),
           adjust = padj, fmi = pp$fmi)
    })
  }
  out
}


# ── MNAR sensitivity: delta adjustment and the tipping point ────────────────
# The main analysis assumes missing at random (delta = 0). Here the imputed
# values of one numeric variable are shifted by each delta in turn (as SAS PROC
# MI's MNAR ADJUST statement does), the model is pooled again, and each term's
# estimate and p are reported by delta. The tipping point is the first delta at
# which a term's conclusion at alpha changes from the one at delta = 0.
.mi_sensitivity <- function(spec, settings, params, alpha, pool_coef, aux = NULL, exclude = character(0)) {
  name <- trimws(as.character(params[["mnar_variable"]] %||% ""))
  if (!nzchar(name)) return(NULL)
  token <- if (identical(name, spec$y_name)) ".y." else spec$map[[name]]
  v <- spec$d[[token]]
  if (!is.numeric(v) || length(unique(v[!is.na(v)])) <= 2L) {
    stop(sprintf("delta adjustment shifts numbers, so '%s' must be numeric with more than two values", name),
         call. = FALSE)
  }
  if (!anyNA(v)) stop(sprintf("'%s' has no missing values to shift", name), call. = FALSE)
  text <- trimws(as.character(params[["mnar_deltas"]] %||% ""))
  deltas <- if (nzchar(text)) suppressWarnings(as.numeric(trimws(unlist(strsplit(text, "[,; ]+"))))) else numeric(0)
  deltas <- deltas[!is.na(deltas)]
  if (!length(deltas)) {
    s <- stats::sd(v, na.rm = TRUE)
    deltas <- signif(c(-1, -0.5, 0.5, 1) * s, 3)
  }
  deltas <- sort(unique(c(0, deltas)), method = "radix")
  deltas <- deltas[order(abs(deltas), deltas)]
  rows <- lapply(deltas, function(delta) {
    imp <- .mi_impute(spec, settings, aux = aux, exclude = exclude, params = params,
                      shift = if (delta == 0) NULL else list(token = token, delta = delta))
    c(list(delta = delta), pool_coef(imp))
  })
  terms <- rows[[1L]]$term
  sig0 <- rows[[1L]]$p < alpha
  tipping <- lapply(seq_along(terms), function(k) {
    hits <- vapply(rows, function(r) (r$p[[k]] < alpha) != sig0[[k]], logical(1L))
    neg <- deltas < 0 & hits
    pos <- deltas > 0 & hits
    list(term = terms[[k]], significant_at_mar = sig0[[k]],
         below = if (any(neg)) max(deltas[neg]) else NULL, above = if (any(pos)) min(deltas[pos]) else NULL)
  })
  list(variable = name, response = identical(token, ".y."), deltas = deltas,
       table = list(delta = rep(deltas, each = length(terms)), term = rep(terms, length(deltas)),
                    b = unlist(lapply(rows, `[[`, "b")), se = unlist(lapply(rows, `[[`, "se")),
                    p = unlist(lapply(rows, `[[`, "p"))),
       tipping = tipping, default_deltas = !nzchar(text))
}
