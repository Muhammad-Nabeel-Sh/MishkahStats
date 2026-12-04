#!/usr/bin/env Rscript
# Regenerate engine/tests_auto/power_reference_values.json.
#
# Run from the repository root with the bundled R:
#   engine/r/win-x64/bin/Rscript.exe scripts/generate_power_reference.R
#
# The committed `reference` values are continuous calculations from the R
# packages (or the stated closed-form derivation).  `n_total` applies the
# design rounding used by the calculator: whole subjects, balanced groups,
# balanced cells, or two equal arms.  The JSON is still tested without R; this
# script is the reproducible provenance path for the committed fixture.

suppressPackageStartupMessages({
  library(WebPower)
  library(TOSTER)
  library(exact2x2)
  library(pROC)
  library(jsonlite)
})

args <- commandArgs(trailingOnly = TRUE)
out_path <- if (length(args) >= 1) args[[1]] else {
  file.path("engine", "tests_auto", "power_reference_values.json")
}

wp_version <- as.character(packageVersion("WebPower"))
toster_version <- as.character(packageVersion("TOSTER"))
exact2x2_version <- as.character(packageVersion("exact2x2"))
proc_version <- as.character(packageVersion("pROC"))
r_version <- paste(R.version$major, R.version$minor, sep = ".")

ceil <- function(x) as.integer(ceiling(x - 1e-12))
round_up_group <- function(total, groups) groups * ceil(total / groups)
round_up_two_arms <- function(total) 2L * ceil(total / 2)

# Exact central two-sided binomial rejection region, matching the calculator's
# normal-free exact path (not the likelihood-order p-value used by binom.test).
exact_binom_power <- function(n, p0, p1, alpha = 0.05) {
  a2 <- alpha / 2
  k_lo <- qbinom(a2, n, p0) - 1
  k_hi <- qbinom(1 - a2, n, p0)
  if (k_hi <= k_lo) return(0)
  pbinom(k_lo, n, p1) + (1 - pbinom(k_hi - 1, n, p1))
}

exact_binom_n <- function(p0, p1, alpha = 0.05, power = 0.8) {
  for (n in 3:10000) {
    if (exact_binom_power(n, p0, p1, alpha) >= power) return(as.integer(n))
  }
  stop("exact binomial N not found")
}

# Noncentral-F power for a balanced one-way design cell count.
f_power <- function(n_total, df1, df2, ncp, alpha = 0.05) {
  if (df2 <= 0 || ncp <= 0) return(0)
  pf(qf(1 - alpha, df1, df2), df1, df2, ncp = ncp, lower.tail = FALSE)
}

solve_ncp_f_n <- function(df1, df2_fn, ncp_fn, power, lower_bound, upper = 1e6) {
  f <- function(n) f_power(n, df1, df2_fn(n), ncp_fn(n)) - power
  uniroot(f, c(lower_bound, upper), tol = 1e-8)$root
}

# ── one-sample / two-sample t and proportions ─────────────────────────────
one_mean_ref <- wp.t(type = "one.sample", d = 0.5, power = 0.8)$n
paired_ref <- wp.t(type = "paired", d = 0.5, power = 0.8)$n
two_means_ref <- 2 * wp.t(type = "two.sample", d = 0.5, power = 0.8)$n
h_prop <- 2 * asin(sqrt(0.65)) - 2 * asin(sqrt(0.5))
one_prop_ref <- wp.prop(type = "1p", h = h_prop, power = 0.8)$n
two_prop_ref <- 2 * wp.prop(type = "2p", h = h_prop, power = 0.8)$n

# ── ANOVA, correlation, regression, repeated measures ─────────────────────
anova_ref <- wp.anova(f = 0.25, k = 3, power = 0.8)$n
correlation_ref <- wp.correlation(r = 0.3, power = 0.8)$n
regression_ref <- wp.regression(f2 = 0.1 / 0.9, p1 = 3, power = 0.8)$n
mixed_ref <- wp.rmanova(ng = 2, nm = 3, f = 0.25, power = 0.8, type = 2)$n

# ── survival and one-sided designs ─────────────────────────────────────────
z_two <- qnorm(1 - 0.05 / 2) + qnorm(0.8)
logrank_events <- 4 * z_two^2 / (log(1.5))^2
logrank_ref <- logrank_events / 0.5
cox_events <- z_two^2 / (log(1.5)^2 * 1^2 * (1 - 0.2))
cox_ref <- cox_events / 0.5
parametric_ref <- 4 * z_two^2 / (log(0.7))^2 / 0.5
noninf_ref <- 4 * ((qnorm(0.95) + qnorm(0.8)) / 0.5)^2

# Mann-Whitney (Noether/ARE) and Kruskal-Wallis (ANOVA / ARE).
mw_p <- 0.65
mw_are <- 0.86
mw_ref <- (4 * z_two^2) / (12 * (mw_p - 0.5)^2 * mw_are)
kruskal_ref <- anova_ref / 0.955

# ── exact designs ──────────────────────────────────────────────────────────
tost_ref <- 2 * power_t_TOST(power = 0.8, eqb = 0.5, sd = 1,
                             alpha = 0.05, type = "two.sample")$n
binomial_n <- exact_binom_n(0.5, 0.65)
fisher_fit <- suppressWarnings(exact2x2::ss2x2(
  p0 = 0.5, p1 = 0.3, power = 0.8, sig.level = 0.05,
  alternative = "two.sided"))
fisher_ref <- fisher_fit$n0 + fisher_fit$n1

# pROC's Obuchowski one-ROC-curve power calculation (kappa = controls/cases).
roc_fit <- pROC::power.roc.test(
  auc = 0.75, power = 0.8, kappa = 1, sig.level = 0.05)
roc_ref <- roc_fit$ncases + roc_fit$ncontrols

# Two-way ANOVA focus A: rows=3, cols=2, f_a=.25, df1=2, df2=N-6.
twoway_ref <- solve_ncp_f_n(
  df1 = 2, df2_fn = function(n) n - 6,
  ncp_fn = function(n) 0.25^2 * n, power = 0.8, lower_bound = 8)

# Polynomial regression: degree 2, df1=1, df2=N-3, ncp=f^2*N.
polynomial_ref <- solve_ncp_f_n(
  df1 = 1, df2_fn = function(n) n - 3,
  ncp_fn = function(n) 0.25^2 * n, power = 0.8, lower_bound = 4)

# Permutation test uses the two-sample t reference at d=.5.
permutation_ref <- two_means_ref

cases <- list(
  list(
    id = "one_mean", mode = "A Priori",
    params = list(effect_size = 0.5, alpha = 0.05, power = 0.8,
                  alternative = "two-sided"),
    n_total = ceil(one_mean_ref), reference = one_mean_ref,
    source = sprintf("WebPower %s::wp.t(type='one.sample', d=0.5, power=0.8)", wp_version)
  ),
  list(
    id = "paired", mode = "A Priori",
    params = list(effect_size = 0.5, alpha = 0.05, power = 0.8,
                  alternative = "two-sided"),
    n_total = ceil(paired_ref), reference = paired_ref,
    source = sprintf("WebPower %s::wp.t(type='paired', d=0.5, power=0.8)", wp_version)
  ),
  list(
    id = "two_means", mode = "A Priori",
    params = list(effect_size = 0.5, alpha = 0.05, power = 0.8,
                  alternative = "two-sided", ratio = 1),
    n_total = round_up_two_arms(two_means_ref), reference = two_means_ref,
    source = sprintf("WebPower %s::wp.t(type='two.sample', d=0.5, power=0.8)", wp_version)
  ),
  list(
    id = "one_prop", mode = "A Priori",
    params = list(prop_null = 0.5, prop_alt = 0.65, alpha = 0.05,
                  power = 0.8, alternative = "two-sided"),
    n_total = ceil(one_prop_ref), reference = one_prop_ref,
    source = sprintf("WebPower %s::wp.prop(type='1p', h=2*asin(sqrt(.65))-2*asin(sqrt(.5)))", wp_version)
  ),
  list(
    id = "two_prop", mode = "A Priori",
    params = list(prop1 = 0.5, prop2 = 0.65, alpha = 0.05, power = 0.8,
                  alternative = "two-sided", ratio = 1),
    n_total = round_up_two_arms(two_prop_ref), reference = two_prop_ref,
    source = sprintf("WebPower %s::wp.prop(type='2p', h=2*asin(sqrt(.65))-2*asin(sqrt(.5)))", wp_version)
  ),
  list(
    id = "anova", mode = "A Priori",
    params = list(effect_size = 0.25, k_groups = 3, alpha = 0.05,
                  power = 0.8),
    n_total = round_up_group(anova_ref, 3), reference = anova_ref,
    source = sprintf("WebPower %s::wp.anova(f=0.25, k=3, power=0.8); balanced 3 groups", wp_version)
  ),
  list(
    id = "correlation", mode = "A Priori",
    params = list(effect_size = 0.3, alpha = 0.05, power = 0.8,
                  alternative = "two-sided"),
    n_total = ceil(correlation_ref), reference = correlation_ref,
    source = sprintf("WebPower %s::wp.correlation(r=0.3, power=0.8)", wp_version)
  ),
  list(
    id = "regression", mode = "A Priori",
    params = list(effect_size = 0.1, k_predictors = 3, alpha = 0.05,
                  power = 0.8, alternative = "two-sided"),
    n_total = ceil(regression_ref), reference = regression_ref,
    source = sprintf("WebPower %s::wp.regression(f2=0.1/0.9, p1=3, power=0.8)", wp_version)
  ),
  list(
    id = "logrank", mode = "A Priori",
    params = list(hr = 1.5, event_fraction = 0.5, ratio = 1,
                  alpha = 0.05, power = 0.8),
    n_total = ceil(logrank_ref), reference = logrank_ref,
    source = "Schoenfeld formula: events=4*(z_.975+z_.8)^2/log(1.5)^2; N=events/0.5"
  ),
  list(
    id = "cox", mode = "A Priori",
    params = list(hr = 1.5, k = 3, sd_x = 1, r2_x = 0.2,
                  event_rate = 0.5, alpha = 0.05, power = 0.8),
    n_total = ceil(cox_ref), reference = cox_ref,
    source = "Schoenfeld formula with sd_x=1 and R2_x=0.2; N=events/0.5"
  ),
  list(
    id = "equiv", mode = "A Priori",
    params = list(param_type = "Mean", margin = 0.5, expected_diff = 0,
                  sd = 1, ratio = 1, alpha = 0.05, power = 0.8),
    n_total = round_up_two_arms(tost_ref), reference = tost_ref,
    source = sprintf("TOSTER %s::power_t_TOST; continuous total %.5f, integer 70/group=140", toster_version, tost_ref)
  ),
  list(
    id = "binomial", mode = "A Priori",
    params = list(p0 = 0.5, p1 = 0.65, alpha = 0.05, power = 0.8,
                  alternative = "two-sided"),
    n_total = binomial_n, reference = binomial_n,
    source = "Exact central two-sided binomial enumeration"
  ),
  list(
    id = "mannwhitney", mode = "A Priori",
    params = list(effect_size = 0.65, are = 0.86, alpha = 0.05,
                  power = 0.8, alternative = "two-sided"),
    n_total = round_up_two_arms(mw_ref), reference = mw_ref,
    source = "Noether/ARE: n=4*(z_.975+z_.8)^2/(12*(p-0.5)^2*ARE)"
  ),
  list(
    id = "kruskal", mode = "A Priori",
    params = list(effect_size = 0.25, k_groups = 3, are = 0.955,
                  alpha = 0.05, power = 0.8),
    n_total = round_up_group(kruskal_ref, 3), reference = kruskal_ref,
    source = "ANOVA total / ARE"
  ),
  list(
    id = "twoway_anova", mode = "A Priori",
    params = list(f_a = 0.25, f_b = 0.25, f_ab = 0.1, rows = 3,
                  cols = 2, focus = "A", alpha = 0.05, power = 0.8),
    n_total = round_up_group(twoway_ref, 6), reference = twoway_ref,
    source = "Noncentral F, df1=2, df2=N-6; balanced 6 cells"
  ),
  list(
    id = "non_inferiority", mode = "A Priori",
    params = list(effect_size = 0.5, sd = 1, alpha = 0.05, power = 0.8),
    n_total = round_up_two_arms(noninf_ref), reference = noninf_ref,
    source = "n per group=2*((z_.95+z_.8)*sd/margin)^2; total=2n"
  ),
  list(
    id = "mixed_anova", mode = "A Priori",
    params = list(effect_size = 0.25, n_groups = 2, n_time = 3,
                  alpha = 0.05, power = 0.8),
    n_total = ceil(mixed_ref), reference = mixed_ref,
    source = sprintf("WebPower %s::wp.rmanova(type=2, ng=2, nm=3, f=0.25)", wp_version)
  ),
  list(
    id = "polynomial_regression", mode = "A Priori",
    params = list(effect_size = 0.25, degree = 2, alpha = 0.05,
                  power = 0.8),
    n_total = ceil(polynomial_ref), reference = polynomial_ref,
    source = "Noncentral F, df1=1, df2=N-3, ncp=f^2*N"
  ),
  list(
    id = "parametric_survival", mode = "A Priori",
    params = list(hazard_ratio = 0.7, event_rate = 0.5, alpha = 0.05,
                  power = 0.8),
    n_total = ceil(parametric_ref), reference = parametric_ref,
    source = "Schoenfeld events=4*(z_.975+z_.8)^2/log(0.7)^2; N=events/0.5"
  ),
  list(
    id = "permutation_test", mode = "A Priori",
    params = list(effect_size = 0.5, alpha = 0.05, power = 0.8),
    n_total = round_up_two_arms(permutation_ref), reference = permutation_ref,
    source = "Two-sample t approximation, balanced 2 arms"
  ),
  list(
    id = "fisher", mode = "A Priori",
    params = list(p1 = 0.5, p2 = 0.3, ratio = 1, method = "Exact (two-sided)",
                  alpha = 0.05, power = 0.8),
    n_total = fisher_ref, reference = fisher_ref,
    source = sprintf("exact2x2 %s::ss2x2(p0=.5, p1=.3, power=.8); n0=%d n1=%d",
                     exact2x2_version, fisher_fit$n0, fisher_fit$n1)
  ),
  list(
    id = "roc_auc", mode = "A Priori",
    params = list(auc = 0.75, null_auc = 0.5, ratio = 1,
                  alpha = 0.05, power = 0.8),
    n_total = round_up_two_arms(roc_ref), reference = roc_ref,
    source = sprintf("pROC %s::power.roc.test(auc=.75, power=.8, kappa=1); Obuchowski variance", proc_version)
  )
)

# Fixed precision keeps the committed JSON byte-stable across platforms; the
# surrounding tests use tolerances, not last-digit equality.
cases <- lapply(cases, function(case) {
  if (!is.null(case$reference)) case$reference <- round(case$reference, 6)
  case
})

fixture <- list(
  `_comment` = paste0(
    "Power-reference fixture regenerated by scripts/generate_power_reference.R ",
    "with R ", r_version, ". `reference` is the continuous R/closed-form value; ",
    "`n_total` applies the calculator's design rounding. `tolerance` is the ",
    "permitted absolute difference from the calculator's reported N."
  ),
  cases = cases
)

dir.create(dirname(out_path), recursive = TRUE, showWarnings = FALSE)
json_text <- jsonlite::toJSON(fixture, auto_unbox = TRUE, pretty = TRUE,
                              digits = NA)
# writeBin avoids platform-specific CRLF conversion, so the committed fixture
# is byte-stable across Windows, Linux and macOS CI.
writeBin(charToRaw(paste0(json_text, "\n")), out_path)
cat("Wrote", length(cases), "cases to", out_path, "\n")
