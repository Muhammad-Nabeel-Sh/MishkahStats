# Statistics Desktop - Survival Models on the shared model specification.
#
# Cox proportional hazards regression. Effect tests are explicit comparisons of
# partial likelihoods on the design matrix (.sm_lr_table), so what each type
# compares is visible and tests can recompute it. With cluster-robust SEs the
# likelihood ratio is not valid, so tests are robust Wald tests.

.sm_with_contrasts <- function(d, contrasts) {
  for (tok in names(contrasts)) stats::contrasts(d[[tok]], how.many = ncol(contrasts[[tok]])) <- contrasts[[tok]]
  d
}

.sm_rhs <- function(labels, strata_tok, cluster_tok) {
  paste(c(if (length(labels)) labels else "1",
          if (length(strata_tok)) sprintf("strata(%s)", strata_tok),
          if (length(cluster_tok)) sprintf("cluster(%s)", cluster_tok)), collapse = " + ")
}

# Tighter than the default 1e-9, but above the package's Cholesky tolerance
# (about 1.8e-12), which it warns about otherwise. Newton steps converge
# quadratically here, so this reaches the optimum to full working accuracy.
.sm_control <- function() survival::coxph.control(eps = 1e-11, iter.max = 100L)

.sm_fit <- function(labels, d, strata_tok, cluster_tok, ties, env) {
  .need("survival")
  f <- stats::as.formula(paste("survival::Surv(.y., .s.) ~", .sm_rhs(labels, strata_tok, cluster_tok)), env = env)
  ctl <- .sm_control()
  if (is.null(d$.w.)) {
    survival::coxph(f, data = d, ties = ties, control = ctl, model = TRUE)
  } else {
    survival::coxph(f, data = d, weights = .w., ties = ties, control = ctl, model = TRUE)
  }
}

# Partial log-likelihood of a model with these design columns.
.sm_loglik <- function(x, d, strata_tok, ties) {
  y <- survival::Surv(d$.y., d$.s.)
  st <- if (length(strata_tok)) d[[strata_tok]] else NULL
  w <- d$.w.
  ctl <- .sm_control()
  dat <- list(y = y, st = st, w = w, x = x)
  rhs <- c(if (ncol(x)) "x" else "1", if (!is.null(st)) "strata(st)")
  f <- stats::as.formula(paste("y ~", paste(rhs, collapse = " + ")), env = list2env(dat))
  fit <- suppressWarnings(if (is.null(w)) {
    survival::coxph(f, ties = ties, control = ctl)
  } else {
    survival::coxph(f, weights = w, ties = ties, control = ctl)
  })
  list(loglik = fit$loglik[[length(fit$loglik)]], rank = sum(!is.na(stats::coef(fit))))
}

# The sum-coded fixed-effects design, without its intercept column (absorbed in a
# Cox model's baseline hazard), with each column's term.
.sm_design <- function(labels, d_ss) {
  tt <- stats::terms(stats::as.formula(paste("~", paste(labels, collapse = " + "))))
  x <- stats::model.matrix(tt, data = d_ss)
  assign <- attr(x, "assign")
  keep <- assign != 0L
  list(x = x[, keep, drop = FALSE], assign = assign[keep], terms = tt)
}

.sm_lr_table <- function(labels, d_ss, strata_tok, ties, ss_type, spec) {
  design <- .sm_design(labels, d_ss)
  x <- design$x
  assign <- design$assign
  tt <- design$terms
  term_labels <- attr(tt, "term.labels")
  fac <- attr(tt, "factors")
  full <- .sm_loglik(x, d_ss, strata_tok, ties)
  rows <- lapply(seq_along(term_labels), function(k) {
    higher <- which(vapply(seq_along(term_labels), function(j) {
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
    with_term <- if (all(keep_with)) full else .sm_loglik(x[, keep_with, drop = FALSE], d_ss, strata_tok, ties)
    without <- .sm_loglik(x[, keep_without, drop = FALSE], d_ss, strata_tok, ties)
    df <- with_term$rank - without$rank
    stat <- max(2 * (with_term$loglik - without$loglik), 0)
    list(stat = stat, df = df, p = stats::pchisq(stat, df, lower.tail = FALSE))
  })
  list(term = .ms_display(term_labels, spec), stat = vapply(rows, `[[`, 0, "stat"),
       df = vapply(rows, `[[`, 0, "df"), p = vapply(rows, `[[`, 0, "p"))
}

.sm_wald_table <- function(fit_ss, spec) {
  # Every coefficient of a term together, using the fit's (possibly robust) covariance.
  est <- stats::coef(fit_ss)
  v <- stats::vcov(fit_ss)
  keep <- !is.na(est)
  x <- stats::model.matrix(fit_ss)
  assign <- attr(x, "assign")
  labels <- attr(stats::delete.response(stats::terms(fit_ss)), "term.labels")
  fixed <- labels[!grepl("^(strata|cluster)\\(", labels)]
  rows <- lapply(seq_along(fixed), function(k) {
    idx <- which(names(est) %in% colnames(x)[assign == match(fixed[[k]], labels)] & keep)
    b <- est[idx]
    stat <- as.numeric(t(b) %*% solve(v[idx, idx, drop = FALSE], b))
    list(stat = stat, df = length(idx), p = stats::pchisq(stat, length(idx), lower.tail = FALSE))
  })
  list(term = .ms_display(fixed, spec), stat = vapply(rows, `[[`, 0, "stat"),
       df = vapply(rows, `[[`, 0, "df"), p = vapply(rows, `[[`, 0, "p"))
}

.sm_coefficients <- function(fit, spec, alpha) {
  s <- summary(fit)
  tab <- as.data.frame(s$coefficients)
  est <- stats::coef(fit)
  keep <- !is.na(est)
  b <- est[keep]
  se <- sqrt(diag(stats::vcov(fit)[keep, keep, drop = FALSE]))
  stat <- b / se
  q <- stats::qnorm(1 - alpha / 2)
  list(term = .ms_display(names(b), spec), b = unname(b), se = unname(se), stat = unname(stat),
       p = unname(2 * stats::pnorm(abs(stat), lower.tail = FALSE)),
       low = unname(b - q * se), high = unname(b + q * se), aliased = .ms_display(names(est)[!keep], spec))
}

# Kaplan-Meier by cell of the factors: table, curves and log-rank test.
.sm_km <- function(spec, d, alpha) {
  toks <- unlist(spec$map[spec$factors], use.names = FALSE)
  y <- survival::Surv(d$.y., d$.s.)
  conf <- 1 - alpha
  group <- if (length(toks)) interaction(d[toks], drop = TRUE, sep = " / ", lex.order = TRUE) else NULL
  if (!is.null(group) && nlevels(group) > 20L) return(NULL)
  dat <- list(y = y, group = group, w = d$.w.)
  f <- stats::as.formula(if (is.null(group)) "y ~ 1" else "y ~ group", env = list2env(dat))
  fit <- if (is.null(d$.w.)) {
    survival::survfit(f, conf.int = conf)
  } else {
    survival::survfit(f, weights = w, conf.int = conf)
  }
  q <- as.data.frame(summary(fit)$table)
  if (is.null(group)) q <- as.data.frame(t(summary(fit)$table))
  names_col <- if (is.null(group)) "All" else sub("^group=", "", rownames(q))
  strata_sizes <- if (is.null(group)) length(fit$time) else fit$strata
  ends <- cumsum(strata_sizes)
  starts <- c(1L, utils::head(ends, -1L) + 1L)
  curves <- lapply(seq_along(names_col), function(i) {
    idx <- seq.int(starts[[i]], ends[[i]])
    take <- if (length(idx) > 1000L) idx[unique(round(seq(1, length(idx), length.out = 1000L)))] else idx
    list(name = names_col[[i]], time = c(0, fit$time[take]), surv = c(1, fit$surv[take]))
  })
  out <- list(group = names_col, n = q[["records"]], events = q[["events"]], median = q[["median"]],
              low = q[[grep("LCL$", names(q))[[1L]]]], high = q[[grep("UCL$", names(q))[[1L]]]], curves = curves)
  if (!is.null(group)) {
    sd <- if (is.null(d$.w.)) survival::survdiff(f) else NULL
    if (!is.null(sd)) {
      out$logrank <- list(stat = unname(sd$chisq), df = length(sd$n) - 1L,
                          p = stats::pchisq(unname(sd$chisq), length(sd$n) - 1L, lower.tail = FALSE))
    }
  }
  out
}

.sm_hazard_ratios <- function(fit_ss, spec, d_ss, text, adjust, alpha) {
  if (!nzchar(trimws(text))) return(NULL)
  .need("emmeans")
  level <- 1 - alpha
  lapply(.lm_emm_specs(text, spec), function(e) {
    toks <- unlist(spec$map[e$main], use.names = FALSE)
    by <- if (length(e$by)) unlist(spec$map[e$by], use.names = FALSE) else NULL
    g <- suppressMessages(emmeans::emmeans(fit_ss, specs = toks, by = by, data = d_ss))
    adj <- if (adjust == "skip") "none" else adjust
    sm <- summary(emmeans::contrast(g, "pairwise", adjust = adj), type = "response", level = level, infer = c(TRUE, TRUE))
    pt <- as.data.frame(sm)
    label <- as.character(pt$contrast)
    for (nm in c(e$main, e$by)) label <- gsub(spec$map[[nm]], paste0(nm, " "), label, fixed = TRUE)
    out <- list(spec = e$text, main = e$main, by = e$by, contrast = label,
                within = if (length(by)) do.call(paste, c(lapply(by, function(t) as.character(pt[[t]])), sep = ", ")) else NULL,
                ratio = .glm_first_column(pt, c("ratio", "estimate")), se = pt$SE,
                stat = .glm_first_column(pt, c("z.ratio", "t.ratio")), p = pt$p.value,
                low = .glm_first_column(pt, c("asymp.LCL", "lower.CL")),
                high = .glm_first_column(pt, c("asymp.UCL", "upper.CL")),
                note = paste0(paste(attr(sm, "mesg"), collapse = ". "), "."))
    if (length(by)) out$simple <- .lm_simple_effects(g, by, Inf)
    out
  })
}

.sm_blocks <- function(spec, d, strata_tok, cluster_tok, ties, env) {
  if (is.null(spec$blocks)) return(NULL)
  fit_of <- function(labels) suppressWarnings(.sm_fit(labels, d, strata_tok, character(0), ties, env))
  cumulative <- character(0)
  previous <- fit_of(cumulative)
  rows <- list()
  for (i in seq_along(spec$blocks)) {
    added <- setdiff(spec$blocks[[i]], cumulative)
    if (!length(added)) stop(sprintf("block %d adds no new term", i), call. = FALSE)
    cumulative <- c(cumulative, added)
    fit <- fit_of(cumulative)
    ll0 <- previous$loglik[[length(previous$loglik)]]
    ll1 <- fit$loglik[[length(fit$loglik)]]
    df <- sum(!is.na(stats::coef(fit))) - sum(!is.na(stats::coef(previous)))
    stat <- 2 * (ll1 - ll0)
    rows[[i]] <- list(block = i, added = paste(.ms_display(added, spec), collapse = ", "), loglik = ll1, stat = stat,
                      df = df, p = stats::pchisq(stat, df, lower.tail = FALSE), aic = stats::AIC(fit), bic = stats::BIC(fit))
    previous <- fit
  }
  rows
}

# Multiple imputation (model_mi.R). The imputation model uses the event indicator
# and the Nelson-Aalen cumulative hazard at each time, not the time itself
# (White & Royston 2009); cluster ids are left out. Tests are Wald (D1), z-based.
.sm_mi <- function(spec, params, out_base, strata_tok, cluster_tok, ties, alpha) {
  settings <- .mi_settings(params)
  d <- spec$d
  base <- survival::basehaz(survival::coxph(survival::Surv(d$.y., d$.s.) ~ 1, control = .sm_control()), centered = FALSE)
  hazard <- base$hazard[match(d$.y., base$time)]
  hazard[d$.y. < min(base$time)] <- 0
  imputed <- .mi_impute(spec, settings, aux = list(.H. = hazard), exclude = c(".y.", cluster_tok))
  env <- environment()
  notes <- character(0)
  fit_fn <- function(dat, coding) {
    withCallingHandlers(.sm_fit(spec$labels, .sm_with_contrasts(dat, coding), strata_tok, cluster_tok, ties, env),
                        warning = function(w) {
                          notes <<- union(notes, conditionMessage(w))
                          invokeRestart("muffleWarning")
                        })
  }
  assign_fn <- function(dat) {
    des <- .sm_design(spec$labels, .sm_with_contrasts(dat, spec$sum_contrasts))
    list(assign = des$assign, term_labels = attr(des$terms, "term.labels"))
  }
  # coxph's variance is the robust (sandwich) one when there is a cluster term.
  pooled <- .mi_fit_pool(spec, imputed, fit_fn, stats::coef, stats::vcov, function(fit) Inf, alpha,
                         assign_fn = assign_fn)
  mi <- .mi_result(spec, settings, imputed, pooled, params)
  mi$notes <- c(mi$notes, notes)
  c(out_base, list(mi = mi))
}

.register_actions(list(
  survival_model = function(params) {
    .need("survival")
    status_name <- .role_names(params, "status")
    if (!length(status_name)) stop("select the event status variable", call. = FALSE)
    state <- new.env(parent = emptyenv())
    event_text <- trimws(as.character(params[["event"]] %||% ""))
    event_column <- function(p) {
      v <- .as_column(p$data[[status_name]])
      ok <- !is.na(v)
      lv <- if (is.numeric(v)) as.character(sort(unique(v[ok]))) else sort(unique(as.character(v[ok])), method = "radix")
      # One value is valid when nobody was censored, if we can tell what it means.
      single_is_clear <- length(lv) == 1L && (nzchar(event_text) || lv %in% c("0", "1"))
      if (length(lv) != 2L && !single_is_clear) {
        stop(sprintf(paste0("the status variable '%s' needs two values, event and censored; it has %d. ",
                            "If it has one, say which value means the event."),
                     status_name, length(lv)), call. = FALSE)
      }
      event <- if (nzchar(event_text)) event_text else if (length(lv) == 2L) lv[[2L]] else "1"
      if (length(lv) == 1L && !nzchar(event_text) && lv != "1") lv <- c(lv, event)
      if (!(event %in% lv)) {
        stop(sprintf("'%s' is not a value of '%s' (found: %s)", event, status_name, paste(lv, collapse = ", ")), call. = FALSE)
      }
      state$event <- event
      state$censored <- setdiff(lv, event)
      out <- rep(NA_real_, length(v))
      out[ok] <- as.numeric(as.character(v[ok]) == event)
      list(.s. = out)
    }
    time_check <- function(y, name) {
      if (!is.numeric(y)) stop(sprintf("the time variable '%s' must be numeric", name), call. = FALSE)
      if (any(y < 0, na.rm = TRUE)) stop(sprintf("the time variable '%s' has negative values", name), call. = FALSE)
      y
    }
    params$intercept <- TRUE
    spec <- .ms_build(params, time_check, group_roles = c("strata", "cluster"), extra_columns = event_column,
                      extra_labels = c(.s. = status_name))
    alpha <- .num(params$alpha, 0.05)
    ties <- as.character(params$ties %||% "efron")
    if (!ties %in% c("efron", "breslow", "exact")) stop("ties must be efron, breslow or exact", call. = FALSE)
    ss_type <- as.character(params$ss_type %||% "3")
    if (!ss_type %in% c("1", "2", "3")) stop("the test type must be I, II or III", call. = FALSE)
    strata_name <- .role_names(params, "strata")
    cluster_name <- .role_names(params, "cluster")
    strata_tok <- if (length(strata_name)) spec$map[[strata_name]] else character(0)
    cluster_tok <- if (length(cluster_name)) spec$map[[cluster_name]] else character(0)
    robust <- length(cluster_tok) > 0L
    test <- if (robust) "Wald" else if (ss_type == "1") "LR" else as.character(params$test %||% "LR")

    d0 <- spec$d
    n_events <- sum(d0$.s. == 1)
    if (n_events == 0L) stop("no events in the complete cases, so a hazard cannot be estimated", call. = FALSE)
    if (spec$mi) {
      base <- list(time = spec$y_name, status = status_name, event = state$event, censored = state$censored,
                   formula = paste(.ms_display(spec$labels, spec), collapse = " + "),
                   strata = strata_name, cluster = cluster_name, weight = spec$weight, factors = spec$factors,
                   covariates = spec$covariates, unused = spec$unused, ties = ties, robust = robust,
                   contrast = spec$contrast, alpha = alpha, n = nrow(d0), n_total = spec$n_total,
                   n_excluded = spec$n_excluded, n_events = n_events,
                   missing_mode = spec$missing_mode, missing_by_var = spec$missing_by_var)
      return(.sm_mi(spec, params, base, strata_tok, cluster_tok, ties, alpha))
    }
    d <- .sm_with_contrasts(d0, spec$contrasts)
    d_ss <- .sm_with_contrasts(d0, spec$sum_contrasts)

    notes <- character(0)
    env <- environment()
    quietly <- function(data) {
      withCallingHandlers(
        tryCatch(.sm_fit(spec$labels, data, strata_tok, cluster_tok, ties, env), error = function(e) {
          stop(sprintf("the model could not be fitted: %s", conditionMessage(e)), call. = FALSE)
        }),
        warning = function(w) {
          notes <<- union(notes, conditionMessage(w))
          invokeRestart("muffleWarning")
        })
    }
    fit <- quietly(d)
    fit_ss <- quietly(d_ss)
    .lm_refuse_aliased(fit_ss, spec, ss_type, what = "tests")

    tests <- if (test == "Wald") .sm_wald_table(fit_ss, spec) else .sm_lr_table(spec$labels, d_ss, strata_tok, ties, ss_type, spec)
    s <- summary(fit)
    n_params <- sum(!is.na(stats::coef(fit)))
    conc <- s$concordance
    # Coefficients growing without bound: a predictor that orders the events perfectly.
    separated <- any(grepl("converge", notes, fixed = TRUE)) || any(abs(stats::coef(fit)) > 15, na.rm = TRUE)

    out <- list(
      time = spec$y_name, status = status_name, event = state$event, censored = state$censored,
      formula = paste(.ms_display(spec$labels, spec), collapse = " + "),
      strata = strata_name, cluster = cluster_name, weight = spec$weight, factors = spec$factors,
      covariates = spec$covariates, unused = spec$unused, ties = ties, ss_type = ss_type, test = test, robust = robust,
      contrast = spec$contrast, alpha = alpha, separated = separated, notes = notes,
      n = nrow(d0), n_total = spec$n_total, n_excluded = spec$n_excluded, n_events = n_events, n_params = n_params,
      missing_mode = spec$missing_mode, missing_by_var = spec$missing_by_var,
      tests = tests,
      coefficients = .sm_coefficients(fit, spec, alpha),
      overall = list(lr = unname(s$logtest[["test"]]), lr_df = unname(s$logtest[["df"]]), lr_p = unname(s$logtest[["pvalue"]]),
                     wald = unname(s$waldtest[["test"]]), wald_df = unname(s$waldtest[["df"]]), wald_p = unname(s$waldtest[["pvalue"]]),
                     score = unname(s$sctest[["test"]]), score_df = unname(s$sctest[["df"]]), score_p = unname(s$sctest[["pvalue"]]),
                     robust = if (robust) unname(s$robscore[["test"]]) else NULL),
      log_lik = fit$loglik[[2L]], log_lik_null = fit$loglik[[1L]], aic = stats::AIC(fit), bic = stats::BIC(fit),
      concordance = unname(conc[["C"]]), concordance_se = unname(conc[["se(C)"]]),
      vif = .lm_vif(fit_ss, spec),
      km = .sm_km(spec, d0, alpha),
      hazard_ratios = .sm_hazard_ratios(fit_ss, spec, d_ss, as.character(params$emm %||% ""),
                                        as.character(params$adjust %||% "tukey"), alpha),
      blocks = .sm_blocks(spec, d, strata_tok, cluster_tok, ties, env)
    )
    if (!identical(params$ph_test, FALSE)) {
      z <- tryCatch(survival::cox.zph(fit_ss), error = function(e) e)
      if (inherits(z, "error")) {
        out$notes <- c(out$notes, paste0("The proportional hazards test could not be computed: ", conditionMessage(z)))
      } else {
        tab <- as.data.frame(z$table)
        labels <- rownames(tab)
        labels[labels == "GLOBAL"] <- "All terms together"
        out$ph <- list(term = .ms_display(labels, spec), stat = tab[["chisq"]], df = tab[["df"]], p = tab[["p"]])
      }
    }

    save <- list()
    if (isTRUE(params[["save_linear"]])) save$linear <- .lm_pad(stats::predict(fit, type = "lp"), spec)
    if (isTRUE(params[["save_risk"]])) save$risk <- .lm_pad(stats::predict(fit, type = "risk"), spec)
    if (isTRUE(params[["save_martingale"]])) save$martingale <- .lm_pad(stats::residuals(fit, type = "martingale"), spec)
    if (isTRUE(params[["save_deviance"]])) save$deviance <- .lm_pad(stats::residuals(fit, type = "deviance"), spec)
    if (length(save)) out$save <- save
    out
  }
))
