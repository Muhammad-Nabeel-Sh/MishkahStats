# Mishkah Stats — independence / autocorrelation / collinearity diagnostics
# migrated from Python to R.
#
# Mirrors the original Python block output in ``engine/tests/diagnostics.py``;
# the numbers now come from R's canonical implementations (lmtest, tseries,
# trend, car, DescTools).  Registered via r_migration (Python fallback kept).
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params[["data"]][[role]] (use .vec(params, role))
#   * multi-role columns arrive under their real names, listed by
#     .role_names(params, "predictors")
#   * option fields arrive as top-level params (use .num)

# ── shared helpers ──────────────────────────────────────────────────────────

# A finite univariate series from a single role.
.diag_series <- function(params, role = "dv", min_n = 4) {
  x <- .numvec(.vec(params, role))
  if (is.null(x)) stop(sprintf("column '%s' is required", role))
  x <- x[is.finite(x)]
  if (length(x) < min_n) {
    stop(sprintf("need at least %d finite observations (got %d)", min_n, length(x)))
  }
  x
}

# A data.frame with response ``.y`` and one or more numeric predictors, plus the
# predictor names.  Handles both single-role (``predictor``) and multi-role
# (``predictors``) inputs.
.diag_reg <- function(params, pred_roles = c("predictor"), min_n = 6) {
  y <- .numvec(.vec(params, "dv"))
  if (is.null(y)) stop("select a dependent variable")
  yn <- .role_names(params, "dv"); yn <- if (length(yn)) yn[[1]] else "y"
  cols <- list(.y = y)
  pnames <- character(0)
  for (r in pred_roles) {
    for (nm in .role_names(params, r)) {
      cols[[nm]] <- .numvec(.as_column(params[["data"]][[nm]]))
      pnames <- c(pnames, nm)
    }
  }
  if (!length(pnames)) stop("select at least one predictor")
  df <- as.data.frame(cols, stringsAsFactors = FALSE, check.names = FALSE)
  df <- df[stats::complete.cases(df), , drop = FALSE]
  if (nrow(df) < min_n) {
    stop(sprintf("need at least %d complete observations (got %d)", min_n, nrow(df)))
  }
  list(df = df, yname = yn, pnames = pnames)
}

# A complete-case predictor matrix (no response) for collinearity diagnostics.
.diag_preds <- function(params, extra = 5) {
  nms <- .role_names(params, "predictors")
  if (length(nms) < 2) stop("need at least 2 predictors")
  cols <- list()
  for (nm in nms) cols[[nm]] <- .numvec(.as_column(params[["data"]][[nm]]))
  df <- as.data.frame(cols, stringsAsFactors = FALSE, check.names = FALSE)
  df <- df[stats::complete.cases(df), , drop = FALSE]
  if (nrow(df) < length(nms) + extra) {
    stop("need at least (predictors + 5) complete observations")
  }
  list(df = df, names = nms)
}

# Standard VIFs (with an intercept) via car::vif.  The response is irrelevant to
# the VIFs, so a deterministic dummy column is used.
.diag_vif <- function(df, nms) {
  df$.dummy <- seq_len(nrow(df))
  rhs <- paste(.bq(nms), collapse = " + ")
  fit <- stats::lm(stats::as.formula(paste(".dummy ~", rhs)), data = df)
  v <- as.numeric(car::vif(fit))
  names(v) <- nms
  v
}

# tseries::adf.test critical values (Banerjee et al. table interpolated on n).
.diag_adf_crit <- function(n) {
  tab <- -cbind(
    c(4.38, 4.15, 4.04, 3.99, 3.98, 3.96), c(3.95, 3.80, 3.73, 3.69, 3.68, 3.66),
    c(3.60, 3.50, 3.45, 3.43, 3.42, 3.41), c(3.24, 3.18, 3.15, 3.13, 3.13, 3.12),
    c(1.14, 1.19, 1.22, 1.23, 1.24, 1.25), c(0.80, 0.87, 0.90, 0.92, 0.93, 0.94),
    c(0.50, 0.58, 0.62, 0.64, 0.65, 0.66), c(0.15, 0.24, 0.28, 0.31, 0.32, 0.33))
  tableT <- c(25, 50, 100, 250, 500, 1e5)
  ipl <- vapply(seq_len(ncol(tab)),
                function(i) stats::approx(tableT, tab[, i], n, rule = 2)$y, numeric(1))
  c("1%" = ipl[1], "5%" = ipl[3], "10%" = ipl[4])
}

.register_actions(list(

  # ── Durbin-Watson (first-order residual autocorrelation) ───────────────────
  durbin_watson = function(params) {
    .need("lmtest")
    d <- .diag_reg(params, c("predictor"))
    fit <- stats::lm(.y ~ ., data = d$df)
    r <- lmtest::dwtest(fit)
    list(d = .safe(r$statistic), p_value = .safe(r$p.value),
         n = nrow(d$df), predictors = length(d$pnames),
         predictor = d$pnames[[1]],
         residuals = as.numeric(stats::resid(fit)),
         fitted = as.numeric(stats::fitted(fit)),
         method = "R lmtest::dwtest")
  },

  # ── Ljung-Box (autocorrelation up to lag q) ────────────────────────────────
  ljung_box = function(params) {
    x <- .diag_series(params, "dv", min_n = 4)
    q <- as.integer(.num(params[["lags"]], 10)); if (!is.finite(q) || q < 1) q <- 10
    r <- stats::Box.test(x, lag = q, type = "Ljung-Box")
    list(q = .safe(r$statistic), p_value = .safe(r$p.value),
         lags = q, n = length(x), values = x,
         method = "R stats::Box.test (Ljung-Box)")
  },

  # ── Breusch-Godfrey (serial correlation up to lag q) ───────────────────────
  breusch_godfrey = function(params) {
    .need("lmtest")
    d <- .diag_reg(params, c("predictors"))
    q <- as.integer(.num(params[["lags"]], 2)); if (!is.finite(q) || q < 1) q <- 2
    fit <- stats::lm(.y ~ ., data = d$df)
    b1 <- lmtest::bgtest(fit, order = q)
    b2 <- lmtest::bgtest(fit, order = q, type = "F")
    list(lm = .safe(b1$statistic), lm_p = .safe(b1$p.value),
         f = .safe(b2$statistic), f_p = .safe(b2$p.value),
         lags = q, n = nrow(d$df),
         residuals = as.numeric(stats::resid(fit)),
         fitted = as.numeric(stats::fitted(fit)),
         method = "R lmtest::bgtest")
  },

  # ── von Neumann ratio (randomness) ─────────────────────────────────────────
  von_neumann = function(params) {
    .need("DescTools")
    x <- .diag_series(params, "dv", min_n = 4)
    n <- length(x)
    r <- DescTools::VonNeumannTest(x, unbiased = FALSE)
    v <- .safe(unname(r$statistic[["VN"]]))
    var_v <- 4 * (n - 2) / (n^2 - 1)
    z <- (v - 2) / sqrt(var_v)
    p <- 2 * stats::pnorm(-abs(z))
    list(v = v, z = z, p_value = p, n = n, values = x,
         method = "R DescTools::VonNeumannTest")
  },

  # ── Rainbow test (linearity) — mirrors the original central-subset F test ──
  rainbow_test = function(params) {
    d <- .diag_reg(params, c("predictor"))
    df <- d$df[order(d$df[[d$pnames[[1]]]]), , drop = FALSE]
    n <- nrow(df); nc <- max(floor(n / 3), 3)
    idx <- if (2 * nc < n) (nc + 1):(n - nc) else seq_len(n)
    fit_full <- stats::lm(.y ~ ., data = df)
    fit_c <- stats::lm(.y ~ ., data = df[idx, , drop = FALSE])
    rss_full <- sum(stats::resid(fit_full)^2)
    rss_center <- sum(stats::resid(fit_c)^2)
    k <- length(d$pnames) + 1
    df1 <- n - length(idx); df2 <- length(idx) - 2 * k
    if (df2 > 0 && rss_center > 0) {
      f <- ((rss_full - rss_center) / df1) / (rss_center / df2)
      p <- stats::pf(f, df1, df2, lower.tail = FALSE)
    } else {
      f <- NA_real_; p <- NA_real_
    }
    list(f = f, p_value = p, rss_full = rss_full, rss_center = rss_center,
         n = n, df1 = df1, df2 = df2,
         x = as.numeric(df[[d$pnames[[1]]]]), y = as.numeric(df$.y),
         center_index = as.integer(idx), predictor = d$pnames[[1]],
         intercept = .safe(stats::coef(fit_full)[[1]]),
         slope = .safe(stats::coef(fit_full)[[d$pnames[[1]]]]),
         method = "R central-subset F test (Rainbow)")
  },

  # ── Ramsey RESET (specification / neglected non-linearity) ─────────────────
  reset_test = function(params) {
    .need("lmtest")
    d <- .diag_reg(params, c("predictors"))
    fit <- stats::lm(.y ~ ., data = d$df)
    r <- lmtest::resettest(fit, power = 2:3, type = "fitted")
    list(f = .safe(r$statistic), p_value = .safe(r$p.value),
         df_num = .safe(r$parameter[[1]]), df_denom = .safe(r$parameter[[2]]),
         n = nrow(d$df),
         residuals = as.numeric(stats::resid(fit)),
         fitted = as.numeric(stats::fitted(fit)),
         method = "R lmtest::resettest")
  },

  # ── Chow test (structural break) — mirrors the original pooled/segment F ───
  chow_test = function(params) {
    d <- .diag_reg(params, c("predictor"))
    frac <- .num(params[["break_frac"]], 0.5)
    if (!is.finite(frac) || frac < 0.1 || frac > 0.9) {
      stop("break fraction must be between 0.1 and 0.9")
    }
    df <- d$df; n <- nrow(df); k <- length(d$pnames) + 1
    brk <- as.integer(n * frac)
    if (min(brk, n - brk) <= k) stop("each subsample needs more rows than parameters")
    fit_p <- stats::lm(.y ~ ., data = df)
    fit_1 <- stats::lm(.y ~ ., data = df[seq_len(brk), , drop = FALSE])
    fit_2 <- stats::lm(.y ~ ., data = df[(brk + 1):n, , drop = FALSE])
    rss_p <- sum(stats::resid(fit_p)^2)
    r1 <- sum(stats::resid(fit_1)^2); r2 <- sum(stats::resid(fit_2)^2)
    f <- ((rss_p - (r1 + r2)) / k) / ((r1 + r2) / (n - 2 * k))
    p <- stats::pf(f, k, n - 2 * k, lower.tail = FALSE)
    list(brk = brk, f = f, p_value = p, df_num = k, df_denom = n - 2 * k,
         rss_pooled = rss_p, rss_segments = r1 + r2, rss1 = r1, rss2 = r2,
         n = n, values = as.numeric(df$.y), predictor = d$pnames[[1]],
         method = "R pooled/segment Chow F test")
  },

  # ── KPSS (level stationarity) ──────────────────────────────────────────────
  kpss = function(params) {
    .need("tseries")
    x <- .diag_series(params, "dv", min_n = 10)
    r <- tseries::kpss.test(x, null = "Level", lshort = FALSE)
    list(statistic = .safe(r$statistic), p_value = .safe(r$p.value),
         lags = as.integer(r$parameter), n = length(x),
         crit_10 = 0.347, crit_5 = 0.463, crit_1 = 0.739, values = x,
         method = "R tseries::kpss.test (level, long lags)")
  },

  # ── Augmented Dickey-Fuller (unit root) ────────────────────────────────────
  adf = function(params) {
    .need("tseries")
    x <- .diag_series(params, "dv", min_n = 10)
    n <- length(x)
    r <- tseries::adf.test(x)
    cv <- .diag_adf_crit(n)
    list(statistic = .safe(r$statistic), p_value = .safe(r$p.value),
         lags = as.integer(r$parameter),
         n = n - as.integer(r$parameter) - 1, n_total = n,
         crit_1 = cv[["1%"]], crit_5 = cv[["5%"]], crit_10 = cv[["10%"]],
         values = x, method = "R tseries::adf.test")
  },

  # ── Pettitt (single change point) ──────────────────────────────────────────
  pettitt = function(params) {
    .need("trend")
    x <- .diag_series(params, "dv", min_n = 6)
    r <- trend::pettitt.test(x)
    list(k = .safe(unname(r$statistic[["U*"]])),
         change_point = as.integer(r$estimate),
         p_value = .safe(r$p.value), n = length(x), values = x,
         method = "R trend::pettitt.test")
  },

  # ── Variance inflation factors ─────────────────────────────────────────────
  vif = function(params) {
    .need("car")
    d <- .diag_preds(params)
    v <- .diag_vif(d$df, d$names)
    list(vif = as.numeric(v), predictors = d$names,
         n = nrow(d$df), p = length(d$names),
         tolerance = as.numeric(1 / v),
         corr = lapply(seq_along(d$names),
                       function(i) as.numeric(stats::cor(d$df[, d$names])[i, ])),
         method = "R car::vif")
  },

  # ── Tolerance (1 / VIF) ────────────────────────────────────────────────────
  tolerance = function(params) {
    .need("car")
    d <- .diag_preds(params)
    v <- .diag_vif(d$df, d$names)
    list(tolerance = as.numeric(1 / v), vif = as.numeric(v),
         predictors = d$names, n = nrow(d$df), p = length(d$names),
         method = "R car::vif (tolerance = 1/VIF)")
  },

  # ── Condition indices (scaled design matrix) ───────────────────────────────
  condition_index = function(params) {
    d <- .diag_preds(params, extra = 0)
    X <- as.matrix(d$df)
    Xd <- cbind(1, X)
    s <- svd(Xd)$d
    idx <- max(s) / s
    list(indices = as.numeric(idx), condition_number = max(idx),
         n = nrow(Xd), p = ncol(Xd), predictors = d$names,
         method = "R svd() condition indices")
  }
))
