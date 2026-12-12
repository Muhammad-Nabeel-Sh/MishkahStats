# Mishkah Stats — classical correlation tests migrated from Python to R.
# Mirrors the original Python block output; numbers from stats::cor.test.
# Registered via r_migration (Python fallback preserved).

.corr_two <- function(params) {
  x <- .numvec(.vec(params, "x_col")); y <- .numvec(.vec(params, "y_col"))
  if (is.null(x) || is.null(y)) stop("select two numeric variables")
  ok <- is.finite(x) & is.finite(y); x <- x[ok]; y <- y[ok]
  if (length(x) < 3) stop("need at least 3 complete pairs")
  xn <- .role_names(params, "x_col"); yn <- .role_names(params, "y_col")
  list(x = x, y = y,
       xname = if (length(xn)) xn[[1]] else "X",
       yname = if (length(yn)) yn[[1]] else "Y")
}

.register_actions(list(

  # ── Pearson ────────────────────────────────────────────────────────────────
  pearson_correlation = function(params) {
    d <- .corr_two(params)
    ct <- stats::cor.test(d$x, d$y, method = "pearson")
    list(x_col = d$xname, y_col = d$yname, n = length(d$x),
         mean_x = mean(d$x), sd_x = stats::sd(d$x),
         mean_y = mean(d$y), sd_y = stats::sd(d$y),
         r = unname(ct$estimate), p_value = ct$p.value,
         values_x = d$x, values_y = d$y,
         method = "R stats::cor.test (Pearson)")
  },

  # ── Spearman ───────────────────────────────────────────────────────────────
  spearman_correlation = function(params) {
    d <- .corr_two(params)
    ct <- stats::cor.test(d$x, d$y, method = "spearman")
    list(x_col = d$xname, y_col = d$yname, n = length(d$x),
         rho = unname(ct$estimate), p_value = ct$p.value,
         r_pearson = unname(stats::cor(d$x, d$y, method = "pearson")),
         values_x = d$x, values_y = d$y,
         method = "R stats::cor.test (Spearman)")
  },

  # ── Kendall tau-b ──────────────────────────────────────────────────────────
  kendall_tau_b = function(params) {
    d <- .corr_two(params)
    ct <- stats::cor.test(d$x, d$y, method = "kendall")
    list(x_col = d$xname, y_col = d$yname, n = length(d$x),
         tau = unname(ct$estimate), p_value = ct$p.value,
         r_pearson = unname(stats::cor(d$x, d$y, method = "pearson")),
         rho = unname(stats::cor(d$x, d$y, method = "spearman")),
         values_x = d$x, values_y = d$y,
         method = "R stats::cor.test (Kendall tau-b)")
  },

  # ── Point-biserial ─────────────────────────────────────────────────────────
  point_biserial = function(params) {
    dv <- .numvec(.vec(params, "dv")); g <- .vec(params, "group")
    if (is.null(dv) || is.null(g)) stop("select a variable and a grouping variable")
    d <- data.frame(y = dv, g = as.character(g))
    d <- d[stats::complete.cases(d), , drop = FALSE]
    lv <- unique(d$g)
    if (length(lv) != 2) stop("point-biserial needs a binary grouping variable")
    g0 <- d$y[d$g == lv[[1]]]; g1 <- d$y[d$g == lv[[2]]]
    y <- c(g0, g1)
    constant <- stats::sd(y) == 0
    if (constant) {
      r_pb <- NA_real_; p <- NA_real_; t_ind <- NA_real_; p_ind <- NA_real_
    } else {
      binary <- c(rep(0, length(g0)), rep(1, length(g1)))
      ct <- stats::cor.test(binary, y)
      r_pb <- unname(ct$estimate); p <- ct$p.value
      tt <- stats::t.test(g0, g1)
      t_ind <- unname(tt$statistic); p_ind <- tt$p.value
    }
    list(group1 = lv[[1]], group2 = lv[[2]], n0 = length(g0), n1 = length(g1),
         mean0 = mean(g0), sd0 = stats::sd(g0), mean1 = mean(g1), sd1 = stats::sd(g1),
         r_pb = r_pb, p_value = p, t_ind = t_ind, p_ind = p_ind, constant = constant,
         values0 = g0, values1 = g1,
         method = "R stats::cor.test (point-biserial)")
  },

  # ── partial correlation ────────────────────────────────────────────────────
  partial_correlation = function(params) {
    .need("ppcor")
    x <- .numvec(.vec(params, "x_col")); y <- .numvec(.vec(params, "y_col"))
    covs <- .role_names(params, "covariates")
    if (!length(covs)) stop("provide at least one control variable")
    df <- data.frame(.x = x, .y = y)
    for (cn in covs) df[[cn]] <- .as_column(params[["data"]][[cn]])
    df <- df[stats::complete.cases(df), , drop = FALSE]
    n <- nrow(df); k <- length(covs)
    if (n < k + 3) stop("too few complete observations for the number of controls")
    Z <- as.matrix(df[, covs, drop = FALSE])
    pc <- ppcor::pcor.test(df$.x, df$.y, Z)
    r <- as.numeric(pc$estimate)
    dfree <- n - k - 2
    se <- 1 / sqrt(n - k - 3); zc <- stats::qnorm(0.975)
    list(r = r, p_value = as.numeric(pc$p.value), n = n, k = k, dfree = dfree,
         t = r * sqrt(dfree / (1 - r^2)),
         zero = unname(stats::cor(df$.x, df$.y)), covariates = covs,
         ci_low = tanh(atanh(r) - zc * se), ci_high = tanh(atanh(r) + zc * se),
         rx = as.numeric(stats::residuals(stats::lm(df$.x ~ Z))),
         ry = as.numeric(stats::residuals(stats::lm(df$.y ~ Z))),
         method = "R ppcor::pcor.test")
  },

  # ── semi-partial (part) correlation ────────────────────────────────────────
  semipartial_correlation = function(params) {
    .need("ppcor")
    x <- .numvec(.vec(params, "x_col")); y <- .numvec(.vec(params, "y_col"))
    covs <- .role_names(params, "covariates")
    if (!length(covs)) stop("provide at least one control variable")
    df <- data.frame(.x = x, .y = y)
    for (cn in covs) df[[cn]] <- .as_column(params[["data"]][[cn]])
    df <- df[stats::complete.cases(df), , drop = FALSE]
    n <- nrow(df); k <- length(covs)
    if (n < k + 3) stop("too few complete observations for the number of controls")
    Z <- as.matrix(df[, covs, drop = FALSE])
    rx <- as.numeric(stats::residuals(stats::lm(df$.x ~ Z)))
    r_part <- unname(stats::cor(rx, df$.y))
    r_partial <- as.numeric(ppcor::pcor.test(df$.x, df$.y, Z)$estimate)
    dfree <- n - k - 2
    t <- r_part * sqrt(dfree / (1 - r_part^2))
    list(r_part = r_part, r_partial = r_partial,
         p_value = 2 * stats::pt(-abs(t), dfree), n = n, k = k, dfree = dfree,
         t = t, covariates = covs,
         method = "R residual-based semi-partial")
  },

  # ── distance correlation ───────────────────────────────────────────────────
  distance_correlation = function(params) {
    .need("energy")
    x <- .numvec(.vec(params, "x_col")); y <- .numvec(.vec(params, "y_col"))
    ok <- is.finite(x) & is.finite(y); x <- x[ok]; y <- y[ok]
    n <- length(x)
    if (n < 8) stop("distance correlation needs at least 8 complete observations")
    dcor <- as.numeric(energy::dcor(x, y, index = 1))
    perms <- as.integer(.num(params[["permutations"]], 1000))
    seed <- as.integer(.num(params[["seed"]], 42))
    B <- max(200L, perms)
    set.seed(seed)
    null <- vapply(seq_len(B), function(i)
      as.numeric(energy::dcor(x, sample(y), index = 1)), numeric(1))
    list(dcor = dcor, pearson = unname(stats::cor(x, y)),
         p_value = (sum(null >= dcor) + 1) / (B + 1), n = n, B = B,
         null = as.numeric(null),
         method = "R energy::dcor (permutation)")
  }
))
