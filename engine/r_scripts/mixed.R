# Statistics Desktop — mixed models, GEE, and missing-data handlers.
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

.mixed_re_terms <- function(params) {
  raw <- params$re_terms
  if (is.null(raw)) return(character(0))
  s <- paste(unlist(raw, use.names = FALSE), collapse = "\n")
  terms <- trimws(unlist(strsplit(s, "[;\n]")))
  terms[nzchar(terms)]
}

.term_vars <- function(terms) {
  if (!length(terms)) return(character(0))
  unique(unlist(lapply(terms, function(t) all.vars(stats::as.formula(paste("~", t))))))
}

.mixed_re <- function(random, groups, re_terms) {
  if (length(re_terms)) return(sprintf("(%s)", re_terms))
  if (!length(groups)) stop("a grouping / cluster variable is required")
  slopes <- if (length(random)) paste(sprintf("`%s`", random), collapse = " + ") else "1"
  re <- sprintf("(%s | `%s`)", slopes, groups[[1]])
  if (length(groups) > 1) {
    re <- c(re, sprintf("(1 | `%s`)", groups[-1]))
  }
  re
}

.mixed_formula <- function(y, fixed, re) {
  rhs <- if (length(fixed)) paste(sprintf("`%s`", fixed), collapse = " + ") else "1"
  if (length(re)) rhs <- paste(rhs, paste(re, collapse = " + "), sep = " + ")
  f <- stats::as.formula(sprintf("`%s` ~ %s", y, rhs))
  environment(f) <- parent.frame()
  f
}

.mixed_cols <- function(params, y, fixed, random, re_terms) {
  unique(c(y, fixed, random, .mixed_groups(params), .term_vars(re_terms)))
}

.fixed_rows <- function(fit, robust = FALSE, cluster = NULL) {
  if (robust && requireNamespace("clubSandwich", quietly = TRUE) && !is.null(cluster)) {
    ct <- tryCatch(
      clubSandwich::coef_test(fit, vcov = "CR2", cluster = cluster, test = "Satterthwaite"),
      error = function(e) NULL
    )
    if (!is.null(ct)) {
      return(lapply(seq_len(nrow(ct)), function(i) list(
        term = rownames(ct)[i], estimate = .safe(ct$beta[i]), se = .safe(ct$SE[i]),
        statistic = .safe(ct$tstat[i]), p = .safe(ct$p_Satt[i]),
        ci_low = .safe(ct$beta[i] - 1.96 * ct$SE[i]), ci_high = .safe(ct$beta[i] + 1.96 * ct$SE[i])
      )))
    }
  }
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

.type3_rows <- function(fit) {
  a <- tryCatch(car::Anova(fit, type = 3), error = function(e) NULL)
  if (is.null(a)) return(list())
  df <- as.data.frame(a)
  nm <- rownames(df)
  stat_col <- intersect(c("Chisq", "F value", "LR Chisq"), names(df))[1]
  p_col <- intersect(c("Pr(>Chisq)", "Pr(>F)", "Pr(>|Chisq|)"), names(df))[1]
  lapply(seq_len(nrow(df)), function(i) list(
    term = as.character(nm[i]),
    statistic = .safe(df[[stat_col]][i]),
    df = .safe(df[["Df"]][i]),
    p = .safe(df[[p_col]][i])
  ))
}

.mixed_result <- function(fit, extra = list()) {
  c(list(
    fixed = .fixed_rows(fit),
    random = .random_rows(fit),
    performance = .perf_rows(fit),
    n = tryCatch(as.integer(stats::nobs(fit)), error = function(e) NA_integer_)
  ), extra)
}

# ── linear mixed model (Satterthwaite/KR p-values, Type III, robust SE) ─────

mixed_linear <- function(params) {
  .need("lme4")
  .need("broom.mixed")
  y <- .mixed_y(params)
  fixed <- .mixed_fixed(params)
  random <- .mixed_random(params)
  re_terms <- .mixed_re_terms(params)
  groups <- .mixed_groups(params)
  re <- .mixed_re(random, groups, re_terms)
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  reml <- !identical(params$reml, FALSE)
  p_method <- params$p_method %||% "satterthwaite"
  form <- .mixed_formula(y, fixed, re)
  reml_fit <- lme4::lmer(form, data = df, REML = reml)
  robust <- isTRUE(params$robust)
  cluster <- if (robust && length(groups)) df[[groups[[1]]]] else NULL
  out <- list(model_type = "linear mixed model", reml = reml,
              p_method = p_method, robust = robust, re_terms = as.list(re))
  if (p_method %in% c("satterthwaite", "kenward-roger") &&
      requireNamespace("lmerTest", quietly = TRUE)) {
    fit <- tryCatch(lmerTest::as_lmerModLmerTest(reml_fit), error = function(e) reml_fit)
    out$fixed <- .fixed_rows(fit)
    out$random <- .random_rows(fit)
    out$performance <- .perf_rows(fit)
    out$n <- tryCatch(as.integer(stats::nobs(fit)), error = function(e) NA_integer_)
    if (robust) out$fixed <- .fixed_rows(fit, robust = TRUE, cluster = cluster)
    if (isTRUE(params$type3)) {
      out$type3 <- tryCatch(.type3_rows(fit), error = function(e) list())
    }
  } else {
    out$fixed <- .fixed_rows(reml_fit, robust = robust, cluster = cluster)
    if (isTRUE(params$type3)) out$type3 <- .type3_rows(reml_fit)
  }
  out
}

# ── generalized linear mixed model (broader families, zero-inflation) ───────

mixed_glmm <- function(params) {
  .need("broom.mixed")
  y <- .mixed_y(params)
  fixed <- .mixed_fixed(params)
  random <- .mixed_random(params)
  re_terms <- .mixed_re_terms(params)
  groups <- .mixed_groups(params)
  re <- .mixed_re(random, groups, re_terms)
  family <- params$family %||% "binomial"
  zi <- isTRUE(params$zero_inflated)
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  form <- .mixed_formula(y, fixed, re)

  lme4_fams <- c("binomial", "poisson", "gaussian")
  if (family %in% lme4_fams && !zi) {
    .need("lme4")
    fam <- switch(family, binomial = stats::binomial(), poisson = stats::poisson(),
                  gaussian = stats::gaussian())
    fit <- lme4::glmer(form, data = df, family = fam)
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
    args <- list(form, data = df, family = fam)
    if (zi) args$ziformula <- ~1
    fit <- do.call(glmmTMB::glmmTMB, args)
    mt <- sprintf("%s GLMM (glmmTMB%s)", family, if (zi) ", zero-inflated" else "")
  }
  out <- .mixed_result(fit, list(model_type = mt, family = family,
                                 zero_inflated = zi, re_terms = as.list(re)))
  if (isTRUE(params$type3)) out$type3 <- .type3_rows(fit)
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
  cs <- params$cov_struct %||% "us"
  df <- .frame_of(params, unique(c(outcome, time, subject, group, covs)))
  df[[time]] <- factor(df[[time]])
  df[[subject]] <- factor(df[[subject]])
  rhs <- c(sprintf("`%s`", group), sprintf("`%s`", covs))
  if (length(group)) rhs <- c(rhs, sprintf("`%s`:`%s`", group[[1]], time))
  rhs <- rhs[nzchar(rhs)]
  form <- stats::as.formula(sprintf(
    "`%s` ~ %s + %s(`%s` | `%s`)",
    outcome, if (length(rhs)) paste(rhs, collapse = " + ") else "1",
    cs, time, subject
  ))
  environment(form) <- environment()
  fit <- mmrm::mmrm(form, data = df)
  co <- summary(fit)$coefficients
  rows <- lapply(seq_len(nrow(co)), function(i) list(
    term = rownames(co)[i], estimate = as.numeric(co[i, "Estimate"]),
    se = as.numeric(co[i, "Std. Error"]), statistic = as.numeric(co[i, "t value"]),
    p = as.numeric(co[i, ncol(co)]), df = .safe(co[i, "df"])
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
  family <- params$family %||% "gaussian"
  corstr <- params$corstr %||% "exchangeable"
  df <- .frame_of(params, unique(c(y, fixed, groups)))
  fam <- switch(family, gaussian = stats::gaussian(), binomial = stats::binomial(),
                poisson = stats::poisson(), stop(sprintf("unsupported family: %s", family)))
  fit <- geepack::geeglm(.mixed_formula(y, fixed, character(0)), data = df,
                         id = df[[groups[[1]]]], family = fam, corstr = corstr)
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
  link <- params$link %||% "logit"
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

.mixed_fit_lmer <- function(params) {
  .need("lme4")
  y <- .mixed_y(params); fixed <- .mixed_fixed(params)
  random <- .mixed_random(params); re_terms <- .mixed_re_terms(params)
  groups <- .mixed_groups(params)
  re <- .mixed_re(random, groups, re_terms)
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  form <- .mixed_formula(y, fixed, re)
  lme4::lmer(form, data = df)
}

mixed_emmeans <- function(params) {
  .need("emmeans")
  fit <- .mixed_fit_lmer(params)
  spec <- params$spec %||% (if (length(.mixed_fixed(params))) .mixed_fixed(params)[[1]] else NULL)
  if (is.null(spec) || !nzchar(spec)) stop("choose a factor for estimated marginal means")
  by <- params$by
  contrast_method <- params$contrast %||% "pairwise"
  emm <- if (!is.null(by) && nzchar(by)) {
    emmeans::emmeans(fit, specs = spec, by = by)
  } else {
    emmeans::emmeans(fit, specs = spec)
  }
  emm_df <- as.data.frame(emm)
  emm_rows <- lapply(seq_len(nrow(emm_df)), function(i) list(
    level = paste(as.character(emm_df[i, seq_len(ncol(emm_df) - 2)]), collapse = " "),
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
  fit <- .mixed_fit_lmer(params)
  trend <- params$trend_var
  spec <- params$spec
  if (is.null(trend) || !nzchar(trend)) stop("choose a continuous variable for the slope")
  if (is.null(spec) || !nzchar(spec)) stop("choose a factor to compare slopes across")
  tr <- emmeans::emtrends(fit, specs = spec, var = trend)
  df <- as.data.frame(tr)
  rows <- lapply(seq_len(nrow(df)), function(i) list(
    level = paste(as.character(df[i, seq_len(ncol(df) - 3)]), collapse = " "),
    slope = .safe(df[[trend]][i]), se = .safe(df$SE[i]),
    ci_low = .safe(df$lower.CL[i]), ci_high = .safe(df$upper.CL[i])
  ))
  list(slopes = rows, trend_var = trend, spec = spec)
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
  family <- params$family %||% "gaussian"
  df <- .frame_of(params, .mixed_cols(params, y, fixed, random, re_terms))
  form <- .mixed_formula(y, fixed, re)
  fit <- if (identical(family, "gaussian")) {
    lme4::lmer(form, data = df)
  } else {
    lme4::glmer(form, data = df, family = switch(family,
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
  model_type <- params$model_type %||% "linear"
  m <- as.integer(.num(params$m, 5))
  maxit <- as.integer(.num(params$maxit, 5))
  seed <- as.integer(.num(params$seed, 123))
  cols <- c(outcome, predictors)
  if (identical(model_type, "cox")) {
    cols <- c(cols, .role_names(params, "time"), .role_names(params, "status"))
  }
  df <- .frame_of(params, unique(cols))
  imp <- mice::mice(df, m = m, maxit = maxit, seed = seed, printFlag = FALSE)
  formstr <- sprintf("`%s` ~ %s", outcome[[1]],
                     paste(sprintf("`%s`", predictors), collapse = " + "))
  if (identical(model_type, "cox")) {
    .need("survival")
    tvar <- .role_names(params, "time")[[1]]
    svar <- .role_names(params, "status")[[1]]
    coxstr <- sprintf("survival::Surv(`%s`, `%s`) ~ %s", tvar, svar,
                      paste(sprintf("`%s`", predictors), collapse = " + "))
    fit <- with(imp, survival::coxph(stats::as.formula(coxstr)))
  } else if (identical(model_type, "logistic")) {
    fit <- with(imp, stats::glm(stats::as.formula(formstr), family = stats::binomial()))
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
