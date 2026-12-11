# Mishkah Stats — normality & variance-homogeneity diagnostics migrated
# from Python to R (canonical reference implementations).
#
# Each handler mirrors the block output of the original Python test in
# engine/tests/diagnostics.py; only the numbers now come from R.  Registration
# is via engine/r_migration.py (with a Python fallback when R is unavailable),
# so these are NOT new catalog entries.
#
# Actions:
#   shapiro_wilk      stats::shapiro.test
#   ks_normality      stats::ks.test (normal, estimated parameters)
#   anderson_darling  nortest::ad.test
#   jarque_bera       tseries::jarque.bera.test
#   dagostino         fBasics::dagoTest
#   mardia            psych::mardia (multivariate normality)
#   levene_test       car::leveneTest(center = mean)
#   bartlett_test     stats::bartlett.test
#   fligner_killeen   stats::fligner.test
#   brown_forsythe    car::leveneTest(center = median)
#   cochran_c         Cochran's C (computed directly; no package required)

# ── shared helpers ──────────────────────────────────────────────────────────

# Selected column name for a single role (falls back to a default label).
.dn_name <- function(params, role, default) {
  nm <- .role_names(params, role)
  if (length(nm) >= 1) nm[[1]] else default
}

# One numeric variable (finite values only), mirroring the Python _num().
.dn_series <- function(params) {
  x <- .numvec(.vec(params, "dv"))
  if (is.null(x)) stop("select a numeric variable")
  x <- x[is.finite(x)]
  if (length(x) < 4) stop("need at least 4 observations")
  list(x = x, n = length(x), dv = .dn_name(params, "dv", "dv"))
}

# dv + grouping factor, mirroring the Python _groups() helper.
.dn_groups <- function(params) {
  dv <- .numvec(.vec(params, "dv")); g <- .vec(params, "group")
  if (is.null(dv) || is.null(g)) {
    stop("select a test variable and a grouping variable")
  }
  d <- data.frame(.y = dv, .g = as.character(g), stringsAsFactors = FALSE)
  d <- d[stats::complete.cases(d), , drop = FALSE]
  lv <- unique(d$.g)
  if (length(lv) < 2) stop("the grouping variable needs at least two levels")
  vals <- lapply(lv, function(l) d$.y[d$.g == l])
  list(lv = lv,
       ns = vapply(vals, length, numeric(1)),
       variances = vapply(vals, stats::var, numeric(1)),
       values = unname(vals),
       y = d$.y, g = d$.g, dv = .dn_name(params, "dv", "dv"))
}

.register_actions(list(

  # ── Shapiro-Wilk ───────────────────────────────────────────────────────────
  shapiro_wilk = function(params) {
    s <- .dn_series(params)
    if (s$n < 8) stop("Shapiro-Wilk needs at least 8 observations")
    if (s$n > 5000) {
      stop("Shapiro-Wilk is limited to 5000 observations; use Anderson-Darling")
    }
    r <- stats::shapiro.test(s$x)
    list(w = unname(r$statistic), p_value = r$p.value, n = s$n,
         dv = s$dv, values = s$x,
         method = "R stats::shapiro.test")
  },

  # ── Kolmogorov-Smirnov (normality, estimated parameters) ───────────────────
  # The parameters are estimated from the sample, so the p-value comes from the
  # Lilliefors null distribution (nortest::lillie.test), not the fixed-parameter KS.
  ks_normality = function(params) {
    .need("nortest")
    s <- .dn_series(params)
    mu <- mean(s$x); sigma <- stats::sd(s$x)
    r <- nortest::lillie.test(s$x)
    list(d = unname(r$statistic), p_value = r$p.value, n = s$n,
         mu = mu, sigma = sigma, dv = s$dv, values = s$x,
         method = "R nortest::lillie.test (Lilliefors)")
  },

  # ── Anderson-Darling ───────────────────────────────────────────────────────
  anderson_darling = function(params) {
    .need("nortest")
    s <- .dn_series(params)
    r <- nortest::ad.test(s$x)
    n <- s$n
    # Size-adjusted critical values (matches scipy.stats.anderson dist="norm").
    avals <- c(0.561, 0.631, 0.752, 0.873, 1.035)
    sig <- c(15, 10, 5, 2.5, 1)
    crit <- round(avals / (1 + 0.75 / n + 2.25 / n^2), 3)
    list(a2 = unname(r$statistic), p_value = r$p.value, n = n,
         significance = sig, critical = crit, dv = s$dv, values = s$x,
         method = "R nortest::ad.test")
  },

  # ── Jarque-Bera ────────────────────────────────────────────────────────────
  jarque_bera = function(params) {
    .need("tseries")
    s <- .dn_series(params)
    x <- s$x; n <- s$n
    r <- tseries::jarque.bera.test(x)
    m2 <- mean((x - mean(x))^2)
    skew <- mean((x - mean(x))^3) / m2^1.5
    kurt <- mean((x - mean(x))^4) / m2^2 - 3
    list(jb = unname(r$statistic), p_value = r$p.value, skew = skew, kurt = kurt,
         n = n, dv = s$dv, values = x,
         method = "R tseries::jarque.bera.test")
  },

  # ── D'Agostino-Pearson omnibus ─────────────────────────────────────────────
  dagostino = function(params) {
    .need("fBasics")
    s <- .dn_series(params)
    r <- fBasics::dagoTest(s$x)
    list(k2 = as.numeric(r@test$statistic[[1]]),
         p_value = as.numeric(r@test$p.value[[1]]),
         n = s$n, dv = s$dv, values = s$x,
         method = "R fBasics::dagoTest")
  },

  # ── Mardia's multivariate normality ────────────────────────────────────────
  mardia = function(params) {
    .need("psych")
    vars <- .role_names(params, "variables")
    if (length(vars) < 2) stop("Mardia's test needs at least 2 variables")
    d <- .frame_of(params, vars)
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d); p <- ncol(d)
    if (n < 20) stop("need at least 20 complete observations")
    m <- psych::mardia(as.matrix(d), plot = FALSE)
    list(b1p = as.numeric(m$b1p), p_skew = as.numeric(m$p.skew),
         b2p = as.numeric(m$b2p), z_kurt = as.numeric(m$kurtosis),
         p_kurt = as.numeric(m$p.kurt), n = n, p_vars = p, variables = vars,
         method = "R psych::mardia")
  },

  # ── Levene (center = mean) ─────────────────────────────────────────────────
  levene_test = function(params) {
    .need("car")
    d <- .dn_groups(params)
    g <- factor(d$g, levels = d$lv)
    r <- car::leveneTest(d$y, g, center = mean)
    list(f = as.numeric(r[["F value"]][[1]]),
         p_value = as.numeric(r[["Pr(>F)"]][[1]]),
         df1 = as.numeric(r[["Df"]][[1]]), df2 = as.numeric(r[["Df"]][[2]]),
         levels = d$lv, n = d$ns, variances = d$variances, values = d$values,
         dv = d$dv, method = "R car::leveneTest (center = mean)")
  },

  # ── Bartlett ───────────────────────────────────────────────────────────────
  bartlett_test = function(params) {
    d <- .dn_groups(params)
    df <- data.frame(y = d$y, g = factor(d$g, levels = d$lv))
    r <- stats::bartlett.test(y ~ g, data = df)
    list(chi2 = unname(r$statistic), df = unname(r$parameter), p_value = r$p.value,
         groups = length(d$lv), levels = d$lv, n = d$ns,
         variances = d$variances, values = d$values, dv = d$dv,
         method = "R stats::bartlett.test")
  },

  # ── Fligner-Killeen ────────────────────────────────────────────────────────
  fligner_killeen = function(params) {
    d <- .dn_groups(params)
    df <- data.frame(y = d$y, g = factor(d$g, levels = d$lv))
    r <- stats::fligner.test(y ~ g, data = df)
    list(chi2 = unname(r$statistic), df = unname(r$parameter), p_value = r$p.value,
         levels = d$lv, n = d$ns, variances = d$variances, values = d$values,
         dv = d$dv, method = "R stats::fligner.test")
  },

  # ── Brown-Forsythe (Levene on medians) ─────────────────────────────────────
  brown_forsythe = function(params) {
    .need("car")
    d <- .dn_groups(params)
    g <- factor(d$g, levels = d$lv)
    r <- car::leveneTest(d$y, g, center = median)
    list(f = as.numeric(r[["F value"]][[1]]),
         p_value = as.numeric(r[["Pr(>F)"]][[1]]),
         df1 = as.numeric(r[["Df"]][[1]]), df2 = as.numeric(r[["Df"]][[2]]),
         levels = d$lv, n = d$ns, variances = d$variances, values = d$values,
         dv = d$dv, method = "R car::leveneTest (center = median)")
  },

  # ── Cochran's C (outlying variance) ────────────────────────────────────────
  cochran_c = function(params) {
    d <- .dn_groups(params)
    if (length(unique(d$ns)) != 1) {
      stop("Cochran's C requires equal group sizes")
    }
    variances <- d$variances
    c_stat <- max(variances) / sum(variances)
    list(c_stat = c_stat, max_var = max(variances), n_per_group = d$ns[[1]],
         levels = d$lv, variances = variances, values = d$values, dv = d$dv,
         method = "R Cochran's C (computed)")
  }
))
