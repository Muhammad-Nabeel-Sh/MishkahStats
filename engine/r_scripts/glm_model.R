# Mishkah Stats - Generalized Linear Models on the shared model specification.
#
# Effect tests are explicit model comparisons on the design matrix (.glm_lr_table)
# rather than car's refits, so what each type compares is visible here and tests
# can recompute it: Type III drops a term from the full sum-coded model, Type II
# respects marginality, Type I is sequential. A negative binomial's theta stays
# at its full-model estimate in these comparisons, as car and SPSS do.

.GLM_LINKS <- list(
  binomial = c("logit", "probit", "cloglog"),
  poisson = c("log", "identity", "sqrt"),
  quasipoisson = c("log", "identity", "sqrt"),
  negbin = "log",
  gamma = c("log", "identity", "inverse"),
  inverse_gaussian = c("log", "inverse", "identity", "1/mu^2")
)

.glm_family <- function(family, link) {
  switch(family,
    binomial = stats::binomial(link = link),
    poisson = stats::poisson(link = link),
    quasipoisson = stats::quasipoisson(link = link),
    gamma = stats::Gamma(link = link),
    inverse_gaussian = stats::inverse.gaussian(link = link),
    stop(sprintf("unknown family '%s'", family), call. = FALSE))
}

# glm() stops on the relative change in deviance, which is quadratic in the
# estimates near the optimum: its default of 1e-8 (and even 1e-10) leaves slowly
# converging fits, such as inverse Gaussian, accurate to only ~5 digits. The
# negative binomial alternates estimating theta and beta, and its stopping rule
# includes theta's noise, so it cannot use the tightest value.
.glm_control <- function(family) {
  stats::glm.control(epsilon = if (family == "negbin") 1e-12 else 1e-15, maxit = 500L)
}

# Above this theta (alpha = 1/theta below 1e-10) a negative binomial is the Poisson model.
.NB_POISSON_THETA <- 1e10

.NB_POISSON_NOTE <- paste(
  "The counts are not overdispersed, so the negative binomial's theta is infinite",
  "(alpha = 0) and the fit is the Poisson model.")

# MASS::glm.nb, also when the counts are not overdispersed. Then theta's maximum-
# likelihood estimate is infinite, and glm.nb either stops at some huge theta or fails
# with "missing value where TRUE/FALSE needed", depending on the platform's floating
# point. Both cases return the Poisson fit, its limit, as a "negbin" with theta = Inf,
# so every platform reports the same numbers. Other failures are raised as before.
.glm_nb <- function(f, d, contrasts = NULL) {
  .need("MASS")
  weighted <- !is.null(d$.w.)
  fit <- tryCatch(
    if (weighted) {
      MASS::glm.nb(f, data = d, weights = .w., contrasts = contrasts, control = .glm_control("negbin"))
    } else {
      MASS::glm.nb(f, data = d, contrasts = contrasts, control = .glm_control("negbin"))
    },
    error = identity)
  if (!inherits(fit, "error") && is.finite(fit$theta) && fit$theta < .NB_POISSON_THETA) return(fit)
  pois <- tryCatch(suppressWarnings(
    if (weighted) {
      stats::glm(f, family = stats::poisson(), data = d, weights = .w., contrasts = contrasts,
                 control = .glm_control("poisson"))
    } else {
      stats::glm(f, family = stats::poisson(), data = d, contrasts = contrasts, control = .glm_control("poisson"))
    }), error = function(e) NULL)
  # The log-likelihood's slope in alpha = 1/theta at alpha = 0 (the Poisson fit) is
  # sum(w * ((y - mu)^2 - y)) / 2. Positive: it rises into alpha > 0, so theta is
  # finite and a failure there is a real one. Otherwise alpha = 0 is the maximum.
  overdispersed <- is.null(pois) || !pois$converged || {
    mu <- stats::fitted(pois)
    sum(pois$prior.weights * ((pois$y - mu)^2 - pois$y)) > 0
  }
  if (overdispersed) {
    if (inherits(fit, "error")) stop(fit)
    return(fit)
  }
  pois$theta <- Inf
  pois$SE.theta <- NA_real_
  pois$twologlik <- 2 * as.numeric(stats::logLik(pois))
  pois$th.warn <- .NB_POISSON_NOTE
  class(pois) <- c("negbin", class(pois))
  warning(.NB_POISSON_NOTE, call. = FALSE)
  pois
}

.glm_fit <- function(f, d, family, link, contrasts) {
  used <- contrasts[intersect(names(contrasts), all.vars(f))]
  if (!length(used)) used <- NULL
  ctl <- .glm_control(family)
  if (family == "negbin") {
    .glm_nb(f, d, used)
  } else {
    fam <- .glm_family(family, link)
    if (is.null(d$.w.)) {
      stats::glm(f, family = fam, data = d, contrasts = used, control = ctl)
    } else {
      stats::glm(f, family = fam, data = d, weights = .w., contrasts = used, control = ctl)
    }
  }
}

# Validates the outcome for its family; a binomial outcome becomes 0/1 for the event.
.glm_response <- function(family, event_text, state) {
  function(y, name) {
    if (family == "binomial") {
      ok <- !is.na(y)
      lv <- if (is.numeric(y)) as.character(sort(unique(y[ok]))) else sort(unique(as.character(y[ok])), method = "radix")
      if (length(lv) != 2L) {
        stop(sprintf("a binomial outcome needs exactly two categories; '%s' has %d", name, length(lv)), call. = FALSE)
      }
      event <- if (nzchar(event_text)) event_text else lv[[2L]]
      if (!(event %in% lv)) {
        stop(sprintf("'%s' is not a category of '%s' (found: %s)", event, name, paste(lv, collapse = ", ")), call. = FALSE)
      }
      state$event <- event
      state$reference <- setdiff(lv, event)
      out <- rep(NA_real_, length(y))
      out[ok] <- as.numeric(as.character(y[ok]) == event)
      return(out)
    }
    if (!is.numeric(y)) stop(sprintf("the response '%s' must be numeric", name), call. = FALSE)
    if (family %in% c("poisson", "quasipoisson", "negbin")) {
      ok <- !is.na(y)
      if (any(y[ok] < 0) || any(y[ok] != round(y[ok]))) {
        stop(sprintf("a count model needs whole numbers of 0 or more; '%s' has other values", name), call. = FALSE)
      }
    } else if (any(y <= 0, na.rm = TRUE)) {
      stop(sprintf("this family needs positive values; '%s' has zero or negative values", name), call. = FALSE)
    }
    y
  }
}

# Aggregated binomial data: the response counts events out of a number of trials.
# The model is fitted to the proportion with the trials as prior weights, which
# gives the binomial likelihood of the counts (as cbind(events, failures) does).
.glm_trials <- function(params, family) {
  trials <- .role_names(params, "trials")
  if (length(trials) && family != "binomial") {
    stop("a number of trials only applies to the binomial family", call. = FALSE)
  }
  if (length(trials) && length(.role_names(params, "weight"))) {
    stop("with a number of trials, the trials are the weights; remove the weight variable", call. = FALSE)
  }
  trials
}

.glm_count_response <- function(y, name) {
  if (!is.numeric(y)) stop(sprintf("with trials, the response '%s' must be a count of events", name), call. = FALSE)
  ok <- !is.na(y)
  if (any(y[ok] < 0) || any(y[ok] != round(y[ok]))) {
    stop(sprintf("the event count '%s' must be whole numbers of 0 or more", name), call. = FALSE)
  }
  y
}

.glm_trials_column <- function(trials) {
  function(p) {
    n <- suppressWarnings(as.numeric(.as_column(p$data[[trials]])))
    ok <- !is.na(n)
    if (any(n[ok] < 1) || any(n[ok] != round(n[ok]))) {
      stop(sprintf("the number of trials '%s' must be whole numbers of 1 or more", trials), call. = FALSE)
    }
    list(.n. = n)
  }
}

.glm_as_proportion <- function(spec, trials) {
  d <- spec$d
  if (any(d$.y. > d$.n.)) {
    stop(sprintf("some rows have more events in '%s' than trials in '%s'", spec$y_name, trials), call. = FALSE)
  }
  d$.y. <- d$.y. / d$.n.
  d$.w. <- d$.n.
  spec$d <- d
  spec$trials <- trials
  spec
}

.glm_refit_deviance <- function(fit, x) {
  r <- suppressWarnings(stats::glm.fit(
    x = x, y = fit$y, weights = fit$prior.weights, offset = fit$offset, family = stats::family(fit),
    mustart = fit$fitted.values, control = stats::glm.control(epsilon = 1e-15, maxit = 500L),
    intercept = FALSE))
  list(deviance = r$deviance, rank = if (ncol(x)) r$rank else 0L)
}

# Compare the model with and without each term; see the header for what each type does.
.glm_lr_table <- function(fit, spec, ss_type, phi, estimated) {
  x <- stats::model.matrix(fit)
  assign <- attr(x, "assign")
  tt <- stats::terms(fit)
  labels <- attr(tt, "term.labels")
  fac <- attr(tt, "factors")
  full <- .glm_refit_deviance(fit, x)
  dfe <- stats::df.residual(fit)
  rows <- lapply(seq_along(labels), function(k) {
    higher <- which(vapply(seq_along(labels), function(j) {
      j != k && all(fac[fac[, k] > 0, j] > 0)
    }, logical(1L)))
    keep_with <- switch(ss_type,
      "1" = assign <= k,
      "2" = !(assign %in% higher),
      "3" = rep(TRUE, length(assign)))
    keep_without <- switch(ss_type,
      "1" = assign < k,
      "2" = !(assign %in% c(k, higher)),
      "3" = assign != k)
    with_term <- if (all(keep_with)) full else .glm_refit_deviance(fit, x[, keep_with, drop = FALSE])
    without <- .glm_refit_deviance(fit, x[, keep_without, drop = FALSE])
    df1 <- with_term$rank - without$rank
    change <- without$deviance - with_term$deviance
    if (estimated) {
      stat <- (change / df1) / phi
      p <- stats::pf(stat, df1, dfe, lower.tail = FALSE)
    } else {
      stat <- change
      p <- stats::pchisq(stat, df1, lower.tail = FALSE)
    }
    list(stat = stat, df = df1, p = p)
  })
  list(term = .ms_display(labels, spec),
       stat = vapply(rows, `[[`, 0, "stat"), df = vapply(rows, `[[`, 0, "df"), p = vapply(rows, `[[`, 0, "p"))
}

.glm_wald_table <- function(fit_ss, spec, ss_type, vcov_fn) {
  .need("car")
  a <- as.data.frame(car::Anova(fit_ss, type = if (ss_type == "3") 3L else 2L, test.statistic = "Wald",
                                vcov. = vcov_fn))
  a <- a[rownames(a) != "(Intercept)", , drop = FALSE]
  list(term = .ms_display(rownames(a), spec), stat = a[["Chisq"]], df = a[["Df"]], p = a[["Pr(>Chisq)"]])
}

.glm_coefficients <- function(fit, spec, robust, alpha, ci_method, estimated) {
  est <- stats::coef(fit)
  keep <- !is.na(est)
  b <- est[keep]
  v <- if (robust != "none") {
    .need("sandwich")
    sandwich::vcovHC(fit, type = robust)
  } else {
    stats::vcov(fit)[keep, keep, drop = FALSE]
  }
  se <- sqrt(diag(v))
  stat <- b / se
  dfe <- stats::df.residual(fit)
  p <- if (estimated) 2 * stats::pt(abs(stat), dfe, lower.tail = FALSE) else 2 * stats::pnorm(abs(stat), lower.tail = FALSE)
  q <- if (estimated) stats::qt(1 - alpha / 2, dfe) else stats::qnorm(1 - alpha / 2)
  low <- b - q * se
  high <- b + q * se
  ci_used <- "wald"
  ci_note <- NULL
  if (ci_method == "profile" && robust == "none") {
    prof <- tryCatch(suppressWarnings(suppressMessages(stats::confint(fit, level = 1 - alpha))),
                     error = function(e) e)
    if (inherits(prof, "error")) {
      ci_note <- paste0("Profile intervals failed, so Wald intervals are shown: ", conditionMessage(prof))
    } else {
      prof <- matrix(prof, ncol = 2L)
      if (nrow(prof) == length(est)) prof <- prof[keep, , drop = FALSE]
      # An interval with no finite limit keeps its NA: the data do not bound it.
      low <- prof[, 1L]
      high <- prof[, 2L]
      ci_used <- "profile"
    }
  }
  labels <- names(b)
  labels[labels == "(Intercept)"] <- "Intercept"
  list(term = .ms_display(labels, spec), b = unname(b), se = unname(se), stat = unname(stat), p = unname(p),
       low = unname(low), high = unname(high), ci_used = ci_used, ci_note = ci_note,
       aliased = .ms_display(names(est)[!keep], spec))
}

# Each block adds its terms to the previous ones; all fits use the same cases.
.glm_blocks <- function(spec, d, env, family, link, estimated) {
  if (is.null(spec$blocks)) return(NULL)
  has_offset <- length(spec$exposure) > 0L
  fit_of <- function(labels) {
    .glm_fit(.ms_formula(labels, spec$intercept, env, offset = has_offset), d, family, link, spec$contrasts)
  }
  cumulative <- character(0)
  previous <- suppressWarnings(fit_of(cumulative))
  rows <- list()
  for (i in seq_along(spec$blocks)) {
    added <- setdiff(spec$blocks[[i]], cumulative)
    if (!length(added)) stop(sprintf("block %d adds no new term", i), call. = FALSE)
    cumulative <- c(cumulative, added)
    fit <- suppressWarnings(fit_of(cumulative))
    df1 <- stats::df.residual(previous) - stats::df.residual(fit)
    if (estimated) {
      phi <- sum(stats::residuals(fit, type = "pearson")^2) / stats::df.residual(fit)
      stat <- ((stats::deviance(previous) - stats::deviance(fit)) / df1) / phi
      p <- stats::pf(stat, df1, stats::df.residual(fit), lower.tail = FALSE)
    } else {
      # From the log-likelihoods, because each block's negative binomial has its own theta.
      stat <- as.numeric(2 * (stats::logLik(fit) - stats::logLik(previous)))
      p <- stats::pchisq(stat, df1, lower.tail = FALSE)
    }
    aic <- suppressWarnings(stats::AIC(fit))
    bic <- suppressWarnings(stats::BIC(fit))
    rows[[i]] <- list(block = i, added = paste(.ms_display(added, spec), collapse = ", "),
                      deviance = stats::deviance(fit), stat = stat, df = df1, p = p,
                      aic = if (is.finite(aic)) aic else NA_real_, bic = if (is.finite(bic)) bic else NA_real_)
    previous <- fit
  }
  rows
}

.glm_first_column <- function(tab, names) {
  hit <- intersect(names, colnames(tab))
  if (length(hit)) tab[[hit[[1L]]]] else rep(NA_real_, nrow(tab))
}

.glm_emmeans <- function(fit_ss, spec, d, text, adjust, alpha, df = NULL) {
  if (!nzchar(trimws(text))) return(NULL)
  .need("emmeans")
  level <- 1 - alpha
  lapply(.lm_emm_specs(text, spec), function(e) {
    toks <- unlist(spec$map[e$main], use.names = FALSE)
    by <- if (length(e$by)) unlist(spec$map[e$by], use.names = FALSE) else NULL
    g <- suppressMessages(if (is.null(df)) emmeans::emmeans(fit_ss, specs = toks, by = by, data = d) else
      emmeans::emmeans(fit_ss, specs = toks, by = by, data = d, df = df))
    tab <- as.data.frame(summary(g, type = "response", level = level, infer = c(TRUE, FALSE)))
    levels_of <- lapply(c(toks, by), function(t) as.character(tab[[t]]))
    names(levels_of) <- c(e$main, e$by)
    out <- list(spec = e$text, main = e$main, by = e$by, levels = levels_of,
                emmean = .glm_first_column(tab, c("prob", "rate", "response", "emmean")),
                se = tab$SE, df = tab$df,
                low = .glm_first_column(tab, c("asymp.LCL", "lower.CL")),
                high = .glm_first_column(tab, c("asymp.UCL", "upper.CL")))
    if (adjust != "skip" && nrow(tab) > 1L) {
      sm <- summary(emmeans::contrast(g, "pairwise", adjust = adjust), type = "response",
                    level = level, infer = c(TRUE, TRUE))
      pt <- as.data.frame(sm)
      kind <- intersect(c("odds.ratio", "ratio"), colnames(pt))
      label <- as.character(pt$contrast)
      for (nm in c(e$main, e$by)) label <- gsub(spec$map[[nm]], paste0(nm, " "), label, fixed = TRUE)
      out$pairs <- list(
        contrast = label,
        by = if (length(by)) do.call(paste, c(lapply(by, function(t) as.character(pt[[t]])), sep = ", ")) else NULL,
        kind = if (length(kind)) kind[[1L]] else "difference",
        estimate = .glm_first_column(pt, c("odds.ratio", "ratio", "estimate")), se = pt$SE,
        df = if (is.null(pt$df)) NULL else ifelse(is.finite(pt$df), pt$df, NA_real_),
        stat = .glm_first_column(pt, c("z.ratio", "t.ratio")), p = pt$p.value,
        low = .glm_first_column(pt, c("asymp.LCL", "lower.CL")),
        high = .glm_first_column(pt, c("asymp.UCL", "upper.CL")),
        note = paste0(paste(attr(sm, "mesg"), collapse = ". "), "."))
    }
    if (length(by)) out$simple <- .lm_simple_effects(g, by, unique(tab$df)[[1L]])
    out
  })
}

# Discrimination and calibration of a binary-outcome model.
.glm_binary_summary <- function(fit, cutoff) {
  y <- fit$y
  p <- stats::fitted(fit)
  w <- fit$prior.weights
  n <- sum(w)
  null_dev <- fit$null.deviance
  dev <- stats::deviance(fit)
  cox_snell <- 1 - exp((dev - null_dev) / n)
  out <- list(
    mcfadden = 1 - dev / null_dev, cox_snell = cox_snell,
    nagelkerke = cox_snell / (1 - exp(-null_dev / n)),
    tjur = sum(w[y == 1] * p[y == 1]) / sum(w[y == 1]) - sum(w[y == 0] * p[y == 0]) / sum(w[y == 0]))
  pred <- p >= cutoff
  out$classification <- list(cutoff = cutoff, tp = sum(w[pred & y == 1]), fn = sum(w[!pred & y == 1]),
                             fp = sum(w[pred & y == 0]), tn = sum(w[!pred & y == 0]))
  if (all(w == 1)) {
    r <- rank(p)
    n1 <- sum(y == 1)
    n0 <- sum(y == 0)
    out$auc <- (sum(r[y == 1]) - n1 * (n1 + 1) / 2) / (n1 * n0)
    ord <- order(-p)
    tpr <- c(0, cumsum(y[ord] == 1) / n1)
    fpr <- c(0, cumsum(y[ord] == 0) / n0)
    take <- unique(round(seq(1, length(tpr), length.out = min(length(tpr), 500L))))
    out$roc <- list(fpr = fpr[take], tpr = tpr[take])
    # Hosmer-Lemeshow on deciles of risk.
    breaks <- unique(stats::quantile(p, seq(0, 1, 0.1), names = FALSE))
    if (length(breaks) >= 4L) {
      group <- cut(p, breaks, include.lowest = TRUE)
      obs <- tapply(y, group, sum)
      expected <- tapply(p, group, sum)
      size <- tapply(y, group, length)
      stat <- sum((obs - expected)^2 / (expected * (1 - expected / size)))
      out$hosmer_lemeshow <- list(stat = stat, df = nlevels(group) - 2L,
                                  p = stats::pchisq(stat, nlevels(group) - 2L, lower.tail = FALSE))
    }
  }
  out
}

# Multiple imputation (model_mi.R). Tests use t and F with the residual df when
# the dispersion is estimated, z and chi-square-like F otherwise.
.glm_mi <- function(spec, params, family, link, state, alpha, robust, estimated) {
  settings <- .mi_settings(params)
  # log(exposure) predicts the counts, so it belongs in the imputation model.
  aux <- if (length(spec$exposure)) list(.le. = log(spec$d$.e.)) else NULL
  smc <- if (family == "binomial" && link %in% c("auto", "logit") && !length(spec$exposure) &&
              !length(spec$weight) && all(spec$d$.y. %in% c(0, 1))) list(kind = "glm") else NULL
  imputed <- .mi_impute(spec, settings, aux = aux, exclude = if (length(spec$exposure)) ".e." else character(0),
                        params = params, smc = smc)
  env <- environment()
  f <- .ms_formula(spec$labels, spec$intercept, env, offset = length(spec$exposure) > 0L)
  notes <- character(0)
  fit_fn <- function(dat, coding) {
    withCallingHandlers(.glm_fit(f, dat, family, link, coding), warning = function(w) {
      notes <<- union(notes, conditionMessage(w))
      invokeRestart("muffleWarning")
    })
  }
  vcov_fn <- if (robust != "none") {
    .need("sandwich")
    function(fit) sandwich::vcovHC(fit, type = robust)
  } else {
    stats::vcov
  }
  dfcom_fn <- if (estimated) stats::df.residual else function(fit) Inf
  pooled <- .mi_fit_pool(spec, imputed, fit_fn, stats::coef, vcov_fn, dfcom_fn, alpha)
  mi <- .mi_result(spec, settings, imputed, pooled, params)
  inv <- if (link == "identity") NULL else stats::family(pooled$fits[[1L]])$linkinv
  mi <- c(mi, .mi_emmeans(pooled$fits, imputed$data, spec, params, alpha, dfcom_fn(pooled$fits[[1L]]), inv_link = inv,
                          vcov_fn = if (robust != "none") vcov_fn else NULL))
  mi$sensitivity <- .mi_sensitivity(spec, settings, params, alpha, function(imp) {
    .mi_fit_pool(spec, imp, fit_fn, stats::coef, vcov_fn, dfcom_fn, alpha)$coefficients
  }, aux = aux, exclude = if (length(spec$exposure)) ".e." else character(0))
  mi$notes <- c(mi$notes, notes)
  if (family == "negbin") {
    thetas <- vapply(pooled$fits, function(x) x$theta, numeric(1L))
    mi$theta_range <- range(thetas)
  }
  list(family = family, link = link, response = spec$y_name, intercept = spec$intercept,
       formula = paste(.ms_display(spec$labels, spec), collapse = " + "),
       event = state$event, reference = state$reference, trials = spec$trials, estimated = estimated,
       contrast = spec$contrast, robust = robust, alpha = alpha, weight = spec$weight, exposure = spec$exposure,
       factors = spec$factors, covariates = spec$covariates, unused = spec$unused,
       n = nrow(spec$d), n_total = spec$n_total, n_excluded = spec$n_excluded,
       missing_mode = spec$missing_mode, missing_by_var = spec$missing_by_var, mi = mi)
}

.register_actions(list(
  generalized_linear_model = function(params) {
    family <- as.character(params[["family"]] %||% "binomial")
    if (!family %in% names(.GLM_LINKS)) stop(sprintf("unknown family '%s'", family), call. = FALSE)
    link <- as.character(params[["link"]] %||% "auto")
    if (link == "auto") link <- if (family == "binomial") "logit" else "log"
    if (!link %in% .GLM_LINKS[[family]]) {
      stop(sprintf("the %s link is not available for this family (choose: %s)", link,
                   paste(.GLM_LINKS[[family]], collapse = ", ")), call. = FALSE)
    }
    state <- new.env(parent = emptyenv())
    trials <- .glm_trials(params, family)
    spec <- .ms_build(params, if (length(trials)) .glm_count_response else
                        .glm_response(family, trimws(as.character(params[["event"]] %||% "")), state),
                      extra_columns = if (length(trials)) .glm_trials_column(trials) else NULL,
                      extra_labels = if (length(trials)) c(.n. = trials) else NULL)
    if (length(trials)) spec <- .glm_as_proportion(spec, trials)
    if (length(spec$exposure) && link != "log") {
      stop("exposure enters as log(exposure), so it needs the log link", call. = FALSE)
    }
    d <- spec$d
    alpha <- .num(params[["alpha"]], 0.05)
    ss_type <- as.character(params[["ss_type"]] %||% "3")
    if (!ss_type %in% c("1", "2", "3")) stop("the test type must be I, II or III", call. = FALSE)
    robust <- as.character(params[["robust"]] %||% "none")
    if (!robust %in% c("none", "HC0", "HC1", "HC3")) stop("unknown robust SE type", call. = FALSE)
    ci_method <- as.character(params[["ci_method"]] %||% "wald")
    estimated <- family %in% c("quasipoisson", "gamma", "inverse_gaussian")
    test <- if (estimated) "F" else if (ss_type == "1") "LR" else as.character(params[["test"]] %||% "LR")
    if (spec$mi) return(.glm_mi(spec, params, family, link, state, alpha, robust, estimated))

    notes <- character(0)
    env <- environment()
    has_offset <- length(spec$exposure) > 0L
    f <- .ms_formula(spec$labels, spec$intercept, env, offset = has_offset)
    fit_quietly <- function(contrasts) {
      withCallingHandlers(
        tryCatch(.glm_fit(f, d, family, link, contrasts), error = function(e) {
          stop(sprintf("the model could not be fitted: %s. A different link or simpler terms may help.",
                       conditionMessage(e)), call. = FALSE)
        }),
        warning = function(w) {
          notes <<- union(notes, conditionMessage(w))
          invokeRestart("muffleWarning")
        })
    }
    fit <- fit_quietly(spec$contrasts)
    fit_ss <- fit_quietly(spec$sum_contrasts)
    if (stats::df.residual(fit) < 1L) {
      stop("the model uses every observation, so nothing is left to test it against", call. = FALSE)
    }
    .lm_refuse_aliased(fit_ss, spec, ss_type, what = "tests")

    dfe <- stats::df.residual(fit)
    pearson <- sum(stats::residuals(fit, type = "pearson")^2)
    # Dispersion: 1 for binomial, Poisson and negative binomial, Pearson / df otherwise.
    phi <- if (estimated) pearson / dfe else 1
    vcov_fn <- if (robust != "none") {
      .need("sandwich")
      function(m, ...) sandwich::vcovHC(m, type = robust)
    } else {
      NULL
    }
    tests <- if (test == "Wald") {
      if (is.null(vcov_fn)) vcov_fn <- stats::vcov
      .glm_wald_table(fit_ss, spec, ss_type, vcov_fn)
    } else {
      .glm_lr_table(fit_ss, spec, ss_type, phi, estimated)
    }

    y <- fit$y
    binary <- family == "binomial" && all(y %in% c(0, 1))
    fitted_values <- stats::fitted(fit)
    separated <- binary && any(fitted_values < 1e-8 | fitted_values > 1 - 1e-8)
    term_text <- paste(.ms_display(attr(stats::terms(fit), "term.labels"), spec), collapse = " + ")
    aic <- suppressWarnings(stats::AIC(fit))
    bic <- suppressWarnings(stats::BIC(fit))
    df_null <- fit$df.null
    model_df <- df_null - dfe
    change <- fit$null.deviance - stats::deviance(fit)
    model_stat <- if (estimated) (change / max(model_df, 1L)) / phi else change
    model_p <- if (model_df < 1L) NA_real_ else if (estimated) {
      stats::pf(model_stat, model_df, dfe, lower.tail = FALSE)
    } else {
      stats::pchisq(model_stat, model_df, lower.tail = FALSE)
    }
    hat <- stats::hatvalues(fit)
    deviance_residuals <- stats::residuals(fit, type = "deviance")
    std <- suppressWarnings(stats::rstandard(fit, type = "deviance"))
    cooks <- suppressWarnings(stats::cooks.distance(fit))
    nesting <- .lm_nesting(fit_ss, spec)

    out <- list(
      family = family, link = link, response = spec$y_name, formula = term_text, intercept = spec$intercept,
      event = state$event, reference = state$reference, trials = spec$trials, binary = binary, separated = separated,
      converged = isTRUE(fit$converged), notes = notes, ss_type = ss_type, test = test, estimated = estimated,
      contrast = spec$contrast, robust = robust, alpha = alpha, weight = spec$weight, exposure = spec$exposure,
      factors = spec$factors, covariates = spec$covariates, unused = spec$unused,
      n = nrow(d), n_total = spec$n_total, n_excluded = spec$n_excluded,
      missing_mode = spec$missing_mode, missing_by_var = spec$missing_by_var,
      tests = tests,
      deviance = stats::deviance(fit), null_deviance = fit$null.deviance, df_residual = dfe, df_null = df_null,
      pearson = pearson, dispersion = pearson / dfe, phi = phi, theta = fit$theta, theta_se = fit$SE.theta,
      log_lik = if (estimated && family == "quasipoisson") NA_real_ else as.numeric(stats::logLik(fit)),
      aic = if (is.finite(aic)) aic else NA_real_, bic = if (is.finite(bic)) bic else NA_real_,
      model_stat = model_stat, model_df = model_df, model_p = model_p,
      coefficients = .glm_coefficients(fit, spec, robust, alpha, ci_method, estimated),
      vif = .lm_vif(fit_ss, spec),
      blocks = .glm_blocks(spec, d, env, family, link, estimated),
      emmeans = .glm_emmeans(fit_ss, spec, d, as.character(params[["emm"]] %||% ""),
                             as.character(params[["adjust"]] %||% "tukey"), alpha),
      planned = .ms_planned(fit_ss, spec, d, params[["planned"]], alpha, as.character(params[["planned_adjust"]] %||% "none"), exp_scale = .ms_ratio_link(fit_ss)),
      coding = spec$coding,
      influence = list(max_cooks = max(cooks, na.rm = TRUE), n_cooks = sum(cooks > 4 / length(cooks), na.rm = TRUE),
                       max_leverage = max(hat), n_std3 = sum(abs(std) > 3, na.rm = TRUE))
    )
    if (!is.null(nesting)) {
      out$nesting_warning <- paste0("**Do not interpret these tests for ", nesting$inner, " and ", nesting$outer,
                                    ":** ", .lm_nesting_text(nesting), ".",
                                    " In this Type I table, whichever is entered first absorbs the other's effect.")
    }
    if (binary) out$binary_summary <- .glm_binary_summary(fit, .num(params[["cutoff"]], 0.5))

    plot_n <- 5000L
    take <- if (length(y) > plot_n) unique(round(seq(1, length(y), length.out = plot_n))) else seq_along(y)
    out$plot <- list(fitted = as.numeric(stats::predict(fit, type = "link"))[take],
                     residuals = as.numeric(deviance_residuals)[take], thinned = length(y) > plot_n)

    save <- list()
    if (isTRUE(params[["save_fitted"]])) save$fitted <- .lm_pad(fitted_values, spec)
    if (isTRUE(params[["save_linear"]])) save$linear <- .lm_pad(stats::predict(fit, type = "link"), spec)
    if (isTRUE(params[["save_deviance"]])) save$deviance <- .lm_pad(deviance_residuals, spec)
    if (isTRUE(params[["save_pearson"]])) save$pearson <- .lm_pad(stats::residuals(fit, type = "pearson"), spec)
    if (isTRUE(params[["save_standardized"]])) save$standardized <- .lm_pad(std, spec)
    if (isTRUE(params[["save_leverage"]])) save$leverage <- .lm_pad(hat, spec)
    if (isTRUE(params[["save_cooks"]])) save$cooks <- .lm_pad(cooks, spec)
    out$syntax <- .syn_try(.syn_glm(params, spec, d, fit, family, link, ss_type, test, alpha, state$event, trials))
    if (length(save)) out$save <- save
    out
  }
))
