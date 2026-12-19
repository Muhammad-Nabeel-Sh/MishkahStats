# Mishkah Stats — classical nonparametric tests migrated from Python to R.
# Mirrors the block output of the original Python tests; numbers come from R's
# canonical implementations (stats::wilcox.test / kruskal.test / ks.test).
# Registered through engine/r_migration.py (Python fallback preserved).

# Exact p-values when R would use them (n < 50, no ties, no zero differences),
# unless the dialog asks for one method. Returns the chosen test and both p-values.
.np_wilcox <- function(params, ...) {
  method <- .classical_chr(params[["method"]], "auto")
  asym <- suppressWarnings(stats::wilcox.test(..., exact = FALSE))
  ex <- tryCatch(suppressWarnings(stats::wilcox.test(..., exact = TRUE)), error = function(e) NULL)
  args <- list(...)
  x <- args[[1]]; y <- if (length(args) > 1 && is.numeric(args[[2]])) args[[2]] else NULL
  paired <- isTRUE(args$paired)
  vals <- if (paired) x - y else if (is.null(y)) x else c(x, y)
  n <- if (paired || is.null(y)) sum(vals != 0) else length(vals)
  ties <- if (paired || is.null(y)) anyDuplicated(abs(vals[vals != 0])) > 0 || any(vals == 0)
          else anyDuplicated(vals) > 0
  can_exact <- !ties && !is.null(ex)
  use_exact <- switch(method, exact = can_exact, asymptotic = FALSE, can_exact && n < 50)
  list(test = if (use_exact) ex else asym, exact = use_exact,
       p_exact = if (can_exact) ex$p.value else NA_real_, p_asymptotic = asym$p.value,
       exact_unavailable = identical(method, "exact") && !can_exact)
}

.register_actions(list(

  # ── Mann-Whitney U ─────────────────────────────────────────────────────────
  mann_whitney = function(params) {
    d <- .classical_groups(params)
    a <- d$x; b <- d$y
    n1 <- length(a); n2 <- length(b)
    if (n1 < 1 || n2 < 1) stop("need data in both groups")
    alpha <- .num(params[["alpha"]], 0.05)
    tails <- .classical_chr(params[["tails"]], "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    ww <- .np_wilcox(params, a, b, alternative = alt)
    w <- ww$test
    u <- unname(w$statistic)
    r <- rank(c(a, b))
    list(
      group1 = d$g1, group2 = d$g2, n1 = n1, n2 = n2,
      median1 = stats::median(a), median2 = stats::median(b),
      mean_rank1 = mean(r[seq_len(n1)]),
      mean_rank2 = mean(r[(n1 + 1):(n1 + n2)]),
      u = u, p_value = w$p.value,
      # P(a > b) - P(a < b): positive when group 1 tends to be higher (u is group 1's W).
      rank_biserial = (2 * u) / (n1 * n2) - 1,
      exact = ww$exact, p_exact = ww$p_exact, p_asymptotic = ww$p_asymptotic,
      exact_unavailable = ww$exact_unavailable,
      values1 = a, values2 = b,
      method = "R stats::wilcox.test (Mann-Whitney)"
    )
  },

  # ── Kruskal-Wallis ─────────────────────────────────────────────────────────
  kruskal_wallis = function(params) {
    d <- .classical_kgroups(params)
    kt <- stats::kruskal.test(.y ~ .g, data = d$df)
    lv <- d$levels; k <- length(lv); N <- nrow(d$df)
    h <- unname(kt$statistic)
    r <- rank(d$df$.y)
    ns <- vapply(lv, function(l) sum(d$df$.g == l), numeric(1))
    meds <- vapply(lv, function(l) stats::median(d$df$.y[d$df$.g == l]), numeric(1))
    mr <- vapply(lv, function(l) mean(r[d$df$.g == l]), numeric(1))
    pairs <- list()
    for (i in seq_len(k)) for (j in seq_len(k)) if (i < j) {
      wi <- d$df$.y[d$df$.g == lv[[i]]]; wj <- d$df$.y[d$df$.g == lv[[j]]]
      if (length(wi) && length(wj)) {
        ww <- suppressWarnings(stats::wilcox.test(wi, wj, exact = FALSE))
        pairs[[length(pairs) + 1]] <- list(
          pair = paste0(lv[[i]], " vs ", lv[[j]]),
          u = unname(ww$statistic), p = ww$p.value)
      }
    }
    np <- length(pairs)
    for (i in seq_along(pairs)) pairs[[i]]$p_adj <- min(1, pairs[[i]]$p * np)
    vals <- lapply(lv, function(l) d$df$.y[d$df$.g == l])
    list(
      levels = lv, n = ns, medians = meds, mean_ranks = mr, values = vals,
      h = h, df = k - 1, p_value = kt$p.value,
      eta2 = (h - k + 1) / (N - k), pairs = pairs,
      method = "R stats::kruskal.test"
    )
  },

  # ── Wilcoxon signed-rank (paired) ──────────────────────────────────────────
  wilcoxon_paired = function(params) {
    a <- .numvec(.vec(params, "dv1")); b <- .numvec(.vec(params, "dv2"))
    ok <- is.finite(a) & is.finite(b); a <- a[ok]; b <- b[ok]
    n <- length(a)
    if (n < 5) stop("need at least 5 paired observations")
    tails <- .classical_chr(params[["tails"]], "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    ww <- .np_wilcox(params, a, b, paired = TRUE, alternative = alt)
    w <- ww$test
    stat <- unname(w$statistic)
    z <- (stat - n * (n + 1) / 4) / sqrt(n * (n + 1) * (2 * n + 1) / 24)
    list(
      n = n, median1 = stats::median(a), mean1 = mean(a),
      median2 = stats::median(b), mean2 = mean(b),
      median_diff = stats::median(b - a), mean_diff = mean(b - a),
      w = stat, z = z, p_value = w$p.value, r = abs(z) / sqrt(n),
      exact = ww$exact, p_exact = ww$p_exact, p_asymptotic = ww$p_asymptotic,
      exact_unavailable = ww$exact_unavailable,
      values1 = a, values2 = b,
      method = "R stats::wilcox.test (paired)"
    )
  },

  # ── Two-sample Kolmogorov-Smirnov ──────────────────────────────────────────
  two_sample_ks = function(params) {
    d <- .classical_groups(params)
    a <- d$x; b <- d$y
    if (length(a) < 3 || length(b) < 3) stop("each group needs at least 3 observations")
    ks <- suppressWarnings(stats::ks.test(a, b))
    list(
      group1 = d$g1, group2 = d$g2, n1 = length(a), n2 = length(b),
      d = unname(ks$statistic), p_value = ks$p.value,
      values1 = a, values2 = b,
      method = "R stats::ks.test"
    )
  },

  # ── one-sample Wilcoxon signed-rank ────────────────────────────────────────
  one_sample_wilcoxon = function(params) {
    x <- .numvec(.vec(params, "dv")); x <- x[is.finite(x)]
    n <- length(x)
    if (n < 3) stop("need at least 3 observations")
    mu <- .num(params[["mu"]], 0)
    tails <- .classical_chr(params[["tails"]], "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    ww <- .np_wilcox(params, x - mu, alternative = alt)
    w <- ww$test
    stat <- unname(w$statistic)
    z <- (stat - n * (n + 1) / 4) / sqrt(n * (n + 1) * (2 * n + 1) / 24)
    list(n = n, median = stats::median(x), mu = mu, w = stat, z = z,
         p_value = w$p.value, r = abs(z) / sqrt(n), values = x,
         exact = ww$exact, p_exact = ww$p_exact, p_asymptotic = ww$p_asymptotic,
         exact_unavailable = ww$exact_unavailable,
         method = "R stats::wilcox.test (one-sample)")
  },

  # ── sign test (one-sample) ─────────────────────────────────────────────────
  sign_test_one_sample = function(params) {
    x <- .numvec(.vec(params, "dv")); x <- x[is.finite(x)]
    theta <- .num(params[["theta"]], 0)
    d <- x - theta
    n_pos <- sum(d > 0); n_neg <- sum(d < 0); n_total <- n_pos + n_neg
    p <- if (n_total > 0) stats::binom.test(max(n_pos, n_neg), n_total, 0.5)$p.value else 1
    list(n_total = n_total, n_pos = n_pos, n_neg = n_neg,
         median = stats::median(x), theta = theta, p_value = p,
         prop_pos = if (n_total > 0) n_pos / n_total else NA_real_,
         values = x, method = "R exact binomial sign test")
  },

  # ── sign test (paired) ─────────────────────────────────────────────────────
  sign_test_paired = function(params) {
    a <- .numvec(.vec(params, "dv1")); b <- .numvec(.vec(params, "dv2"))
    ok <- is.finite(a) & is.finite(b); a <- a[ok]; b <- b[ok]
    d <- b - a
    n_pos <- sum(d > 0); n_neg <- sum(d < 0); n_total <- n_pos + n_neg
    p <- if (n_total > 0) stats::binom.test(max(n_pos, n_neg), n_total, 0.5)$p.value else 1
    list(n_total = n_total, n_pos = n_pos, n_neg = n_neg,
         median_diff = stats::median(d), p_value = p, diffs = d,
         method = "R exact binomial sign test (paired)")
  },

  # ── Friedman test ──────────────────────────────────────────────────────────
  friedman = function(params) {
    vars <- .role_names(params, "variables")
    if (length(vars) < 3) stop("need at least 3 repeated-measure columns")
    d <- .frame_of(params, vars)
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d); k <- length(vars)
    if (n < 3) stop("need at least 3 complete subjects")
    y <- as.matrix(d)
    ft <- stats::friedman.test(y)
    stat <- unname(ft$statistic)
    list(variables = vars, n = n, k = k, stat = stat, df = k - 1,
         p_value = ft$p.value, kendall_w = stat / (n * (k - 1)),
         medians = as.numeric(apply(y, 2, stats::median)),
         means = as.numeric(colMeans(y)),
         iqr = vapply(seq_len(k), function(j) sprintf("%.2f\u2013%.2f",
           stats::quantile(y[, j], 0.25), stats::quantile(y[, j], 0.75)), character(1)),
         trajectories = lapply(seq_len(n), function(i) as.numeric(y[i, ])),
         method = "R stats::friedman.test")
  },

  # ── Mood's median test ─────────────────────────────────────────────────────
  moods_median = function(params) {
    d <- .classical_kgroups(params)
    all_vals <- d$df$.y; gm <- stats::median(all_vals)
    lv <- d$levels
    above <- vapply(lv, function(l) sum(d$df$.y[d$df$.g == l] > gm), numeric(1))
    below <- vapply(lv, function(l) sum(d$df$.y[d$df$.g == l] <= gm), numeric(1))
    ch <- suppressWarnings(stats::chisq.test(rbind(above, below)))
    chi2 <- unname(ch$statistic); N <- length(all_vals)
    list(levels = lv,
         n = vapply(lv, function(l) sum(d$df$.g == l), numeric(1)),
         medians = vapply(lv, function(l) stats::median(d$df$.y[d$df$.g == l]), numeric(1)),
         above = above, below = below, grand_median = gm,
         chi2 = chi2, df = unname(ch$parameter), p_value = ch$p.value,
         phi = sqrt(chi2 / N),
         values = lapply(lv, function(l) d$df$.y[d$df$.g == l]),
         method = "R Mood's median test")
  },

  # ── Brunner-Munzel ─────────────────────────────────────────────────────────
  brunner_munzel = function(params) {
    .need("lawstat")
    d <- .classical_groups(params)
    x <- d$x; y <- d$y
    if (length(x) < 2 || length(y) < 2) stop("each group needs at least 2 observations")
    bm <- lawstat::brunner.munzel.test(x, y)
    mw <- suppressWarnings(stats::wilcox.test(x, y))
    list(group1 = d$g1, group2 = d$g2, n1 = length(x), n2 = length(y),
         w = as.numeric(bm$statistic), df = as.numeric(bm$parameter),
         p_value = as.numeric(bm$p.value), p_hat = as.numeric(bm$estimate),
         mw_stat = unname(mw$statistic), mw_p = mw$p.value,
         values1 = x, values2 = y,
         method = "R lawstat::brunner.munzel.test")
  },

  # ── Mann-Kendall trend ─────────────────────────────────────────────────────
  mann_kendall = function(params) {
    .need("trend")
    x <- .numvec(.vec(params, "dv")); x <- x[is.finite(x)]
    n <- length(x)
    if (n < 8) stop("need at least 8 time points")
    mk <- trend::mk.test(x)
    ss <- trend::sens.slope(x)
    est <- mk$estimates
    list(n = n, s = as.numeric(est[["S"]]), var_s = as.numeric(est[["varS"]]),
         z = as.numeric(mk$statistic), p_value = mk$p.value,
         sens_slope = as.numeric(ss$estimates[["Sen's slope"]]),
         values = x, method = "R trend::mk.test + trend::sens.slope")
  }
))
