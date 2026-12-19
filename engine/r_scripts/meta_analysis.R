# Mishkah Stats — meta-analysis action handlers.
#
# All heavy lifting uses metafor; `meta`, `netmeta`, `mada` etc. are added by
# later phases. Functions here return plain R lists that jsonlite serializes.
#
# Conventions
# -----------
# * Effects are pooled on the analysis scale (e.g. log OR); `log_scale` tells
#   the caller whether to exponentiate for display.
# * `params[["data"]]` is a named list of equal-length vectors, one per column.
# * Studies are labelled from `data$label` / `data$study`, else "Study i".
#
# Shared helpers (`%||%`, `.need`, `.num`, `.colvec`, `.safe`, ...) live in
# dispatch.R so every domain file can use them.

# Measures that are analysed on the log scale and must be exponentiated for
# display (ratios). Correlations/mean differences/proportions are not.
.EXP_MEASURES <- c("OR", "RR", "HR", "IRR", "DPLO")

.is_exp_measure <- function(measure) toupper(measure) %in% .EXP_MEASURES

.MEASURE_MAP <- list(
  OR = list(escalc = "OR", kind = "2x2"),
  RR = list(escalc = "RR", kind = "2x2"),
  RD = list(escalc = "RD", kind = "2x2"),
  AS = list(escalc = "AS", kind = "2x2"),
  SMD = list(escalc = "SMD", kind = "means"),
  MD = list(escalc = "MD", kind = "means"),
  COR = list(escalc = "COR", kind = "cor"),
  ZCOR = list(escalc = "ZCOR", kind = "cor"),
  PROP = list(escalc = "PR", kind = "prop"),
  PLO = list(escalc = "PLO", kind = "prop"),
  IR = list(escalc = "IR", kind = "rate"),
  IRR = list(escalc = "IRR", kind = "rate2"),
  IRD = list(escalc = "IRD", kind = "rate2"),
  MN = list(escalc = "MN", kind = "mean1")
)

# ── effect-size resolution (all input modes converge here) ──────────────────

.args_for <- function(kind, data) {
  switch(
    kind,
    `2x2` = {
      ai <- .colvec(data, "ai"); ci <- .colvec(data, "ci")
      bi <- .colvec(data, "bi"); di <- .colvec(data, "di")
      n1i <- .colvec(data, "n1i"); n2i <- .colvec(data, "n2i")
      if (is.null(bi) && !is.null(n1i)) bi <- n1i - ai
      if (is.null(di) && !is.null(n2i)) di <- n2i - ci
      list(ai = ai, bi = bi, ci = ci, di = di)
    },
    means = {
      m1i <- .colvec(data, "m1i"); sd1i <- .colvec(data, "sd1i"); n1i <- .colvec(data, "n1i")
      m2i <- .colvec(data, "m2i"); sd2i <- .colvec(data, "sd2i"); n2i <- .colvec(data, "n2i")
      if (is.null(m1i)) m1i <- .colvec(data, "mean1")
      if (is.null(m2i)) m2i <- .colvec(data, "mean2")
      if (is.null(sd1i)) sd1i <- .colvec(data, "sd1")
      if (is.null(sd2i)) sd2i <- .colvec(data, "sd2")
      if (is.null(n1i)) n1i <- .colvec(data, "n1")
      if (is.null(n2i)) n2i <- .colvec(data, "n2")
      list(m1i = m1i, sd1i = sd1i, n1i = n1i, m2i = m2i, sd2i = sd2i, n2i = n2i)
    },
    cor = {
      ri <- .colvec(data, "ri"); if (is.null(ri)) ri <- .colvec(data, "r")
      ni <- .colvec(data, "ni"); if (is.null(ni)) ni <- .colvec(data, "n")
      list(ri = ri, ni = ni)
    },
    prop = {
      xi <- .colvec(data, "xi"); if (is.null(xi)) xi <- .colvec(data, "events")
      ni <- .colvec(data, "ni"); if (is.null(ni)) ni <- .colvec(data, "n")
      list(xi = xi, ni = ni)
    },
    rate = {
      xi <- .colvec(data, "xi"); if (is.null(xi)) xi <- .colvec(data, "events")
      ti <- .colvec(data, "ti"); if (is.null(ti)) ti <- .colvec(data, "person_time")
      list(xi = xi, ti = ti)
    },
    rate2 = {
      list(
        x1i = .colvec(data, "x1i"), t1i = .colvec(data, "t1i"),
        x2i = .colvec(data, "x2i"), t2i = .colvec(data, "t2i")
      )
    },
    mean1 = {
      mi <- .colvec(data, "mi"); if (is.null(mi)) mi <- .colvec(data, "mean")
      sdi <- .colvec(data, "sdi"); if (is.null(sdi)) sdi <- .colvec(data, "sd")
      ni <- .colvec(data, "ni"); if (is.null(ni)) ni <- .colvec(data, "n")
      list(mi = mi, sdi = sdi, ni = ni)
    },
    stop(sprintf("unsupported effect kind: %s", kind))
  )
}

.generic_effects <- function(data, level) {
  eff <- .colvec(data, "effect")
  lo <- .colvec(data, "ci_low"); if (is.null(lo)) lo <- .colvec(data, "lower")
  hi <- .colvec(data, "ci_high"); if (is.null(hi)) hi <- .colvec(data, "upper")
  if (is.null(eff) || is.null(lo) || is.null(hi)) {
    stop("generic ratio input needs effect, ci_low and ci_high")
  }
  # `level` here is the level of the intervals as entered (95 by default).
  z <- stats::qnorm(1 - (1 - level / 100) / 2)
  yi <- log(eff)
  se <- (log(hi) - log(lo)) / (2 * z)
  list(yi = yi, vi = se^2, se = se, log_scale = TRUE)
}

.resolve_effects <- function(params) {
  measure <- toupper(params[["measure"]] %||% "GEN")

  yi <- .numvec(params[["yi"]])
  vi <- .numvec(params[["vi"]])
  se <- .numvec(params[["se"]])

  labels <- .colvec(params[["data"]], "label")
  if (is.null(labels)) labels <- .colvec(params[["data"]], "study")
  if (is.null(labels)) labels <- params[["labels"]]

  if (!is.null(yi)) {
    if (is.null(vi) && !is.null(se)) vi <- se^2
    if (is.null(vi)) stop("provide 'vi' or 'se' together with 'yi'")
    labels <- labels %||% sprintf("Study %d", seq_along(yi))
    return(list(
      yi = yi, vi = vi, se = sqrt(vi), studies = labels,
      measure = measure, log_scale = .is_exp_measure(measure), has_2x2 = FALSE
    ))
  }

  data <- params[["data"]]
  if (is.null(data)) stop("no effect data supplied (need 'yi'/'vi' or 'data' + 'measure')")

  if (!is.null(.colvec(data, "effect")) &&
      !is.null(.colvec(data, "ci_low")) && !is.null(.colvec(data, "ci_high"))) {
    # The entered intervals are 95% ("Effect + 95% CI"); the analysis level
    # only sets the width of the intervals reported, never the studies' SEs.
    g <- .generic_effects(data, .num(params[["input_ci_level"]], 95))
    labels <- labels %||% sprintf("Study %d", seq_along(g$yi))
    return(c(g, list(studies = labels, measure = measure, has_2x2 = FALSE)))
  }

  d_yi <- .colvec(data, "yi")
  if (!is.null(d_yi)) {
    d_se <- .colvec(data, "se")
    d_vi <- .colvec(data, "vi")
    if (is.null(d_vi) && !is.null(d_se)) d_vi <- as.numeric(d_se)^2
    if (is.null(d_vi)) stop("generic input needs a 'se' or 'vi' column")
    d_yi <- as.numeric(d_yi)
    return(list(
      yi = d_yi, vi = as.numeric(d_vi), se = sqrt(as.numeric(d_vi)),
      studies = labels %||% sprintf("Study %d", seq_along(d_yi)),
      measure = measure, log_scale = .is_exp_measure(measure), has_2x2 = FALSE
    ))
  }

  meta <- .MEASURE_MAP[[measure]]
  if (is.null(meta)) stop(sprintf("unsupported measure: %s", measure))

  .need("metafor")
  args <- .args_for(meta$kind, data)
  add <- .num(params[["add"]], 0)
  esc_args <- c(list(measure = meta$escalc), args)
  if (add > 0) esc_args$add <- add
  esc <- do.call(metafor::escalc, esc_args)

  yi <- as.numeric(esc$yi)
  vi <- as.numeric(esc$vi)
  labels <- labels %||% sprintf("Study %d", seq_along(yi))
  res <- list(
    yi = yi, vi = vi, se = sqrt(vi), studies = labels,
    measure = measure, log_scale = .is_exp_measure(measure),
    has_2x2 = identical(meta$kind, "2x2")
  )
  if (res$has_2x2) res$mh_data <- args
  res
}

# ── actions ─────────────────────────────────────────────────────────────────

meta_convert_es <- function(params) {
  es <- .resolve_effects(params)
  level <- .num(params[["level"]], 95)
  z <- stats::qnorm(1 - (1 - level / 100) / 2)
  list(
    measure = es$measure,
    log_scale = isTRUE(es$log_scale),
    k = length(es$yi),
    yi = es$yi,
    vi = es$vi,
    se = es$se,
    ci_low = es$yi - z * es$se,
    ci_high = es$yi + z * es$se,
    display = if (isTRUE(es$log_scale)) exp(es$yi) else es$yi,
    display_ci_low = if (isTRUE(es$log_scale)) exp(es$yi - z * es$se) else es$yi - z * es$se,
    display_ci_high = if (isTRUE(es$log_scale)) exp(es$yi + z * es$se) else es$yi + z * es$se,
    studies = as.list(es$studies)
  )
}

.mh_measure <- function(measure) {
  m <- toupper(measure)
  if (m %in% c("OR", "RR", "RD", "AS")) m else "OR"
}

# Prediction interval for a random-effects fit. metafor 5.x keeps it only in
# predict(), not on the fit (fit$pi.lb is NULL). A fixed-effect, MH or Peto
# fit has no between-study variance, so it gets no prediction interval.
.prediction_interval <- function(fit, model) {
  none <- c(NA_real_, NA_real_)
  if (!(model %in% c("random", "re")) || !inherits(fit, "rma.uni")) return(none)
  if (identical(fit$method, "FE") || identical(fit$method, "EE")) return(none)
  p <- tryCatch(stats::predict(fit), error = function(e) NULL)
  if (is.null(p) || is.null(p$pi.lb)) return(none)
  c(.safe(p$pi.lb), .safe(p$pi.ub))
}

.pool_result <- function(fit, es, model, method) {
  beta <- .safe(fit$beta)
  pi <- .prediction_interval(fit, model)
  ci_lb <- .safe(fit$ci.lb); ci_ub <- .safe(fit$ci.ub)
  tau2 <- .safe(fit$tau2)
  out <- list(
    k = as.integer(.safe(fit$k)),
    estimate = beta,
    se = .safe(fit$se),
    ci_low = ci_lb,
    ci_high = ci_ub,
    z = .safe(fit$zval),
    p = .safe(fit$pval),
    # metafor keeps the error rate in fit$level (0.05 for a 95% interval).
    conf_level = 100 * (1 - .safe(fit$level)),
    measure = es$measure,
    model = model,
    method = as.character(fit$method %||% method),
    log_scale = isTRUE(es$log_scale),
    tau2 = tau2,
    tau = if (is.na(tau2)) NA_real_ else sqrt(tau2),
    Q = .safe(fit$QE),
    Q_df = .safe(fit$k - 1),
    Q_p = .safe(fit$QEp),
    I2 = .safe(fit$I2),
    H2 = .safe(fit$H2),
    pi_low = pi[1],
    pi_high = pi[2],
    studies = as.list(es$studies)
  )
  if (isTRUE(es$log_scale)) {
    out$display <- exp(beta)
    out$display_ci_low <- exp(ci_lb)
    out$display_ci_high <- exp(ci_ub)
    out$display_pi_low <- if (is.na(out$pi_low)) NA_real_ else exp(out$pi_low)
    out$display_pi_high <- if (is.na(out$pi_high)) NA_real_ else exp(out$pi_high)
  } else {
    out$display <- beta
    out$display_ci_low <- ci_lb
    out$display_ci_high <- ci_ub
    out$display_pi_low <- out$pi_low
    out$display_pi_high <- out$pi_high
  }
  out
}

meta_pool <- function(params) {
  .need("metafor")
  es <- .resolve_effects(params)
  model <- tolower(params[["model"]] %||% "random")
  method <- toupper(params[["method"]] %||% "REML")
  level <- .num(params[["level"]], 95)
  knha <- isTRUE(params[["knha"]])
  test <- if (knha) "knha" else "z"

  if (method == "MH" && isTRUE(es$has_2x2)) {
    fit <- do.call(
      metafor::rma.mh,
      c(es$mh_data, list(measure = .mh_measure(es$measure), level = level))
    )
    model <- "fixed"
  } else if (method == "PETO" && isTRUE(es$has_2x2)) {
    fit <- do.call(metafor::rma.peto, c(es$mh_data, list(level = level)))
    model <- "fixed"
  } else if (model %in% c("fixed", "fe", "equal", "common")) {
    fit <- metafor::rma(yi = es$yi, vi = es$vi, method = "FE", level = level)
    method <- "FE"
  } else {
    fit <- metafor::rma(yi = es$yi, vi = es$vi, method = method, test = test, level = level)
  }
  out <- .pool_result(fit, es, model, method)
  out$per_study <- .per_study(fit, es)
  out
}

# Per-study effects, CIs and weights ("%W") for the forest plot.
.per_study <- function(fit, es) {
  k <- length(es$yi)
  # fit$level is metafor's error rate (0.05 for 95%), not the percentage.
  z <- stats::qnorm(1 - .safe(fit$level) / 2)
  w <- tryCatch(as.numeric(weights(fit)), error = function(e) rep(NA_real_, k))
  wpct <- if (all(is.na(w))) rep(NA_real_, k) else 100 * w / sum(w, na.rm = TRUE)
  list(
    studies = as.list(es$studies),
    yi = as.list(es$yi),
    vi = as.list(es$vi),
    se = as.list(es$se),
    ci_low = as.list(es$yi - z * es$se),
    ci_high = as.list(es$yi + z * es$se),
    display = as.list(if (isTRUE(es$log_scale)) exp(es$yi) else es$yi),
    display_ci_low = as.list(if (isTRUE(es$log_scale)) exp(es$yi - z * es$se) else es$yi - z * es$se),
    display_ci_high = as.list(if (isTRUE(es$log_scale)) exp(es$yi + z * es$se) else es$yi + z * es$se),
    weight_pct = as.list(wpct)
  )
}

meta_heterogeneity <- function(params) {
  .need("metafor")
  es <- .resolve_effects(params)
  method <- toupper(params[["method"]] %||% "REML")
  level <- .num(params[["level"]], 95)
  test <- if (isTRUE(params[["knha"]])) "knha" else "z"
  fit <- metafor::rma(yi = es$yi, vi = es$vi, method = method, test = test, level = level)
  out <- .pool_result(fit, es, "random", method)
  list(
    k = out$k, estimate = out$estimate, se = out$se,
    ci_low = out$ci_low, ci_high = out$ci_high, z = out$z, p = out$p,
    conf_level = out$conf_level, model = out$model, method = out$method,
    display = out$display, display_ci_low = out$display_ci_low,
    display_ci_high = out$display_ci_high,
    Q = out$Q, Q_df = out$Q_df, Q_p = out$Q_p,
    I2 = out$I2, H2 = out$H2, tau2 = out$tau2, tau = out$tau,
    pi_low = out$pi_low, pi_high = out$pi_high,
    display_pi_low = out$display_pi_low, display_pi_high = out$display_pi_high,
    measure = es$measure, log_scale = isTRUE(es$log_scale)
  )
}

meta_subgroup <- function(params) {
  .need("metafor")
  es <- .resolve_effects(params)
  group <- .colvec(params[["data"]], "group")
  if (is.null(group)) stop("subgroup analysis requires a 'group' column")
  method <- toupper(params[["method"]] %||% "REML")
  level <- .num(params[["level"]], 95)

  fit <- metafor::rma(
    yi = es$yi, vi = es$vi,
    mods = ~ factor(group), method = method, level = level
  )
  groups <- sort(unique(group))
  per <- lapply(groups, function(g) {
    idx <- which(group == g)
    f <- metafor::rma(yi = es$yi[idx], vi = es$vi[idx], method = method, level = level)
    list(
      label = as.character(g),
      k = as.integer(.safe(f$k)),
      estimate = .safe(f$beta),
      se = .safe(f$se),
      ci_low = .safe(f$ci.lb),
      ci_high = .safe(f$ci.ub),
      p = .safe(f$pval),
      tau2 = .safe(f$tau2),
      I2 = .safe(f$I2)
    )
  })
  list(
    overall = .pool_result(
      metafor::rma(yi = es$yi, vi = es$vi, method = method, level = level),
      es, "random", method
    ),
    groups = per,
    QM = .safe(fit$QM),
    QM_df = .safe(fit$QMdf),
    QM_p = .safe(fit$QMp),
    measure = es$measure,
    log_scale = isTRUE(es$log_scale)
  )
}

meta_metareg <- function(params) {
  .need("metafor")
  es <- .resolve_effects(params)
  mods <- params[["mods"]]
  if (is.null(mods)) stop("meta-regression requires 'mods'")
  df <- as.data.frame(
    lapply(mods, function(x) unlist(x, use.names = FALSE)),
    stringsAsFactors = FALSE
  )
  method <- toupper(params[["method"]] %||% "REML")
  # Build the design matrix explicitly: metafor does not expand `.` formulas.
  mm <- stats::model.matrix(~ ., data = df)
  fit <- metafor::rma(yi = es$yi, vi = es$vi, mods = mm, method = method)

  beta <- as.numeric(fit$beta)
  se <- as.numeric(fit$se)
  zval <- as.numeric(fit$zval)
  pval <- as.numeric(fit$pval)
  ci.lb <- as.numeric(fit$ci.lb)
  ci.ub <- as.numeric(fit$ci.ub)
  nm <- colnames(fit$beta)
  if (is.null(nm)) nm <- rownames(fit$beta)
  if (is.null(nm)) nm <- as.character(seq_along(beta))

  coefs <- lapply(seq_along(beta), function(i) list(
    term = as.character(nm[[i]]),
    estimate = beta[[i]], se = se[[i]], z = zval[[i]], p = pval[[i]],
    ci_low = ci.lb[[i]], ci_high = ci.ub[[i]]
  ))
  list(
    coefficients = coefs,
    k = as.integer(.safe(fit$k)),
    R2 = .safe(fit$R2),
    QM = .safe(fit$QM),
    QM_df = .safe(fit$QMdf),
    QM_p = .safe(fit$QMp),
    tau2 = .safe(fit$tau2),
    measure = es$measure,
    log_scale = isTRUE(es$log_scale)
  )
}

meta_bias <- function(params) {
  .need("metafor")
  es <- .resolve_effects(params)
  method <- toupper(params[["method"]] %||% "REML")
  fit <- metafor::rma(yi = es$yi, vi = es$vi, method = method)

  egger <- tryCatch(metafor::regtest(fit, model = "lm"), error = function(e) NULL)
  begg <- tryCatch(metafor::ranktest(fit), error = function(e) NULL)
  tf <- tryCatch(metafor::trimfill(fit), error = function(e) NULL)

  out <- list(
    funnel = list(
      studies = as.list(es$studies),
      yi = as.list(es$yi),
      se = as.list(es$se),
      vi = as.list(es$vi),
      display = as.list(if (isTRUE(es$log_scale)) exp(es$yi) else es$yi)
    ),
    measure = es$measure,
    log_scale = isTRUE(es$log_scale)
  )
  if (!is.null(egger)) {
    out$egger <- list(
      estimate = .safe(egger$est), se = .safe(egger$se),
      z = .safe(egger$zval), p = .safe(egger$pval),
      ci_low = .safe(egger$ci.lb), ci_high = .safe(egger$ci.ub)
    )
  }
  if (!is.null(begg)) {
    out$begg <- list(tau = .safe(begg$tau), p = .safe(begg$pval))
  }
  if (!is.null(tf)) {
    out$trimfill <- list(
      k0 = as.integer(.safe(tf$k0)),
      estimate = .safe(tf$beta), se = .safe(tf$se),
      ci_low = .safe(tf$ci.lb), ci_high = .safe(tf$ci.ub),
      p = .safe(tf$pval),
      filled = as.list(as.logical(tf$fill))
    )
  }
  out
}

meta_sensitivity <- function(params) {
  .need("metafor")
  es <- .resolve_effects(params)
  method <- toupper(params[["method"]] %||% "REML")
  level <- .num(params[["level"]], 95)
  fit <- metafor::rma(yi = es$yi, vi = es$vi, method = method, level = level)

  loo <- metafor::leave1out(fit)
  cum <- metafor::cumul(fit, order = seq_along(es$yi))

  list(
    leave1out = list(
      studies = as.list(es$studies),
      estimate = .safe_vec(loo$estimate),
      se = .safe_vec(loo$se),
      ci_low = .safe_vec(loo$ci.lb),
      ci_high = .safe_vec(loo$ci.ub),
      p = .safe_vec(loo$pval),
      Q = .safe_vec(loo$Q),
      Q_p = .safe_vec(loo$Qp),
      display = as.list(if (isTRUE(es$log_scale)) exp(.safe_vec(loo$estimate)) else .safe_vec(loo$estimate)),
      display_ci_low = as.list(if (isTRUE(es$log_scale)) exp(.safe_vec(loo$ci.lb)) else .safe_vec(loo$ci.lb)),
      display_ci_high = as.list(if (isTRUE(es$log_scale)) exp(.safe_vec(loo$ci.ub)) else .safe_vec(loo$ci.ub))
    ),
    cumulative = list(
      studies = as.list(es$studies),
      estimate = .safe_vec(cum$estimate),
      se = .safe_vec(cum$se),
      ci_low = .safe_vec(cum$ci.lb),
      ci_high = .safe_vec(cum$ci.ub),
      p = .safe_vec(cum$pval),
      display = as.list(if (isTRUE(es$log_scale)) exp(.safe_vec(cum$estimate)) else .safe_vec(cum$estimate)),
      display_ci_low = as.list(if (isTRUE(es$log_scale)) exp(.safe_vec(cum$ci.lb)) else .safe_vec(cum$ci.lb)),
      display_ci_high = as.list(if (isTRUE(es$log_scale)) exp(.safe_vec(cum$ci.ub)) else .safe_vec(cum$ci.ub))
    ),
    overall = .pool_result(fit, es, "random", method),
    measure = es$measure,
    log_scale = isTRUE(es$log_scale)
  )
}

# Trial-sequential / Z-score analysis. The cumulative z-curve is built by
# adding studies in order; monitoring boundaries use O'Brien-Fleming alpha
# spending against an (approximate) required information size.
meta_tsa <- function(params) {
  .need("metafor")
  es <- .resolve_effects(params)
  method <- toupper(params[["method"]] %||% "REML")
  alpha <- .num(params[["alpha"]], 0.05)
  power <- .num(params[["power"]], 0.8)
  effect <- .num(params[["effect"]], NA_real_)
  n <- .numvec(params[["n"]])
  k <- length(es$yi)
  if (is.null(n)) n <- rep(1, k)

  cum_est <- numeric(k); cum_se <- numeric(k); cum_z <- numeric(k)
  cum_info <- numeric(k)
  for (i in seq_len(k)) {
    f <- metafor::rma(yi = es$yi[1:i], vi = es$vi[1:i], method = method)
    cum_est[[i]] <- as.numeric(f$beta)
    cum_se[[i]] <- as.numeric(f$se)
    cum_z[[i]] <- cum_est[[i]] / cum_se[[i]]
    cum_info[[i]] <- sum(1 / es$vi[1:i])
  }

  z_a <- stats::qnorm(1 - alpha / 2)
  z_b <- stats::qnorm(power)
  required_info <- if (!is.na(effect) && effect != 0) {
    ((z_a + z_b) / effect)^2
  } else {
    cum_info[[k]]
  }
  t <- pmin(cum_info / required_info, 1)
  # O'Brien-Fleming-like boundary: z_a / sqrt(t), capped at z_a at full info.
  boundary <- z_a / sqrt(pmax(t, .Machine$double.eps))

  list(
    studies = as.list(es$studies),
    n = as.list(as.numeric(n)),
    cumulative_n = as.list(as.numeric(cumsum(n))),
    cumulative_information = as.list(cum_info),
    cumulative_estimate = as.list(cum_est),
    cumulative_se = as.list(cum_se),
    cumulative_z = as.list(cum_z),
    information_fraction = as.list(t),
    boundary = as.list(boundary),
    alpha = alpha,
    power = power,
    required_information = required_info,
    required_studies = if (!is.na(effect) && effect != 0) ceiling(required_info / mean(1 / es$vi)) else k,
    measure = es$measure,
    log_scale = isTRUE(es$log_scale)
  )
}

# ── Baujat plot data + influence diagnostics ────────────────────────────────

meta_baujat <- function(params) {
  .need("metafor")
  es <- .resolve_effects(params)
  method <- toupper(params[["method"]] %||% "REML")
  fit <- metafor::rma(yi = es$yi, vi = es$vi, method = method)
  b <- as.data.frame(metafor::baujat(fit))
  list(
    studies = as.list(es$studies),
    x = as.list(as.numeric(b$x)),
    y = as.list(as.numeric(b$y)),
    estimate = as.numeric(fit$beta),
    se = as.numeric(fit$se),
    Q = as.numeric(fit$QE),
    tau2 = as.numeric(fit$tau2),
    k = length(es$yi),
    log_scale = isTRUE(es$log_scale)
  )
}

# ── robust variance estimation (multilevel / dependent effects) ─────────────

meta_rve <- function(params) {
  .need("metafor")
  .need("clubSandwich")
  es <- .resolve_effects(params)
  cluster <- .as_column(params[["cluster"]])
  if (is.null(cluster)) cluster <- .colvec(params[["data"]], "cluster")
  if (is.null(cluster)) {
    cluster <- rep(1L, length(es$yi))
  }
  dat <- data.frame(yi = es$yi, vi = es$vi, cluster = factor(cluster))
  method <- toupper(params[["method"]] %||% "REML")
  fit <- metafor::rma.mv(yi, vi, random = ~ 1 | cluster,
                         data = dat, method = method)
  ct <- clubSandwich::coef_test(fit, vcov = "CR2")
  list(
    estimate = as.numeric(fit$beta[1]),
    se = as.numeric(ct$SE[1]),
    df = as.numeric(ct$df_Satt[1]),
    t = as.numeric(ct$tstat[1]),
    p = as.numeric(ct$p_Satt[1]),
    ci_low = as.numeric(fit$beta[1]) - stats::qt(0.975, ct$df_Satt[1]) * ct$SE[1],
    ci_high = as.numeric(fit$beta[1]) + stats::qt(0.975, ct$df_Satt[1]) * ct$SE[1],
    tau2 = as.numeric(fit$sigma2[1]),
    k = length(es$yi),
    clusters = length(unique(cluster)),
    log_scale = isTRUE(es$log_scale)
  )
}

# ── network meta-analysis (netmeta) ─────────────────────────────────────────

meta_nma <- function(params) {
  .need("netmeta")
  d <- params[["data"]]
  t1 <- as.character(.colvec(d, "treat1"))
  t2 <- as.character(.colvec(d, "treat2"))
  te <- .numvec(.colvec(d, "TE"))
  sete <- .numvec(.colvec(d, "seTE"))
  lab <- .colvec(d, "label")
  if (is.null(t1) || is.null(t2)) stop("treat1 and treat2 are required")
  if (is.null(te) || is.null(sete)) stop("TE and seTE are required")
  if (is.null(lab)) lab <- sprintf("Study %d", seq_along(te))
  sm <- toupper(params[["measure"]] %||% "OR")
  small <- as.character(params[["small_values"]] %||% "bad")

  net <- netmeta::netmeta(TE = te, seTE = sete, treat1 = t1, treat2 = t2,
                          studlab = lab, sm = sm, common = FALSE, random = TRUE,
                          warn = FALSE)
  rk <- netmeta::netrank(net, small.values = small)
  trts <- as.character(net$trts)
  pscore <- as.numeric(rk$ranking.random)
  names(pscore) <- trts

  comps <- list()
  for (i in seq_along(trts)) {
    for (j in seq_along(trts)) {
      if (i >= j) next
      comps[[length(comps) + 1L]] <- list(
        a = trts[[i]], b = trts[[j]],
        te = as.numeric(net$TE.random[i, j]),
        low = as.numeric(net$lower.random[i, j]),
        high = as.numeric(net$upper.random[i, j])
      )
    }
  }
  key <- paste(pmin(t1, t2), pmax(t1, t2), sep = "|")
  tab <- table(key)
  edges <- lapply(names(tab), function(k) {
    parts <- strsplit(k, "|", fixed = TRUE)[[1]]
    list(a = parts[[1]], b = parts[[2]], n = as.integer(tab[[k]]))
  })
  list(
    sm = sm, treatments = as.list(trts), pscore = as.list(pscore),
    comparisons = comps, edges = edges,
    Q = as.numeric(net$Q), tau2 = as.numeric(net$tau2),
    k = length(te), n_trts = length(trts), small_values = small
  )
}

# ── diagnostic test accuracy (mada bivariate Reitsma) ───────────────────────

meta_dta <- function(params) {
  .need("mada")
  d <- params[["data"]]
  tp <- .numvec(.colvec(d, "tp"))
  fp <- .numvec(.colvec(d, "fp"))
  fn <- .numvec(.colvec(d, "fn"))
  tn <- .numvec(.colvec(d, "tn"))
  if (is.null(tp) || is.null(fp) || is.null(fn) || is.null(tn)) {
    stop("tp, fp, fn and tn are required")
  }
  lab <- .colvec(d, "label")
  r <- mada::reitsma(data.frame(TP = tp, FP = fp, FN = fn, TN = tn))
  co <- as.numeric(coef(r))
  ci <- stats::confint(r)
  s <- summary(r)
  sens <- stats::plogis(co[[1]])
  fpr <- stats::plogis(co[[2]])
  tpr <- tp / (tp + fn)
  fpr_study <- fp / (fp + tn)
  list(
    sensitivity = sens, specificity = 1 - fpr,
    sens_low = stats::plogis(ci[1, 1]), sens_high = stats::plogis(ci[1, 2]),
    spec_low = 1 - stats::plogis(ci[2, 2]),
    spec_high = 1 - stats::plogis(ci[2, 1]),
    auc = as.numeric(s$AUC)[[1]],
    i2 = as.numeric(s$i2)[[1]],
    k = length(tp),
    study_tpr = as.list(tpr), study_fpr = as.list(fpr_study),
    studies = as.list(lab %||% sprintf("Study %d", seq_along(tp)))
  )
}

# ── dose-response meta-analysis (restricted cubic spline via metafor) ───────

meta_dose_response <- function(params) {
  .need("metafor")
  d <- params[["data"]]
  dose <- .numvec(.colvec(d, "dose"))
  yi <- .numvec(.colvec(d, "yi"))
  se <- .numvec(.colvec(d, "se"))
  if (is.null(dose) || is.null(yi) || is.null(se)) {
    stop("dose, yi and se are required")
  }
  method <- toupper(params[["method"]] %||% "REML")
  k <- length(dose)
  df <- as.integer(.num(params[["df"]], 3L))
  df <- max(1L, min(df, length(unique(dose)) - 1L))

  basis <- splines::ns(dose, df = df)
  fit <- metafor::rma(yi, se^2, mods = basis, method = method)
  grid <- seq(min(dose), max(dose), length.out = 60)
  pr <- stats::predict(fit, newmods = stats::predict(basis, grid))
  list(
    curve_dose = as.list(grid),
    curve = as.list(as.numeric(pr$pred)),
    curve_low = as.list(as.numeric(pr$ci.lb)),
    curve_high = as.list(as.numeric(pr$ci.ub)),
    df = df, k = k, p_mod = as.numeric(fit$QMp),
    tau2 = as.numeric(fit$tau2), method = method
  )
}
# ── risk-of-bias visualisation (robvis → PNG) ───────────────────────────────

meta_rob_plot <- function(params) {
  .need("robvis")
  .need("ggplot2")
  d <- params[["data"]]
  tool <- as.character(params[["tool"]] %||% "ROB2")
  n_dom <- switch(tool, "ROB2" = 5L, "ROBINS-I" = 7L, "QUADAS-2" = 4L, 5L)
  studies <- as.character(.colvec(d, "label"))
  if (is.null(studies)) studies <- sprintf("Study %d", seq_along(.colvec(d, "d1")))
  cols <- setdiff(names(d), "label")
  cols <- cols[seq_len(min(n_dom, length(cols)))]

  lv <- c("Low", "Some concerns", "High")
  df <- data.frame(Study = studies, stringsAsFactors = FALSE)
  for (i in seq_along(cols)) {
    v <- as.character(.colvec(d, cols[[i]]))
    if (is.null(v)) v <- rep("No information", length(studies))
    df[[paste0("D", i)]] <- v
  }
  dom_cols <- paste0("D", seq_along(cols))
  overall <- apply(df[, dom_cols, drop = FALSE], 1, function(r) {
    idx <- match(r, lv)
    if (all(is.na(idx))) "No information" else lv[max(idx, na.rm = TRUE)]
  })
  df$Overall <- overall

  tl <- robvis::rob_traffic_light(df, tool = tool, psize = 4)
  sm <- robvis::rob_summary(df, tool = tool, weighted = FALSE)

  .rob_png <- function(plot, w, h) {
    f <- tempfile(fileext = ".png")
    ggplot2::ggsave(f, plot, width = w, height = h, dpi = 130, bg = "white")
    raw <- readBin(f, "raw", n = file.info(f)$size)
    jsonlite::base64_enc(raw)
  }
  traffic_b64 <- .rob_png(tl, 8, max(2.5, 0.35 * length(studies) + 1.5))
  summary_b64 <- .rob_png(sm, 8, max(2.5, 0.45 * length(cols) + 1.5))

  out <- tempfile(fileext = ".png")
  combined <- if (requireNamespace("patchwork", quietly = TRUE)) {
    patchwork::wrap_plots(tl, sm, ncol = 1)
  } else {
    tl
  }
  ggplot2::ggsave(out, combined, width = 8, height = 9, dpi = 130, bg = "white")
  raw <- readBin(out, "raw", n = file.info(out)$size)
  list(filename = "robvis.png", mime = "image/png",
       base64 = jsonlite::base64_enc(raw),
       traffic_base64 = traffic_b64,
       summary_base64 = summary_b64,
       tool = tool, n_domains = length(cols))
}

# ── action registration (consumed by dispatch.R) ────────────────────────────

.register_actions(list(
  convert_es = meta_convert_es,
  pool = meta_pool,
  heterogeneity = meta_heterogeneity,
  subgroup = meta_subgroup,
  metareg = meta_metareg,
  bias = meta_bias,
  sensitivity = meta_sensitivity,
  tsa = meta_tsa,
  baujat = meta_baujat,
  rve = meta_rve,
  nma = meta_nma,
  dta = meta_dta,
  dose_response = meta_dose_response,
  rob_plot = meta_rob_plot
))
