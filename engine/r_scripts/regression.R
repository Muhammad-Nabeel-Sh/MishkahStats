# Mishkah Stats — regression / calibration tests migrated from Python to R.
# Mirrors the original Python block output; numbers come from stats::lm,
# stats::glm and stats::cancor.  Registered via r_migration (Python fallback
# preserved).
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params[["data"]][[role]] (use .vec(params, role))
#   * multi-role columns arrive as params[["roles"]][[role]] (names) with their
#     values flattened into params[["data"]][[name]] (use .role_names / .frame_of)
#   * option fields arrive as top-level params (use .num)

# QR rank tolerance for lm(). R's default (1e-7) treats some estimable but
# ill-conditioned designs as rank-deficient and silently drops a term: on the
# NIST StRD "Filip" polynomial it drops x^10 and returns wrong coefficients.
# 1e-10 fits Filip to ~7 significant digits; exact collinearity (duplicate or
# linearly dependent columns) is still detected.
.LM_TOL <- 1e-10

# Terms lm() could not estimate (NA coefficients): exactly collinear predictors.
.aliased_terms <- function(fit) {
  b <- stats::coef(fit)
  names(b)[is.na(b)]
}

# lm() on an equilibrated design: each predictor is divided by its largest
# absolute value before the QR, then estimates and SEs are divided back.
# t, p, fitted values, residuals and R² are unchanged; ill-conditioned designs
# keep more digits (NIST StRD Wampler5: 5.5 -> 6.1 significant digits).
.lm_scaled <- function(data, response, preds, intercept = TRUE) {
  scale <- vapply(preds, function(p) {
    m <- max(abs(data[[p]]))
    if (is.finite(m) && m > 0) m else 1
  }, numeric(1))
  for (p in preds) data[[p]] <- data[[p]] / scale[[p]]
  # Without an intercept (regression through the origin) summary.lm reports
  # the uncentered R-squared and F on p, n - p df, as NIST StRD NoInt1/2 certify.
  formula <- stats::reformulate(".", response = response, intercept = intercept)
  fit <- stats::lm(formula, data = data, tol = .LM_TOL)
  list(fit = fit, scale = scale)
}

# Coefficient table of a .lm_scaled() fit, on the original predictor scale.
.unscaled_coefs <- function(sf) {
  cf <- summary(sf$fit)$coefficients
  k <- match(gsub("`", "", rownames(cf)), names(sf$scale))
  hit <- !is.na(k)
  cf[hit, "Estimate"] <- cf[hit, "Estimate"] / sf$scale[k[hit]]
  cf[hit, "Std. Error"] <- cf[hit, "Std. Error"] / sf$scale[k[hit]]
  cf
}

.register_actions(list(

  # ── simple linear regression ───────────────────────────────────────────────
  regression_simple = function(params) {
    dv <- .numvec(.vec(params, "dv")); x <- .numvec(.vec(params, "predictor"))
    if (is.null(dv) || is.null(x)) stop("select an outcome and a predictor")
    d <- data.frame(y = dv, x = x)
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d)
    if (n < 3) stop("need at least 3 complete observations")
    fit <- stats::lm(y ~ x, data = d)
    cf <- summary(fit)$coefficients
    res <- as.numeric(stats::residuals(fit))
    list(
      n = n,
      intercept = unname(cf["(Intercept)", "Estimate"]),
      se_intercept = unname(cf["(Intercept)", "Std. Error"]),
      t_intercept = unname(cf["(Intercept)", "t value"]),
      p_intercept = unname(cf["(Intercept)", "Pr(>|t|)"]),
      slope = unname(cf["x", "Estimate"]),
      se_slope = unname(cf["x", "Std. Error"]),
      t_slope = unname(cf["x", "t value"]),
      p_value = unname(cf["x", "Pr(>|t|)"]),
      r = unname(stats::cor(d$x, d$y)),
      r2 = unname(summary(fit)$r.squared),
      adj_r2 = unname(summary(fit)$adj.r.squared),
      rmse = sqrt(mean(res^2)),
      values_x = d$x, values_y = d$y,
      fitted = as.numeric(stats::fitted(fit)), residuals = res,
      method = "R stats::lm"
    )
  },

  # ── multiple linear regression ─────────────────────────────────────────────
  regression_multiple = function(params) {
    dv <- .numvec(.vec(params, "dv"))
    preds <- .role_names(params, "predictors")
    if (is.null(dv) || !length(preds)) stop("select an outcome and at least one predictor")
    d <- .frame_of(params, preds)
    d$.y <- dv
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d)
    intercept <- !isFALSE(params[["intercept"]])
    # Defined as long as one residual degree of freedom remains; small samples
    # get a caution in the result rather than a refusal.
    k <- length(preds) + as.integer(intercept)
    if (n <= k) {
      stop(sprintf("need more complete observations (%d) than coefficients (%d)", n, k))
    }
    sf <- .lm_scaled(d, ".y", setdiff(names(d), ".y"), intercept = intercept)
    fit <- sf$fit
    cf <- .unscaled_coefs(sf)
    fs <- summary(fit)$fstatistic
    list(
      intercept = intercept,
      aliased = .aliased_terms(fit),
      terms = rownames(cf),
      estimates = as.numeric(cf[, "Estimate"]),
      ses = as.numeric(cf[, "Std. Error"]),
      ts = as.numeric(cf[, "t value"]),
      ps = as.numeric(cf[, "Pr(>|t|)"]),
      n = n,
      r2 = unname(summary(fit)$r.squared),
      adj_r2 = unname(summary(fit)$adj.r.squared),
      f = unname(fs[["value"]]),
      f_p = unname(stats::pf(fs[["value"]], fs[["numdf"]], fs[["dendf"]],
                             lower.tail = FALSE)),
      rmse = unname(summary(fit)$sigma),
      fitted = as.numeric(stats::fitted(fit)),
      residuals = as.numeric(stats::residuals(fit)),
      predictors = preds, method = "R stats::lm"
    )
  },

  # ── polynomial regression ──────────────────────────────────────────────────
  regression_polynomial = function(params) {
    dv <- .numvec(.vec(params, "dv")); x <- .numvec(.vec(params, "predictor"))
    degree <- as.integer(.num(params[["degree"]], 2))
    if (is.null(dv) || is.null(x)) stop("select an outcome and a predictor")
    if (is.na(degree) || degree < 1) stop("polynomial degree must be a positive integer")
    d <- data.frame(y = dv, x = x)
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d)
    if (n < degree + 2) {
      stop(sprintf("need at least %d observations for degree-%d polynomial",
                   degree + 2, degree))
    }
    # Design matrix: columns x^1 .. x^degree (lm then puts the intercept first).
    X <- vapply(seq_len(degree), function(k) d$x^k, numeric(n))
    dd <- data.frame(y = d$y, X)
    names(dd)[-1] <- paste0(".p", seq_len(degree))
    sf <- .lm_scaled(dd, "y", setdiff(names(dd), "y"))
    fit <- sf$fit
    aliased <- .aliased_terms(fit)
    if (length(aliased)) {
      stop(sprintf("the degree-%d terms are collinear (%s cannot be estimated); use a lower degree",
                   degree, paste(sub("^.p", "x^", aliased, fixed = FALSE), collapse = ", ")))
    }
    cf <- .unscaled_coefs(sf)
    ord <- c(paste0(".p", degree:1), "(Intercept)")
    fs <- summary(fit)$fstatistic
    ss_res <- sum(stats::residuals(fit)^2)
    ss_tot <- sum((d$y - mean(d$y))^2)
    list(
      degree = degree, n = n,
      coefs = as.numeric(cf[ord, "Estimate"]),
      ses = as.numeric(cf[ord, "Std. Error"]),
      ts = as.numeric(cf[ord, "t value"]),
      ps = as.numeric(cf[ord, "Pr(>|t|)"]),
      r2 = unname(summary(fit)$r.squared),
      adj_r2 = unname(summary(fit)$adj.r.squared),
      rmse = unname(summary(fit)$sigma),
      f = unname(fs[["value"]]),
      f_p = unname(stats::pf(fs[["value"]], fs[["numdf"]], fs[["dendf"]],
                             lower.tail = FALSE)),
      ss_reg = ss_tot - ss_res, ss_res = ss_res, ss_tot = ss_tot,
      values_x = d$x, values_y = d$y,
      method = "R stats::lm (poly, raw)"
    )
  },

  # ── canonical correlation ──────────────────────────────────────────────────
  canonical_correlation = function(params) {
    s1 <- .role_names(params, "set1"); s2 <- .role_names(params, "set2")
    if (length(s1) < 1 || length(s2) < 1) stop("each set needs at least one variable")
    d <- .frame_of(params, c(s1, s2))
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d); p <- length(s1); q <- length(s2)
    if (n < p + q + 2) stop("too few complete observations for these variable sets")
    X <- as.matrix(d[, s1, drop = FALSE])
    Y <- as.matrix(d[, s2, drop = FALSE])
    cc <- stats::cancor(X, Y)
    r <- as.numeric(cc$cor)
    rows <- lapply(seq_along(r), function(i) {
      remaining <- r[i:length(r)]
      lam <- prod(1 - remaining^2)
      chi2 <- if (lam > 0) -(n - 1 - (p + q + 1) / 2) * log(lam) else Inf
      dfree <- (p - (i - 1)) * (q - (i - 1))
      pval <- if (is.finite(chi2)) {
        stats::pchisq(chi2, dfree, lower.tail = FALSE)
      } else {
        0
      }
      list(r = r[[i]], chi2 = chi2, df = dfree, p = pval)
    })
    list(r = r, n = n, p = p, q = q, set1 = s1, set2 = s2, rows = rows,
         method = "R stats::cancor")
  },

  # ── Hosmer-Lemeshow goodness-of-fit ────────────────────────────────────────
  hosmer_lemeshow = function(params) {
    preds <- .role_names(params, "predictors")
    if (!length(preds)) stop("Hosmer-Lemeshow needs at least 1 predictor")
    d <- .frame_of(params, preds)
    d$.y <- .binary_outcome(.vec(params, "dv"))$y  # 0/1 or text categories
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d)
    if (n < 30) stop("need at least 30 complete observations")
    fit <- stats::glm(.y ~ ., data = d, family = stats::binomial(),
                      control = .glm_control("binomial"))
    pred <- as.numeric(stats::fitted(fit))

    G <- 10L
    n_per <- n %/% G
    ord <- order(pred)
    pred_sorted <- pred[ord]; y_sorted <- d$.y[ord]
    obs_counts <- numeric(G); exp_counts <- numeric(G); mid_probs <- numeric(G)
    chi2 <- 0
    for (g in seq_len(G)) {
      start <- (g - 1) * n_per + 1
      end <- if (g < G) start + n_per - 1 else n
      y_g <- y_sorted[start:end]; p_g <- pred_sorted[start:end]
      obs_g <- sum(y_g); exp_g <- sum(p_g); n_g <- length(y_g)
      obs_counts[g] <- obs_g; exp_counts[g] <- exp_g; mid_probs[g] <- mean(p_g)
      if (n_g > 0 && exp_g > 0 && exp_g < n_g) {
        chi2 <- chi2 + (obs_g - exp_g)^2 / (exp_g * (1 - exp_g / n_g))
      }
    }
    df_hl <- G - 2
    p_hl <- if (df_hl > 0) stats::pchisq(chi2, df_hl, lower.tail = FALSE) else 1
    list(obs_counts = obs_counts, exp_counts = exp_counts, mid_probs = mid_probs,
         chi2 = chi2, df = df_hl, p_value = p_hl, n = n, n_per = n_per,
         n_predictors = length(preds), predictors = preds, G = G,
         method = "R stats::glm + decile-based HL chi-square")
  },

  # ── calibration assessment ─────────────────────────────────────────────────
  calibration = function(params) {
    raw <- .vec(params, "dv"); x <- .numvec(.vec(params, "predictor"))
    if (is.null(raw) || is.null(x)) stop("select a binary outcome and a predictor")
    d <- data.frame(y = .binary_outcome(raw)$y, x = x)  # 0/1 or text categories
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d)
    if (n < 20) stop("need at least 20 observations for calibration assessment")
    y_bin <- d$y
    fit <- stats::glm(y_bin ~ d$x, family = stats::binomial(),
                      control = .glm_control("binomial"))
    y_prob <- as.numeric(stats::fitted(fit))

    n_bins <- min(10L, max(3L, n %/% 10))
    edges <- seq(0, 1, length.out = n_bins + 1)
    bin_centers <- numeric(0); obs_prop <- numeric(0); bin_counts <- integer(0)
    for (i in seq_len(n_bins)) {
      lo <- edges[i]; hi <- edges[i + 1]
      mask <- if (i == n_bins) (y_prob >= lo & y_prob <= hi)
              else (y_prob >= lo & y_prob < hi)
      if (sum(mask) > 0) {
        bin_centers <- c(bin_centers, mean(y_prob[mask]))
        obs_prop <- c(obs_prop, mean(y_bin[mask]))
        bin_counts <- c(bin_counts, sum(mask))
      }
    }
    expected <- bin_centers * bin_counts
    observed <- obs_prop * bin_counts
    chi2 <- sum((observed - expected)^2 / pmax(expected, 1) +
                (bin_counts - observed - (bin_counts - expected))^2 /
                pmax(bin_counts - expected, 1))
    df_hl <- length(bin_centers) - 2
    p_hl <- if (df_hl > 0) stats::pchisq(chi2, df_hl, lower.tail = FALSE) else 1

    logit_probs <- stats::qlogis(pmin(pmax(y_prob, 1e-12), 1 - 1e-12))
    # Logistic recalibration: logit P(Y=1) = a + b * logit(p_hat).
    cal_fit <- stats::glm(y_bin ~ logit_probs, family = stats::binomial(),
                          control = .glm_control("binomial"))
    cal_slope <- unname(stats::coef(cal_fit)[["logit_probs"]])
    cal_intercept <- unname(stats::coef(cal_fit)[["(Intercept)"]])
    cal_se <- sqrt(diag(stats::vcov(cal_fit)))
    zc <- stats::qnorm(0.975)
    slope_ci <- cal_slope + c(-1, 1) * zc * unname(cal_se[["logit_probs"]])
    int_ci <- cal_intercept + c(-1, 1) * zc * unname(cal_se[["(Intercept)"]])

    brier <- mean((y_prob - y_bin)^2)
    list(cal_slope = cal_slope, cal_intercept = cal_intercept,
         slope_ci = slope_ci, intercept_ci = int_ci,
         brier = brier, brier_scaled = 1 - brier / (mean(y_bin) * (1 - mean(y_bin))),
         citl = mean(y_bin) - mean(y_prob),
         chi2 = chi2, p_value = p_hl, df = df_hl, n_bins = n_bins,
         bin_centers = bin_centers, obs_proportions = obs_prop,
         bin_counts = bin_counts, expected = expected, n = n,
         intercept = unname(stats::coef(fit)[["(Intercept)"]]),
         coef = unname(stats::coef(fit)[["d$x"]]),
         method = "R stats::glm + calibration slope/intercept")
  }
))
