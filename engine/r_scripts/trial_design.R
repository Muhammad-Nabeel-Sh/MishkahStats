# Mishkah Stats - trial design handlers (Phase R7).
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
  k <- as.integer(.num(params[["k"]], 3L))
  if (k < 2L || k > 10L) stop("number of analyses (k) must be between 2 and 10")
  alpha <- .num(params[["alpha"]], 0.025)
  beta <- .num(params[["beta"]], 0.1)
  sided <- as.integer(.num(params[["sided"]], 1L))
  delta <- .num(params[["effect"]], 0.2)
  spend <- as.character(params[["spending"]] %||% "OF")
  timing <- .numvec(params[["timing"]])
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
  type <- as.character(params[["type"]] %||% "b")
  args <- list(
    type = type,
    parameters = as.integer(.num(params[["parameters"]], 20)),
    shrinkage = .num(params[["shrinkage"]], 0.9)
  )
  if (type == "b") {
    prevalence <- .num(params[["prevalence"]], NA_real_)
    if (!is.na(prevalence)) args$prevalence <- prevalence
    csrsq <- .num(params[["csrsquared"]], NA_real_)
    if (!is.na(csrsq)) args$csrsquared <- csrsq
    cstat <- .num(params[["cstatistic"]], NA_real_)
    if (!is.na(cstat)) args$cstatistic <- cstat
  } else if (type == "c") {
    args$rsquared <- .num(params[["rsquared"]], 0.288)
    args$intercept <- .num(params[["intercept"]], 0)
    args$sd <- .num(params[["sd"]], 1)
  } else if (type == "s") {
    csrsq <- .num(params[["csrsquared"]], NA_real_)
    if (!is.na(csrsq)) {
      args$csrsquared <- csrsq
    } else {
      args$nagrsquared <- .num(params[["nagrsquared"]], 0.288)
    }
    args$rate <- .num(params[["rate"]], 0.05)
    args$timepoint <- .num(params[["timepoint"]], 12)
    args$meanfup <- .num(params[["meanfup"]], 12)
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
  solve_for <- as.character(params[["solve_for"]] %||% "power")
  J <- .num(params[["cluster_size"]], NA_real_)
  f <- .num(params[["effect"]], NA_real_)
  icc <- .num(params[["icc"]], 0.05)
  alpha <- .num(params[["alpha"]], 0.05)
  if (is.na(J) || J < 2) stop("cluster size (subjects per cluster) must be >= 2")
  if (is.na(f) || f <= 0) stop("effect size (f) must be positive")

  if (solve_for == "n") {
    power <- .num(params[["power"]], 0.8)
    r <- WebPower::wp.crt2arm(n = NULL, J = J, f = f, icc = icc,
                              power = power, alpha = alpha,
                              interval = c(2, 10000))
    n <- as.numeric(r$n)
  } else {
    n <- .num(params[["n_clusters"]], 20)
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
  k <- as.integer(.num(params[["k"]], 3L))
  alpha <- .num(params[["alpha"]], 0.025)
  beta <- .num(params[["beta"]], 0.1)
  sided <- as.integer(.num(params[["sided"]], 1L))
  info <- .numvec(params[["timing"]])
  if (is.null(info) || length(info) != k) info <- seq_len(k) / k
  type_of_design <- switch(tolower(as.character(params[["spending"]] %||% "of")),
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

# ── simulation-based power for mixed models (simr) ──────────────────────────

trial_mixed_power <- function(params) {
  .need("lme4")
  .need("simr")
  n_clusters <- max(2L, as.integer(.num(params[["n_clusters"]], 30L)))
  cluster_size <- max(2L, as.integer(.num(params[["cluster_size"]], 10L)))
  effect <- .num(params[["effect"]], 0.3)
  icc <- min(0.95, max(0, .num(params[["icc"]], 0.2)))
  family <- as.character(params[["family"]] %||% "gaussian")
  nsim <- max(10L, as.integer(.num(params[["nsim"]], 100L)))
  alpha <- .num(params[["alpha"]], 0.05)
  seed <- as.integer(.num(params[["seed"]], 20261009L))

  set.seed(seed)
  total <- n_clusters * cluster_size
  cluster <- rep(seq_len(n_clusters), each = cluster_size)
  x <- stats::rnorm(total)
  tau <- sqrt(icc / max(1e-6, 1 - icc))
  u <- stats::rnorm(n_clusters, 0, tau)
  eta <- effect * x + u[cluster]

  if (family == "binomial") {
    y <- stats::rbinom(total, 1, stats::plogis(eta))
  } else if (family == "poisson") {
    y <- stats::rpois(total, exp(eta))
  } else {
    y <- eta + stats::rnorm(total)
  }
  dat <- data.frame(y = y, x = x, cluster = factor(cluster))

  fit <- if (family == "binomial") {
    suppressMessages(lme4::glmer(y ~ x + (1 | cluster),
                                 data = dat, family = stats::binomial))
  } else if (family == "poisson") {
    suppressMessages(lme4::glmer(y ~ x + (1 | cluster),
                                 data = dat, family = stats::poisson))
  } else {
    suppressMessages(lme4::lmer(y ~ x + (1 | cluster), data = dat))
  }

  ps <- suppressMessages(
    simr::powerSim(fit, simr::fixed("x", "z"), nsim = nsim,
                   alpha = alpha, seed = seed))
  pvals <- suppressWarnings(as.numeric(ps$pval))
  pvals <- pvals[!is.na(pvals)]
  n_ok <- length(pvals)
  if (n_ok == 0) stop("simulation produced no valid p-values")
  p <- mean(pvals < alpha)
  ci <- tryCatch(
    stats::binom.test(sum(pvals < alpha), n_ok)$conf.int,
    error = function(e) c(NA_real_, NA_real_))
  list(
    family = family, power = p,
    ci_low = as.numeric(ci[[1]]), ci_high = as.numeric(ci[[2]]),
    nsim = nsim, n_valid = n_ok, n_clusters = n_clusters,
    cluster_size = cluster_size, effect = effect, icc = icc,
    total_n = total, alpha = alpha
  )
}

# ── stepped-wedge cluster design power (swdpwr) ─────────────────────────────

.sw_design <- function(K) {
  periods <- K + 1L
  design <- matrix(0L, K, periods)
  for (i in seq_len(K)) if (i + 1L <= periods) design[i, (i + 1L):periods] <- 1L
  design
}

trial_stepped_wedge <- function(params) {
  .need("swdpwr")
  K <- max(3L, as.integer(.num(params[["K"]], 8L)))
  family <- as.character(params[["family"]] %||% "binomial")
  type <- as.character(params[["type"]] %||% "cross-sectional")
  start <- .num(params[["meanresponse_start"]], 0.3)
  end0 <- .num(params[["meanresponse_end0"]], start)
  effect <- .num(params[["effect"]], NA_real_)
  end1 <- .num(params[["meanresponse_end1"]], NA_real_)
  type1 <- .num(params[["typeIerror"]], 0.05)
  design <- .sw_design(K)

  base_args <- list(
    K = K, design = design, family = family, model = "conditional",
    link = "identity", type = type,
    meanresponse_start = start, meanresponse_end0 = end0,
    typeIerror = type1
  )
  if (!is.na(effect)) {
    base_args$effectsize_beta <- effect
  } else if (!is.na(end1)) {
    base_args$meanresponse_end1 <- end1
  } else {
    stop("provide either an effect size (beta) or meanresponse_end1")
  }
  r <- do.call(swdpwr::swdpower, base_args)
  list(
    K = K, periods = K + 1L, family = family, type = type,
    power = as.numeric(r$Power), effect = effect, end1 = end1,
    meanresponse_start = start, typeIerror = type1
  )
}

# ── structural-equation / mediation power (WebPower) ────────────────────────

trial_sem_power <- function(params) {
  .need("WebPower")
  solve_for <- as.character(params[["solve_for"]] %||% "power")
  df <- .num(params[["df"]], 20)
  rmsea0 <- .num(params[["rmsea0"]], 0.05)
  rmsea1 <- .num(params[["rmsea1"]], 0.08)
  type <- as.character(params[["type"]] %||% "close")
  alpha <- .num(params[["alpha"]], 0.05)
  if (solve_for == "n") {
    r <- WebPower::wp.sem.rmsea(n = NULL, df = df, rmsea0 = rmsea0,
                                rmsea1 = rmsea1,
                                power = .num(params[["power"]], 0.8),
                                alpha = alpha, type = type)
  } else {
    r <- WebPower::wp.sem.rmsea(n = .num(params[["n"]], 200), df = df,
                                rmsea0 = rmsea0, rmsea1 = rmsea1,
                                power = NULL, alpha = alpha, type = type)
  }
  list(solve_for = solve_for, n = as.numeric(r$n), df = df,
       rmsea0 = rmsea0, rmsea1 = rmsea1, power = as.numeric(r$power),
       alpha = alpha, type = type)
}

trial_mediation_power <- function(params) {
  .need("WebPower")
  solve_for <- as.character(params[["solve_for"]] %||% "power")
  a <- .num(params[["a"]], 0.5)
  b <- .num(params[["b"]], 0.5)
  alpha <- .num(params[["alpha"]], 0.05)
  if (solve_for == "n") {
    r <- WebPower::wp.mediation(n = NULL, power = .num(params[["power"]], 0.8),
                                a = a, b = b, alpha = alpha)
  } else {
    r <- WebPower::wp.mediation(n = .num(params[["n"]], 100), power = NULL,
                                a = a, b = b, alpha = alpha)
  }
  list(solve_for = solve_for, n = as.numeric(r$n), power = as.numeric(r$power),
       a = a, b = b, alpha = alpha,
       indirect_effect = a * b)
}

# ── external-validation sample size (pmvalsampsize, binary outcome) ─────────

trial_pmvalsampsize <- function(params) {
  .need("pmvalsampsize")
  args <- list(
    type = "b",
    prevalence = .num(params[["prevalence"]], 0.1),
    cstatistic = .num(params[["cstatistic"]], 0.75),
    oe = .num(params[["oe"]], 1), oeciwidth = .num(params[["oeciwidth"]], 0.2),
    cslope = .num(params[["cslope"]], 1), csciwidth = .num(params[["csciwidth"]], 0.2),
    cstatciwidth = .num(params[["cstatciwidth"]], 0.1),
    simobs = as.integer(.num(params[["simobs"]], 1e6)), seed = 123456
  )
  lp <- as.character(params[["lp"]] %||% "normal")
  if (lp == "normal") {
    args$lpnormal <- c(.num(params[["lp_mean"]], -2), .num(params[["lp_sd"]], 1.5))
  } else if (lp == "beta") {
    args$lpbeta <- c(.num(params[["lp_a"]], 1), .num(params[["lp_b"]], 9))
  } else {
    stop(sprintf("unknown linear-predictor distribution: %s", lp))
  }
  thr <- .num(params[["threshold"]], NA_real_)
  if (!is.na(thr) && thr > 0) {
    args$threshold <- thr
    args$sensitivity <- .num(params[["sensitivity"]], NA_real_)
    args$specificity <- .num(params[["specificity"]], NA_real_)
    args$nbciwidth <- .num(params[["nbciwidth"]], 0.2)
  }
  out <- utils::capture.output(r <- do.call(pmvalsampsize::pmvalsampsize, args))
  tab <- r$results_table
  rows <- lapply(seq_len(nrow(tab)), function(i) list(
    criterion = rownames(tab)[i], n = as.numeric(tab[i, 1]), perf = as.numeric(tab[i, 2]),
    se = as.numeric(tab[i, 3]), width = as.numeric(tab[i, 4])))
  list(sample_size = as.numeric(r$sample_size), events = as.numeric(r$events),
       prevalence = args$prevalence, criteria = rows, lp = lp,
       messages = paste(out[nzchar(trimws(out))], collapse = "\n"))
}

# ── action registration ─────────────────────────────────────────────────────

.register_actions(list(
  gs_design = trial_gs_design,
  pmsampsize = trial_pmsampsize,
  pmvalsampsize = trial_pmvalsampsize,
  crt_power = trial_crt_power,
  rpact_design = trial_rpact_design,
  mixed_power = trial_mixed_power,
  stepped_wedge = trial_stepped_wedge,
  sem_power = trial_sem_power,
  mediation_power = trial_mediation_power
))
