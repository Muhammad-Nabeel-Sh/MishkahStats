# Mishkah Stats - Linear Models (ANOVA / ANCOVA / regression in one dialog).
#
# See model_spec.R for the specification. SS and estimated marginal means come
# from a sum-to-zero fit (Type III needs it; Type I/II and EMMs do not depend on
# the coding); coefficients use the coding the user asked for.

.lm_fit <- function(f, d, contrasts) {
  used <- contrasts[intersect(names(contrasts), all.vars(f))]
  if (!length(used)) used <- NULL
  if (is.null(d$.w.)) {
    stats::lm(f, data = d, contrasts = used)
  } else {
    stats::lm(f, data = d, weights = .w., contrasts = used)
  }
}

.lm_empty_cells <- function(spec, d) {
  toks <- unlist(spec$map[spec$factors], use.names = FALSE)
  if (length(toks) < 2L) return(0L)
  sum(table(d[toks]) == 0L)
}

# Factor pairs in an aliased model where each level of `inner` occurs in only one
# level of `outer` (Subject within Sex), so their effects cannot be separated.
# The explanation names the likely design, because no SS type can fix this.
.lm_nesting <- function(fit, spec) {
  if (!anyNA(stats::coef(fit))) return(NULL)
  labels <- attr(stats::terms(fit), "term.labels")
  used <- spec$factors[vapply(spec$factors, function(nm) {
    any(grepl(spec$map[[nm]], labels, fixed = TRUE))
  }, logical(1L))]
  pairs <- expand.grid(inner = used, outer = used, stringsAsFactors = FALSE)
  pairs <- pairs[pairs$inner != pairs$outer, , drop = FALSE]
  d <- fit$model
  for (i in seq_len(nrow(pairs))) {
    a <- d[[spec$map[[pairs$inner[[i]]]]]]
    b <- d[[spec$map[[pairs$outer[[i]]]]]]
    if (nlevels(a) > nlevels(b) && all(rowSums(table(a, b) > 0L) == 1L)) {
      return(list(inner = pairs$inner[[i]], outer = pairs$outer[[i]]))
    }
  }
  NULL
}

.lm_nesting_text <- function(n) {
  sprintf(paste0("each level of '%s' occurs in only one level of '%s' (%s is nested within %s), so their ",
                 "effects cannot be separated. If %s identifies people or units measured more than once, ",
                 "use Linear Mixed Model (under Mixed Models) with %s as the random effect: Linear Models ",
                 "would treat those measurements as independent. Otherwise keep only one of the two"),
          n$inner, n$outer, n$inner, n$outer, n$inner, n$inner)
}

.lm_refuse_aliased <- function(fit, spec, ss_type, what = "sums of squares") {
  bad <- names(stats::coef(fit))[is.na(stats::coef(fit))]
  if (!length(bad) || ss_type == "1") return(invisible())
  empty <- .lm_empty_cells(spec, fit$model)
  nesting <- .lm_nesting(fit, spec)
  why <- if (!is.null(nesting)) {
    paste0(.lm_nesting_text(nesting), ". Changing the SS type would not fix this")
  } else if (empty > 0L) {
    sprintf("the design has %d empty cell(s), so its highest interaction cannot be estimated. Remove that interaction from the model terms, or use Type I, whose tests depend on term order", empty)
  } else {
    sprintf("%s is a linear combination of the other terms. Remove it from the model", .ms_display(bad[[1L]], spec))
  }
  stop(sprintf("Type %s %s are not defined here: %s.",
               c("2" = "II", "3" = "III")[[ss_type]], what, why), call. = FALSE)
}

.lm_anova_table <- function(fit_ss, spec, ss_type, conf) {
  a <- if (ss_type == "1") {
    stats::anova(fit_ss)
  } else {
    .need("car")
    car::Anova(fit_ss, type = if (ss_type == "3") 3L else 2L)
  }
  a <- as.data.frame(a)
  rows <- rownames(a)
  a <- a[rows != "Residuals", , drop = FALSE]
  sse <- sum(stats::weighted.residuals(fit_ss)^2)
  dfe <- stats::df.residual(fit_ss)
  ss <- a[["Sum Sq"]]
  dfn <- a[["Df"]]
  f <- a[["F value"]]
  eta <- ss / (ss + sse)
  n_obs <- stats::nobs(fit_ss)
  omega <- pmax(dfn * (f - 1) / (dfn * (f - 1) + n_obs), 0)
  ci <- t(mapply(.ms_eta_ci, f, dfn, MoreArgs = list(df2 = dfe, conf = conf)))
  is_int <- rownames(a) == "(Intercept)"
  eta[is_int] <- NA_real_
  omega[is_int] <- NA_real_
  ci[is_int, ] <- NA_real_
  labels <- rownames(a)
  labels[is_int] <- "Intercept"
  list(term = .ms_display(labels, spec), ss = ss, df = dfn, ms = ss / dfn, f = f,
       p = a[["Pr(>F)"]], eta = eta, omega = omega, eta_low = ci[, 1L], eta_high = ci[, 2L])
}

.lm_coefficients <- function(fit, spec, robust, alpha) {
  s <- summary(fit)
  est <- stats::coef(fit)
  keep <- !is.na(est)
  b <- est[keep]
  dfe <- stats::df.residual(fit)
  v <- if (robust != "none") {
    .need("sandwich")
    sandwich::vcovHC(fit, type = robust)
  } else {
    stats::vcov(fit)[keep, keep, drop = FALSE]
  }
  se <- sqrt(diag(v))
  tv <- b / se
  p <- 2 * stats::pt(abs(tv), dfe, lower.tail = FALSE)
  q <- stats::qt(1 - alpha / 2, dfe)

  x <- stats::model.matrix(fit)[, keep, drop = FALSE]
  wt <- stats::weights(fit)
  wt <- if (is.null(wt)) rep(1, nrow(x)) else wt
  wsd <- function(z) {
    m <- sum(wt * z) / sum(wt)
    sqrt(sum(wt * (z - m)^2) / (length(z) - 1L))
  }
  y <- fit$model[[1L]]
  beta <- apply(x, 2L, wsd) / wsd(y) * b
  is_int <- names(b) == "(Intercept)"
  beta[is_int] <- NA_real_
  partial <- tv / sqrt(tv^2 + dfe)
  semi <- tv * sqrt((1 - s$r.squared) / dfe)
  partial[is_int] <- NA_real_
  semi[is_int] <- NA_real_
  if (robust != "none" || !spec$intercept) {
    partial[] <- NA_real_
    semi[] <- NA_real_
  }
  labels <- names(b)
  labels[is_int] <- "Intercept"
  list(term = .ms_display(labels, spec), b = unname(b), se = unname(se), t = unname(tv),
       p = unname(p), low = unname(b - q * se), high = unname(b + q * se),
       beta = unname(beta), partial = unname(partial), semipartial = unname(semi),
       aliased = .ms_display(names(est)[!keep], spec))
}

.lm_vif <- function(fit_ss, spec) {
  if (length(attr(stats::terms(fit_ss), "term.labels")) < 2L) return(NULL)
  if (any(attr(stats::terms(fit_ss), "order") > 1L)) return(NULL)  # needs centring to mean anything
  .need("car")
  v <- tryCatch(suppressMessages(car::vif(fit_ss)), error = function(e) NULL)
  if (is.null(v)) return(NULL)
  if (is.matrix(v)) {
    list(term = .ms_display(rownames(v), spec), gvif = unname(v[, 1L]), df = unname(v[, 2L]),
         adjusted = unname(v[, 3L]))
  } else {
    list(term = .ms_display(names(v), spec), gvif = unname(v), df = rep(1, length(v)), adjusted = unname(sqrt(v)))
  }
}

# Each block adds its terms to the previous ones; all fits use the same cases.
.lm_blocks <- function(spec, d, env, contrasts) {
  if (is.null(spec$blocks)) return(NULL)
  cumulative <- character(0)
  rows <- list()
  fit_of <- function(labels) {
    f <- if (length(labels)) {
      .ms_formula(labels, spec$intercept, env)
    } else {
      stats::as.formula(paste0(".y. ~ ", if (spec$intercept) "1" else "0"), env = env)
    }
    .lm_fit(f, d, contrasts)
  }
  previous <- fit_of(character(0))
  for (i in seq_along(spec$blocks)) {
    added <- setdiff(spec$blocks[[i]], cumulative)
    if (!length(added)) {
      stop(sprintf("block %d adds no new term", i), call. = FALSE)
    }
    cumulative <- c(cumulative, added)
    fit <- fit_of(cumulative)
    cmp <- as.data.frame(stats::anova(previous, fit))
    s <- summary(fit)
    r2_prev <- if (length(stats::coef(previous)) > as.integer(spec$intercept)) summary(previous)$r.squared else 0
    rows[[i]] <- list(block = i, added = paste(.ms_display(added, spec), collapse = ", "),
                      r2 = s$r.squared, adj_r2 = s$adj.r.squared, delta_r2 = s$r.squared - r2_prev,
                      f = cmp[["F"]][[2L]], df1 = cmp[["Df"]][[2L]], df2 = stats::df.residual(fit),
                      p = cmp[["Pr(>F)"]][[2L]], aic = stats::AIC(fit), bic = stats::BIC(fit))
    previous <- fit
  }
  rows
}

# "A", "A:B", "A * B" (cells) or "A | B" (A within each level of B).
.lm_emm_specs <- function(text, spec) {
  parts <- trimws(unlist(strsplit(gsub("×", ":", text, fixed = TRUE), ",", fixed = TRUE)))
  parts <- parts[nzchar(parts)]
  name_of <- function(tok) {
    nm <- gsub("`", "", trimws(tok), fixed = TRUE)
    if (!(nm %in% spec$factors)) {
      stop(sprintf("'%s' in estimated marginal means is not a selected factor", nm), call. = FALSE)
    }
    nm
  }
  lapply(parts, function(p) {
    pieces <- strsplit(p, "|", fixed = TRUE)[[1L]]
    if (length(pieces) > 2L) stop(sprintf("could not read '%s'; use A | B", p), call. = FALSE)
    main <- vapply(trimws(unlist(strsplit(pieces[[1L]], "[:*]"))), name_of, character(1L), USE.NAMES = FALSE)
    by <- if (length(pieces) == 2L) {
      vapply(trimws(unlist(strsplit(pieces[[2L]], "[:*]"))), name_of, character(1L), USE.NAMES = FALSE)
    } else {
      character(0)
    }
    list(text = p, main = main, by = by)
  })
}

# F for "all these means are equal" within each `by` group, from the estimates
# and their covariance. (emmeans::joint_tests rounds F to 3 decimals.)
.lm_simple_effects <- function(g, by, df2) {
  ctr <- emmeans::contrast(g, "pairwise", adjust = "none")
  keys <- do.call(paste, c(lapply(by, function(t) as.character(ctr@grid[[t]])), sep = ", "))
  keep <- !is.na(ctr@bhat)
  b <- ctr@bhat[keep]
  rows <- lapply(unique(keys), function(k) {
    l <- ctr@linfct[keys == k, keep, drop = FALSE]
    q <- qr(t(l))
    l <- l[q$pivot[seq_len(q$rank)], , drop = FALSE]
    est <- l %*% b
    f <- as.numeric(t(est) %*% solve(l %*% ctr@V %*% t(l), est)) / q$rank
    list(by = k, df1 = q$rank, f = f, p = stats::pf(f, q$rank, df2, lower.tail = FALSE))
  })
  list(by = vapply(rows, `[[`, "", "by"), df1 = vapply(rows, `[[`, 0L, "df1"), df2 = rep(df2, length(rows)),
       f = vapply(rows, `[[`, 0, "f"), p = vapply(rows, `[[`, 0, "p"))
}

.lm_emmeans <- function(fit_ss, spec, d, text, adjust, alpha) {
  if (!nzchar(trimws(text))) return(NULL)
  .need("emmeans")
  emm_specs <- .lm_emm_specs(text, spec)
  level <- 1 - alpha
  lapply(emm_specs, function(e) {
    toks <- unlist(spec$map[e$main], use.names = FALSE)
    by <- if (length(e$by)) unlist(spec$map[e$by], use.names = FALSE) else NULL
    g <- suppressMessages(emmeans::emmeans(fit_ss, specs = toks, by = by, data = d))
    tab <- as.data.frame(summary(g, level = level, infer = c(TRUE, FALSE)))
    cols <- c(e$main, e$by)
    levels_of <- lapply(c(toks, by), function(t) as.character(tab[[t]]))
    names(levels_of) <- cols
    out <- list(spec = e$text, main = e$main, by = e$by, levels = levels_of,
                emmean = tab$emmean, se = tab$SE, df = tab$df,
                low = tab$lower.CL, high = tab$upper.CL)
    if (adjust != "skip" && nrow(tab) > 1L) {
      adj <- if (adjust == "none") "none" else adjust
      sm <- summary(emmeans::contrast(g, "pairwise", adjust = adj), level = level, infer = c(TRUE, TRUE))
      pt <- as.data.frame(sm)
      label <- as.character(pt$contrast)
      for (nm in c(e$main, e$by)) {
        label <- gsub(spec$map[[nm]], paste0(nm, " "), label, fixed = TRUE)
      }
      out$pairs <- list(contrast = label, by = if (length(by)) do.call(paste, c(lapply(by, function(t) as.character(pt[[t]])), sep = ", ")) else NULL,
                        estimate = pt$estimate, se = pt$SE, df = pt$df, t = pt$t.ratio,
                        p = pt$p.value, low = pt$lower.CL, high = pt$upper.CL,
                        note = paste0(paste(attr(sm, "mesg"), collapse = ". "), "."))
    }
    if (length(by)) out$simple <- .lm_simple_effects(g, by, stats::df.residual(fit_ss))
    out
  })
}

# Planned contrasts, and for a one-way design without covariates or weights the
# version that does not assume equal variances (SPSS ONEWAY's second row): each
# group's own variance, with Welch-Satterthwaite df.
.lm_planned <- function(fit_ss, spec, d, params, alpha) {
  out <- .ms_planned(fit_ss, spec, d, params[["planned"]], alpha, as.character(params[["planned_adjust"]] %||% "none"))
  if (is.null(out)) return(NULL)
  one_way <- length(spec$labels) == 1L && length(spec$factors) == 1L && !length(spec$covariates) &&
    is.null(d$.w.) && spec$labels == spec$map[[spec$factors]]
  if (one_way) {
    g <- d[[spec$map[[spec$factors]]]]
    n <- tabulate(g, nlevels(g))
    v <- tapply(d$.y., g, stats::var)
    m <- tapply(d$.y., g, mean)
    q <- stats::qt(1 - alpha / 2, 1)
    specs <- .ms_planned_specs(params[["planned"]], spec, d)
    w <- lapply(specs, `[[`, "weights")
    out[[1L]]$welch <- lapply(w, function(c) {
      terms <- c^2 * v / n
      se <- sqrt(sum(terms))
      df <- sum(terms)^2 / sum(terms^2 / (n - 1))
      est <- sum(c * m)
      q <- stats::qt(1 - alpha / 2, df)
      list(estimate = est, se = se, df = df, t = est / se, p = 2 * stats::pt(abs(est / se), df, lower.tail = FALSE),
           low = est - q * se, high = est + q * se)
    })
  }
  out
}

.lm_assumptions <- function(fit, spec, d, center) {
  out <- list()
  toks <- unlist(spec$map[spec$factors], use.names = FALSE)
  res <- stats::residuals(fit)
  if (length(toks) && is.null(d$.w.)) {
    .need("car")
    group <- interaction(d[toks], drop = TRUE, sep = " / ")
    if (min(table(group)) >= 2L) {
      lt <- as.data.frame(car::leveneTest(res ~ group, center = if (center == "median") stats::median else mean))
      out$levene <- list(center = center, f = lt[["F value"]][[1L]], df1 = lt[["Df"]][[1L]],
                         df2 = lt[["Df"]][[2L]], p = lt[["Pr(>F)"]][[1L]])
    }
  }
  if (length(res) >= 3L && length(res) <= 5000L && stats::sd(res) > 0) {
    sw <- stats::shapiro.test(res)
    out$shapiro <- list(w = unname(sw$statistic), p = sw$p.value)
  }
  .need("lmtest")
  bp <- tryCatch(lmtest::bptest(fit), error = function(e) NULL)
  if (!is.null(bp)) out$bp <- list(stat = unname(bp$statistic), df = unname(bp$parameter), p = bp$p.value)

  # Homogeneity of regression slopes: add every factor x covariate interaction.
  if (length(toks) && length(spec$covariates)) {
    covs <- unlist(spec$map[spec$covariates], use.names = FALSE)
    extra <- as.vector(outer(toks, covs, paste, sep = ":"))
    have <- attr(stats::terms(fit), "term.labels")
    same <- function(a) {
      any(vapply(strsplit(have, ":", fixed = TRUE), function(p) setequal(p, strsplit(a, ":", fixed = TRUE)[[1L]]), logical(1L)))
    }
    extra <- extra[!vapply(extra, same, logical(1L))]
    if (length(extra)) {
      bigger <- .lm_fit(.ms_formula(c(have, extra), spec$intercept, environment()), d, spec$sum_contrasts)
      cmp <- as.data.frame(stats::anova(fit, bigger))
      out$slopes <- list(f = cmp[["F"]][[2L]], df1 = cmp[["Df"]][[2L]], df2 = cmp[["Res.Df"]][[2L]],
                         p = cmp[["Pr(>F)"]][[2L]])
    }
  }
  out
}

.lm_descriptives <- function(spec, d) {
  toks <- unlist(spec$map[spec$factors], use.names = FALSE)
  if (!length(toks)) return(NULL)
  group <- interaction(d[toks], drop = TRUE, lex.order = TRUE)
  if (nlevels(group) > 100L) return(NULL)
  first <- !duplicated(group)
  ord <- order(as.integer(group[first]))
  levels_of <- lapply(toks, function(t) as.character(d[[t]][first][ord]))
  names(levels_of) <- spec$factors
  list(levels = levels_of,
       n = as.vector(tapply(d$.y., group, length)),
       mean = as.vector(tapply(d$.y., group, mean)),
       sd = as.vector(tapply(d$.y., group, stats::sd)))
}

# A vector for the complete cases, spread over all rows (NA where excluded).
.lm_pad <- function(x, spec) {
  out <- rep(NA_real_, spec$n_total)
  out[spec$kept] <- as.numeric(x)
  out[!is.finite(out)] <- NA_real_
  out
}

# Multiple imputation: pooled coefficients, D1 term tests and pooled R² (model_mi.R).
.lm_mi <- function(spec, params, alpha, robust) {
  settings <- .mi_settings(params)
  smc <- if (!length(spec$weight)) list(kind = "lm") else NULL
  imputed <- .mi_impute(spec, settings, params = params, smc = smc)
  env <- environment()
  f <- .ms_formula(spec$labels, spec$intercept, env)
  vcov_fn <- if (robust != "none") {
    .need("sandwich")
    function(fit) sandwich::vcovHC(fit, type = robust)
  } else {
    stats::vcov
  }
  pooled <- .mi_fit_pool(spec, imputed, function(dat, coding) .lm_fit(f, dat, coding), stats::coef, vcov_fn,
                         stats::df.residual, alpha, r2 = spec$intercept)
  if (stats::df.residual(pooled$fits[[1L]]) < 1L) {
    stop("the model uses every observation, so no residual variance is left to test against", call. = FALSE)
  }
  blocks <- if (!is.null(spec$blocks) && length(spec$blocks) > 1L) .mi_blocks(spec, imputed, .lm_fit) else NULL
  base <- .mi_result(spec, settings, imputed, pooled, params)
  if (!is.null(blocks)) {
    base$ignored <- setdiff(base$ignored, "hierarchical blocks")
    base$blocks <- blocks
  }
  base$diagnostics <- tryCatch(.mi_lm_diagnostics(pooled$fits), error = function(e) NULL)
  list(response = spec$y_name, formula = paste(.ms_display(spec$labels, spec), collapse = " + "),
       intercept = spec$intercept, contrast = spec$contrast, robust = robust, alpha = alpha,
       weight = spec$weight, factors = spec$factors, covariates = spec$covariates, unused = spec$unused,
       n = nrow(spec$d), n_total = spec$n_total, n_excluded = spec$n_excluded,
       missing_mode = spec$missing_mode, missing_by_var = spec$missing_by_var,
       mi = c(base,
              .mi_emmeans(pooled$fits, imputed$data, spec, params, alpha, stats::df.residual(pooled$fits[[1L]]),
                          vcov_fn = if (robust != "none") vcov_fn else NULL),
              list(sensitivity = .mi_sensitivity(spec, settings, params, alpha, function(imp) {
                .mi_fit_pool(spec, imp, function(dat, coding) .lm_fit(f, dat, coding), stats::coef, vcov_fn,
                             stats::df.residual, alpha)$coefficients
              }))))
}

.register_actions(list(
  linear_model = function(params) {
    spec <- .ms_build(params)
    d <- spec$d
    alpha <- .num(params[["alpha"]], 0.05)
    ss_type <- as.character(params[["ss_type"]] %||% "3")
    if (!ss_type %in% c("1", "2", "3")) stop("SS type must be I, II or III", call. = FALSE)
    robust <- as.character(params[["robust"]] %||% "none")
    if (!robust %in% c("none", "HC0", "HC1", "HC2", "HC3", "HC4")) stop("unknown robust SE type", call. = FALSE)
    if (spec$mi) return(.lm_mi(spec, params, alpha, robust))

    env <- environment()
    f <- .ms_formula(spec$labels, spec$intercept, env)
    fit <- .lm_fit(f, d, spec$contrasts)
    fit_ss <- .lm_fit(f, d, spec$sum_contrasts)
    if (stats::df.residual(fit) < 1L) {
      stop("the model uses every observation, so no residual variance is left to test against", call. = FALSE)
    }
    .lm_refuse_aliased(fit_ss, spec, ss_type)

    s <- summary(fit)
    res <- stats::residuals(fit)
    fitted <- stats::fitted(fit)
    wt <- stats::weights(fit)
    wt_or_1 <- if (is.null(wt)) rep(1, length(res)) else wt
    sse <- sum(wt_or_1 * res^2)
    y <- d$.y.
    ybar <- if (spec$intercept) sum(wt_or_1 * y) / sum(wt_or_1) else 0
    sst <- sum(wt_or_1 * (y - ybar)^2)
    dfe <- stats::df.residual(fit)
    dfm <- fit$rank - as.integer(spec$intercept)
    fs <- s$fstatistic
    model_p <- if (is.null(fs)) NA_real_ else stats::pf(fs[[1L]], fs[[2L]], fs[[3L]], lower.tail = FALSE)

    term_text <- paste(.ms_display(attr(stats::terms(fit), "term.labels"), spec), collapse = " + ")
    hat <- stats::hatvalues(fit)
    std <- suppressWarnings(stats::rstandard(fit))
    cooks <- suppressWarnings(stats::cooks.distance(fit))

    out <- list(
      response = spec$y_name, formula = term_text, intercept = spec$intercept,
      ss_type = ss_type, contrast = spec$contrast, robust = robust, alpha = alpha,
      weight = spec$weight, factors = spec$factors, covariates = spec$covariates,
      unused = spec$unused, n = nrow(d), n_total = spec$n_total, n_excluded = spec$n_excluded,
      missing_mode = spec$missing_mode, missing_by_var = spec$missing_by_var,
      anova = .lm_anova_table(fit_ss, spec, ss_type, 1 - 2 * alpha),
      model_ss = sst - sse, model_df = dfm, error_ss = sse, error_df = dfe, total_ss = sst,
      r2 = s$r.squared, adj_r2 = s$adj.r.squared, sigma = s$sigma,
      f = if (is.null(fs)) NA_real_ else fs[[1L]], model_p = model_p,
      aic = stats::AIC(fit), bic = stats::BIC(fit),
      coefficients = .lm_coefficients(fit, spec, robust, alpha),
      vif = .lm_vif(fit_ss, spec),
      blocks = .lm_blocks(spec, d, env, spec$contrasts),
      emmeans = .lm_emmeans(fit_ss, spec, d, as.character(params[["emm"]] %||% ""),
                            as.character(params[["adjust"]] %||% "tukey"), alpha),
      planned = .lm_planned(fit_ss, spec, d, params, alpha),
      coding = spec$coding,
      influence = list(max_cooks = max(cooks, na.rm = TRUE), n_cooks = sum(cooks > 4 / length(res), na.rm = TRUE),
                       max_leverage = max(hat), n_std3 = sum(abs(std) > 3, na.rm = TRUE))
    )
    nesting <- .lm_nesting(fit_ss, spec)
    if (!is.null(nesting)) {
      out$nesting_warning <- paste0(
        "**Do not interpret these tests for ", nesting$inner, " and ", nesting$outer, ":** ",
        .lm_nesting_text(nesting),
        ".", " In this Type I table, whichever is entered first absorbs the other's effect.")
    }
    if (!identical(params[["descriptives"]], FALSE)) out$descriptives <- .lm_descriptives(spec, d)
    if (!identical(params[["assumptions"]], FALSE)) {
      out$assumptions <- .lm_assumptions(fit, spec, d, as.character(params[["levene_center"]] %||% "mean"))
    }

    plot_n <- 5000L
    take <- if (length(res) > plot_n) unique(round(seq(1, length(res), length.out = plot_n))) else seq_along(res)
    ok <- is.finite(std)
    theo <- stats::qnorm(stats::ppoints(sum(ok)))
    sorted <- sort(std[ok])
    take_qq <- if (length(sorted) > plot_n) unique(round(seq(1, length(sorted), length.out = plot_n))) else seq_along(sorted)
    out$plot <- list(fitted = as.numeric(fitted[take]), residuals = as.numeric(res[take]),
                     qq_x = theo[take_qq], qq_y = as.numeric(sorted[take_qq]), thinned = length(res) > plot_n)

    save <- list()
    if (isTRUE(params[["save_fitted"]])) save$fitted <- .lm_pad(fitted, spec)
    if (isTRUE(params[["save_residuals"]])) save$residuals <- .lm_pad(res, spec)
    if (isTRUE(params[["save_standardized"]])) save$standardized <- .lm_pad(res / s$sigma, spec)
    if (isTRUE(params[["save_studentized"]])) save$studentized <- .lm_pad(std, spec)
    if (isTRUE(params[["save_deleted"]])) save$deleted <- .lm_pad(suppressWarnings(stats::rstudent(fit)), spec)
    if (isTRUE(params[["save_leverage"]])) save$leverage <- .lm_pad(hat, spec)
    if (isTRUE(params[["save_cooks"]])) save$cooks <- .lm_pad(cooks, spec)
    out$syntax <- .syn_try(.syn_linear(spec, d, fit, ss_type, alpha))
    if (length(save)) out$save <- save
    out
  }
))
