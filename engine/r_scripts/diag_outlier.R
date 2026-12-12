# Mishkah Stats — outlier / influence / sphericity diagnostics migrated
# from Python to R.  Mirrors the original Python block layout in
# ``engine/tests/diagnostics.py``; the numbers now come from R's canonical
# implementations (outliers, robustbase, psych, stats).  Registered via
# ``r_migration`` (Python fallback preserved).
#
# Input conventions (registered through r_runner.make_r_test):
#   * single-role columns arrive as params[["data"]][[role]]  (use .vec/.numvec)
#   * multi-role selections arrive as params[["roles"]][[role]] plus their real
#     column names in params[["data"]] (use .role_names + .frame_of)
#   * option fields arrive as top-level params (use .num)

# ── shared helpers ───────────────────────────────────────────────────────────

.diag_alpha <- function(params, default = 0.05) .num(params[["alpha"]], default)

# First column of a data.frame whose name matches a regular expression.
.diag_pick_col <- function(df, pattern) {
  nm <- grep(pattern, names(df), value = TRUE)
  if (!length(nm)) return(NULL)
  df[[nm[[1]]]]
}

# Fit y ~ predictors on complete cases; used by every influence diagnostic.
.diag_influence_lm <- function(params, dv_role = "dv", pred_role = "predictors") {
  dvs <- .role_names(params, dv_role)
  preds <- .role_names(params, pred_role)
  if (!length(dvs)) stop("select a dependent variable")
  if (!length(preds)) stop("select at least one predictor")
  dv <- dvs[[1]]
  df <- .frame_of(params, c(dv, preds))
  if (is.null(df[[dv]])) stop("dependent variable not found")
  df <- df[stats::complete.cases(df), , drop = FALSE]
  if (nrow(df) < length(preds) + 5) {
    stop("need at least (predictors + 5) complete observations")
  }
  # Internal, collision-free names so a predictor literally called "y" or a
  # duplicated column name can never break the formula.
  d <- data.frame(.y = .numvec(df[[dv]]))
  for (j in seq_along(preds)) d[[paste0(".x", j)]] <- .numvec(df[[preds[[j]]]])
  fit <- stats::lm(.y ~ ., data = d)
  list(fit = fit, n = nrow(d), k = length(stats::coef(fit)),
       preds = preds, dv = dv)
}

.diag_numeric_matrix <- function(params, role = "variables", min_cols = 2) {
  vars <- .role_names(params, role)
  if (length(vars) < min_cols) {
    stop(sprintf("select at least %d numeric variables", min_cols))
  }
  df <- .frame_of(params, vars)
  df <- df[stats::complete.cases(df), , drop = FALSE]
  m <- as.matrix(df)
  storage.mode(m) <- "double"
  list(mat = m, names = vars, n = nrow(m), p = ncol(m))
}

.register_actions(list(

  # ── Grubbs (single outlier) ────────────────────────────────────────────────
  grubbs = function(params) {
    .need("outliers")
    x <- .numvec(.vec(params, "dv"))
    if (is.null(x)) stop("select a numeric variable")
    x <- x[is.finite(x)]
    n <- length(x)
    if (n < 3) stop("Grubbs' test needs at least 3 observations")
    alpha <- .diag_alpha(params)
    gt <- outliers::grubbs.test(x, type = 10, two.sided = TRUE)
    g <- unname(gt$statistic[["G"]])
    xbar <- mean(x); s <- stats::sd(x)
    idx <- which.max(abs(x - xbar))
    t_crit <- stats::qt(1 - alpha / (2 * n), n - 2)
    g_crit <- (n - 1) / sqrt(n) * sqrt(t_crit^2 / (n - 2 + t_crit^2))
    list(n = n, mean = xbar, sd = s, g = g, g_crit = g_crit, t_crit = t_crit,
         p_value = gt$p.value, suspect = x[[idx]], row = idx,
         is_outlier = gt$p.value < alpha, values = as.numeric(x),
         method = "R outliers::grubbs.test (exact p)")
  },

  # ── Rosner (multiple outliers) ─────────────────────────────────────────────
  rosner = function(params) {
    x <- .numvec(.vec(params, "dv"))
    if (is.null(x)) stop("select a numeric variable")
    x <- x[is.finite(x)]
    n <- length(x)
    if (n < 3) stop("Rosner's test needs at least 3 observations")
    k <- as.integer(.num(params[["max_outliers"]], 3))
    alpha <- .diag_alpha(params)
    if (requireNamespace("EnvStats", quietly = TRUE)) {
      rt <- EnvStats::rosnerTest(x, k = k, alpha = alpha)
      st <- rt$all.stats
      iter <- .diag_pick_col(st, "^i$")
      r_i <- .diag_pick_col(st, "^R")
      lambda_i <- .diag_pick_col(st, "^lambda")
      suspect <- .diag_pick_col(st, "^(Value|Obs\\.value)")
      sig <- .diag_pick_col(st, "^Outlier")
      list(iter = as.numeric(iter) + 1, r_i = as.numeric(r_i),
           lambda_i = as.numeric(lambda_i),
           suspect = as.numeric(suspect), sig = as.logical(sig),
           n_sig = sum(sig), n_iter = nrow(st),
           max_outliers = k, alpha = alpha,
           method = "R EnvStats::rosnerTest")
    } else {
      # Pure-R mirror of the Python generalized ESD (EnvStats unavailable).
      work <- x; n_work <- n; n_sig <- 0
      iter <- numeric(0); r_i <- numeric(0); lambda_i <- numeric(0)
      suspect <- numeric(0); sig <- logical(0)
      for (i in seq_len(min(k, n_work - 1))) {
        j <- i - 1                       # 0-based iteration, as in Python
        xbar <- mean(work); s <- stats::sd(work)
        devs <- abs(work - xbar)
        mi <- which.max(devs)
        r <- if (s > 0) devs[[mi]] / s else 0
        ni <- n_work
        t_alpha <- stats::qt(1 - alpha / (ni - j), ni - j - 1)
        lam <- (ni - j - 1) * t_alpha / sqrt((ni - j - 1 + t_alpha^2) * (ni - j))
        is_sig <- r > lam
        if (is_sig) n_sig <- n_sig + 1
        iter <- c(iter, i); r_i <- c(r_i, r); lambda_i <- c(lambda_i, lam)
        suspect <- c(suspect, work[[mi]]); sig <- c(sig, is_sig)
        work <- work[-mi]; n_work <- n_work - 1
      }
      list(iter = iter, r_i = r_i, lambda_i = lambda_i, suspect = suspect,
           sig = sig, n_sig = n_sig, n_iter = length(iter),
           max_outliers = k, alpha = alpha,
           method = "R generalized ESD (Python-mirrored)")
    }
  },

  # ── Mahalanobis distance (multivariate outliers) ───────────────────────────
  mahalanobis = function(params) {
    m <- .diag_numeric_matrix(params, "variables", 2)
    n <- m$n; p <- m$p; data <- m$mat
    if (n < p + 5) stop("need at least (variables + 5) complete observations")
    alpha <- .diag_alpha(params)
    center <- colMeans(data)
    covm <- stats::cov(data)
    md2 <- as.numeric(stats::mahalanobis(data, center, covm))
    p_md <- stats::pchisq(md2, df = p, lower.tail = FALSE)
    alpha_bonf <- alpha / n
    flags <- p_md < alpha_bonf
    chi2_crit <- stats::qchisq(1 - alpha_bonf, df = p)
    ord <- order(md2, decreasing = TRUE)
    list(n = n, p = p, md2 = md2, p_md = as.numeric(p_md), flags = as.logical(flags),
         alpha = alpha, alpha_bonf = alpha_bonf, chi2_crit = chi2_crit,
         sig_count = sum(flags), top = ord[seq_len(min(20, n))],
         variables = m$names, col1 = data[, 1], col2 = data[, 2],
         method = "R stats::mahalanobis")
  },

  # ── IQR rule (compute in R) ────────────────────────────────────────────────
  iqr_outliers = function(params) {
    x <- .numvec(.vec(params, "dv"))
    if (is.null(x)) stop("select a numeric variable")
    x <- x[is.finite(x)]
    n <- length(x)
    if (n < 4) stop("need at least 4 observations")
    qs <- stats::quantile(x, c(0.25, 0.75), type = 7, names = FALSE)
    q1 <- qs[[1]]; q3 <- qs[[2]]; iqr <- q3 - q1
    lo <- q1 - 1.5 * iqr; hi <- q3 + 1.5 * iqr
    elo <- q1 - 3.0 * iqr; ehi <- q3 + 3.0 * iqr
    mild <- (x < lo) | (x > hi)
    extreme <- (x < elo) | (x > ehi)
    list(n = n, q1 = q1, q3 = q3, iqr = iqr, lo = lo, hi = hi,
         elo = elo, ehi = ehi, mild = as.logical(mild), extreme = as.logical(extreme),
         n_mild = sum(mild), n_extreme = sum(extreme), n_out = sum(mild),
         values = as.numeric(x), method = "R 1.5*IQR rule")
  },

  # ── Robust outliers (MCD) ──────────────────────────────────────────────────
  robust_outliers_mcd = function(params) {
    .need("robustbase")
    m <- .diag_numeric_matrix(params, "variables", 2)
    n <- m$n; p <- m$p; data <- m$mat
    if (n < p + 1) stop("need more observations than variables")
    alpha <- .diag_alpha(params)
    mcd <- robustbase::covMcd(data, alpha = 0.75)
    md <- as.numeric(stats::mahalanobis(data, mcd$center, mcd$cov))
    threshold <- stats::qchisq(1 - alpha, df = p)
    flags <- md > threshold
    ord <- order(md, decreasing = TRUE)
    top <- ord[flags[ord]]
    top <- top[seq_len(min(15, length(top)))]
    list(n = n, p = p, md = md, flags = as.logical(flags), threshold = threshold,
         n_outliers = sum(flags), alpha = alpha, top = as.integer(top),
         variables = m$names, center = as.numeric(mcd$center),
         method = "R robustbase::covMcd")
  },

  # ── Cook's distance ────────────────────────────────────────────────────────
  cooks_distance = function(params) {
    d <- .diag_influence_lm(params)
    n <- d$n; k <- d$k
    cooks <- as.numeric(stats::cooks.distance(d$fit))
    threshold <- 4 / n
    flags <- cooks > threshold
    ord <- order(cooks, decreasing = TRUE)
    list(n = n, k = k, cooks = cooks, threshold = threshold,
         flags = as.logical(flags), top = ord[seq_len(min(10, n))],
         n_flag = sum(flags), method = "R stats::cooks.distance")
  },

  # ── DFFITS ─────────────────────────────────────────────────────────────────
  dffits = function(params) {
    d <- .diag_influence_lm(params)
    n <- d$n; k <- d$k
    dff <- as.numeric(stats::dffits(d$fit))
    threshold <- 2 * sqrt(k / n)
    flags <- abs(dff) > threshold
    ord <- order(abs(dff), decreasing = TRUE)
    list(n = n, k = k, dff = dff, threshold = threshold,
         flags = as.logical(flags), top = ord[seq_len(min(10, n))],
         n_flag = sum(flags), method = "R stats::dffits")
  },

  # ── Leverage (hat values) ──────────────────────────────────────────────────
  leverage = function(params) {
    d <- .diag_influence_lm(params)
    n <- d$n; k <- d$k
    h <- as.numeric(stats::hatvalues(d$fit))
    threshold <- 2 * k / n
    flags <- h > threshold
    ord <- order(h, decreasing = TRUE)
    list(n = n, k = k, h = h, threshold = threshold,
         flags = as.logical(flags), top = ord[seq_len(min(10, n))],
         n_flag = sum(flags), method = "R stats::hatvalues")
  },

  # ── DFBETAS ────────────────────────────────────────────────────────────────
  dfbetas = function(params) {
    d <- .diag_influence_lm(params)
    n <- d$n
    dfb <- stats::dfbetas(d$fit)
    pred_names <- c("(Intercept)", d$preds)
    k <- ncol(dfb)
    threshold <- 2 / sqrt(n)
    n_flagged <- sum(abs(dfb) > threshold)
    max_abs <- apply(abs(dfb), 2, max)
    top_idx <- apply(abs(dfb), 2, which.max)
    max_signed <- vapply(seq_len(k), function(j) dfb[top_idx[[j]], j], numeric(1))
    list(n = n, k = k, threshold = threshold, n_flagged = n_flagged,
         predictor_names = pred_names, max_abs = as.numeric(max_abs),
         top_idx = as.integer(top_idx), max_signed = as.numeric(max_signed),
         dfb = unname(dfb), method = "R stats::dfbetas")
  },

  # ── Chi-square test for a variance ─────────────────────────────────────────
  chi2_variance = function(params) {
    x <- .numvec(.vec(params, "dv"))
    if (is.null(x)) stop("select a numeric variable")
    x <- x[is.finite(x)]
    n <- length(x)
    if (n < 4) stop("need at least 4 observations")
    sigma0 <- .num(params[["sigma0"]], 1.0)
    alpha <- .diag_alpha(params)
    s2 <- stats::var(x)
    if (requireNamespace("EnvStats", quietly = TRUE)) {
      vt <- EnvStats::varTest(x, sigma.squared = sigma0^2,
                              alternative = "two.sided", conf.level = 1 - alpha)
      stat <- unname(vt$statistic)
      p <- vt$p.value
      ci <- as.numeric(vt$conf.int)
      method <- "R EnvStats::varTest"
    } else {
      stat <- (n - 1) * s2 / sigma0^2
      p <- 2 * min(stats::pchisq(stat, n - 1),
                   stats::pchisq(stat, n - 1, lower.tail = FALSE))
      ci <- c((n - 1) * s2 / stats::qchisq(1 - alpha / 2, n - 1),
              (n - 1) * s2 / stats::qchisq(alpha / 2, n - 1))
      method <- "R chi-square variance test (EnvStats unavailable)"
    }
    if (length(ci) < 2) ci <- c(NA_real_, NA_real_)
    list(n = n, s2 = s2, sigma0 = sigma0, sigma0_sq = sigma0^2, stat = stat,
         df = n - 1, p_value = p, ci_low = ci[[1]], ci_high = ci[[2]],
         alpha = alpha, values = as.numeric(x), method = method)
  },

  # ── Bartlett's test of sphericity ──────────────────────────────────────────
  bartlett_sphericity = function(params) {
    m <- .diag_numeric_matrix(params, "variables", 2)
    n <- m$n; p <- m$p; data <- m$mat
    if (n < p + 1) stop("need more observations than variables")
    alpha <- .diag_alpha(params)
    R <- stats::cor(data)
    dl <- determinant(R, logarithm = TRUE)
    if (as.numeric(dl$sign) <= 0) {
      stop("correlation matrix is singular; remove duplicate variables")
    }
    logdet <- as.numeric(dl$modulus)
    if (requireNamespace("psych", quietly = TRUE)) {
      b <- psych::cortest.bartlett(R, n = n)
      stat <- as.numeric(b$chisq); dfree <- as.numeric(b$df)
      p_val <- as.numeric(b$p.value)
      method <- "R psych::cortest.bartlett"
    } else {
      stat <- -(n - 1 - (2 * p + 5) / 6) * logdet
      dfree <- p * (p - 1) / 2
      p_val <- stats::pchisq(stat, dfree, lower.tail = FALSE)
      method <- "R Bartlett sphericity (psych unavailable)"
    }
    list(n = n, p = p, R = unname(R), logdet = logdet, stat = stat,
         df = dfree, p_value = p_val, alpha = alpha, variables = m$names,
         method = method)
  },

  # ── Mauchly's test of sphericity (R stats::mauchly.test) ───────────────────
  # W and p come from stats::mauchly.test on the multivariate intercept model,
  # which tests sphericity of the p - 1 contrasts orthogonal to the mean.
  mauchly_sphericity = function(params) {
    m <- .diag_numeric_matrix(params, "variables", 3)
    n <- m$n; p <- m$p; data <- m$mat
    if (n <= p) stop("Mauchly's test needs more subjects than repeated measures")
    alpha <- .diag_alpha(params)
    fit <- stats::lm(data ~ 1)
    mt <- stats::mauchly.test(fit, X = ~1)
    W <- unname(mt$statistic)
    k <- p - 1
    rdf <- n - 1
    rho <- 1 - (2 * k^2 + k + 2) / (6 * k * rdf)
    chi2 <- -rdf * rho * log(W)
    df_m <- k * (k + 1) / 2 - 1
    # Covariance of orthonormal contrasts for the epsilon corrections.
    C <- stats::contr.helmert(p)
    C <- sweep(C, 2, sqrt(colSums(C^2)), "/")
    S <- stats::cov(data %*% C)
    trS <- sum(diag(S))
    eps_gg <- min(1.0, trS^2 / (k * sum(diag(S %*% S))))
    eps_hf <- min(1.0, ((rdf + 1) * k * eps_gg - 2) / (k * (rdf - k * eps_gg)))
    list(n = n, p = p, W = W, chi2 = chi2, df = df_m, p_value = unname(mt$p.value),
         eps_lower = 1 / k, eps_gg = eps_gg, eps_hf = eps_hf, alpha = alpha,
         variables = m$names, method = "R stats::mauchly.test")
  }
))
