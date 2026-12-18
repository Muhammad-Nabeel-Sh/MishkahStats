# Mishkah Stats — classical tests migrated from Python to R (canonical
# reference implementations). Each handler mirrors the block output of the
# original Python test so the UI is unchanged; only the numbers come from R.
#
# Registration: these are NOT new catalog entries. They replace the `run` of an
# existing registry test via engine/r_migration.py (with a Python fallback when
# R is unavailable).

# A scalar string option (JSON scalars arrive wrapped in a length-1 list).
.classical_chr <- function(x, default) {
  if (is.null(x) || length(x) == 0) return(default)
  if (is.list(x)) x <- x[[1]]
  v <- as.character(x)
  if (length(v) == 0 || is.na(v)) default else v
}

.register_actions(list(

  # ── independent-samples t-test (Student + Welch) ───────────────────────────
  ttest_independent = function(params) {
    .need("car")
    dv <- .numvec(.vec(params, "dv"))
    grp <- .vec(params, "group")
    if (is.null(dv) || is.null(grp)) {
      stop("select a test variable and a grouping variable")
    }
    d <- data.frame(.y = dv, .g = as.character(grp))
    d <- d[stats::complete.cases(d), , drop = FALSE]
    lv <- unique(d$.g)
    if (length(lv) < 2) stop("the grouping variable needs at least two levels")

    pk <- .classical_pick(params, lv, is.numeric(grp)); g1 <- pk$g1; g2 <- pk$g2; auto <- pk$auto
    x <- d$.y[d$.g == g1]; y <- d$.y[d$.g == g2]
    n1 <- length(x); n2 <- length(y)
    if (n1 < 2 || n2 < 2) stop("each group needs at least 2 observations")

    alpha <- .num(params[["alpha"]], 0.05)
    tails <- .classical_chr(params[["tails"]], "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    ts <- stats::t.test(x, y, var.equal = TRUE, alternative = alt, conf.level = 1 - alpha)
    tw <- stats::t.test(x, y, var.equal = FALSE, alternative = alt, conf.level = 1 - alpha)

    m1 <- mean(x); m2 <- mean(y); sd1 <- stats::sd(x); sd2 <- stats::sd(y)
    diff <- m1 - m2
    pooled <- sqrt(((n1 - 1) * sd1^2 + (n2 - 1) * sd2^2) / (n1 + n2 - 2))
    dcoh <- if (pooled > 0) diff / pooled else NA_real_
    hg <- if (is.finite(dcoh)) (1 - 3 / (4 * (n1 + n2) - 9)) * dcoh else NA_real_

    lev <- tryCatch(
      car::leveneTest(c(x, y), factor(rep(c(g1, g2), c(n1, n2))), center = mean),
      error = function(e) NULL
    )
    list(
      group1 = g1, group2 = g2, levels = lv, auto_picked = auto,
      n1 = n1, n2 = n2, m1 = m1, m2 = m2, sd1 = sd1, sd2 = sd2,
      se1 = sd1 / sqrt(n1), se2 = sd2 / sqrt(n2),
      t_student = unname(ts$statistic), p_student = ts$p.value,
      df_student = unname(ts$parameter),
      ci_low_student = ts$conf.int[[1]], ci_high_student = ts$conf.int[[2]],
      se_student = if (unname(ts$statistic) != 0) diff / unname(ts$statistic) else NA_real_,
      t_welch = unname(tw$statistic), p_welch = tw$p.value,
      df_welch = unname(tw$parameter),
      ci_low_welch = tw$conf.int[[1]], ci_high_welch = tw$conf.int[[2]],
      se_welch = if (unname(tw$statistic) != 0) diff / unname(tw$statistic) else NA_real_,
      cohens_d = dcoh, hedges_g = hg,
      levene_stat = if (is.null(lev)) NA_real_ else as.numeric(lev[["F value"]][[1]]),
      levene_p = if (is.null(lev)) NA_real_ else as.numeric(lev[["Pr(>F)"]][[1]]),
      values1 = x, values2 = y,
      method = "R stats::t.test (+ car::leveneTest)"
    )
  },

  # ── Welch's t-test (unequal variances) ─────────────────────────────────────
  ttest_welch = function(params) {
    d <- .classical_groups(params)
    x <- d$x; y <- d$y
    n1 <- length(x); n2 <- length(y)
    if (n1 < 2 || n2 < 2) stop("each group needs at least 2 observations")
    alpha <- .num(params[["alpha"]], 0.05)
    tails <- .classical_chr(params[["tails"]], "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    tw <- stats::t.test(x, y, var.equal = FALSE, alternative = alt, conf.level = 1 - alpha)
    m1 <- mean(x); m2 <- mean(y); sd1 <- stats::sd(x); sd2 <- stats::sd(y)
    diff <- m1 - m2
    pooled <- sqrt(((n1 - 1) * sd1^2 + (n2 - 1) * sd2^2) / (n1 + n2 - 2))
    dcoh <- if (pooled > 0) diff / pooled else NA_real_
    g <- if (is.finite(dcoh)) (1 - 3 / (4 * (n1 + n2 - 2) - 1)) * dcoh else NA_real_
    dci <- .classical_d_ci(dcoh, n1, n2, alpha)
    list(
      group1 = d$g1, group2 = d$g2, n1 = n1, n2 = n2, m1 = m1, m2 = m2,
      sd1 = sd1, sd2 = sd2, diff = diff, pooled_sd = pooled,
      t = unname(tw$statistic), df = unname(tw$parameter), p_value = tw$p.value,
      ci_low = tw$conf.int[[1]], ci_high = tw$conf.int[[2]],
      cohens_d = dcoh, cohens_d_low = dci[[1]], cohens_d_high = dci[[2]],
      hedges_g = g, values1 = x, values2 = y,
      method = "R stats::t.test (Welch)"
    )
  },

  # ── one-sample t-test ──────────────────────────────────────────────────────
  ttest_one_sample = function(params) {
    x <- .numvec(.vec(params, "dv")); x <- x[is.finite(x)]
    n <- length(x)
    if (n < 2) stop("need at least 2 observations")
    mu <- .num(params[["mu"]], 0)
    alpha <- .num(params[["alpha"]], 0.05)
    tails <- .classical_chr(params[["tails"]], "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    tt <- stats::t.test(x, mu = mu, alternative = alt, conf.level = 1 - alpha)
    m <- mean(x); sd <- stats::sd(x); se <- sd / sqrt(n)
    list(
      n = n, mean = m, sd = sd, se = se, mu = mu,
      t = unname(tt$statistic), df = unname(tt$parameter), p_value = tt$p.value,
      ci_low = tt$conf.int[[1]], ci_high = tt$conf.int[[2]],
      cohens_d = if (sd > 0) (m - mu) / sd else NA_real_, values = x,
      method = "R stats::t.test (one-sample)"
    )
  },

  # ── paired t-test ──────────────────────────────────────────────────────────
  ttest_paired = function(params) {
    a <- .numvec(.vec(params, "dv1")); b <- .numvec(.vec(params, "dv2"))
    if (is.null(a) || is.null(b)) stop("select two variables")
    ok <- is.finite(a) & is.finite(b); a <- a[ok]; b <- b[ok]
    n <- length(a)
    if (n < 2) stop("need at least 2 paired observations")
    alpha <- .num(params[["alpha"]], 0.05)
    tails <- .classical_chr(params[["tails"]], "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    tt <- stats::t.test(a, b, paired = TRUE, alternative = alt, conf.level = 1 - alpha)
    dd <- a - b; md <- mean(dd); sdd <- stats::sd(dd); sed <- sdd / sqrt(n)
    list(
      n = n, mean1 = mean(a), sd1 = stats::sd(a), mean2 = mean(b), sd2 = stats::sd(b),
      mean_diff = md, sd_diff = sdd, se_diff = sed,
      t = unname(tt$statistic), df = unname(tt$parameter), p_value = tt$p.value,
      ci_low = tt$conf.int[[1]], ci_high = tt$conf.int[[2]],
      r = stats::cor(a, b), cohens_d = if (sdd > 0) md / sdd else NA_real_,
      values1 = a, values2 = b,
      method = "R stats::t.test (paired)"
    )
  },

  # ── F-test for two variances ───────────────────────────────────────────────
  ftest_variances = function(params) {
    d <- .classical_groups(params)
    x <- d$x; y <- d$y
    n1 <- length(x); n2 <- length(y)
    if (n1 < 3 || n2 < 3) stop("each group needs at least 3 observations")
    s1 <- stats::var(x); s2 <- stats::var(y)
    if (s1 >= s2) { f <- s1 / s2; df1 <- n1 - 1; df2 <- n2 - 1 } else {
      f <- s2 / s1; df1 <- n2 - 1; df2 <- n1 - 1
    }
    list(
      group1 = d$g1, group2 = d$g2, n1 = n1, n2 = n2,
      var1 = s1, var2 = s2, sd1 = sqrt(s1), sd2 = sqrt(s2),
      f = f, df1 = df1, df2 = df2,
      p_value = 2 * stats::pf(f, df1, df2, lower.tail = FALSE),
      values1 = x, values2 = y,
      method = "R F-test for two variances"
    )
  },

  # ── one-sample z-test (known σ) ────────────────────────────────────────────
  ztest_one_sample = function(params) {
    x <- .numvec(.vec(params, "dv")); x <- x[is.finite(x)]
    n <- length(x)
    if (n < 2) stop("need at least 2 observations")
    mu <- .num(params[["mu"]], 0); sigma <- .num(params[["sigma"]], 1)
    if (sigma <= 0) stop("known sigma must be positive")
    alpha <- .num(params[["alpha"]], 0.05)
    tails <- .classical_chr(params[["tails"]], "two")
    m <- mean(x); sd <- stats::sd(x); se <- sigma / sqrt(n); z <- (m - mu) / se
    if (tails == "greater") {
      p <- stats::pnorm(z, lower.tail = FALSE); lo <- m - stats::qnorm(1 - alpha) * se; hi <- Inf
    } else if (tails == "less") {
      p <- stats::pnorm(z); lo <- -Inf; hi <- m + stats::qnorm(1 - alpha) * se
    } else {
      p <- 2 * stats::pnorm(-abs(z)); crit <- stats::qnorm(1 - alpha / 2)
      lo <- m - crit * se; hi <- m + crit * se
    }
    list(n = n, mean = m, sd = sd, sigma = sigma, mu = mu, se = se, z = z,
         p_value = p, ci_low = lo, ci_high = hi, values = x,
         method = "One-sample z-test")
  },

  # ── one-way ANOVA (Fisher) + Tukey HSD ─────────────────────────────────────
  anova_one_way = function(params) {
    d <- .classical_kgroups(params)
    # Sums of squares are shift-invariant; centring on the first observation
    # (an exact subtraction for nearby values) avoids catastrophic cancellation
    # when the data share many leading digits (NIST StRD SmLs07-09).
    shifted <- d$df
    shifted$.y <- shifted$.y - shifted$.y[[1]]
    fit <- stats::aov(.y ~ .g, data = shifted)
    s <- summary(fit)[[1]]
    ss_b <- s[["Sum Sq"]][[1]]; ss_w <- s[["Sum Sq"]][[2]]
    df_b <- s[["Df"]][[1]]; df_w <- s[["Df"]][[2]]
    f <- s[["F value"]][[1]]; p <- s[["Pr(>F)"]][[1]]
    ss_t <- ss_b + ss_w
    lv <- d$levels
    ns <- vapply(lv, function(l) sum(d$df$.g == l), numeric(1))
    means <- vapply(lv, function(l) mean(d$df$.y[d$df$.g == l]), numeric(1))
    sds <- vapply(lv, function(l) stats::sd(d$df$.y[d$df$.g == l]), numeric(1))
    vals <- lapply(lv, function(l) d$df$.y[d$df$.g == l])
    tuk <- tryCatch(stats::TukeyHSD(fit)[[1]], error = function(e) NULL)
    tukey <- list()
    if (!is.null(tuk)) {
      rn <- rownames(tuk)
      tukey <- lapply(seq_len(nrow(tuk)), function(i) list(
        pair = rn[[i]], diff = tuk[i, "diff"], lo = tuk[i, "lwr"],
        hi = tuk[i, "upr"], p = tuk[i, "p adj"]))
    }
    list(levels = lv, n = ns, means = means, sds = sds, values = vals,
         f = f, df_b = df_b, df_w = df_w, p_value = p,
         eta2 = if (ss_t > 0) ss_b / ss_t else NA_real_,
         ss_b = ss_b, ss_w = ss_w, ss_t = ss_t, tukey = tukey,
         method = "R stats::aov + TukeyHSD")
  },

  # ── one-way Welch ANOVA ────────────────────────────────────────────────────
  welch_anova = function(params) {
    .need("onewaytests")
    d <- .classical_kgroups(params)
    w <- onewaytests::welch.test(.y ~ .g, data = d$df)
    lv <- d$levels
    ns <- vapply(lv, function(l) sum(d$df$.g == l), numeric(1))
    means <- vapply(lv, function(l) mean(d$df$.y[d$df$.g == l]), numeric(1))
    sds <- vapply(lv, function(l) stats::sd(d$df$.y[d$df$.g == l]), numeric(1))
    vals <- lapply(lv, function(l) d$df$.y[d$df$.g == l])
    par <- as.numeric(w$parameter)
    list(levels = lv, n = ns, means = means, sds = sds, variances = sds^2,
         values = vals, f = as.numeric(w$statistic),
         df1 = par[[1]], df2 = par[[2]], p_value = as.numeric(w$p.value),
         method = "R onewaytests::welch.test")
  },

  # ── two-way ANOVA (Type II) ────────────────────────────────────────────────
  anova_two_way = function(params) {
    .need("car")
    dv <- .numvec(.vec(params, "dv"))
    a <- .vec(params, "factor_a"); b <- .vec(params, "factor_b")
    if (is.null(dv) || is.null(a) || is.null(b)) stop("select outcome and two factors")
    d <- data.frame(y = dv, A = factor(as.character(a)), B = factor(as.character(b)))
    d <- d[stats::complete.cases(d), , drop = FALSE]
    d$A <- droplevels(d$A); d$B <- droplevels(d$B)
    if (nlevels(d$A) < 2 || nlevels(d$B) < 2) stop("each factor needs at least two levels")
    if (nrow(d) < 10) stop("need at least 10 complete observations")
    fit <- stats::lm(y ~ A * B, data = d)
    an <- car::Anova(fit, type = 2)
    ss_resid <- an["Residuals", "Sum Sq"]; N <- nrow(d)
    ms_resid <- ss_resid / an["Residuals", "Df"]
    row_of <- function(term) {
      ss <- an[term, "Sum Sq"]; dfe <- an[term, "Df"]
      num <- ss - dfe * ms_resid; den <- ss + (N - dfe) * ms_resid
      list(f = unname(an[term, "F value"]), df = dfe,
           p = unname(an[term, "Pr(>F)"]),
           eta_p = ss / (ss + ss_resid),
           omega_p = if (den > 0) max(0, num / den) else NA_real_)
    }
    agg <- aggregate(d$y, by = list(A = d$A, B = d$B),
                     FUN = function(v) c(n = length(v), m = mean(v), s = stats::sd(v)))
    cells <- lapply(seq_len(nrow(agg)), function(i) list(
      label = paste0(agg$A[i], " × ", agg$B[i]), n = agg$x[i, "n"],
      mean = agg$x[i, "m"], sd = agg$x[i, "s"],
      values = d$y[d$A == agg$A[i] & d$B == agg$B[i]]))
    list(a = row_of("A"), b = row_of("B"), ab = row_of("A:B"), cells = cells,
         method = "R car::Anova (Type II)")
  },

  # ── ANCOVA (group effect adjusted for a covariate) ─────────────────────────
  ancova = function(params) {
    .need("car")
    dv <- .numvec(.vec(params, "dv")); g <- .vec(params, "group")
    cov <- .numvec(.vec(params, "covariate"))
    if (is.null(dv) || is.null(g) || is.null(cov)) {
      stop("select outcome, group and covariate")
    }
    d <- data.frame(y = dv, g = factor(as.character(g)), cov = cov)
    d <- d[stats::complete.cases(d), , drop = FALSE]; d$g <- droplevels(d$g)
    if (nlevels(d$g) < 2) stop("grouping variable needs at least two levels")
    if (nrow(d) < 10) stop("need at least 10 complete observations")
    fit <- stats::lm(y ~ g + cov, data = d)
    an <- car::Anova(fit, type = 2)
    ss_g <- an["g", "Sum Sq"]; ss_res <- an["Residuals", "Sum Sq"]
    beta <- unname(stats::coef(fit)["cov"])
    inter <- unname(stats::coef(fit)["(Intercept)"])
    grand_cov <- mean(d$cov)
    lv <- levels(d$g)
    adj <- vapply(lv, function(l) {
      tr <- if (l == lv[[1]]) 0 else unname(stats::coef(fit)[paste0("g", l)])
      inter + tr + beta * grand_cov
    }, numeric(1))
    list(levels = lv,
         n = vapply(lv, function(l) sum(d$g == l), numeric(1)),
         means = vapply(lv, function(l) mean(d$y[d$g == l]), numeric(1)),
         adj_means = adj, cov = d$cov, y = d$y, g = as.character(d$g),
         f_group = unname(an["g", "F value"]), df_group = an["g", "Df"],
         df_resid = an["Residuals", "Df"], p_value = unname(an["g", "Pr(>F)"]),
         ss_group = ss_g, ss_resid = ss_res, beta_cov = beta, grand_cov = grand_cov,
         partial_eta = ss_g / (ss_g + ss_res),
         method = "R car::Anova (Type II ANCOVA)")
  },

  # ── repeated-measures ANOVA (single within factor) ─────────────────────────
  repeated_measures_anova = function(params) {
    vars <- .role_names(params, "variables")
    if (length(vars) < 2) stop("need at least 2 columns")
    d <- .frame_of(params, vars)
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d); k <- length(vars)
    if (n < 3) stop("need at least 3 complete subjects")
    y <- as.matrix(d)
    grand <- mean(y)
    ss_total <- sum((y - grand)^2)
    ss_subject <- k * sum((rowMeans(y) - grand)^2)
    ss_time <- n * sum((colMeans(y) - grand)^2)
    ss_error <- ss_total - ss_subject - ss_time
    df_num <- k - 1; df_den <- (n - 1) * (k - 1)
    ms_time <- ss_time / df_num; ms_error <- ss_error / df_den
    f <- ms_time / ms_error
    list(variables = vars, n = n, k = k,
         means = as.numeric(colMeans(y)), sds = apply(y, 2, stats::sd),
         trajectories = lapply(seq_len(n), function(i) as.numeric(y[i, ])),
         f = f, df_num = df_num, df_den = df_den,
         p_value = stats::pf(f, df_num, df_den, lower.tail = FALSE),
         ss_time = ss_time, ss_subject = ss_subject, ss_error = ss_error,
         ms_time = ms_time, ms_error = ms_error,
         partial_eta = ss_time / (ss_time + ss_error),
         method = "R classical univariate RM ANOVA")
  }
))

# ── shared helpers ──────────────────────────────────────────────────────────

# Resolve the two groups for a dv/group test (auto-picking when needed).
# The two levels to compare. A level the user named must be in the data (Python's
# group_levels.pick_two_levels says the same); with none named, the first two levels.
.classical_pick <- function(params, lv, numeric = FALSE) {
  req <- function(key) {
    v <- .classical_chr(params[[key]], NULL)
    if (is.null(v) || !nzchar(trimws(v))) NULL else v
  }
  req1 <- req("group1"); req2 <- req("group2")
  gname <- .classical_chr(params[["roles"]][["group"]], "the grouping variable")
  # A numeric grouping column matches by value ("1.0" names 1); text only as written.
  find <- function(which, r) {
    if (is.null(r)) return(NA_integer_)
    i <- match(r, lv)
    if (is.na(i) && numeric) {
      num <- suppressWarnings(as.numeric(r))
      if (!is.na(num)) i <- match(TRUE, suppressWarnings(as.numeric(lv)) == num)
    }
    if (is.na(i)) {
      stop(sprintf(paste0("%s '%s' is not among the levels of '%s' in the data analysed ",
                          "(levels present: %s). It may have been renamed or recoded, or its cases set to ",
                          "missing or left out by Select Cases or Split File. Choose a level that is present."),
                   which, r, gname, paste(utils::head(lv, 20), collapse = ", ")))
    }
    i
  }
  i1 <- find("Group 1", req1); i2 <- find("Group 2", req2)
  if (!is.na(i1) && !is.na(i2) && i1 == i2) {
    stop(sprintf("Group 1 and Group 2 are both '%s': choose two different levels of '%s'.", lv[[i1]], gname))
  }
  idx <- seq_along(lv)
  if (is.na(i1)) i1 <- idx[idx != if (is.na(i2)) 0L else i2][[1]]
  if (is.na(i2)) i2 <- idx[idx != i1][[1]]
  list(g1 = lv[[i1]], g2 = lv[[i2]], auto = is.null(req1) || is.null(req2))
}

.classical_groups <- function(params) {
  dv <- .numvec(.vec(params, "dv")); grp <- .vec(params, "group")
  if (is.null(dv) || is.null(grp)) stop("select a test variable and a grouping variable")
  d <- data.frame(.y = dv, .g = as.character(grp))
  d <- d[stats::complete.cases(d), , drop = FALSE]
  lv <- unique(d$.g)
  if (length(lv) < 2) stop("the grouping variable needs at least two levels")
  pk <- .classical_pick(params, lv, is.numeric(grp)); g1 <- pk$g1; g2 <- pk$g2
  list(x = d$.y[d$.g == g1], y = d$.y[d$.g == g2], g1 = g1, g2 = g2, levels = lv)
}

# k-group data.frame (dv + grouping factor) for the ANOVA-family tests.
.classical_kgroups <- function(params) {
  dv <- .numvec(.vec(params, "dv")); g <- .vec(params, "group")
  if (is.null(dv) || is.null(g)) stop("select an outcome and a grouping variable")
  d <- data.frame(.y = dv, .g = factor(as.character(g)))
  d <- d[stats::complete.cases(d), , drop = FALSE]
  d$.g <- droplevels(d$.g)
  if (nlevels(d$.g) < 2) stop("need at least two groups with data")
  list(df = d, levels = levels(d$.g))
}

# Non-central-t CI for Cohen's d (matches the Python _cohens_d_ci).
.classical_d_ci <- function(d, n1, n2, alpha) {
  if (!is.finite(d)) return(c(NA_real_, NA_real_))
  df_n <- n1 + n2 - 2
  nt <- sqrt(n1 * n2 / (n1 + n2))
  tstat <- d * nt
  lo <- tryCatch(stats::uniroot(function(ncp) stats::pt(tstat, df_n, ncp) - (1 - alpha / 2),
                                c(-60, 60))$root, error = function(e) NA_real_)
  hi <- tryCatch(stats::uniroot(function(ncp) stats::pt(tstat, df_n, ncp) - (alpha / 2),
                                c(-60, 60))$root, error = function(e) NA_real_)
  c(lo / nt, hi / nt)
}
