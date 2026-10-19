# Statistics Desktop — generalized linear models migrated from Python to R.
# Mirrors the original Python block output; numbers from stats::glm, nnet::multinom
# and MASS::polr / MASS::glm.nb. Registered via r_migration (Python fallback kept).

# Resolve a role name trying several spellings ("predictor" vs "predictors").
.glm_role_names <- function(params, roles) {
  for (r in roles) {
    nm <- .role_names(params, r)
    if (length(nm)) return(nm)
  }
  character(0)
}

# Build the modelling frame from the selected role columns.
.glm_frame <- function(params) {
  dv <- .glm_role_names(params, c("dv"))
  preds <- .glm_role_names(params, c("predictor", "predictors"))
  if (!length(dv)) stop("select an outcome variable")
  if (!length(preds)) stop("select at least one predictor")
  df <- .frame_of(params, c(dv, preds))
  if (!nrow(df)) stop("no data for the selected columns")
  df <- df[stats::complete.cases(df), , drop = FALSE]
  if (!nrow(df)) stop("no complete observations for the selected columns")
  list(df = df, dv = dv[[1]], preds = preds, n = nrow(df))
}

# Predictor columns only (the response is added by each handler as `.y`).
.glm_dat <- function(d) d$df[, d$preds, drop = FALSE]

# Grid over the first predictor for response-curve figures.
.glm_grid <- function(x, n = 200) seq(min(x), max(x), length.out = n)

.register_actions(list(

  # ── Binary logistic regression ─────────────────────────────────────────────
  logistic_regression = function(params) {
    d <- .glm_frame(params)
    dat <- .glm_dat(d)
    yv <- .numvec(d$df[[d$dv]])
    if (is.null(yv)) stop("the outcome must be numeric")
    lv <- sort(unique(yv[is.finite(yv)]))
    if (length(lv) != 2) stop("the outcome must have exactly two categories")
    y01 <- as.numeric(yv == lv[[2]])
    dat$.y <- y01
    alpha <- .num(params$alpha, 0.05)
    fit <- stats::glm(.mk_formula(".y", d$preds), data = dat,
                      family = stats::binomial())
    sm <- summary(fit)$coefficients
    est <- sm[, 1]; se <- sm[, 2]; z <- sm[, 3]; p <- sm[, 4]
    zq <- stats::qnorm(1 - alpha / 2)
    ci <- tryCatch(
      suppressMessages(stats::confint(fit, level = 1 - alpha)),
      error = function(e) cbind(est - zq * se, est + zq * se)
    )
    null_fit <- stats::glm(.mk_formula(".y", character(0)), data = dat,
                           family = stats::binomial())
    ll_model <- as.numeric(stats::logLik(fit))
    ll_null <- as.numeric(stats::logLik(null_fit))
    probs <- unname(stats::fitted(fit))
    pred_class <- as.integer(probs > 0.5)
    tp <- sum(pred_class == 1 & y01 == 1); fp <- sum(pred_class == 1 & y01 == 0)
    fn <- sum(pred_class == 0 & y01 == 1); tn <- sum(pred_class == 0 & y01 == 0)
    xname <- d$preds[[1]]; xv <- dat[[xname]]
    xg <- .glm_grid(xv)
    nd <- data.frame(xg); names(nd) <- xname
    probs_grid <- as.numeric(stats::predict(fit, newdata = nd, type = "response"))
    list(dv = d$dv, predictors = d$preds, n = d$n,
         terms = unname(names(est)), estimate = unname(est), se = unname(se),
         z = unname(z), p = unname(p), or = unname(exp(est)),
         or_low = unname(exp(ci[, 1])), or_high = unname(exp(ci[, 2])),
         aic = as.numeric(stats::AIC(fit)), mcfadden = 1 - ll_model / ll_null,
         ll_model = ll_model, ll_null = ll_null,
         accuracy = mean(pred_class == y01),
         sensitivity = if ((tp + fn) > 0) tp / (tp + fn) else NA_real_,
         specificity = if ((tn + fp) > 0) tn / (tn + fp) else NA_real_,
         tp = tp, fp = fp, fn = fn, tn = tn,
         levels = as.character(lv), x = unname(xv), y = y01,
         probs = probs_grid, x_name = xname, x_grid = unname(xg),
         method = "R stats::glm (binomial)")
  },

  # ── Multinomial logistic regression ────────────────────────────────────────
  multinomial_logistic = function(params) {
    .need("nnet")
    d <- .glm_frame(params)
    dat <- .glm_dat(d)
    yv <- as.character(d$df[[d$dv]])
    lv <- sort(unique(yv))
    if (length(lv) < 3) stop("multinomial logistic needs 3+ outcome categories")
    dat$.y <- factor(yv, levels = lv)
    fit <- nnet::multinom(.mk_formula(".y", d$preds), data = dat, trace = FALSE,
                          maxit = 1000, reltol = 1e-12)
    cm <- stats::coef(fit)
    se <- summary(fit)$standard.errors
    z <- cm / se
    p <- 2 * stats::pnorm(-abs(z))
    fit0 <- nnet::multinom(.mk_formula(".y", character(0)), data = dat,
                           trace = FALSE, maxit = 1000, reltol = 1e-12)
    ll_model <- as.numeric(stats::logLik(fit))
    ll_null <- as.numeric(stats::logLik(fit0))
    lr <- 2 * (ll_model - ll_null)
    lr_df <- length(stats::coef(fit)) - length(stats::coef(fit0))
    lr_p <- stats::pchisq(lr, lr_df, lower.tail = FALSE)
    cats <- rownames(cm); terms <- colnames(cm)
    rows <- lapply(seq_len(nrow(cm)), function(i) list(
      category = cats[[i]], estimate = unname(cm[i, ]), se = unname(se[i, ]),
      z = unname(z[i, ]), p = unname(p[i, ]), rrr = unname(exp(cm[i, ]))))
    xname <- d$preds[[1]]
    xg <- .glm_grid(dat[[xname]])
    nd <- data.frame(xg); names(nd) <- xname
    pp <- as.matrix(stats::predict(fit, newdata = nd, type = "probs"))
    list(dv = d$dv, predictors = d$preds, n = d$n,
         categories = cats, reference = lv[[1]], terms = terms, rows = rows,
         aic = as.numeric(stats::AIC(fit)), lr = lr, lr_df = lr_df, lr_p = lr_p,
         ll_model = ll_model, ll_null = ll_null,
         x_grid = unname(xg), x_name = xname, prob_cols = colnames(pp),
         probs = lapply(seq_len(nrow(pp)), function(i) unname(pp[i, ])),
         method = "R nnet::multinom")
  },

  # ── Ordinal (proportional-odds) logistic regression ────────────────────────
  ordinal_logistic = function(params) {
    .need("MASS")
    d <- .glm_frame(params)
    dat <- .glm_dat(d)
    yv <- as.character(d$df[[d$dv]])
    lv <- sort(unique(yv))
    if (length(lv) < 3) stop("ordinal logistic needs 3+ ordered categories")
    dat$.y <- factor(yv, levels = lv, ordered = TRUE)
    fit <- MASS::polr(.mk_formula(".y", d$preds), data = dat, Hess = TRUE)
    ct <- stats::coef(summary(fit))
    beta <- fit$coefficients
    se <- ct[names(beta), "Std. Error"]
    tv <- ct[names(beta), "t value"]
    pv <- 2 * stats::pnorm(-abs(tv))
    zeta <- fit$zeta
    ll <- as.numeric(stats::logLik(fit))
    xname <- d$preds[[1]]
    xg <- .glm_grid(dat[[xname]])
    beta1 <- unname(beta[[1]])
    cum <- outer(xg, unname(zeta), function(xx, zz) stats::plogis(zz - beta1 * xx))
    list(dv = d$dv, predictors = d$preds, n = d$n,
         terms = names(beta), estimate = unname(beta), se = unname(se),
         t = unname(tv), p = unname(pv), or = unname(exp(beta)),
         thresholds = unname(zeta), threshold_names = names(zeta),
         levels = lv, aic = as.numeric(stats::AIC(fit)), loglik = ll,
         x_grid = unname(xg), x_name = xname,
         cum = lapply(seq_len(nrow(cum)), function(i) unname(cum[i, ])),
         method = "R MASS::polr")
  },

  # ── Poisson regression ─────────────────────────────────────────────────────
  poisson_regression = function(params) {
    d <- .glm_frame(params)
    dat <- .glm_dat(d)
    y <- .numvec(d$df[[d$dv]])
    if (is.null(y)) stop("the count outcome must be numeric")
    if (any(y < 0, na.rm = TRUE)) stop("the count outcome must be non-negative")
    dat$.y <- y
    fit <- stats::glm(.mk_formula(".y", d$preds), data = dat,
                      family = stats::poisson())
    sm <- summary(fit)$coefficients
    est <- sm[, 1]; se <- sm[, 2]; z <- sm[, 3]; p <- sm[, 4]
    dfres <- fit$df.residual
    dev <- fit$deviance
    pear <- sum(stats::residuals(fit, type = "pearson")^2)
    xname <- d$preds[[1]]
    xg <- .glm_grid(dat[[xname]])
    nd <- data.frame(xg); names(nd) <- xname
    mu <- as.numeric(stats::predict(fit, newdata = nd, type = "response"))
    list(dv = d$dv, predictors = d$preds, n = d$n,
         terms = unname(names(est)), estimate = unname(est), se = unname(se),
         z = unname(z), p = unname(p), irr = unname(exp(est)),
         aic = as.numeric(stats::AIC(fit)), deviance = dev, pearson = pear,
         df_residual = dfres, dispersion_deviance = dev / dfres,
         dispersion_pearson = pear / dfres,
         ll = as.numeric(stats::logLik(fit)),
         x = unname(dat[[xname]]), y = unname(y), x_name = xname,
         x_grid = unname(xg), mu = mu,
         method = "R stats::glm (poisson)")
  },

  # ── Negative binomial regression ───────────────────────────────────────────
  negative_binomial_regression = function(params) {
    .need("MASS")
    d <- .glm_frame(params)
    dat <- .glm_dat(d)
    y <- .numvec(d$df[[d$dv]])
    if (is.null(y)) stop("the count outcome must be numeric")
    if (any(y < 0, na.rm = TRUE)) stop("the count outcome must be non-negative")
    dat$.y <- y
    fit <- MASS::glm.nb(.mk_formula(".y", d$preds), data = dat)
    sm <- summary(fit)$coefficients
    est <- sm[, 1]; se <- sm[, 2]; z <- sm[, 3]; p <- sm[, 4]
    theta <- unname(fit$theta)
    dfres <- fit$df.residual
    dev <- fit$deviance
    pear <- sum(stats::residuals(fit, type = "pearson")^2)
    xname <- d$preds[[1]]
    xg <- .glm_grid(dat[[xname]])
    nd <- data.frame(xg); names(nd) <- xname
    mu <- as.numeric(stats::predict(fit, newdata = nd, type = "response"))
    list(dv = d$dv, predictors = d$preds, n = d$n,
         terms = unname(names(est)), estimate = unname(est), se = unname(se),
         z = unname(z), p = unname(p), irr = unname(exp(est)),
         theta = theta, dispersion = 1 / theta,
         aic = as.numeric(stats::AIC(fit)), deviance = dev, pearson = pear,
         df_residual = dfres, dispersion_deviance = dev / dfres,
         dispersion_pearson = pear / dfres,
         ll = as.numeric(stats::logLik(fit)),
         x = unname(dat[[xname]]), y = unname(y), x_name = xname,
         x_grid = unname(xg), mu = mu,
         method = "R MASS::glm.nb")
  }
))
