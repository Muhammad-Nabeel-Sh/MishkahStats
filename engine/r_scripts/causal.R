# Mishkah Stats — causal inference handlers.
#
# Packages: MatchIt, WeightIt, cobalt, mediation, causalweight, dagitty,
# estimatr, survey, sandwich. Shared helpers live in dispatch.R.
#
# Roles: treatment (single, binary), outcome (single), covariates (multi),
# mediator (single), group (single), time (single).

.causal_treat <- function(params) {
  t <- .role_names(params, "treatment")
  if (!length(t)) stop("a treatment / exposure variable is required")
  t[[1]]
}
.causal_outcome <- function(params) {
  o <- .role_names(params, "outcome")
  if (!length(o)) stop("an outcome variable is required")
  o[[1]]
}
.causal_covs <- function(params) .role_names(params, "covariates")

# Tidy an estimatr::lm_robust fit (its $coefficients is a plain vector, so use broom).
.tidy_lmrobust <- function(fit) {
  td <- tryCatch(broom::tidy(fit, conf.int = TRUE), error = function(e) NULL)
  if (is.null(td)) return(list())
  lapply(seq_len(nrow(td)), function(i) list(
    term = as.character(td$term[i]), estimate = .safe(td$estimate[i]),
    se = .safe(td$std.error[i]), t = .safe(td$statistic[i]), p = .safe(td$p.value[i]),
    ci_low = .safe(td$conf.low[i]), ci_high = .safe(td$conf.high[i])
  ))
}

# ── propensity-score matching (MatchIt) + balance (cobalt) ──────────────────

.cobalt_balance <- function(obj, map) {
  b <- tryCatch(cobalt::bal.tab(obj, un = TRUE), error = function(e) NULL)
  if (is.null(b) || is.null(b$Balance)) return(list())
  bal <- as.data.frame(b$Balance)
  rows <- lapply(seq_len(nrow(bal)), function(i) list(
    covariate = .restore_names(rownames(bal)[i], map),
    smd_before = .safe(bal[["Diff.Un"]][i]),
    smd_after = .safe(bal[["Diff.Adj"]][i]),
    vr_before = .safe(bal[["V.Ratio.Un"]][i]),
    vr_after = .safe(bal[["V.Ratio.Adj"]][i])
  ))
  rows
}

causal_ps_match <- function(params) {
  .need("MatchIt")
  treat <- .causal_treat(params)
  outcome <- .causal_outcome(params)
  covs <- .causal_covs(params)
  if (!length(covs)) stop("select at least one covariate")
  method <- params[["method"]] %||% "nearest"
  ratio <- as.integer(.num(params[["ratio"]], 1))
  estimand <- params[["estimand"]] %||% "ATT"
  caliper <- params[["caliper"]]
  df <- .frame_of(params, unique(c(treat, outcome, covs)))
  # MatchIt and cobalt read names back out of the formula unquoted, so they only see internal names.
  map <- .internal_names(names(df))
  names(df) <- map[names(df)]
  args <- list(formula = .mk_formula(map[[treat]], unname(map[covs])), data = df, method = method,
               distance = params[["distance"]] %||% "glm", estimand = estimand)
  if (identical(method, "nearest")) args$ratio <- ratio
  if (!is.null(caliper) && !identical(caliper, "") && !is.na(suppressWarnings(as.numeric(caliper)))) {
    args$caliper <- as.numeric(caliper)
  }
  m <- .with_names_in_errors(map, do.call(MatchIt::matchit, args))
  md <- MatchIt::match.data(m)
  effect <- tryCatch(
    estimatr::lm_robust(.mk_formula(map[[outcome]], map[[treat]]), data = md, weights = weights),
    error = function(e) NULL
  )
  coefs <- if (!is.null(effect)) .tidy_lmrobust(effect) else list()
  coefs <- lapply(coefs, function(row) { row$term <- .restore_names(row$term, map); row })
  list(
    balance = .cobalt_balance(m, map),
    coefficients = coefs,
    n_total = nrow(df), n_matched = nrow(md),
    method = method, estimand = estimand, ratio = ratio
  )
}

# ── propensity-score weighting (WeightIt) + balance ─────────────────────────

causal_ps_weight <- function(params) {
  .need("WeightIt")
  treat <- .causal_treat(params)
  outcome <- .causal_outcome(params)
  covs <- .causal_covs(params)
  if (!length(covs)) stop("select at least one covariate")
  estimand <- params[["estimand"]] %||% "ATE"
  method <- params[["method"]] %||% "glm"
  stabilize <- isTRUE(params[["stabilize"]])
  df <- .frame_of(params, unique(c(treat, outcome, covs)))
  # WeightIt and cobalt read names back out of the formula unquoted, so they only see internal names.
  map <- .internal_names(names(df))
  names(df) <- map[names(df)]
  w <- .with_names_in_errors(map, WeightIt::weightit(
    .mk_formula(map[[treat]], unname(map[covs])), data = df, method = method,
    estimand = estimand, stabilize = stabilize
  ))
  df$.w <- w$weights
  effect <- tryCatch(
    estimatr::lm_robust(.mk_formula(map[[outcome]], map[[treat]]), data = df, weights = .w),
    error = function(e) NULL
  )
  coefs <- if (!is.null(effect)) .tidy_lmrobust(effect) else list()
  coefs <- lapply(coefs, function(row) { row$term <- .restore_names(row$term, map); row })
  list(
    balance = .cobalt_balance(w, map),
    coefficients = coefs,
    estimand = estimand, method = method, n = nrow(df),
    ess = tryCatch(sum(w$weights)^2 / sum(w$weights^2), error = function(e) NA_real_)
  )
}

# ── doubly-robust AIPW (manual influence-function estimator) ────────────────

causal_aipw <- function(params) {
  treat <- .causal_treat(params)
  outcome <- .causal_outcome(params)
  covs <- .causal_covs(params)
  if (!length(covs)) stop("select at least one covariate")
  outcome_type <- params[["outcome_type"]] %||% "continuous"
  trim <- .num(params[["trim"]], 0.01)
  df <- .frame_of(params, unique(c(treat, outcome, covs)))
  t <- as.numeric(df[[treat]])
  y <- as.numeric(df[[outcome]])
  X <- df[, covs, drop = FALSE]
  d <- data.frame(y = y, t = t, X, check.names = FALSE)

  gfit <- stats::glm(stats::as.formula(paste("t ~", paste(.bq(covs), collapse = " + "))),
                     data = d, family = stats::binomial(), control = .glm_control("binomial"))
  g <- stats::fitted(gfit)
  g <- pmin(pmax(g, trim), 1 - trim)
  fam <- if (identical(outcome_type, "binary")) stats::binomial() else stats::gaussian()
  m1 <- stats::glm(stats::as.formula(paste("y ~", paste(.bq(covs), collapse = " + "))),
                   data = d, subset = t == 1, family = fam, control = .glm_control("outcome"))
  m0 <- stats::glm(stats::as.formula(paste("y ~", paste(.bq(covs), collapse = " + "))),
                   data = d, subset = t == 0, family = fam, control = .glm_control("outcome"))
  m1p <- stats::predict(m1, newdata = d, type = "response")
  m0p <- stats::predict(m0, newdata = d, type = "response")
  psi <- (m1p - m0p) + t * (y - m1p) / g - (1 - t) * (y - m0p) / (1 - g)
  ate <- mean(psi)
  se <- stats::sd(psi) / sqrt(length(psi))
  z <- ate / se
  list(
    ate = ate, se = se, ci_low = ate - 1.96 * se, ci_high = ate + 1.96 * se,
    z = z, p = 2 * stats::pnorm(-abs(z)),
    outcome_type = outcome_type, trim = trim, n = length(psi)
  )
}

# ── causal mediation (mediation) ────────────────────────────────────────────

causal_mediation <- function(params) {
  .need("mediation")
  treat <- .causal_treat(params)
  outcome <- .causal_outcome(params)
  mediator <- .role_names(params, "mediator")
  if (!length(mediator)) stop("a mediator variable is required")
  mediator <- mediator[[1]]
  covs <- .causal_covs(params)
  boot <- as.integer(.num(params[["boot"]], 500))
  df <- .frame_of(params, unique(c(treat, outcome, mediator, covs)))
  rhs_cov <- if (length(covs)) paste(" +", paste(.bq(covs), collapse = " + ")) else ""
  med_form <- stats::as.formula(sprintf("%s ~ %s%s", .bq(mediator), .bq(treat), rhs_cov))
  out_form <- stats::as.formula(sprintf("%s ~ %s + %s%s", .bq(outcome), .bq(treat), .bq(mediator), rhs_cov))
  med_fit <- do.call(stats::lm, list(formula = med_form, data = df))
  out_fit <- do.call(stats::lm, list(formula = out_form, data = df))
  med <- mediation::mediate(med_fit, out_fit, treat = treat, mediator = mediator,
                            boot = boot > 0, sims = max(boot, 1))
  ci_lo <- function(ci) if (is.null(ci) || length(ci) < 1) NA_real_ else .safe(ci[[1]])
  ci_hi <- function(ci) if (is.null(ci) || length(ci) < 2) NA_real_ else .safe(ci[[2]])
  mrow <- function(label, est, ci, p) list(effect = label, estimate = .safe(est),
                                           ci_low = ci_lo(ci), ci_high = ci_hi(ci), p = .safe(p))
  rows <- list(
    mrow("ACME", med$d.avg, med$d.avg.ci, med$d.avg.p),
    mrow("ADE", med$z.avg, med$z.avg.ci, med$z.avg.p),
    mrow("Total effect", med$tau.coef, med$tau.ci, med$tau.p),
    mrow("Proportion mediated", med$n.avg, med$n.avg.ci, med$n.avg.p)
  )
  list(effects = rows, n = nrow(df), boot = boot,
       prop_mediated = .safe(med$n.avg))
}

# ── difference-in-differences ───────────────────────────────────────────────

causal_did <- function(params) {
  .need("estimatr")
  outcome <- .causal_outcome(params)
  group <- .role_names(params, "group")
  time <- .role_names(params, "time")
  if (!length(group) || !length(time)) stop("provide a group and a time (pre/post) variable")
  group <- group[[1]]; time <- time[[1]]
  covs <- .causal_covs(params)
  df <- .frame_of(params, unique(c(outcome, group, time, covs)))
  rhs <- sprintf("%s * %s", .bq(group), .bq(time))
  if (length(covs)) rhs <- paste(rhs, "+", paste(.bq(covs), collapse = " + "))
  fit <- estimatr::lm_robust(stats::as.formula(sprintf("%s ~ %s", .bq(outcome), rhs)), data = df)
  rows <- .tidy_lmrobust(fit)
  did_row <- Filter(function(r) grepl(":", r$term), rows)
  did <- if (length(did_row)) did_row[[1]] else NULL
  list(coefficients = rows, n = nrow(df),
       did_term = if (!is.null(did)) did$term else NA_character_,
       did_estimate = if (!is.null(did)) did$estimate else NA_real_,
       did_p = if (!is.null(did)) did$p else NA_real_)
}

# ── DAG adjustment sets (dagitty) ───────────────────────────────────────────

causal_dag <- function(params) {
  .need("dagitty")
  dag <- params[["dag"]]
  if (is.null(dag) || !nzchar(trimws(paste(unlist(dag), collapse = " ")))) {
    stop("provide a DAG in dagitty syntax, e.g. 'dag { X -> Y; Z -> X; Z -> Y }'")
  }
  dag <- paste(unlist(dag), collapse = "\n")
  exposure <- params[["exposure"]] %||% "X"
  outcome <- params[["outcome"]] %||% "Y"
  g <- dagitty::dagitty(dag)
  sets <- dagitty::adjustmentSets(g, exposure = exposure, outcome = outcome)
  # unname(): a named list would arrive as an object keyed "1", "2", ...
  set_list <- unname(lapply(sets, function(s) as.list(as.character(s))))
  pp <- tryCatch(dagitty::paths(g, exposure, outcome), error = function(e) NULL)
  list(
    adjustment_sets = set_list,
    n_sets = length(set_list),
    exposure = exposure, outcome = outcome,
    paths = if (is.null(pp)) list() else as.list(as.character(pp$paths[pp$open])),
    closed_paths = if (is.null(pp)) list() else as.list(as.character(pp$paths[!pp$open]))
  )
}

.register_actions(list(
  ps_match = causal_ps_match,
  ps_weight = causal_ps_weight,
  aipw = causal_aipw,
  mediation = causal_mediation,
  did = causal_did,
  dag = causal_dag
))
