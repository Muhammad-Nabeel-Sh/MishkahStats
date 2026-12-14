# Mishkah Stats — mixed models, GEE, and missing-data handlers.
#
# Packages: lme4, lmerTest, glmmTMB, nlme, geepack, ordinal, emmeans, mmrm,
# performance, DHARMa, clubSandwich, influence.ME, effectsize, mice, naniar,
# broom.mixed. Shared helpers live in dispatch.R.
#
# Roles: y (single), fixed (multi), random (multi slopes), group (multi
# grouping variables), outcome/predictors/time/status/subject, covariates.
# Options: re_terms (free-text random-effects terms, e.g. "1 | school/class"),
# p_method, type3, robust, family, ziformula, cov_struct, contrast, by, spec,
# trend_var, ...
#
# Options may come from a shared project file and column names from a shared
# dataset. Random terms are parsed and checked against an allow-list before
# anything is evaluated, other text options must be from a fixed list or the
# selected columns, and every column reaches a formula through .mixed_bq().

.MIXED_RE_FUNCTIONS <- c("log", "log10", "log2", "log1p", "sqrt", "exp")
.MIXED_TMB_STRUCTURES <- c("us", "cs", "diag", "ar1", "ou", "toep", "hetar1", "homcs", "homdiag")
.MIXED_COV_STRUCTS <- c("us", "toep", "toeph", "ar1", "ar1h", "ad", "adh", "cs", "csh")
.MIXED_CONTRASTS <- c("pairwise", "revpairwise", "tukey", "trt.vs.ctrl", "trt.vs.ctrl1", "trt.vs.ctrlk", "dunnett",
                      "eff", "del.eff", "poly", "consec", "mean_chg", "identity")

# A column name quoted for a formula. Refused rather than escaped: packages deparse
# and re-read formulas internally, which could undo an escape.
.mixed_bq <- function(names) .bq(names)

.mixed_re_column <- function(e, cols) {
  if (!as.character(e) %in% cols) {
    stop(sprintf("'%s' in a random term is not a selected column", as.character(e)), call. = FALSE)
  }
  invisible()
}

.mixed_re_lhs <- function(e, cols) {
  if (is.numeric(e)) {
    if (length(e) == 1L && e %in% c(0, 1)) return(invisible())
    stop("before | in a random term, the only numbers allowed are 0 and 1", call. = FALSE)
  }
  if (is.symbol(e)) return(.mixed_re_column(e, cols))
  if (!is.call(e) || !is.symbol(e[[1L]]) || !is.null(names(e))) {
    stop("could not read a random term; write it like 1 + age | subject", call. = FALSE)
  }
  fn <- as.character(e[[1L]])
  nargs <- length(e) - 1L
  args <- as.list(e)[-1L]
  if ((fn %in% c("+", "-", ":", "*") && nargs == 2L) || (fn == "(" && nargs == 1L)) {
    for (a in args) .mixed_re_lhs(a, cols)
  } else if ((fn == "I" || fn %in% .MIXED_RE_FUNCTIONS) && nargs == 1L) {
    .nls_check(args[[1L]], cols)
  } else if (fn == "poly" && nargs == 2L) {
    k <- args[[2L]]
    if (!is.symbol(args[[1L]]) || !is.numeric(k) || length(k) != 1L || k != round(k) || k < 1 || k > 10) {
      stop("in a random term, use poly(column, degree) with a degree from 1 to 10", call. = FALSE)
    }
    .mixed_re_column(args[[1L]], cols)
  } else {
    stop(sprintf("'%s' is not allowed in a random term", fn), call. = FALSE)
  }
  invisible()
}

.mixed_re_check <- function(e, cols, structures) {
  if (is.call(e) && is.symbol(e[[1L]]) && is.null(names(e))) {
    fn <- as.character(e[[1L]])
    if (fn == "+" && length(e) == 3L) {
      .mixed_re_check(e[[2L]], cols, structures)
      .mixed_re_check(e[[3L]], cols, structures)
      return(invisible())
    }
    if (fn == "(" && length(e) == 2L) return(.mixed_re_check(e[[2L]], cols, structures))
    if (fn %in% c("|", "||") && length(e) == 3L) {
      .mixed_re_lhs(e[[2L]], cols)
      .mm_check_rhs(e[[3L]], cols)  # from mixed_model.R; the left side differs, as it allows functions
      return(invisible())
    }
    # glmmTMB covariance structures wrap one bar: ar1(0 + time | subject).
    if (structures && fn %in% .MIXED_TMB_STRUCTURES && length(e) == 2L) {
      inner <- e[[2L]]
      if (is.call(inner) && identical(inner[[1L]], as.name("|")) && length(inner) == 3L) {
        return(.mixed_re_check(inner, cols, structures))
      }
    }
  }
  stop("write each random term like 1 | subject or 1 + age | subject", call. = FALSE)
}

# One checked term as canonical text, or nothing for a line holding only a comment.
.mixed_re_term <- function(text, cols, structures) {
  exprs <- tryCatch(parse(text = text, keep.source = FALSE), error = function(e) {
    stop(sprintf("could not read the random term '%s'. Write it like 1 + age | subject.", text), call. = FALSE)
  })
  if (!length(exprs)) return(character(0))
  if (length(exprs) != 1L) stop(sprintf("give one random term per line, not '%s'", text), call. = FALSE)
  .mixed_re_check(exprs[[1L]], cols, structures)
  .mixed_bq(all.vars(exprs[[1L]]))
  paste(deparse(exprs[[1L]], width.cutoff = 500L), collapse = " ")
}

# A text option that must name one of the fixed effects.
.mixed_fixed_choice <- function(value, fixed, what) {
  value <- as.character(value)
  if (length(value) != 1L || !value %in% fixed) {
    stop(sprintf("the %s '%s' is not a selected fixed effect", what, paste(value, collapse = " ")), call. = FALSE)
  }
  value
}

.mixed_y <- function(params) {
  y <- .role_names(params, "y")
  if (!length(y)) y <- .role_names(params, "outcome")
  if (!length(y)) stop("a dependent variable is required")
  y[[1]]
}

.mixed_fixed <- function(params) {
  f <- .role_names(params, "fixed")
  if (!length(f)) f <- .role_names(params, "predictors")
  f
}

.mixed_random <- function(params) .role_names(params, "random")
.mixed_groups <- function(params) .role_names(params, "group")

# The dataset columns sent to R are the selected ones, so those are the allow-list.
.mixed_re_terms <- function(params, structures = FALSE) {
  raw <- params[["re_terms"]]
  if (is.null(raw)) return(character(0))
  s <- paste(unlist(raw, use.names = FALSE), collapse = "\n")
  terms <- trimws(unlist(strsplit(s, "[;\r\n]")))
  cols <- names(params[["data"]])
  unlist(lapply(terms[nzchar(terms)], .mixed_re_term, cols = cols, structures = structures), use.names = FALSE) %||%
    character(0)
}

.term_vars <- function(terms) {
  if (!length(terms)) return(character(0))
  unique(unlist(lapply(terms, function(t) all.vars(stats::as.formula(paste("~", t))))))
}

.mixed_re <- function(random, groups, re_terms) {
  if (length(re_terms)) return(sprintf("(%s)", re_terms))
  if (!length(groups)) stop("a grouping / cluster variable is required")
  slopes <- if (length(random)) paste(.mixed_bq(random), collapse = " + ") else "1"
  group_terms <- .mixed_bq(groups)
  re <- sprintf("(%s | %s)", slopes, group_terms[[1]])
  if (length(groups) > 1) {
    re <- c(re, sprintf("(1 | %s)", group_terms[-1]))
  }
  re
}

# `extra` adds fixed terms built here from checked column names (an interaction).
.mixed_formula <- function(y, fixed, re, extra = NULL) {
  rhs <- if (length(fixed)) paste(c(.mixed_bq(fixed), extra), collapse = " + ") else "1"
  if (length(re)) rhs <- paste(rhs, paste(re, collapse = " + "), sep = " + ")
  f <- stats::as.formula(sprintf("%s ~ %s", .mixed_bq(y), rhs))
  environment(f) <- parent.frame()
  f
}

.mixed_cols <- function(params, y, fixed, random, re_terms) {
  unique(c(y, fixed, random, .mixed_groups(params), .term_vars(re_terms)))
}

# CR2 rows, or NULL when they cannot be computed.
.robust_rows <- function(fit, cluster) {
  if (is.null(cluster) || !requireNamespace("clubSandwich", quietly = TRUE)) return(NULL)
  ct <- tryCatch(
    clubSandwich::coef_test(fit, vcov = "CR2", cluster = cluster, test = "Satterthwaite"),
    error = function(e) NULL
  )
  if (is.null(ct)) return(NULL)
  lapply(seq_len(nrow(ct)), function(i) list(
    term = rownames(ct)[i], estimate = .safe(ct$beta[i]), se = .safe(ct$SE[i]),
    statistic = .safe(ct$tstat[i]), p = .safe(ct$p_Satt[i]),
    ci_low = .safe(ct$beta[i] - 1.96 * ct$SE[i]), ci_high = .safe(ct$beta[i] + 1.96 * ct$SE[i])
  ))
}

.ddf_name <- function(p_method) if (p_method == "kenward-roger") "Kenward-Roger" else "Satterthwaite"

# Fixed effects of a lmerTest fit, with the df method the user chose. Asymptotic
# inference treats the variance components as known: z tests and normal intervals.
.lmer_fixed_rows <- function(fit, p_method) {
  asymptotic <- p_method == "asymptotic"
  tab <- as.data.frame(stats::coef(summary(fit, ddf = if (asymptotic) "lme4" else .ddf_name(p_method))))
  b <- tab[["Estimate"]]
  se <- tab[["Std. Error"]]
  stat <- b / se
  if (asymptotic) {
    df <- rep(NA_real_, length(b))
    p <- 2 * stats::pnorm(abs(stat), lower.tail = FALSE)
    q <- stats::qnorm(0.975)
  } else {
    df <- tab[["df"]]
    # lmerTest quietly falls back to lme4's table when it cannot compute the df.
    if (is.null(df)) stop(sprintf("%s degrees of freedom could not be computed for this model", .ddf_name(p_method)), call. = FALSE)
    p <- 2 * stats::pt(abs(stat), df, lower.tail = FALSE)
    q <- stats::qt(0.975, df)
  }
  lapply(seq_along(b), function(i) list(
    term = rownames(tab)[i], estimate = .safe(b[i]), se = .safe(se[i]), statistic = .safe(stat[i]),
    p = .safe(p[i]), ci_low = .safe(b[i] - q[pmin(i, length(q))] * se[i]),
    ci_high = .safe(b[i] + q[pmin(i, length(q))] * se[i]), df = .safe(df[i])
  ))
}

.fixed_rows <- function(fit) {
  td <- broom.mixed::tidy(fit, effects = "fixed", conf.int = TRUE)
  col <- function(nm) if (nm %in% names(td)) td[[nm]] else rep(NA_real_, nrow(td))
  est <- col("estimate"); se <- col("std.error"); stat <- col("statistic")
  pv <- col("p.value"); lo <- col("conf.low"); hi <- col("conf.high")
  lapply(seq_len(nrow(td)), function(i) list(
    term = as.character(td$term[i]), estimate = .safe(est[i]),
    se = .safe(se[i]), statistic = .safe(stat[i]),
    p = .safe(pv[i]), ci_low = .safe(lo[i]), ci_high = .safe(hi[i])
  ))
}

.random_rows <- function(fit) {
  td <- tryCatch(broom.mixed::tidy(fit, effects = "ran_pars"), error = function(e) NULL)
  if (!is.null(td) && nrow(td) > 0) {
    return(lapply(seq_len(nrow(td)), function(i) list(
      group = as.character(td$group[i]), term = as.character(td$term[i]),
      estimate = .safe(td$estimate[i])
    )))
  }
  # Fallback: variance components directly from VarCorr (lmerTest fits, etc.).
  vc <- tryCatch(as.data.frame(lme4::VarCorr(fit)), error = function(e) NULL)
  if (is.null(vc) || !nrow(vc)) return(list())
  lapply(seq_len(nrow(vc)), function(i) list(
    group = as.character(vc$grp[i]),
    term = paste(stats::na.omit(c(as.character(vc$var1[i]), as.character(vc$var2[i]))), collapse = ":"),
    estimate = .safe(vc$vcov[i])
  ))
}

.perf_rows <- function(fit) {
  p <- tryCatch(as.data.frame(performance::model_performance(fit)), error = function(e) NULL)
  if (is.null(p) || !ncol(p)) return(list())
  lapply(names(p), function(nm) list(metric = nm, value = .safe(p[[nm]][1])))
}

# Sum-to-zero coding for the categorical fixed effects: the only coding for which
# Type III main effects are meaningful when the model has interactions.
.mixed_sum_contrasts <- function(df, vars) {
  categorical <- Filter(function(v) {
    x <- df[[v]]
    is.character(x) || is.factor(x) || is.logical(x)
  }, intersect(vars, names(df)))
  if (!length(categorical)) return(NULL)
  stats::setNames(rep(list("contr.sum"), length(categorical)), categorical)
}

# Type III F tests from a sum-coded refit, with the df method the user chose; the
# asymptotic tests are the same statistics as Wald chi-squares.
.mixed_type3_lmer <- function(form, df, reml, p_method) {
  sum_coding <- .mixed_sum_contrasts(df, all.vars(lme4::nobars(form)[[3L]]))
  fit <- lmerTest::lmer(form, data = df, REML = reml, contrasts = sum_coding)
  a <- as.data.frame(stats::anova(fit, type = "III", ddf = .ddf_name(p_method)))
  lapply(seq_len(nrow(a)), function(i) {
    f <- a[["F value"]][i]
    num <- a[["NumDF"]][i]
    if (p_method == "asymptotic") {
      chisq <- f * num
      list(term = rownames(a)[i], statistic = .safe(chisq), df = .safe(num),
           p = .safe(stats::pchisq(chisq, num, lower.tail = FALSE)), test = "Wald chi-square")
    } else {
      list(term = rownames(a)[i], statistic = .safe(f), df = .safe(num), p = .safe(a[["Pr(>F)"]][i]),
           den_df = .safe(a[["DenDF"]][i]), test = "F")
    }
  })
}

# Type III Wald chi-squares from car, for models with no denominator df.
.mixed_type3_car <- function(fit_with, form, df, vars = all.vars(lme4::nobars(form)[[3L]])) {
  .need("car")
  a <- as.data.frame(car::Anova(fit_with(.mixed_sum_contrasts(df, vars)), type = 3))
  lapply(seq_len(nrow(a)), function(i) list(
    term = rownames(a)[i], statistic = .safe(a[["Chisq"]][i]), df = .safe(a[["Df"]][i]),
    p = .safe(a[["Pr(>Chisq)"]][i]), test = "Wald chi-square"
  ))
}

# A failed Type III table should not lose the model, and should not vanish unexplained.
.with_type3 <- function(out, rows) {
  r <- tryCatch(rows(), error = function(e) e)
  if (inherits(r, "error")) {
    out$type3_error <- conditionMessage(r)
  } else {
    out$type3 <- r
  }
  out
}

.mixed_result <- function(fit, extra = list()) {
  c(list(
    fixed = .fixed_rows(fit),
    random = .random_rows(fit),
    performance = .perf_rows(fit),
    n = tryCatch(as.integer(stats::nobs(fit)), error = function(e) NA_integer_)
  ), extra)
}

# lme4's defaults leave 4-5 correct digits; these reach about 6.5. A tight PIRLS
# tolerance can fail on hard data, so that case falls back to the defaults.
.glmer_tight <- function(form, df, fam, contrasts = NULL) {
  ctl <- lme4::glmerControl(optimizer = "bobyqa", tolPwrss = 1e-12,
                            optCtrl = list(rhoend = 1e-10, maxfun = 1e5))
  tryCatch(lme4::glmer(form, data = df, family = fam, control = ctl, contrasts = contrasts),
           error = function(e) lme4::glmer(form, data = df, family = fam, contrasts = contrasts))
}

# nlminb on TMB's exact gradient, finished with Newton steps on that gradient.
.tmb_optimizer <- function(start, objective, gradient, control) {
  o <- stats::nlminb(start, objective, gradient, control = control)
  par <- .newton_polish(gradient, o$par, steps = 3L)
  names(par) <- names(o$par)
  list(par = par, objective = objective(par), convergence = o$convergence, message = o$message)
}

# ── linear mixed model (Satterthwaite/KR p-values, Type III, robust SE) ─────

mixed_linear <- function(params) {
  .need("lme4")
  .need("broom.mixed")
  .need("lmerTest")
  y <- .mixed_y(params)
  fixed <- .mixed_fixed(params)
  random <- .mixed_random(params)
  re_terms <- .mixed_re_terms(params)
  groups <- .mixed_groups(params)
  re <- .mixed_re(random, groups, re_terms)
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  reml <- !identical(params[["reml"]], FALSE)
  p_method <- as.character(params[["p_method"]] %||% "satterthwaite")
  if (length(p_method) != 1L || !p_method %in% c("satterthwaite", "kenward-roger", "asymptotic")) {
    stop("unknown p-value method; use satterthwaite, kenward-roger or asymptotic", call. = FALSE)
  }
  if (p_method == "kenward-roger") {
    .need("pbkrtest")
    if (!reml) stop("Kenward-Roger needs REML estimation", call. = FALSE)
  }
  form <- .mixed_formula(y, fixed, re)
  fit <- lmerTest::lmer(form, data = df, REML = reml)
  robust_rows <- if (isTRUE(params[["robust"]])) {
    .robust_rows(fit, if (length(groups)) df[[groups[[1]]]] else NULL)
  }
  out <- list(model_type = "linear mixed model", reml = reml,
              p_method = p_method, robust = !is.null(robust_rows), re_terms = as.list(re))
  if (isTRUE(params[["robust"]]) && is.null(robust_rows)) out$robust_unavailable <- TRUE
  out$fixed <- robust_rows %||% .lmer_fixed_rows(fit, p_method)
  out$random <- .random_rows(fit)
  out$performance <- .perf_rows(fit)
  out$n <- tryCatch(as.integer(stats::nobs(fit)), error = function(e) NA_integer_)
  if (isTRUE(params[["type3"]])) {
    out <- .with_type3(out, function() .mixed_type3_lmer(form, df, reml, p_method))
  }
  out
}

# ── generalized linear mixed model (broader families, zero-inflation) ───────

mixed_glmm <- function(params) {
  .need("broom.mixed")
  y <- .mixed_y(params)
  fixed <- .mixed_fixed(params)
  random <- .mixed_random(params)
  re_terms <- .mixed_re_terms(params, structures = TRUE)
  groups <- .mixed_groups(params)
  re <- .mixed_re(random, groups, re_terms)
  family <- params[["family"]] %||% "binomial"
  zi <- isTRUE(params[["zero_inflated"]])
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  # glmer re-reads a binomial response's name unquoted, so the response is fitted as .y.
  df$.y. <- df[[y]]
  form <- .mixed_formula(".y.", fixed, re)

  lme4_fams <- c("binomial", "poisson", "gaussian")
  if (family %in% lme4_fams && !zi) {
    .need("lme4")
    fam <- switch(family, binomial = stats::binomial(), poisson = stats::poisson(),
                  gaussian = stats::gaussian())
    fit_with <- function(contrasts = NULL) {
      if (family == "gaussian") lme4::glmer(form, data = df, family = fam, contrasts = contrasts)
      else .glmer_tight(form, df, fam, contrasts)
    }
    mt <- sprintf("%s GLMM", family)
  } else {
    .need("glmmTMB")
    fam <- switch(family,
      binomial = glmmTMB::binomial(),
      poisson = glmmTMB::poisson(),
      gaussian = glmmTMB::gaussian(),
      nbinom1 = glmmTMB::nbinom1(),
      nbinom = glmmTMB::nbinom2(),
      nbinom2 = glmmTMB::nbinom2(),
      gamma = glmmTMB::Gamma(link = "log"),
      beta = glmmTMB::beta_family(),
      tweedie = glmmTMB::tweedie(),
      stop(sprintf("unsupported family: %s", family))
    )
    args <- list(form, data = df, family = fam,
                 control = glmmTMB::glmmTMBControl(optimizer = .tmb_optimizer))
    if (zi) args$ziformula <- ~1
    fit_with <- function(contrasts = NULL) {
      do.call(glmmTMB::glmmTMB, c(args, list(contrasts = contrasts)))
    }
    mt <- sprintf("%s GLMM (glmmTMB%s)", family, if (zi) ", zero-inflated" else "")
  }
  out <- .mixed_result(fit_with(), list(model_type = mt, family = family,
                                        zero_inflated = zi, re_terms = as.list(re)))
  if (isTRUE(params[["type3"]])) out <- .with_type3(out, function() .mixed_type3_car(fit_with, form, df, fixed))
  out
}

# ── mixed model for repeated measures (MMRM) ────────────────────────────────

mixed_mmrm <- function(params) {
  .need("mmrm")
  outcome <- .role_names(params, "outcome")
  time <- .role_names(params, "time")
  subject <- .role_names(params, "subject")
  group <- .role_names(params, "group")
  covs <- .role_names(params, "covariates")
  if (!length(outcome) || !length(time) || !length(subject)) {
    stop("outcome, time and subject are required")
  }
  outcome <- outcome[[1]]; time <- time[[1]]; subject <- subject[[1]]
  cs <- as.character(params[["cov_struct"]] %||% "us")
  if (length(cs) != 1L || !cs %in% .MIXED_COV_STRUCTS) {
    stop(sprintf("unknown covariance structure; use one of %s", paste(.MIXED_COV_STRUCTS, collapse = ", ")), call. = FALSE)
  }
  df <- .frame_of(params, unique(c(outcome, time, subject, group, covs)))
  df[[time]] <- factor(df[[time]])
  df[[subject]] <- factor(df[[subject]])
  rhs <- c(.mixed_bq(group), .mixed_bq(covs))
  if (length(group)) rhs <- c(rhs, sprintf("%s:%s", .mixed_bq(group[[1]]), .mixed_bq(time)))
  rhs <- rhs[nzchar(rhs)]
  form <- stats::as.formula(sprintf(
    "%s ~ %s + %s(%s | %s)",
    .mixed_bq(outcome), if (length(rhs)) paste(rhs, collapse = " + ") else "1",
    cs, .mixed_bq(time), .mixed_bq(subject)
  ))
  environment(form) <- environment()
  fit <- mmrm::mmrm(form, data = df)
  co <- summary(fit)$coefficients
  rows <- lapply(seq_len(nrow(co)), function(i) list(
    term = rownames(co)[i], estimate = as.numeric(co[i, "Estimate"]),
    se = as.numeric(co[i, "Std. Error"]), statistic = as.numeric(co[i, "t value"]),
    p = as.numeric(co[i, ncol(co)]), df = .safe(co[i, "df"]),
    # 95% CI with the Satterthwaite df mmrm uses for the test.
    ci_low = as.numeric(co[i, "Estimate"] - stats::qt(0.975, co[i, "df"]) * co[i, "Std. Error"]),
    ci_high = as.numeric(co[i, "Estimate"] + stats::qt(0.975, co[i, "df"]) * co[i, "Std. Error"])
  ))
  list(coefficients = rows, cov_struct = cs, n = nrow(df),
       subjects = length(unique(df[[subject]])))
}

# ── GEE ─────────────────────────────────────────────────────────────────────

mixed_gee <- function(params) {
  .need("geepack")
  y <- .mixed_y(params)
  fixed <- .mixed_fixed(params)
  groups <- .mixed_groups(params)
  if (!length(groups)) stop("a cluster / subject id is required")
  family <- params[["family"]] %||% "gaussian"
  corstr <- params[["corstr"]] %||% "exchangeable"
  df <- .frame_of(params, unique(c(y, fixed, groups)))
  # geeglm reads clusters as runs of consecutive rows: unsorted data would split a
  # subject into several clusters and give wrong robust SEs.
  df <- df[order(as.character(df[[groups[[1]]]]), seq_len(nrow(df))), , drop = FALSE]
  # geeglm turns the id into numbers with as.numeric(): text ids ("s01") become NA
  # and every robust SE collapses to ~0 or NaN, silently. Pass integer codes.
  cluster_id <- as.integer(factor(as.character(df[[groups[[1]]]])))
  fam <- switch(family, gaussian = stats::gaussian(), binomial = stats::binomial(),
                poisson = stats::poisson(), stop(sprintf("unsupported family: %s", family)))
  fit <- geepack::geeglm(.mixed_formula(y, fixed, character(0)), data = df,
                         id = cluster_id, family = fam, corstr = corstr,
                         # The default epsilon (1e-4) leaves as few as 4.5 correct digits.
                         control = geepack::geese.control(epsilon = 1e-12, maxit = 500L))
  co <- summary(fit)$coefficients
  rows <- lapply(seq_len(nrow(co)), function(i) list(
    term = rownames(co)[i], estimate = as.numeric(co[i, "Estimate"]),
    se = as.numeric(co[i, "Std.err"]), statistic = as.numeric(co[i, "Wald"]),
    p = as.numeric(co[i, "Pr(>|W|)"])
  ))
  list(coefficients = rows, family = family, corstr = corstr,
       n = nrow(df), clusters = length(unique(df[[groups[[1]]]])))
}

# ── ordinal (cumulative link) mixed model ───────────────────────────────────

mixed_ordinal <- function(params) {
  .need("ordinal")
  y <- .mixed_y(params)
  fixed <- .mixed_fixed(params)
  random <- .mixed_random(params)
  re_terms <- .mixed_re_terms(params)
  groups <- .mixed_groups(params)
  re <- .mixed_re(random, groups, re_terms)
  link <- params[["link"]] %||% "logit"
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  df[[y]] <- as.ordered(df[[y]])
  form <- .mixed_formula(y, fixed, re)
  fit <- ordinal::clmm(form, data = df, link = link)
  co <- summary(fit)$coefficients
  rows <- lapply(seq_len(nrow(co)), function(i) list(
    term = rownames(co)[i], estimate = as.numeric(co[i, "Estimate"]),
    se = as.numeric(co[i, "Std. Error"]), statistic = as.numeric(co[i, "z value"]),
    p = as.numeric(co[i, "Pr(>|z|)"])
  ))
  list(coefficients = rows, link = link, n = nrow(df))
}

# ── estimated marginal means / contrasts / simple slopes ────────────────────

.mixed_fit_lmer <- function(params, extra = NULL) {
  .need("lme4")
  y <- .mixed_y(params); fixed <- .mixed_fixed(params)
  random <- .mixed_random(params); re_terms <- .mixed_re_terms(params)
  groups <- .mixed_groups(params)
  re <- .mixed_re(random, groups, re_terms)
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  form <- .mixed_formula(y, fixed, re, extra)
  lme4::lmer(form, data = df)
}

mixed_emmeans <- function(params) {
  .need("emmeans")
  fixed <- .mixed_fixed(params)
  spec <- params[["spec"]] %||% (if (length(fixed)) fixed[[1]] else NULL)
  if (is.null(spec) || !nzchar(spec)) stop("choose a factor for estimated marginal means")
  spec <- .mixed_fixed_choice(spec, fixed, "factor")
  by <- params[["by"]]
  if (!is.null(by) && nzchar(by)) by <- .mixed_fixed_choice(by, fixed, "slicing variable")
  contrast_method <- as.character(params[["contrast"]] %||% "pairwise")
  if (length(contrast_method) != 1L || !contrast_method %in% .MIXED_CONTRASTS) {
    stop(sprintf("unknown contrast method; use one of %s", paste(.MIXED_CONTRASTS, collapse = ", ")), call. = FALSE)
  }
  fit <- .mixed_fit_lmer(params)
  emm <- if (!is.null(by) && nzchar(by)) {
    emmeans::emmeans(fit, specs = spec, by = by)
  } else {
    emmeans::emmeans(fit, specs = spec)
  }
  emm_df <- as.data.frame(emm)
  # The factor columns are the ones before `emmean` (then SE, df and the CI).
  fcols <- seq_len(match("emmean", names(emm_df)) - 1L)
  emm_rows <- lapply(seq_len(nrow(emm_df)), function(i) list(
    level = paste(vapply(fcols, function(j) as.character(emm_df[[j]][i]), ""), collapse = " "),
    estimate = .safe(emm_df$emmean[i]), se = .safe(emm_df$SE[i]),
    ci_low = .safe(emm_df$lower.CL[i]), ci_high = .safe(emm_df$upper.CL[i])
  ))
  ctr <- as.data.frame(if (!is.null(by) && nzchar(by)) {
    emmeans::contrast(emm, method = contrast_method)
  } else {
    emmeans::contrast(emm, method = contrast_method)
  })
  pcol <- intersect(c("p.value", "p.value"), names(ctr))[1]
  tcol <- intersect(c("t.ratio", "z.ratio"), names(ctr))[1]
  ctr_rows <- lapply(seq_len(nrow(ctr)), function(i) list(
    contrast = as.character(ctr$contrast[i]), estimate = .safe(ctr$estimate[i]),
    se = .safe(ctr$SE[i]), statistic = .safe(ctr[[tcol]][i]), p = .safe(ctr[[pcol]][i])
  ))
  list(emmeans = emm_rows, contrasts = ctr_rows, spec = spec,
       by = if (!is.null(by)) by else NA_character_, contrast = contrast_method,
       n = tryCatch(as.integer(stats::nobs(fit)), error = function(e) NA_integer_))
}

mixed_slopes <- function(params) {
  .need("emmeans")
  trend <- params[["trend_var"]]
  spec <- params[["spec"]]
  if (is.null(trend) || !nzchar(trend)) stop("choose a continuous variable for the slope")
  if (is.null(spec) || !nzchar(spec)) stop("choose a factor to compare slopes across")
  # emtrends reads var as an expression and evaluates it, so it must be a plain column.
  trend <- .mixed_fixed_choice(trend, .mixed_fixed(params), "slope variable")
  spec <- .mixed_fixed_choice(spec, .mixed_fixed(params), "factor")
  if (identical(trend, spec)) stop("the slope variable and the factor must differ")
  # Slopes can differ between levels only if the model lets them: add the
  # factor-by-slope interaction (main effects alone force equal slopes).
  fit <- .mixed_fit_lmer(params, extra = paste(.mixed_bq(spec), .mixed_bq(trend), sep = ":"))
  tr <- emmeans::emtrends(fit, specs = spec, var = trend)
  tab <- as.data.frame(emmeans::test(tr))
  ci <- as.data.frame(stats::confint(tr))
  if (nrow(tab) < 2L) stop(sprintf("'%s' must be categorical to compare slopes across its levels", spec))
  slope_col <- paste0(trend, ".trend")
  rows <- lapply(seq_len(nrow(tab)), function(i) list(
    level = as.character(tab[[spec]][i]),
    slope = .safe(tab[[slope_col]][i]), se = .safe(tab$SE[i]), df = .safe(tab$df[i]),
    t = .safe(tab$t.ratio[i]), p = .safe(tab$p.value[i]),
    ci_low = .safe(ci$lower.CL[i]), ci_high = .safe(ci$upper.CL[i])
  ))
  pr <- as.data.frame(graphics::pairs(tr, adjust = "holm"))
  pairs_rows <- lapply(seq_len(nrow(pr)), function(i) list(
    contrast = as.character(pr$contrast[i]), estimate = .safe(pr$estimate[i]), se = .safe(pr$SE[i]),
    df = .safe(pr$df[i]), t = .safe(pr$t.ratio[i]), p = .safe(pr$p.value[i])
  ))
  df_method <- tryCatch(as.character(attr(summary(tr), "mesg")), error = function(e) character(0))
  list(slopes = rows, pairs = pairs_rows, trend_var = trend, spec = spec,
       df_method = df_method[grepl("Degrees-of-freedom", df_method)],
       n = tryCatch(as.integer(stats::nobs(fit)), error = function(e) NA_integer_))
}

mixed_influence <- function(params) {
  .need("lme4")
  y <- .mixed_y(params); fixed <- .mixed_fixed(params)
  random <- .mixed_random(params); re_terms <- .mixed_re_terms(params)
  groups <- .mixed_groups(params)
  if (length(groups) != 1) stop("influence diagnostics require exactly one grouping variable")
  re <- .mixed_re(random, groups, re_terms)
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  form <- .mixed_formula(y, fixed, re)
  fit <- lme4::lmer(form, data = df)
  beta <- lme4::fixef(fit)
  V <- stats::vcov(fit)
  p <- length(beta)
  gvec <- df[[groups[[1]]]]
  levs <- unique(gvec)
  cooks <- rep(NA_real_, length(levs))
  names(cooks) <- as.character(levs)
  for (k in seq_along(levs)) {
    sub <- df[gvec != levs[k], , drop = FALSE]
    fitk <- tryCatch(lme4::lmer(form, data = sub), error = function(e) NULL)
    if (is.null(fitk)) next
    d <- lme4::fixef(fitk) - beta
    cooks[k] <- as.numeric(t(d) %*% solve(V) %*% d) / p
  }
  ord <- order(cooks, decreasing = TRUE, na.last = TRUE)
  rows <- lapply(ord, function(i) list(cluster = names(cooks)[i], cooks = .safe(cooks[i])))
  list(groups = rows, threshold = 4 / length(cooks), n_clusters = length(cooks))
}

# ── mixed-model diagnostics ─────────────────────────────────────────────────

mixed_diagnostics <- function(params) {
  .need("lme4")
  .need("performance")
  y <- .mixed_y(params); fixed <- .mixed_fixed(params)
  random <- .mixed_random(params); re_terms <- .mixed_re_terms(params)
  groups <- .mixed_groups(params)
  re <- .mixed_re(random, groups, re_terms)
  family <- params[["family"]] %||% "gaussian"
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  form <- .mixed_formula(y, fixed, re)
  fit <- if (identical(family, "gaussian")) {
    lme4::lmer(form, data = df)
  } else {
    .glmer_tight(form, df, switch(family,
      binomial = stats::binomial(), poisson = stats::poisson()))
  }
  out <- list(performance = .perf_rows(fit), model_type = family, n = nrow(df))
  out$singular <- tryCatch(as.logical(performance::check_singularity(fit)), error = function(e) NA)
  if (requireNamespace("DHARMa", quietly = TRUE)) {
    sim <- tryCatch(DHARMa::simulateResiduals(fit, plot = FALSE), error = function(e) NULL)
    if (!is.null(sim)) {
      tests <- list(
        uniformity = tryCatch(DHARMa::testUniformity(sim), error = function(e) NULL),
        dispersion = tryCatch(DHARMa::testDispersion(sim), error = function(e) NULL),
        zero_inflation = tryCatch(DHARMa::testZeroInflation(sim), error = function(e) NULL)
      )
      out$dharma <- Filter(Negate(is.null), lapply(names(tests), function(nm) {
        t <- tests[[nm]]
        if (is.null(t)) return(NULL)
        list(test = nm, statistic = .safe(t$statistic), p = .safe(t$p.value))
      }))
    }
  }
  out
}

# ── missing-data patterns ───────────────────────────────────────────────────

missing_patterns <- function(params) {
  .need("naniar")
  vars <- .role_names(params, "variables")
  if (!length(vars)) stop("select at least one variable")
  df <- .frame_of(params, vars)
  summ <- naniar::miss_var_summary(df)
  rows <- lapply(seq_len(nrow(summ)), function(i) list(
    variable = as.character(summ$variable[i]),
    n_miss = as.integer(summ$n_miss[i]),
    pct_miss = as.numeric(summ$pct_miss[i])
  ))
  n_complete <- sum(stats::complete.cases(df))
  list(variables = rows, n = nrow(df), n_complete = n_complete,
       pct_complete = if (nrow(df)) round(100 * n_complete / nrow(df), 2) else NA_real_)
}

# ── multiple imputation + pooled analysis ───────────────────────────────────

mixed_multiple_imputation <- function(params) {
  .need("mice")
  outcome <- .role_names(params, "outcome")
  predictors <- .role_names(params, "predictors")
  if (!length(outcome)) stop("an outcome variable is required")
  if (!length(predictors)) stop("select at least one predictor")
  model_type <- params[["model_type"]] %||% "linear"
  m <- as.integer(.num(params[["m"]], 5))
  maxit <- as.integer(.num(params[["maxit"]], 5))
  seed <- as.integer(.num(params[["seed"]], 123))
  cols <- c(outcome, predictors)
  if (identical(model_type, "cox")) {
    cols <- c(cols, .role_names(params, "time"), .role_names(params, "status"))
  }
  df <- .frame_of(params, unique(cols))
  imp <- mice::mice(df, m = m, maxit = maxit, seed = seed, printFlag = FALSE)
  formstr <- sprintf("%s ~ %s", .mixed_bq(outcome[[1]]),
                     paste(.mixed_bq(predictors), collapse = " + "))
  if (identical(model_type, "cox")) {
    .need("survival")
    tvar <- .role_names(params, "time")[[1]]
    svar <- .role_names(params, "status")[[1]]
    coxstr <- sprintf("survival::Surv(%s, %s) ~ %s", .mixed_bq(tvar), .mixed_bq(svar),
                      paste(.mixed_bq(predictors), collapse = " + "))
    fit <- with(imp, survival::coxph(stats::as.formula(coxstr)))
  } else if (identical(model_type, "logistic")) {
    fit <- with(imp, stats::glm(stats::as.formula(formstr), family = stats::binomial(),
                                control = .glm_control("binomial")))
  } else {
    fit <- with(imp, stats::lm(stats::as.formula(formstr)))
  }
  pooled <- summary(mice::pool(fit), conf.int = TRUE)
  col <- function(nm, alt = NULL) {
    if (nm %in% names(pooled)) return(pooled[[nm]])
    if (!is.null(alt) && alt %in% names(pooled)) return(pooled[[alt]])
    rep(NA_real_, nrow(pooled))
  }
  lo <- col("conf.low", "2.5 %"); hi <- col("conf.high", "97.5 %")
  rows <- lapply(seq_len(nrow(pooled)), function(i) list(
    term = as.character(pooled$term[i]), estimate = .safe(pooled$estimate[i]),
    se = .safe(pooled$std.error[i]), statistic = .safe(pooled$statistic[i]),
    p = .safe(pooled$p.value[i]), ci_low = .safe(lo[i]), ci_high = .safe(hi[i]),
    fmi = .safe(col("fmi")[i])
  ))
  list(coefficients = rows, m = m, model_type = model_type,
       n = nrow(df), missing_cells = sum(is.na(df)))
}

.register_actions(list(
  linear_mixed = mixed_linear,
  glmm = mixed_glmm,
  mmrm = mixed_mmrm,
  gee = mixed_gee,
  ordinal_mixed = mixed_ordinal,
  emmeans_compare = mixed_emmeans,
  mixed_slopes = mixed_slopes,
  mixed_influence = mixed_influence,
  mixed_diagnostics = mixed_diagnostics,
  missing_patterns = missing_patterns,
  multiple_imputation = mixed_multiple_imputation
))
