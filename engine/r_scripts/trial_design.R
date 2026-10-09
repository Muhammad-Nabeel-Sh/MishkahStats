# Statistics Desktop - trial design handlers (Phase R7).
#
# Packages: gsDesign (group-sequential boundaries), pmsampsize (prediction-model
# sample size), WebPower (cluster / stepped-wedge / longitudinal power), rpact
# (group-sequential cross-check). These are calculator-style actions: they take
# scalar parameters (no dataset) and are surfaced through the Trial Design page
# via /api/calculators/trial_design.
#
# Shared helpers (.num, .numvec, %||%) live in dispatch.R.

.td_spending <- function(name) {
  switch(
    tolower(as.character(name %||% "of")),
    "of" = gsDesign::sfLDOF,
    "pocock" = gsDesign::sfLDPocock,
    "power" = gsDesign::sfPower,
    "linear" = gsDesign::sfLinear,
    gsDesign::sfLDOF
  )
}

# ── group-sequential design (gsDesign) ──────────────────────────────────────

trial_gs_design <- function(params) {
  .need("gsDesign")
  k <- as.integer(.num(params$k, 3L))
  if (k < 2L || k > 10L) stop("number of analyses (k) must be between 2 and 10")
  alpha <- .num(params$alpha, 0.025)
  beta <- .num(params$beta, 0.1)
  sided <- as.integer(.num(params$sided, 1L))
  delta <- .num(params$effect, 0.2)
  spend <- as.character(params$spending %||% "OF")
  timing <- .numvec(params$timing)
  if (!is.null(timing) && length(timing) != k) {
    stop("timing must have one entry per analysis (or be left blank for equal spacing)")
  }
  test_type <- if (sided >= 2L) 2L else 1L
  sfu <- .td_spending(spend)

  d <- gsDesign::gsDesign(
    k = k, test.type = test_type, alpha = alpha, beta = beta,
    delta = delta, sfu = sfu, timing = timing
  )

  timing_out <- as.numeric(d$timing)
  upper_z <- as.numeric(d$upper$bound)
  lower_z <- tryCatch(as.numeric(d$lower$bound), error = function(e) NULL)
  if (is.null(lower_z) || length(lower_z) != k) lower_z <- rep(NA_real_, k)
  nominal_p <- if (sided >= 2L) 2 * stats::pnorm(-abs(upper_z)) else stats::pnorm(-upper_z)
  cum_spend <- cumsum(as.numeric(d$upper$spend))
  n_look <- as.numeric(d$n.I)
  fixed_n <- as.numeric(d$n.fix)
  max_n <- n_look[length(n_look)]
  inflation <- if (is.finite(fixed_n) && fixed_n > 0) max_n / fixed_n else NA_real_

  looks <- lapply(seq_len(k), function(i) list(
    look = i,
    timing = timing_out[[i]],
    information = timing_out[[i]],
    upper_z = upper_z[[i]],
    lower_z = lower_z[[i]],
    nominal_p = nominal_p[[i]],
    alpha_spent = cum_spend[[i]],
    n = n_look[[i]]
  ))

  list(
    k = k, alpha = alpha, beta = beta, sided = sided,
    effect = delta, spending = spend,
    bounds = upper_z, lower_bounds = lower_z,
    nominal_p = nominal_p, alpha_spent = cum_spend,
    timing = timing_out, n_look = n_look,
    fixed_n = fixed_n, max_n = max_n, inflation = inflation,
    power = 1 - beta, looks = looks
  )
}

# ── prediction-model sample size (pmsampsize) ───────────────────────────────

trial_pmsampsize <- function(params) {
  .need("pmsampsize")
  type <- as.character(params$type %||% "b")
  args <- list(
    type = type,
    parameters = as.integer(.num(params$parameters, 20)),
    shrinkage = .num(params$shrinkage, 0.9)
  )
  if (type == "b") {
    prevalence <- .num(params$prevalence, NA_real_)
    if (!is.na(prevalence)) args$prevalence <- prevalence
    csrsq <- .num(params$csrsquared, NA_real_)
    if (!is.na(csrsq)) args$csrsquared <- csrsq
    cstat <- .num(params$cstatistic, NA_real_)
    if (!is.na(cstat)) args$cstatistic <- cstat
  } else if (type == "c") {
    args$rsquared <- .num(params$rsquared, 0.288)
    args$intercept <- .num(params$intercept, 0)
    args$sd <- .num(params$sd, 1)
  } else if (type == "s") {
    csrsq <- .num(params$csrsquared, NA_real_)
    if (!is.na(csrsq)) {
      args$csrsquared <- csrsq
    } else {
      args$nagrsquared <- .num(params$nagrsquared, 0.288)
    }
    args$rate <- .num(params$rate, 0.05)
    args$timepoint <- .num(params$timepoint, 12)
    args$meanfup <- .num(params$meanfup, 12)
  } else {
    stop(sprintf("unknown outcome type: %s", type))
  }

  r <- do.call(pmsampsize::pmsampsize, args)
  grab <- function(nm) {
    v <- r[[nm]]
    if (is.null(v) || length(v) == 0) NA_real_ else as.numeric(v[[1]])
  }
  list(
    type = type,
    sample_size = grab("sample_size"),
    events = grab("events"),
    parameters = grab("parameters"),
    shrinkage = grab("shrinkage"),
    epp = grab("epp"),
    rsquared = if (!is.null(r$rsquared)) grab("rsquared") else NA_real_
  )
}

# ── cluster / stepped-wedge power (WebPower) ────────────────────────────────

trial_crt_power <- function(params) {
  .need("WebPower")
  solve_for <- as.character(params$solve_for %||% "power")
  J <- .num(params$cluster_size, NA_real_)
  f <- .num(params$effect, NA_real_)
  icc <- .num(params$icc, 0.05)
  alpha <- .num(params$alpha, 0.05)
  if (is.na(J) || J < 2) stop("cluster size (subjects per cluster) must be >= 2")
  if (is.na(f) || f <= 0) stop("effect size (f) must be positive")

  if (solve_for == "n") {
    power <- .num(params$power, 0.8)
    r <- WebPower::wp.crt2arm(n = NULL, J = J, f = f, icc = icc,
                              power = power, alpha = alpha,
                              interval = c(2, 10000))
    n <- as.numeric(r$n)
  } else {
    n <- .num(params$n_clusters, 20)
    r <- WebPower::wp.crt2arm(n = n, J = J, f = f, icc = icc,
                              power = NULL, alpha = alpha)
    n <- as.numeric(r$n)
  }
  design_effect <- 1 + (J - 1) * icc
  list(
    solve_for = if (solve_for == "n") "n" else "power",
    n_clusters = n,
    cluster_size = J,
    effect = f,
    icc = icc,
    alpha = alpha,
    power = as.numeric(r$power),
    design_effect = design_effect,
    total_n = 2 * n * J,
    effective_n = (2 * n * J) / design_effect
  )
}

# ── order effects / group-sequential cross-check (rpact) ────────────────────

trial_rpact_design <- function(params) {
  .need("rpact")
  k <- as.integer(.num(params$k, 3L))
  alpha <- .num(params$alpha, 0.025)
  beta <- .num(params$beta, 0.1)
  sided <- as.integer(.num(params$sided, 1L))
  info <- .numvec(params$timing)
  if (is.null(info) || length(info) != k) info <- seq_len(k) / k
  type_of_design <- switch(tolower(as.character(params$spending %||% "of")),
                           "pocock" = "asP", "of" = "asOF", "asOF")
  d <- rpact::getDesignGroupSequential(
    kMax = k, alpha = alpha, beta = beta, sided = sided,
    informationRates = info, typeOfDesign = type_of_design
  )
  ch <- rpact::getDesignCharacteristics(d)
  list(
    k = k, sided = sided, alpha = alpha, beta = beta,
    information_rates = as.numeric(d$informationRates),
    critical_values = as.numeric(d$criticalValues),
    stage_levels = as.numeric(d$stageLevels),
    inflation_factor = as.numeric(ch$inflationFactor)
  )
}

# ── action registration ─────────────────────────────────────────────────────

.register_actions(list(
  gs_design = trial_gs_design,
  pmsampsize = trial_pmsampsize,
  crt_power = trial_crt_power,
  rpact_design = trial_rpact_design
))
