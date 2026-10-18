# Statistics Desktop — classical nonparametric tests migrated from Python to R.
# Mirrors the block output of the original Python tests; numbers come from R's
# canonical implementations (stats::wilcox.test / kruskal.test / ks.test).
# Registered through engine/r_migration.py (Python fallback preserved).

.register_actions(list(

  # ── Mann-Whitney U ─────────────────────────────────────────────────────────
  mann_whitney = function(params) {
    d <- .classical_groups(params)
    a <- d$x; b <- d$y
    n1 <- length(a); n2 <- length(b)
    if (n1 < 1 || n2 < 1) stop("need data in both groups")
    alpha <- .num(params$alpha, 0.05)
    tails <- .classical_chr(params$tails, "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    w <- suppressWarnings(stats::wilcox.test(a, b, alternative = alt, exact = FALSE))
    u <- unname(w$statistic)
    r <- rank(c(a, b))
    list(
      group1 = d$g1, group2 = d$g2, n1 = n1, n2 = n2,
      median1 = stats::median(a), median2 = stats::median(b),
      mean_rank1 = mean(r[seq_len(n1)]),
      mean_rank2 = mean(r[(n1 + 1):(n1 + n2)]),
      u = u, p_value = w$p.value,
      rank_biserial = 1 - (2 * u) / (n1 * n2),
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
    tails <- .classical_chr(params$tails, "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    w <- suppressWarnings(stats::wilcox.test(a, b, paired = TRUE,
                                             alternative = alt, exact = FALSE))
    stat <- unname(w$statistic)
    z <- (stat - n * (n + 1) / 4) / sqrt(n * (n + 1) * (2 * n + 1) / 24)
    list(
      n = n, median1 = stats::median(a), mean1 = mean(a),
      median2 = stats::median(b), mean2 = mean(b),
      median_diff = stats::median(b - a), mean_diff = mean(b - a),
      w = stat, z = z, p_value = w$p.value, r = abs(z) / sqrt(n),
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
  }
))
