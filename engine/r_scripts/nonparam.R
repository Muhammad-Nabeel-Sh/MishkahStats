# Mishkah Stats — extended non-parametric handlers.
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params[["data"]][[role]] (use .vec(params, role))
#   * option fields arrive as top-level params (use .num)
#
# Shared helpers live in dispatch.R (.need, .num, .vec, .role_names, .frame_of,
# .mk_formula, %||%).  Two-sample location/scale tests take x/y columns; the
# k-sample tests take dv + group (+ block) roles and are read from a data.frame.
#
# Package notes (verified against the bundled R runtime):
#   * BWStest::bws_test, DescTools::SiegelTukeyTest/MosesTest, randtests
#   * the two-sample squared-ranks (Conover–Iman) test lives in coin
#     (coin::conover_test); DescTools::ConoverTest is a post-hoc *multiple
#     comparison* routine, not the two-sample scale test.
#   * The Quade test is Quade's (1979) F test from stats::quade.test
#     (requires a block variable).
#   * PMCMRplus::durbinTest / skillingsMackTest take (y, groups, blocks)
#     vectors, not a formula.

# ── shared helpers ──────────────────────────────────────────────────────────

# First element of a (possibly named / matrix-valued) numeric result as a
# plain scalar, so the JSON envelope always carries a number.
.np_scalar <- function(x) {
  v <- suppressWarnings(as.numeric(unlist(x, use.names = FALSE)))
  if (length(v)) v[[1]] else NA_real_
}

# Paired numeric vectors with complete cases.
.np_pairs <- function(params) {
  x <- .numvec(.vec(params, "x")); y <- .numvec(.vec(params, "y"))
  if (is.null(x) || is.null(y)) stop("select two numeric columns")
  ok <- is.finite(x) & is.finite(y)
  x <- x[ok]; y <- y[ok]
  if (length(x) < 4) stop("need at least 4 complete paired observations")
  list(x = x, y = y)
}

# Two independent numeric vectors with NA dropped.
.np_two <- function(params) {
  x <- .numvec(.vec(params, "x")); y <- .numvec(.vec(params, "y"))
  if (is.null(x) || is.null(y)) stop("select two numeric columns")
  x <- x[is.finite(x)]; y <- y[is.finite(y)]
  if (length(x) < 3 || length(y) < 3) {
    stop("need at least 3 observations in each sample")
  }
  list(x = x, y = y)
}

# data.frame of dv / group (and optional block) roles for formula tests.
.np_frame <- function(params, block = FALSE) {
  dv <- .numvec(.vec(params, "dv"))
  g <- .vec(params, "group")
  if (is.null(dv) || is.null(g)) {
    stop("select an outcome variable and a grouping variable")
  }
  d <- data.frame(.dv = dv, .g = factor(as.character(g)))
  if (block) {
    b <- .vec(params, "block")
    if (is.null(b)) stop("select a block / subject variable")
    d$.b <- factor(as.character(b))
  }
  d <- d[stats::complete.cases(d), , drop = FALSE]
  if (nrow(d) < 4) stop("need at least 4 complete observations")
  d$.g <- droplevels(d$.g)
  if (nlevels(d$.g) < 2) stop("the grouping variable needs at least two levels")
  if (block) {
    d$.b <- droplevels(d$.b)
    if (nlevels(d$.b) < 2) stop("the block variable needs at least two levels")
  }
  d
}

.register_actions(list(

  # ── two-sample ────────────────────────────────────────────────────────────

  bws_test = function(params) {
    .need("BWStest")
    s <- .np_two(params)
    r <- BWStest::bws_test(s$x, s$y)
    list(
      statistic = as.numeric(r$statistic), statistic_name = "B",
      p_value = as.numeric(r$p.value),
      n1 = length(s$x), n2 = length(s$y),
      method = as.character(r$method)
    )
  },

  siegel_tukey = function(params) {
    # Computed here rather than with DescTools::SiegelTukeyTest: its ranking
    # (0.99.60) matches values back through 15-digit text and silently drops
    # those that do not round-trip, which loses most continuous data.
    s <- .np_two(params)
    z <- c(s$x, s$y)
    n <- length(z)
    o <- order(z)
    # Siegel & Tukey (1960): rank 1 to the smallest value, 2-3 to the two
    # largest, 4-5 to the next two smallest, and so on alternately inwards.
    pos <- numeric(n)
    i <- 1L; j <- n; r <- 1L; turn <- 0L
    while (i <= j) {
      take <- if (turn == 0L) 1L else 2L
      for (t in seq_len(take)) {
        if (i > j) break
        if (turn %% 2L == 0L) { pos[i] <- r; i <- i + 1L } else { pos[j] <- r; j <- j - 1L }
        r <- r + 1L
      }
      turn <- turn + 1L
    }
    pos <- stats::ave(pos, z[o], FUN = mean)  # tied values share their mean rank
    rk <- numeric(n)
    rk[o] <- pos
    rx <- rk[seq_along(s$x)]
    ry <- rk[length(s$x) + seq_along(s$y)]
    w <- suppressWarnings(stats::wilcox.test(rx, ry, correct = TRUE))
    list(
      statistic = sum(rx), statistic_name = "ST",
      W = as.numeric(w$statistic),
      p_value = as.numeric(w$p.value),
      mean_rank_x = mean(rx), mean_rank_y = mean(ry),
      n1 = length(s$x), n2 = length(s$y),
      method = "Siegel-Tukey test (Wilcoxon rank-sum on Siegel-Tukey ranks)"
    )
  },

  moses_test = function(params) {
    .need("DescTools")
    s <- .np_two(params)
    r <- DescTools::MosesTest(s$x, s$y)
    list(
      statistic = as.numeric(r$statistic), statistic_name = "S",
      p_value = as.numeric(r$p.value),
      n1 = length(s$x), n2 = length(s$y),
      method = as.character(r$method)
    )
  },

  conover_squared_ranks = function(params) {
    .need("coin")
    s <- .np_two(params)
    d <- data.frame(
      .v = c(s$x, s$y),
      .g = factor(rep(c("1", "2"), c(length(s$x), length(s$y))))
    )
    r <- coin::conover_test(.v ~ .g, data = d)
    list(
      statistic = as.numeric(coin::statistic(r)), statistic_name = "Z",
      p_value = as.numeric(coin::pvalue(r)),
      n1 = length(s$x), n2 = length(s$y),
      method = as.character(r@method)
    )
  },

  fligner_policello = function(params) {
    # No bundled R package implements the Fligner-Policello (1981) robust rank
    # test, so the statistic is computed directly: placements of each X among
    # the Y's (and vice versa), with the Behrens-Fisher-style variance.
    s <- .np_two(params)
    x <- s$x; y <- s$y
    m <- length(x); n <- length(y)
    P <- vapply(x, function(xi) sum(y < xi) + 0.5 * sum(y == xi), numeric(1))
    Q <- vapply(y, function(yj) sum(x < yj) + 0.5 * sum(x == yj), numeric(1))
    Pbar <- mean(P); Qbar <- mean(Q)
    # Fligner & Policello (1981): U = (sum P - sum Q) / (2 sqrt(V1 + V2 + Pbar Qbar)),
    # V1 = sum (P - Pbar)^2, V2 = sum (Q - Qbar)^2.
    V1 <- sum((P - Pbar)^2); V2 <- sum((Q - Qbar)^2)
    denom <- 2 * sqrt(V1 + V2 + Pbar * Qbar)
    if (!is.finite(denom) || denom <= 0) stop("zero variance in placements")
    z <- (sum(P) - sum(Q)) / denom
    list(
      statistic = as.numeric(z), statistic_name = "Z",
      p_value = 2 * stats::pnorm(-abs(z)),
      Pbar = Pbar, Qbar = Qbar,
      n1 = m, n2 = n,
      method = "Fligner-Policello (1981)"
    )
  },

  exact_wilcoxon = function(params) {
    .need("coin")
    x <- .numvec(.vec(params, "x"))
    g <- .vec(params, "g")
    if (is.null(x) || is.null(g)) {
      stop("select a numeric outcome and a two-level grouping variable")
    }
    d <- data.frame(.v = x, .g = factor(as.character(g)))
    d <- d[stats::complete.cases(d), , drop = FALSE]
    d$.g <- droplevels(d$.g)
    if (nrow(d) < 4) stop("need at least 4 complete observations")
    if (nlevels(d$.g) != 2) stop("the grouping variable must have exactly two levels")
    dist_used <- "exact"
    r <- tryCatch(
      coin::wilcox_test(.v ~ .g, data = d, distribution = "exact"),
      error = function(e) NULL
    )
    if (is.null(r)) {
      # Exact permutation space infeasible (size/ties): fall back to asymptotic.
      dist_used <- "asymptotic"
      r <- coin::wilcox_test(.v ~ .g, data = d, distribution = "asymptotic")
    }
    lev <- levels(d$.g)
    list(
      statistic = as.numeric(coin::statistic(r)), statistic_name = "Z",
      p_value = as.numeric(coin::pvalue(r)),
      n = nrow(d),
      n1 = sum(d$.g == lev[[1]]), n2 = sum(d$.g == lev[[2]]),
      distribution = dist_used,
      method = as.character(r@method)
    )
  },

  cox_stuart = function(params) {
    .need("randtests")
    x <- .numvec(.vec(params, "x"))
    if (is.null(x)) stop("select a numeric series")
    x <- x[is.finite(x)]
    if (length(x) < 5) stop("need at least 5 observations")
    r <- randtests::cox.stuart.test(x)
    # randtests forms the two-sided p as 1 - pbinom(), which cancels to 0 for
    # strong trends; binom.test gives the same p in full precision.
    s_ <- as.numeric(r$statistic)
    m_ <- as.numeric(r$parameter)
    list(
      statistic = s_, statistic_name = "S",
      p_value = stats::binom.test(s_, m_, 0.5)$p.value,
      n = m_, n_obs = length(x),
      method = as.character(r$method)
    )
  },

  # Pitman–Morgan test for the equality of two paired variances.  No CRAN
  # package ships the classic statistic, so it is computed directly:
  #   t = (s_x^2 - s_y^2) * sqrt(n - 2) / (2 s_x s_y sqrt(1 - r^2)),  df = n - 2
  pitman_morgan = function(params) {
    s <- .np_pairs(params)
    x <- s$x; y <- s$y; n <- length(x)
    vx <- stats::var(x); vy <- stats::var(y); r <- stats::cor(x, y)
    if (!is.finite(vx) || !is.finite(vy) || vx <= 0 || vy <= 0) {
      stop("both samples must have non-zero variance")
    }
    if (!is.finite(r) || (1 - r^2) <= 0) {
      stop("the paired correlation is degenerate (|r| = 1)")
    }
    df <- n - 2
    tval <- (vx - vy) * sqrt(df) / (2 * sqrt(vx) * sqrt(vy) * sqrt(1 - r^2))
    p <- 2 * stats::pt(-abs(tval), df = df)
    list(
      statistic = as.numeric(tval), statistic_name = "t",
      p_value = as.numeric(p), df = as.numeric(df), r = as.numeric(r),
      var_ratio = as.numeric(vx / vy), var_x = as.numeric(vx),
      var_y = as.numeric(vy), n = n,
      method = "Pitman-Morgan test for paired variances"
    )
  },

  # ── k-sample ──────────────────────────────────────────────────────────────

  brown_forsythe_anova = function(params) {
    .need("onewaytests")
    d <- .np_frame(params)
    r <- onewaytests::bf.test(.dv ~ .g, data = d, verbose = FALSE)
    par <- as.numeric(r$parameter)
    list(
      statistic = as.numeric(r$statistic), statistic_name = "F",
      df1 = if (length(par) >= 1) par[[1]] else NA_real_,
      df2 = if (length(par) >= 2) par[[2]] else NA_real_,
      p_value = as.numeric(r$p.value),
      n = nrow(d), n_groups = nlevels(d$.g),
      method = as.character(r$method)
    )
  },

  alexander_govern = function(params) {
    .need("onewaytests")
    d <- .np_frame(params)
    r <- onewaytests::ag.test(.dv ~ .g, data = d, verbose = FALSE)
    par <- as.numeric(r$parameter)
    list(
      statistic = as.numeric(r$statistic), statistic_name = "A",
      df = if (length(par) >= 1) par[[1]] else NA_real_,
      p_value = as.numeric(r$p.value),
      n = nrow(d), n_groups = nlevels(d$.g),
      method = as.character(r$method)
    )
  },

  van_der_waerden = function(params) {
    .need("PMCMRplus")
    d <- .np_frame(params)
    r <- PMCMRplus::vanWaerdenTest(.dv ~ .g, data = d)
    list(
      statistic = as.numeric(r$statistic), statistic_name = "chi-squared",
      df = as.numeric(r$parameter),
      p_value = as.numeric(r$p.value),
      n = nrow(d), n_groups = nlevels(d$.g),
      method = as.character(r$method)
    )
  },

  k_sample_ad = function(params) {
    .need("kSamples")
    d <- .np_frame(params)
    r <- kSamples::ad.test(.dv ~ .g, data = d, method = "asymptotic")
    ad <- r$ad
    stat <- if (is.matrix(ad) && nrow(ad) >= 1) as.numeric(ad[1, 2]) else NA_real_
    pval <- if (is.matrix(ad) && nrow(ad) >= 1) as.numeric(ad[1, 3]) else NA_real_
    adval <- if (is.matrix(ad) && nrow(ad) >= 1) as.numeric(ad[1, 1]) else NA_real_
    list(
      statistic = stat, statistic_name = "T.AD", ad = adval,
      p_value = pval,
      k = as.integer(r$k), N = as.integer(r$N),
      n = nrow(d), n_groups = nlevels(d$.g),
      method = "Anderson-Darling k-sample test (asymptotic)"
    )
  },

  quade = function(params) {
    .need("coin")
    d <- .np_frame(params, block = TRUE)
    if (nlevels(d$.g) < 3) stop("the Quade test needs at least three groups")
    # Quade's (1979) F test, as stats::quade.test.
    r <- stats::quade.test(d$.dv, d$.g, d$.b)
    k <- nlevels(d$.g)
    list(
      statistic = .np_scalar(r$statistic), statistic_name = "F",
      df = .np_scalar(r$parameter[1]), df2 = .np_scalar(r$parameter[2]),
      p_value = .np_scalar(r$p.value),
      n = nrow(d), n_groups = k, n_blocks = nlevels(d$.b),
      method = "Quade F test (stats::quade.test)"
    )
  },

  durbin = function(params) {
    .need("PMCMRplus")
    d <- .np_frame(params, block = TRUE)
    r <- PMCMRplus::durbinTest(d$.dv, d$.g, d$.b)
    list(
      statistic = .np_scalar(r$statistic), statistic_name = "chi-squared",
      df = .np_scalar(r$parameter),
      p_value = .np_scalar(r$p.value),
      n = nrow(d), n_groups = nlevels(d$.g), n_blocks = nlevels(d$.b),
      method = paste(as.character(r$method), collapse = " ")
    )
  },

  skillings_mack = function(params) {
    .need("PMCMRplus")
    d <- .np_frame(params, block = TRUE)
    r <- PMCMRplus::skillingsMackTest(d$.dv, d$.g, d$.b)
    list(
      statistic = .np_scalar(r$statistic), statistic_name = "chi-squared",
      df = .np_scalar(r$parameter),
      p_value = .np_scalar(r$p.value),
      n = nrow(d), n_groups = nlevels(d$.g), n_blocks = nlevels(d$.b),
      method = as.character(r$method)
    )
  },

  # ── omnibus two-sample distribution tests ──────────────────────────────────

  cvm_two_sample = function(params) {
    .need("twosamples")
    s <- .np_two(params)
    nb <- as.integer(.num(params[["nboot"]], 1000))
    r <- twosamples::cvm_test(s$x, s$y, nboots = nb)
    list(
      statistic = as.numeric(r[["Test Stat"]]), statistic_name = "CvM",
      p_value = as.numeric(r[["P-Value"]]),
      n1 = length(s$x), n2 = length(s$y), nboot = nb,
      method = "Two-sample Cramer-von Mises (twosamples, permutation)"
    )
  },

  epps_singleton = function(params) {
    # Epps & Singleton (1986): the empirical characteristic functions of the two
    # samples at t = (0.4, 0.8) / (IQR/2) of the pooled sample, compared through
    # the covariance n/n1 S1 + n/n2 S2; W ~ chi-squared(rank) with the small-sample
    # correction for n < 25 (as scipy.stats.epps_singleton_2samp). A permutation
    # p-value is given as well.
    .need("MASS")
    s <- .np_two(params)
    x <- s$x; y <- s$y
    m <- length(x); n <- length(y); z <- c(x, y); N <- m + n
    sigma <- stats::IQR(z) / 2
    if (!is.finite(sigma) || sigma <= 0) stop("the pooled sample has zero interquartile range")
    ts <- c(0.4, 0.8) / sigma
    J <- length(ts)
    gmat <- function(v) cbind(outer(v, ts, function(a, b) cos(a * b)), outer(v, ts, function(a, b) sin(a * b)))
    covb <- function(g) { g0 <- sweep(g, 2, colMeans(g)); crossprod(g0) / nrow(g) }  # 1/n, as scipy
    stat_of <- function(a, b) {
      ga <- gmat(a); gb <- gmat(b)
      S <- N / length(a) * covb(ga) + N / length(b) * covb(gb)
      d <- colMeans(ga) - colMeans(gb)
      list(w = N * as.numeric(t(d) %*% MASS::ginv(S) %*% d), rank = qr(S, tol = 1e-10)$rank)
    }
    st <- stat_of(x, y)
    W <- st$w
    if (max(m, n) < 25) W <- W / (1 + N^(-0.45) + 10.1 * (m^(-1.7) + n^(-1.7)))
    B <- as.integer(.num(params[["nboot"]], 500))
    set.seed(20240101)
    ge <- 0L
    for (b in seq_len(B)) {
      idx <- sample.int(N, m)
      Wb <- stat_of(z[idx], z[-idx])$w
      if (max(m, n) < 25) Wb <- Wb / (1 + N^(-0.45) + 10.1 * (m^(-1.7) + n^(-1.7)))
      if (is.finite(Wb) && Wb >= W) ge <- ge + 1L
    }
    df <- st$rank
    list(
      statistic = W, statistic_name = "W", df = df,
      p_value = (1 + ge) / (B + 1),
      p_chi = stats::pchisq(W, df, lower.tail = FALSE),
      nboot = B, n1 = m, n2 = n,
      t_points = paste(signif(ts, 3), collapse = ", "),
      method = "Epps-Singleton (1986)"
    )
  },

  zhang_two_sample = function(params) {
    # Omnibus ECDF tests: a Cramer-von Mises distance, an Anderson-Darling-
    # weighted distance and a Kullback-Leibler sum on the ECDFs, each calibrated by
    # permutation. (In the spirit of Zhang 2006, not his likelihood-ratio Z statistics.)
    s <- .np_two(params)
    x <- s$x; y <- s$y
    calc <- function(a, b) {
      zz <- c(a, b); NN <- length(zz)
      Hh <- stats::ecdf(zz)(zz)
      Fa <- stats::ecdf(a)(zz); Fb <- stats::ecdf(b)(zz)
      dd <- (Fa - Fb)^2
      w <- 1 / pmax(Hh * (1 - Hh), 1e-12)
      kl <- function(f) {
        r <- numeric(length(Hh)); ok <- f > 0 & Hh > 0
        r[ok] <- f[ok] * log(f[ok] / Hh[ok]); r
      }
      c(zc = (length(a) * length(b) / NN^2) * sum(dd),
        za = (length(a) * length(b) / NN^2) * sum(w * dd),
        zk = (length(a) * length(b) / NN) * sum(kl(Fa) + kl(Fb)))
    }
    obs <- calc(x, y)
    B <- as.integer(.num(params[["nboot"]], 1000))
    N <- length(x) + length(y); z <- c(x, y); m <- length(x)
    set.seed(20240101)
    perm <- matrix(0, B, 3)
    for (b in seq_len(B)) {
      idx <- sample.int(N, m)
      perm[b, ] <- calc(z[idx], z[-idx])
    }
    pvals <- vapply(seq_len(3), function(j)
      (1 + sum(perm[, j] >= obs[[j]])) / (B + 1), numeric(1))
    list(
      statistic = obs[["zc"]], statistic_name = "Z_C",
      p_value = pvals[[1]],
      zc = obs[["zc"]], za = obs[["za"]], zk = obs[["zk"]],
      p_zc = pvals[[1]], p_za = pvals[[2]], p_zk = pvals[[3]],
      nboot = B, n1 = m, n2 = N - m,
      method = "Omnibus ECDF tests (CvM / AD-weighted / KL, permutation)"
    )
  }
))
