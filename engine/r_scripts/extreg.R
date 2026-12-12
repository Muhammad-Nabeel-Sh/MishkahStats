# Mishkah Stats — extended regression tests migrated from Python to R.
# Mirrors the original Python block output (engine/tests/extended_reg.py); the
# numbers now come from R's canonical implementations:
#   glmnet (penalised), MASS::rlm (robust), quantreg::rq (quantile),
#   AER::tobit (censored), betareg::betareg (beta), pscl::zeroinfl (ZIP/ZINB).
# Registered via r_migration (Python fallback preserved).

.extreg_formula <- function(dv, preds, env = parent.frame()) {
  f <- stats::as.formula(sprintf("%s ~ %s", .bq(dv), paste(.bq(preds), collapse = " + ")))
  environment(f) <- env
  f
}

# M-estimator weight functions w(u) = psi(u) / u matching statsmodels' norms
# (so MASS::rlm reproduces the Python implementation being replaced).
.extreg_psi <- function(norm) {
  switch(
    norm,
    huber = MASS::psi.huber,
    tukey = MASS::psi.bisquare,
    andrew = function(u, deriv = 0) {
      a <- 1.339
      if (!deriv) {
        out <- numeric(length(u))
        ok <- abs(u) <= a * pi
        out[ok] <- ifelse(u[ok] == 0, 1 / a, sin(u[ok] / a) / u[ok])
        out
      } else {
        ifelse(abs(u) <= a * pi, cos(u / a) / a, 0)
      }
    },
    ramsay = function(u, deriv = 0) {
      if (!deriv) exp(-0.3 * abs(u)) else exp(-0.3 * abs(u)) * (1 - 0.3 * abs(u))
    },
    trimmed = function(u, deriv = 0) {
      if (!deriv) as.numeric(abs(u) <= 2.0) else as.numeric(abs(u) <= 2.0)
    },
    stop(sprintf("unknown influence function: %s", norm))
  )
}

# Score of the zero-inflated models (log count link, logit inflation link), in
# (count, zero[, theta]) order.
.zi_score <- function(X, Z, y, negbin) function(th) {
  q <- ncol(X); r <- ncol(Z)
  mu <- exp(drop(X %*% th[seq_len(q)]))
  pi <- stats::plogis(drop(Z %*% th[q + seq_len(r)]))
  y0 <- y == 0
  if (negbin) {
    t <- th[q + r + 1L]
    f0 <- (t / (t + mu))^t
    p0 <- pi + (1 - pi) * f0
    ub <- ifelse(y0, -(1 - pi) * f0 * t / (t + mu) * mu / p0, (y - mu) * t / (t + mu))
    ut <- ifelse(y0, (1 - pi) * f0 * (log(t / (t + mu)) + 1 - t / (t + mu)) / p0,
                 digamma(y + t) - digamma(t) + log(t) + 1 - log(mu + t) - (y + t) / (mu + t))
  } else {
    f0 <- exp(-mu)
    p0 <- pi + (1 - pi) * f0
    ub <- ifelse(y0, -(1 - pi) * f0 * mu / p0, y - mu)
    ut <- NULL
  }
  ug <- ifelse(y0, pi * (1 - pi) * (1 - f0) / p0, -pi)
  c(drop(crossprod(X, ub)), drop(crossprod(Z, ug)), if (negbin) sum(ut))
}

# Common design extraction: numeric outcome + numeric predictors, complete cases.
.extreg_design <- function(params, min_pred = 1L) {
  dvn <- .role_names(params, "dv")
  preds <- .role_names(params, "predictors")
  if (!length(dvn)) stop("select an outcome variable")
  if (length(preds) < min_pred) {
    stop(sprintf("select at least %d predictor(s)", min_pred))
  }
  df <- .frame_of(params, c(dvn[[1]], preds))
  if (!nrow(df)) stop("the selected columns are not present in the dataset")
  for (nm in names(df)) df[[nm]] <- suppressWarnings(as.numeric(df[[nm]]))
  df <- df[stats::complete.cases(df), , drop = FALSE]
  if (nrow(df) < length(preds) + 3) {
    stop("too few complete observations for the predictors")
  }
  list(dv = dvn[[1]], preds = preds, df = df,
       y = as.numeric(df[[dvn[[1]]]]),
       X = as.matrix(df[, preds, drop = FALSE]))
}

.register_actions(list(

  # ── package availability probe (used by the migration tests) ──────────────
  extreg_packages = function(params) {
    pkgs <- c("glmnet", "MASS", "quantreg", "AER", "betareg", "pscl", "robustbase")
    out <- list()
    for (p in pkgs) out[[p]] <- requireNamespace(p, quietly = TRUE)
    list(installed = out)
  },

  # ── penalised regression (glmnet) ─────────────────────────────────────────
  penalized_regression = function(params) {
    .need("glmnet")
    d <- .extreg_design(params, min_pred = 2L)
    model <- params[["model"]] %||% "ridge"
    if (!model %in% c("ridge", "lasso", "elasticnet")) {
      stop(sprintf("unknown penalised model: %s", model))
    }
    alpha <- .num(params[["alpha"]], 1.0)
    l1_ratio <- .num(params[["l1_ratio"]], 0.5)
    standardize <- isTRUE(as.logical(params[["standardize"]] %||% TRUE))
    X <- d$X; y <- d$y; n <- nrow(X); preds <- d$preds
    if (standardize) {
      mu <- colMeans(X)
      sdv <- sqrt(colMeans((X - mu)^2))
      sdv[sdv == 0] <- 1
      Xs <- scale(X, center = mu, scale = sdv)
    } else {
      mu <- rep(0, ncol(X)); sdv <- rep(1, ncol(X)); Xs <- X
    }
    ga <- if (model == "ridge") 0 else if (model == "lasso") 1 else l1_ratio
    lam_scale <- if (model == "ridge") 2 / n else 1
    # The default thresh (1e-7) can leave a correlated design wrong in the 2nd digit.
    fit <- glmnet::glmnet(Xs, y, family = "gaussian", alpha = ga,
                          lambda = alpha * lam_scale, standardize = FALSE,
                          control = list(thresh = 1e-22, maxit = 1e7))
    cf <- as.numeric(stats::coef(fit))
    intercept <- cf[[1]]
    coefs <- cf[-1] / sdv
    yhat <- as.numeric(stats::predict(fit, newx = Xs))
    r2 <- 1 - sum((y - yhat)^2) / sum((y - mean(y))^2)
    nz <- sum(abs(coefs) > 1e-8)

    alphas <- exp(seq(log(10), log(0.01), length.out = 30))
    pathfit <- glmnet::glmnet(Xs, y, family = "gaussian", alpha = ga,
                              lambda = alphas * lam_scale, standardize = FALSE)
    P <- as.matrix(stats::coef(pathfit)[-1, , drop = FALSE])
    P <- t(P) / sdv
    path <- lapply(seq_len(nrow(P)), function(i) as.numeric(P[i, ]))

    cv <- tryCatch({
      set.seed(42)
      glmnet::cv.glmnet(Xs, y, family = "gaussian", alpha = ga,
                        standardize = FALSE)
    }, error = function(e) NULL)

    out <- list(model = model, alpha = alpha, l1_ratio = l1_ratio,
                standardize = standardize, n = n, preds = preds,
                intercept = intercept, coefs = as.numeric(coefs),
                r2 = as.numeric(r2), nz = nz,
                alphas = as.numeric(alphas), path = path,
                y = as.numeric(y), yhat = yhat, method = "R glmnet")
    if (!is.null(cv)) {
      out$cv_lambda <- as.numeric(cv$lambda)
      out$cv_cvm <- as.numeric(cv$cvm)
      out$cv_cvsd <- as.numeric(cv$cvsd)
      out$cv_lambda_min <- as.numeric(cv$lambda.min)
      out$cv_lambda_1se <- as.numeric(cv$lambda.1se)
    }
    out
  },

  # ── robust regression (MASS::rlm) ─────────────────────────────────────────
  robust_regression = function(params) {
    .need("MASS")
    d <- .extreg_design(params)
    norm <- params[["norm"]] %||% "huber"
    X <- cbind(1, d$X)
    colnames(X)[[1]] <- "(Intercept)"
    # rlm's default acc = 1e-4 leaves only about 4.5 correct digits.
    fit <- MASS::rlm(X, d$y, psi = .extreg_psi(norm), method = "M", maxit = 1000,
                     acc = 1e-12)
    co <- summary(fit)$coefficients
    terms <- rownames(co)
    terms[terms == "(Intercept)"] <- "const"
    tv <- as.numeric(co[, "t value"])
    pv <- 2 * stats::pt(-abs(tv), df = length(d$y) - nrow(co))
    list(n = length(d$y), preds = d$preds, terms = terms, norm = norm,
         coefs = as.numeric(co[, "Value"]), se = as.numeric(co[, "Std. Error"]),
         t = tv, p = pv, scale = as.numeric(fit$s),
         weights = as.numeric(fit$w), y = as.numeric(d$y),
         yhat = as.numeric(fit$fitted.values), method = "R MASS::rlm")
  },

  # ── quantile regression (quantreg::rq) ────────────────────────────────────
  quantile_regression = function(params) {
    .need("quantreg")
    d <- .extreg_design(params)
    tau <- .num(params[["quantile"]], 0.5)
    tau <- min(max(tau, 0.01), 0.99)
    alpha <- .num(params[["alpha"]], 0.05)
    fit <- quantreg::rq(.extreg_formula(d$dv, d$preds), data = d$df, tau = tau)
    s <- summary(fit, se = "nid")$coefficients
    terms <- rownames(s)
    terms[terms == "(Intercept)"] <- "const"
    est <- as.numeric(s[, "Value"]); se <- as.numeric(s[, "Std. Error"])
    zc <- stats::qnorm(1 - alpha / 2)
    resid <- d$y - as.numeric(stats::fitted(fit))
    rho <- function(u) u * (tau - (u < 0))
    obj <- sum(rho(resid))
    nul <- sum(rho(d$y - stats::quantile(d$y, tau)))
    list(n = length(d$y), preds = d$preds, terms = terms, tau = tau, alpha = alpha,
         coefs = est, se = se, t = as.numeric(s[, "t value"]),
         p = as.numeric(s[, "Pr(>|t|)"]),
         ci_low = est - zc * se, ci_high = est + zc * se,
         pseudo_r2 = if (nul > 0) 1 - obj / nul else NA_real_,
         y = as.numeric(d$y), yhat = as.numeric(stats::fitted(fit)),
         method = "R quantreg::rq")
  },

  # ── Tobit / censored regression (AER::tobit) ──────────────────────────────
  tobit_regression = function(params) {
    .need("AER")
    lower <- params[["lower"]]; upper <- params[["upper"]]
    has_lo <- !is.null(lower) && length(lower) > 0
    has_hi <- !is.null(upper) && length(upper) > 0
    if (!has_lo && !has_hi) stop("specify a lower and/or upper censoring limit")
    d <- .extreg_design(params)
    left <- if (has_lo) .num(lower, -Inf) else -Inf
    right <- if (has_hi) .num(upper, Inf) else Inf
    fit <- AER::tobit(.extreg_formula(d$dv, d$preds), left = left, right = right,
                      data = d$df)
    co <- summary(fit)$coefficients
    rn <- rownames(co)
    is_sigma <- rn == "Log(scale)"
    terms <- rn; terms[terms == "(Intercept)"] <- "const"
    logsigma <- as.numeric(co[is_sigma, "Estimate"])
    se_logsigma <- as.numeric(co[is_sigma, "Std. Error"])
    sigma <- exp(logsigma); se_sigma <- sigma * se_logsigma
    z_sigma <- if (is.finite(se_sigma) && se_sigma > 0) sigma / se_sigma else NA_real_
    est <- c(as.numeric(co[!is_sigma, "Estimate"]), sigma)
    se <- c(as.numeric(co[!is_sigma, "Std. Error"]), se_sigma)
    z <- c(as.numeric(co[!is_sigma, "z value"]), z_sigma)
    p <- c(as.numeric(co[!is_sigma, "Pr(>|z|)"]),
           if (is.finite(z_sigma)) 2 * stats::pnorm(-abs(z_sigma)) else NA_real_)
    beta <- as.numeric(co[!is_sigma, "Estimate"])
    X <- cbind(1, d$X)
    list(n = length(d$y), preds = d$preds, terms = c(terms[!is_sigma], "sigma"),
         coefs = est, se = se, z = z, p = p, sigma = sigma,
         loglik = as.numeric(stats::logLik(fit)),
         lower = if (is.finite(left)) left else NA_real_,
         upper = if (is.finite(right)) right else NA_real_,
         n_left = sum(d$y <= left), n_right = sum(d$y >= right),
         n_uncensored = sum(d$y > left & d$y < right),
         y = as.numeric(d$y), yhat = as.numeric(X %*% beta),
         method = "R AER::tobit")
  },

  # ── beta regression (betareg::betareg) ────────────────────────────────────
  beta_regression = function(params) {
    .need("betareg")
    d <- .extreg_design(params)
    y <- d$y
    if (any(y <= 0) || any(y >= 1)) {
      stop("beta regression needs the outcome strictly between 0 and 1")
    }
    fit <- betareg::betareg(.extreg_formula(d$dv, d$preds), data = d$df)
    s <- summary(fit)
    cm <- s$coefficients$mean
    terms <- rownames(cm)
    terms[terms == "(Intercept)"] <- "const"
    list(n = length(y), preds = d$preds, terms = terms,
         coefs = as.numeric(cm[, "Estimate"]), se = as.numeric(cm[, "Std. Error"]),
         z = as.numeric(cm[, "z value"]), p = as.numeric(cm[, "Pr(>|z|)"]),
         phi = exp(as.numeric(fit$coefficients$precision)[[1]]),
         pseudo_r2 = as.numeric(s$pseudo.r.squared),
         y = as.numeric(y), yhat = as.numeric(stats::fitted(fit)),
         method = "R betareg::betareg")
  },

  # ── zero-inflated regression (pscl::zeroinfl) ─────────────────────────────
  zero_inflated_regression = function(params) {
    .need("pscl")
    dvn <- .role_names(params, "dv")
    preds <- .role_names(params, "predictors")
    infl <- .role_names(params, "inflate")
    if (!length(dvn)) stop("select a count outcome")
    if (!length(preds)) stop("select at least one predictor")
    df <- .frame_of(params, unique(c(dvn[[1]], preds, infl)))
    for (nm in names(df)) df[[nm]] <- suppressWarnings(as.numeric(df[[nm]]))
    df <- df[stats::complete.cases(df), , drop = FALSE]
    if (nrow(df) < length(preds) + length(infl) + 4) {
      stop("too few complete observations")
    }
    y <- as.numeric(df[[dvn[[1]]]])
    if (any(y < 0) || any(y != round(y))) {
      stop("zero-inflated models need a non-negative integer (count) outcome")
    }
    model <- params[["model"]] %||% "poisson"
    dist <- if (identical(model, "negbin")) "negbin" else "poisson"
    rhs <- paste(.bq(preds), collapse = " + ")
    zrhs <- if (length(infl)) paste(.bq(infl), collapse = " + ") else "1"
    fstr <- sprintf("%s ~ %s | %s", .bq(dvn[[1]]), rhs, zrhs)
    form <- stats::as.formula(fstr)
    fit <- pscl::zeroinfl(form, data = df, dist = dist, link = "logit")
    negbin <- identical(dist, "negbin")
    nc <- length(fit$coefficients$count); nz <- length(fit$coefficients$zero)
    th <- .newton_polish(
      .zi_score(stats::model.matrix(fit, "count"), stats::model.matrix(fit, "zero"), y, negbin),
      unname(c(fit$coefficients$count, fit$coefficients$zero, if (negbin) fit$theta)))
    start <- list(count = th[seq_len(nc)], zero = th[nc + seq_len(nz)])
    if (negbin) start$theta <- th[[nc + nz + 1L]]
    # maxit = 0: no further optimisation, only the Hessian at the solved estimates.
    fit <- pscl::zeroinfl(form, data = df, dist = dist, link = "logit",
                          control = pscl::zeroinfl.control(start = start, maxit = 0L))
    sm <- summary(fit)$coefficients
    cnt <- sm$count; zro <- sm$zero
    cterms <- rownames(cnt); zterms <- rownames(zro)
    cterms[cterms == "(Intercept)"] <- "const"
    zterms[zterms == "(Intercept)"] <- "const"
    terms <- c(cterms, paste0("inflate_", zterms))
    est <- c(as.numeric(cnt[, "Estimate"]), as.numeric(zro[, "Estimate"]))
    se <- c(as.numeric(cnt[, "Std. Error"]), as.numeric(zro[, "Std. Error"]))
    z <- c(as.numeric(cnt[, "z value"]), as.numeric(zro[, "z value"]))
    p <- c(as.numeric(cnt[, "Pr(>|z|)"]), as.numeric(zro[, "Pr(>|z|)"]))
    pi_hat <- as.numeric(stats::predict(fit, type = "zero"))
    mu_hat <- as.numeric(stats::predict(fit, type = "count"))
    if (identical(dist, "negbin")) {
      ll1 <- log(pi_hat * (y == 0) +
                   (1 - pi_hat) * stats::dnbinom(y, mu = mu_hat, size = fit$theta))
    } else {
      ll1 <- log(pi_hat * (y == 0) + (1 - pi_hat) * stats::dpois(y, mu_hat))
    }
    ll2 <- if (identical(dist, "negbin")) {
      nb <- tryCatch(MASS::glm.nb(stats::as.formula(sprintf("%s ~ %s", .bq(dvn[[1]]), rhs)),
                                  data = df, control = .glm_control("negbin")),
                     error = function(e) NULL)
      if (is.null(nb)) NULL else stats::dnbinom(y, mu = stats::fitted(nb),
                                                size = nb$theta, log = TRUE)
    } else {
      base <- stats::glm(stats::as.formula(sprintf("%s ~ %s", .bq(dvn[[1]]), rhs)),
                         data = df, family = stats::poisson(),
                         control = .glm_control("poisson"))
      stats::dpois(y, stats::fitted(base), log = TRUE)
    }
    vuong_z <- NA_real_; vuong_p <- NA_real_
    if (!is.null(ll2)) {
      m <- ll1 - ll2
      sd_m <- stats::sd(m)
      if (is.finite(sd_m) && sd_m > 0) {
        vuong_z <- sqrt(length(m)) * mean(m) / sd_m
        vuong_p <- stats::pnorm(-abs(vuong_z))
      }
    }
    list(n = nrow(df), preds = preds, inflate = infl, model = model, terms = terms,
         coefs = est, se = se, z = z, p = p,
         loglik = as.numeric(stats::logLik(fit)), aic = as.numeric(stats::AIC(fit)),
         vuong_z = vuong_z, vuong_p = vuong_p,
         y = y, yhat = as.numeric(stats::predict(fit, type = "response")),
         method = "R pscl::zeroinfl")
  }
))
