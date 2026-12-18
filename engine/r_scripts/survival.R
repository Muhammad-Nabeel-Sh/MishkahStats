# Mishkah Stats — survival analysis + clinical prediction handlers.
#
# Packages: survival, survminer, cmprsk, riskRegression, survRM2, timeROC,
# rms, glmnet, dcurves, pROC, prodlim. Shared helpers live in dispatch.R.
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params[["data"]]$<role>
#   * multi-role columns arrive as params[["roles"]]$<role> (names) with their
#     values flattened into params[["data"]][[name]]

# Expose `Surv` in the global env so formulas built here and packages that
# eval() in the caller/global environment (rms, timeROC, dcurves) can find it
# without attaching survival.
if (requireNamespace("survival", quietly = TRUE)) {
  Surv <- survival::Surv
}

# ── small helpers ───────────────────────────────────────────────────────────

.coef_rows <- function(beta, se, labels) {
  beta <- as.numeric(beta); se <- as.numeric(se)
  z <- beta / se
  p <- 2 * stats::pnorm(-abs(z))
  nm <- if (!is.null(labels)) labels else (names(beta) %||% as.character(seq_along(beta)))
  lapply(seq_along(beta), function(i) list(
    term = as.character(nm[[i]]),
    estimate = beta[[i]], se = se[[i]], z = z[[i]], p = p[[i]],
    ci_low = beta[[i]] - 1.96 * se[[i]], ci_high = beta[[i]] + 1.96 * se[[i]]
  ))
}

.surv_inputs <- function(params) {
  list(
    time = .numvec(.vec(params, "time")),
    status = .numvec(.vec(params, "status")),
    preds = .role_names(params, "predictors")
  )
}

# ── survival: Cox diagnostics and extensions ────────────────────────────────

survival_cox_assumptions <- function(params) {
  .need("survival")
  inp <- .surv_inputs(params)
  if (is.null(inp$time) || is.null(inp$status)) stop("time and status are required")
  if (!length(inp$preds)) stop("select at least one predictor")
  df <- .frame_of(params, inp$preds)
  df$.time <- inp$time; df$.status <- inp$status
  Surv <- survival::Surv
  fit <- survival::coxph(.mk_formula(quote(Surv(.time, .status)), inp$preds), data = df)
  zph <- survival::cox.zph(fit)
  tab <- zph$table
  rn <- rownames(tab)
  terms <- lapply(seq_len(nrow(tab)), function(i) list(
    term = rn[[i]],
    chisq = as.numeric(tab[i, "chisq"]),
    df = as.numeric(tab[i, "df"]),
    p = as.numeric(tab[i, "p"])
  ))
  list(
    terms = terms,
    global = terms[[length(terms)]],
    method = "Schoenfeld residuals (cox.zph)",
    k = length(inp$time)
  )
}

survival_cox_time_varying <- function(params) {
  .need("survival")
  start <- .numvec(.vec(params, "start"))
  stop_ <- .numvec(.vec(params, "stop"))
  status <- .numvec(.vec(params, "status"))
  preds <- .role_names(params, "predictors")
  if (is.null(start) || is.null(stop_) || is.null(status)) {
    stop("start, stop and status are required")
  }
  df <- .frame_of(params, preds)
  df$.start <- start; df$.stop <- stop_; df$.status <- status
  Surv <- survival::Surv
  fit <- survival::coxph(.mk_formula(quote(Surv(.start, .stop, .status)), preds), data = df)
  s <- summary(fit)
  list(
    coefficients = .coef_rows(s$coefficients[, "coef"], s$coefficients[, "se(coef)"], rownames(s$coefficients)),
    k = length(start), events = sum(status > 0)
  )
}

survival_cox_frailty <- function(params) {
  .need("survival")
  inp <- .surv_inputs(params)
  cluster <- .vec(params, "cluster")
  if (is.null(inp$time) || is.null(inp$status) || is.null(cluster)) {
    stop("time, status and cluster are required")
  }
  df <- .frame_of(params, inp$preds)
  df$.time <- inp$time; df$.status <- inp$status; df$.cluster <- as.factor(cluster)
  Surv <- survival::Surv
  rhs <- paste(c(.bq(inp$preds), "frailty(.cluster)"), collapse = " + ")
  form <- stats::as.formula(paste("Surv(.time, .status) ~", rhs))
  fit <- survival::coxph(form, data = df)
  # Read the fixed effects straight from the fit. summary() and print() on a
  # frailty fit call survival's coxph.wtest from a place that cannot see it when
  # there are few clusters (the non-sparse case), so they fail. With few clusters
  # the cluster effects are also columns of coef/var; keep only unpenalised terms.
  fixed <- unlist(fit$assign[fit$pterms == 0], use.names = FALSE)
  beta <- fit$coefficients[fixed]
  se <- sqrt(diag(fit$var)[fixed])
  theta <- .safe(fit$history[[1]]$theta)
  list(
    coefficients = .coef_rows(beta, se, names(beta)),
    frailty_variance = theta,
    k = length(inp$time), clusters = length(unique(cluster))
  )
}

survival_finegray <- function(params) {
  .need("cmprsk")
  time <- .numvec(.vec(params, "time"))
  status <- .numvec(.vec(params, "status"))
  preds <- .role_names(params, "predictors")
  cause <- .num(params[["cause"]], 1)
  if (is.null(time) || is.null(status)) stop("time and status are required")
  if (!length(preds)) stop("select at least one predictor")
  df <- .frame_of(params, preds)
  X <- stats::model.matrix(~ ., data = df)[, -1, drop = FALSE]
  fit <- cmprsk::crr(time, status, cov1 = X, failcode = cause)
  beta <- fit$coef
  se <- sqrt(diag(fit$var))
  list(
    coefficients = .coef_rows(beta, se, colnames(X)),
    cause = cause,
    k = length(time)
  )
}

survival_cause_specific <- function(params) {
  .need("survival")
  time <- .numvec(.vec(params, "time"))
  status <- .numvec(.vec(params, "status"))
  preds <- .role_names(params, "predictors")
  cause <- .num(params[["cause"]], 1)
  if (is.null(time) || is.null(status)) stop("time and status are required")
  df <- .frame_of(params, preds)
  df$.time <- time; df$.event <- as.integer(status == cause)
  Surv <- survival::Surv
  fit <- survival::coxph(.mk_formula(quote(Surv(.time, .event)), preds), data = df)
  s <- summary(fit)
  list(
    coefficients = .coef_rows(s$coefficients[, "coef"], s$coefficients[, "se(coef)"], rownames(s$coefficients)),
    cause = cause, events = sum(df$.event), k = length(time)
  )
}

survival_rmst <- function(params) {
  .need("survRM2")
  time <- .numvec(.vec(params, "time"))
  status <- .numvec(.vec(params, "status"))
  arm_raw <- .vec(params, "arm")
  tau <- .num(params[["tau"]], NA_real_)
  if (is.null(time) || is.null(status) || is.null(arm_raw)) {
    stop("time, status and arm are required")
  }
  # survRM2 wants arm coded 0/1: the first level (sorted) is arm 0.
  arm_f <- factor(as.character(unlist(arm_raw)))
  if (nlevels(arm_f) != 2L) stop("the arm variable needs exactly two groups")
  arm <- as.integer(arm_f) - 1L
  ok <- is.finite(time) & is.finite(status) & !is.na(arm)
  time <- time[ok]; status <- status[ok]; arm <- arm[ok]
  # tau must not exceed the shorter arm's largest follow-up time; 0 or blank means that time.
  tau_max <- min(tapply(time, arm, max))
  if (is.na(tau) || tau <= 0) tau <- tau_max
  if (tau > tau_max) stop(sprintf("tau = %g is beyond the shorter arm's follow-up (%g); choose tau <= %g",
                                  tau, tau_max, tau_max))
  res <- survRM2::rmst2(time, status, arm, tau = tau)
  a0 <- as.numeric(res$RMST.arm0$rmst)
  a1 <- as.numeric(res$RMST.arm1$rmst)
  dr <- res$unadjusted.result["RMST (arm=1)-(arm=0)", ]
  rr <- res$unadjusted.result["RMST (arm=1)/(arm=0)", ]
  list(
    arm0 = list(rmst = a0[[1]], lower = a0[[2]], upper = a0[[3]]),
    arm1 = list(rmst = a1[[1]], lower = a1[[2]], upper = a1[[3]]),
    difference = as.numeric(dr[[1]]), diff_lower = as.numeric(dr[[2]]),
    diff_upper = as.numeric(dr[[3]]), diff_p = as.numeric(dr[[4]]),
    ratio = as.numeric(rr[[1]]), ratio_lower = as.numeric(rr[[2]]),
    ratio_upper = as.numeric(rr[[3]]), ratio_p = as.numeric(rr[[4]]),
    tau = tau, arm_levels = levels(arm_f)
  )
}

survival_aft <- function(params) {
  .need("survival")
  inp <- .surv_inputs(params)
  dist <- params[["dist"]] %||% "weibull"
  if (is.null(inp$time) || is.null(inp$status)) stop("time and status are required")
  df <- .frame_of(params, inp$preds)
  df$.time <- inp$time; df$.status <- inp$status
  Surv <- survival::Surv
  fit <- survival::survreg(.mk_formula(quote(Surv(.time, .status)), inp$preds), data = df, dist = dist)
  beta <- fit$coefficients
  se <- sqrt(diag(fit$var))[seq_along(beta)]
  list(
    coefficients = .coef_rows(beta, se, names(beta)),
    scale = as.numeric(fit$scale),
    dist = dist,
    k = length(inp$time)
  )
}

survival_tdroc <- function(params) {
  .need("timeROC")
  time <- .numvec(.vec(params, "time"))
  status <- .numvec(.vec(params, "status"))
  marker <- .numvec(.vec(params, "marker"))
  cause <- .num(params[["cause"]], 1)
  times_raw <- params[["times"]]
  if (is.null(time) || is.null(status) || is.null(marker)) {
    stop("time, status and marker are required")
  }
  times <- if (!is.null(times_raw) && length(times_raw) && !identical(times_raw, "")) {
    as.numeric(unlist(times_raw, use.names = FALSE))
  } else {
    as.numeric(stats::quantile(time, probs = c(0.25, 0.5, 0.75)))
  }
  fit <- timeROC::timeROC(
    T = time, delta = status, marker = marker,
    cause = cause, times = times, iid = TRUE
  )
  list(
    times = as.numeric(fit$times),
    auc = as.numeric(fit$AUC),
    se = tryCatch(as.numeric(fit$inference$vect_sd_1), error = function(e) NULL),
    iAUC = .safe(fit$iAUC),
    cause = cause
  )
}

# Kaplan-Meier curves (+ risk table) per group for the Plotly builder.
survival_curves <- function(params) {
  .need("survival")
  time <- .numvec(.vec(params, "time"))
  status <- .numvec(.vec(params, "status"))
  group <- .vec(params, "group")
  if (is.null(time) || is.null(status)) stop("time and status are required")

  df <- data.frame(.time = time, .status = status)
  Surv <- survival::Surv
  if (!is.null(group)) {
    df$.group <- as.factor(group)
    fit <- survival::survfit(Surv(.time, .status) ~ .group, data = df)
  } else {
    fit <- survival::survfit(Surv(.time, .status) ~ 1, data = df)
  }

  sf <- summary(fit, extend = TRUE)
  strata <- sf$strata
  extract <- function(idx, label) list(
    label = label,
    time = as.numeric(sf$time[idx]),
    surv = as.numeric(sf$surv[idx]),
    lower = as.numeric(sf$lower[idx]),
    upper = as.numeric(sf$upper[idx]),
    n_risk = as.numeric(sf$n.risk[idx]),
    n_event = as.numeric(sf$n.event[idx])
  )
  clean <- function(g) sub("^\\.group=", "", g)
  groups <- if (is.null(strata)) {
    list(extract(seq_along(sf$time), "Overall"))
  } else {
    lev <- levels(strata)
    lapply(lev, function(g) extract(which(as.character(strata) == g), clean(g)))
  }
  # Number at risk at fixed times: #(T >= t), as survfit gives it at any time.
  grid <- round(max(time, na.rm = TRUE) * c(0, 0.2, 0.4, 0.6, 0.8, 1), 1)
  st <- summary(fit, times = grid, extend = TRUE)
  risk <- if (is.null(st$strata)) {
    list(list(label = "Overall", n_risk = as.numeric(st$n.risk)))
  } else {
    lapply(levels(st$strata), function(g) list(
      label = clean(g), n_risk = as.numeric(st$n.risk[as.character(st$strata) == g])))
  }

  tbl <- summary(fit)$table
  if (is.null(dim(tbl))) {
    medians <- list(list(label = "Overall", median = .safe(tbl["median"]),
                         lower = .safe(tbl["0.95LCL"]), upper = .safe(tbl["0.95UCL"])))
  } else {
    rn <- rownames(tbl)
    medians <- lapply(seq_len(nrow(tbl)), function(i) list(
      label = clean(rn[[i]]), median = as.numeric(tbl[i, "median"]),
      lower = as.numeric(tbl[i, "0.95LCL"]), upper = as.numeric(tbl[i, "0.95UCL"])
    ))
  }

  # Log-rank test when there are >= 2 groups.
  logrank_p <- NA_real_
  if (!is.null(group) && length(unique(group)) >= 2) {
    sd_ <- survival::survdiff(Surv(.time, .status) ~ .group, data = df)
    logrank_p <- stats::pchisq(sd_$chisq, df = length(sd_$n) - 1, lower.tail = FALSE)
  }

  list(groups = groups, medians = medians, logrank_p = logrank_p, k = length(time),
       risk_times = grid, risk = risk)
}

# ── clinical prediction models ──────────────────────────────────────────────

.rms_fit <- function(params, model_type) {
  .need("rms")
  .need("survival")
  preds <- .role_names(params, "predictors")
  if (!length(preds)) stop("select at least one predictor")
  df <- .frame_of(params, preds)
  Surv <- survival::Surv
  dd <- rms::datadist(df)
  assign("dd", dd, envir = globalenv())
  old <- options(datadist = "dd")
  on.exit(options(old), add = TRUE)
  if (identical(model_type, "cox")) {
    df$.time <- .numvec(.vec(params, "time"))
    df$.status <- .numvec(.vec(params, "status"))
    fit <- rms::cph(.mk_formula(quote(Surv(.time, .status)), preds), data = df, x = TRUE, y = TRUE)
  } else {
    df$.outcome <- .numvec(.vec(params, "outcome"))
    fit <- rms::lrm(.mk_formula(".outcome", preds), data = df, x = TRUE, y = TRUE)
  }
  list(fit = fit, df = df, preds = preds)
}

prediction_validate <- function(params) {
  .need("rms")
  model_type <- params[["model_type"]] %||% "logistic"
  B <- as.integer(.num(params[["B"]], 200))
  ctx <- .rms_fit(params, model_type)
  seed <- .use_seed(params)
  v <- rms::validate(ctx$fit, method = "boot", B = B)
  rn <- rownames(v)
  indices <- lapply(seq_len(nrow(v)), function(i) list(
    index = rn[[i]],
    original = as.numeric(v[i, "index.orig"]),
    optimism = as.numeric(v[i, "optimism"]),
    corrected = as.numeric(v[i, "index.corrected"])
  ))
  list(indices = indices, model_type = model_type, B = B, n = nrow(ctx$df), seed = seed)
}

prediction_calibration <- function(params) {
  .need("rms")
  model_type <- params[["model_type"]] %||% "logistic"
  if (!identical(model_type, "logistic")) {
    stop("calibration currently supports logistic models; use decision_curve for survival")
  }
  B <- as.integer(.num(params[["B"]], 200))
  ctx <- .rms_fit(params, model_type)
  seed <- .use_seed(params)
  cal <- rms::calibrate(ctx$fit, method = "boot", B = B)
  list(
    predicted = as.numeric(cal[, "predy"]),
    observed = as.numeric(cal[, "calibrated.orig"]),
    corrected = as.numeric(cal[, "calibrated.corrected"]),
    B = B, n = nrow(ctx$df), seed = seed
  )
}

decision_curve <- function(params) {
  .need("dcurves")
  .need("survival")
  outcome_type <- params[["outcome_type"]] %||% "binary"
  preds <- .role_names(params, "predictors")
  if (!length(preds)) stop("select at least one predictor")
  df <- .frame_of(params, preds)
  Surv <- survival::Surv
  time_point <- NA_real_
  if (identical(outcome_type, "survival")) {
    df$.time <- .numvec(.vec(params, "time"))
    df$.status <- .numvec(.vec(params, "status"))
    fit <- survival::coxph(.mk_formula(quote(Surv(.time, .status)), preds), data = df)
    time_point <- .num(params[["time_point"]], stats::median(df$.time[df$.status == 1]))
    .need("riskRegression")
    df$.risk <- as.numeric(riskRegression::predictRisk(fit, newdata = df, times = time_point))
    form <- .mk_formula(quote(Surv(.time, .status)), ".risk")
  } else {
    df$.outcome <- .numvec(.vec(params, "outcome"))
    fit <- stats::glm(.mk_formula(".outcome", preds), data = df, family = stats::binomial(),
                      control = .glm_control("binomial"))
    df$.risk <- as.numeric(stats::predict(fit, type = "response"))
    form <- .mk_formula(".outcome", ".risk")
  }
  res <- dcurves::dca(form, data = df, thresholds = seq(0.01, 0.99, by = 0.01),
                      label = list(.risk = "Prediction model"))
  tidy <- as.data.frame(res$dca)
  list(
    columns = names(tidy),
    # Character columns (variable) must stay text: as.numeric() turned them all into NA,
    # which merged the model, "treat all" and "treat none" curves into one.
    table = lapply(tidy, function(x) if (is.numeric(x)) as.numeric(x) else as.character(x)),
    outcome_type = outcome_type,
    time_point = time_point
  )
}

penalized_cox <- function(params) {
  .need("glmnet")
  .need("survival")
  time <- .numvec(.vec(params, "time"))
  status <- .numvec(.vec(params, "status"))
  preds <- .role_names(params, "predictors")
  alpha <- .num(params[["alpha"]], 1)
  nfolds <- as.integer(.num(params[["nfolds"]], 10))
  if (is.null(time) || is.null(status)) stop("time and status are required")
  df <- .frame_of(params, preds)
  x <- stats::model.matrix(~ ., data = df)[, -1, drop = FALSE]
  y <- survival::Surv(time, status)
  seed <- .use_seed(params)  # the cross-validation folds are random
  fit <- glmnet::cv.glmnet(x, y, family = "cox", alpha = alpha, nfolds = nfolds)
  co <- as.matrix(stats::coef(fit, s = "lambda.1se"))
  nz <- which(co[, 1] != 0)
  list(
    lambda_min = as.numeric(fit$lambda.min),
    lambda_1se = as.numeric(fit$lambda.1se),
    lambda = as.numeric(fit$lambda),
    cvm = as.numeric(fit$cvm),
    cvsd = as.numeric(fit$cvsd),
    nonzero = as.list(rownames(co)[nz]),
    coef = as.numeric(co[nz, 1]),
    alpha = alpha
  )
}

roc_compare <- function(params) {
  .need("pROC")
  outcome <- .numvec(.vec(params, "outcome"))
  m1 <- .numvec(.vec(params, "marker1"))
  m2 <- .numvec(.vec(params, "marker2"))
  if (is.null(outcome) || is.null(m1) || is.null(m2)) {
    stop("outcome, marker1 and marker2 are required")
  }
  r1 <- pROC::roc(outcome, m1, quiet = TRUE)
  r2 <- pROC::roc(outcome, m2, quiet = TRUE)
  test <- pROC::roc.test(r1, r2, method = "delong")
  a1 <- as.numeric(pROC::auc(r1))
  a2 <- as.numeric(pROC::auc(r2))
  # test$estimate holds the two AUCs; the difference is computed here.
  list(
    auc1 = a1, ci1 = as.numeric(pROC::ci.auc(r1)),
    auc2 = a2, ci2 = as.numeric(pROC::ci.auc(r2)),
    difference = a1 - a2,
    diff_ci = if (!is.null(test$conf.int)) as.numeric(test$conf.int) else NULL,
    z = as.numeric(test$statistic),
    p = as.numeric(test$p.value)
  )
}

# ── action registration ─────────────────────────────────────────────────────

.register_actions(list(
  cox_assumptions = survival_cox_assumptions,
  cox_time_varying = survival_cox_time_varying,
  cox_frailty = survival_cox_frailty,
  finegray = survival_finegray,
  cause_specific = survival_cause_specific,
  rmst = survival_rmst,
  aft = survival_aft,
  tdroc = survival_tdroc,
  survival_curves = survival_curves,
  prediction_validate = prediction_validate,
  prediction_calibration = prediction_calibration,
  decision_curve = decision_curve,
  penalized_cox = penalized_cox,
  roc_compare = roc_compare
))
