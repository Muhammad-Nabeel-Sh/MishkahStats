# Mishkah Stats — inter-rater agreement / reliability handlers.
#
# Packages: irrCAC (Brennan-Prediger, Bangdiwala, Gwet AC1), irr (ICC),
# psych (ICC cross-check).
#
# Input conventions (registered via r_runner.make_r_test):
#   * multi-rater columns arrive as a ``raters`` multi-role: the selected
#     columns are materialised in ``params[["data"]]`` and their names in
#     ``params[["roles"]][["raters"]]`` (use .role_names(params, "raters")).
#   * option fields arrive as top-level params (use .num / params$<opt>).
#
# ``.agreement_matrix`` builds the subjects x raters numeric matrix every
# handler consumes; incomplete subjects are dropped so the coefficients see a
# rectangular design.

.agreement_matrix <- function(params, role = "raters", min_raters = 2) {
  cols <- .role_names(params, role)
  if (length(cols) < min_raters) {
    stop(sprintf("select at least %d rater columns", min_raters))
  }
  df <- .frame_of(params, cols)
  if (!ncol(df)) stop("could not read the selected rater columns")
  df <- as.data.frame(lapply(df, function(x) suppressWarnings(as.numeric(x))),
                      check.names = FALSE, stringsAsFactors = FALSE)
  ok <- stats::complete.cases(df)
  df <- df[ok, , drop = FALSE]
  if (nrow(df) < 3) stop("need at least 3 complete subjects (rows) across the raters")
  m <- as.matrix(df)
  if (ncol(m) < min_raters) stop("need at least two raters with data")
  m
}

.agreement_categ <- function(m) {
  cats <- sort(unique(as.vector(m)))
  cats[is.finite(cats)]
}

# irrCAC weight argument: either the literal "unweighted" or a q x q matrix.
.agreement_weights <- function(cats, weights) {
  if (is.null(weights) || !nzchar(weights) || weights == "unweighted") {
    return("unweighted")
  }
  if (length(cats) < 2) return("unweighted")
  switch(weights,
    linear = irrCAC::linear.weights(cats),
    ordinal = irrCAC::ordinal.weights(cats),
    quadratic = irrCAC::quadratic.weights(cats),
    "unweighted")
}

# "(-0.147,0.147)" -> c(-0.147, 0.147)
.parse_ci <- function(s) {
  if (is.null(s) || !length(s) || !nzchar(s)) return(c(NA_real_, NA_real_))
  nums <- suppressWarnings(as.numeric(strsplit(gsub("[()]", "", s), ",")[[1]]))
  if (length(nums) < 2) c(NA_real_, NA_real_) else nums[1:2]
}

# Flatten an irrCAC ``est`` data.frame row into a plain list.
.est_row <- function(est, n = NA_real_) {
  ci <- .parse_ci(est$conf.int)
  cf <- .safe(est$coeff.val); se <- .safe(est$coeff.se)
  # irrCAC reports 1 - pt(coeff/se, n - 1): one-sided, and 0 once it underflows.
  p2 <- if (is.finite(cf) && is.finite(se) && se > 0 && is.finite(n))
    2 * stats::pt(-abs(cf / se), n - 1) else .safe(est$p.value)
  list(
    coeff = cf, se = se,
    ci_low = ci[1], ci_high = ci[2], p = p2,
    pa = .safe(est$pa), pe = .safe(est$pe),
    w_name = as.character(est$w.name), n_obs = .safe(est$tot.obs)
  )
}

# ── 1. Brennan-Prediger coefficient ─────────────────────────────────────────

brennan_prediger <- function(params) {
  .need("irrCAC")
  m <- .agreement_matrix(params)
  wname <- params[["weights"]] %||% "unweighted"
  w <- .agreement_weights(.agreement_categ(m), wname)
  conflev <- .num(params[["conflev"]], 0.95)
  bp <- irrCAC::bp.coeff.raw(m, weights = w, conflev = conflev)
  c(.est_row(bp$est, nrow(m)), list(
    method = "Brennan-Prediger (irrCAC::bp.coeff.raw)",
    weights = wname, conflev = conflev,
    n_subjects = nrow(m), n_raters = ncol(m)
  ))
}

# ── 2. Bangdiwala's B (agreement chart) ─────────────────────────────────────
#
# For two raters irrCAC::bangdiwala.table() takes the square contingency table
# and returns B with an analytic CI.  For 3+ raters the package has no
# multi-rater entry point, so B is computed from the pooled agreement chart:
#     B = sum_k q_k^2 / sum_k p_k^2
# with p_k the pooled marginal category proportion and q_k the mean over rater
# pairs of the joint proportion for category k.  This reduces to the irrCAC
# formula when the two raters share marginals.  A subject-level bootstrap gives
# the CI / SE.

.multi_bangdiwala <- function(m) {
  n <- nrow(m); k <- ncol(m)
  cats <- .agreement_categ(m); q <- length(cats)
  idx <- matrix(match(as.vector(m), cats), nrow = n, ncol = k)
  p_k <- as.numeric(table(factor(as.vector(idx), levels = seq_len(q)))) / (n * k)
  q_k <- numeric(q); npair <- 0
  for (a in seq_len(k)) for (b in seq_len(k)) {
    if (a < b) {
      npair <- npair + 1
      same <- idx[, a] == idx[, b]
      for (c in seq_len(q)) q_k[c] <- q_k[c] + sum(same & idx[, a] == c) / n
    }
  }
  if (npair > 0) q_k <- q_k / npair
  list(B = sum(q_k^2) / sum(p_k^2), p_k = p_k, q_k = q_k, cats = cats)
}

bangdiwala_b <- function(params) {
  .need("irrCAC")
  m <- .agreement_matrix(params)
  conflev <- .num(params[["conflev"]], 0.95)
  k <- ncol(m)

  if (k == 2) {
    tab <- table(m[, 1], m[, 2])
    b <- irrCAC::bangdiwala.table(tab, conflev = conflev)
    ci <- .parse_ci(b$coeff.ci)
    return(list(
      coeff = .safe(b$coeff.val), se = .safe(b$coeff.se),
      ci_low = ci[1], ci_high = ci[2],
      p = suppressWarnings(as.numeric(b$coeff.pval)),
      method = "Bangdiwala's B (irrCAC::bangdiwala.table)",
      custom = FALSE, conflev = conflev,
      n_subjects = nrow(m), n_raters = k, pairwise = list()
    ))
  }

  core <- .multi_bangdiwala(m)
  n <- nrow(m); B <- core$B
  Bb <- 2000L
  set.seed(20240517)
  boots <- numeric(Bb)
  for (b in seq_len(Bb)) {
    rows <- sample.int(n, n, replace = TRUE)
    boots[b] <- .multi_bangdiwala(m[rows, , drop = FALSE])$B
  }
  se <- stats::sd(boots)
  ci <- stats::quantile(boots, c((1 - conflev) / 2, 1 - (1 - conflev) / 2),
                        names = FALSE)
  p <- if (is.finite(se) && se > 0) 2 * (1 - stats::pnorm(abs(B / se))) else NA_real_

  # Pairwise B for transparency (each pair via the library).
  pairwise <- list()
  for (a in seq_len(k)) for (b in seq_len(k)) {
    if (a < b) {
      pb <- tryCatch(
        irrCAC::bangdiwala.table(table(m[, a], m[, b]), conflev = conflev),
        error = function(e) NULL)
      if (!is.null(pb)) {
        pairwise[[length(pairwise) + 1]] <- list(
          pair = paste(colnames(m)[a], colnames(m)[b], sep = " / "),
          value = .safe(pb$coeff.val))
      }
    }
  }

  list(
    coeff = B, se = se, ci_low = ci[1], ci_high = ci[2], p = p,
    method = "Bangdiwala's B (multi-rater agreement chart)",
    custom = TRUE, conflev = conflev, n_subjects = n, n_raters = k,
    pairwise = pairwise
  )
}

# ── 3. Gwet's AC2 (weighted agreement) ──────────────────────────────────────
#
# AC2 is Gwet's AC1 with agreement weights (Gwet 2014, ch. 4; irrCAC computes it
# as gwet.ac1.raw(weights = ...)). Computed here for full precision:
#     AC2 = (Pa - Pe) / (1 - Pe)
#     Pa  = mean_i (1/(r(r-1))) sum_{j != l} w(c_ij, c_il)
#     Pe  = T_w / (q(q-1)) sum_k pi_k (1 - pi_k),   T_w = sum of all weights
# The CI/SE come from a subject-level bootstrap.

.gwet_ac2_idx <- function(idx, W, q) {
  n <- nrow(idx); r <- ncol(idx)
  a_i <- numeric(n)
  for (i in seq_len(n)) {
    ci <- idx[i, ]; s <- 0
    for (j in seq_len(r)) for (l in seq_len(r)) {
      if (j != l) s <- s + W[ci[j], ci[l]]
    }
    a_i[i] <- s / (r * (r - 1))
  }
  Pa <- mean(a_i)
  nk <- as.numeric(table(factor(as.vector(idx), levels = seq_len(q))))
  pi_k <- nk / (n * r)
  Pe <- sum(W) / (q * (q - 1)) * sum(pi_k * (1 - pi_k))
  list(AC2 = (Pa - Pe) / (1 - Pe), Pa = Pa, Pe = Pe)
}

gwet_ac2 <- function(params) {
  .need("irrCAC")
  m <- .agreement_matrix(params)
  weights <- params[["weights"]] %||% "quadratic"
  conflev <- .num(params[["conflev"]], 0.95)
  n_boot <- as.integer(.num(params[["n_boot"]], 2000))
  if (n_boot < 100) n_boot <- 2000L

  cats <- .agreement_categ(m); q <- length(cats)
  if (q < 2) stop("Gwet's AC2 needs at least two rating categories")
  idx <- matrix(match(as.vector(m), cats), nrow = nrow(m), ncol = ncol(m))
  d <- abs(outer(cats, cats, "-")) / (q - 1)
  W <- if (identical(weights, "linear")) 1 - d else 1 - d^2

  core <- .gwet_ac2_idx(idx, W, q)
  n <- nrow(m)
  set.seed(20240517)
  boots <- numeric(n_boot)
  for (b in seq_len(n_boot)) {
    rows <- sample.int(n, n, replace = TRUE)
    boots[b] <- .gwet_ac2_idx(idx[rows, , drop = FALSE], W, q)$AC2
  }
  se <- stats::sd(boots)
  ci <- stats::quantile(boots, c((1 - conflev) / 2, 1 - (1 - conflev) / 2),
                        names = FALSE)
  p <- if (is.finite(se) && se > 0) {
    2 * stats::pnorm(-abs(core$AC2 / se))
  } else NA_real_

  # AC1 for comparison (irrCAC only ships AC1).
  ac1 <- tryCatch(irrCAC::gwet.ac1.raw(m), error = function(e) NULL)
  list(
    coeff = core$AC2, pa = core$Pa, pe = core$Pe, se = se,
    ci_low = ci[1], ci_high = ci[2], p = p,
    ac1 = if (!is.null(ac1)) .safe(ac1$est$coeff.val) else NA_real_,
    weights = weights, conflev = conflev,
    method = "Gwet's AC2 (weighted AC1)",
    custom = TRUE, n_subjects = n, n_raters = ncol(m)
  )
}

# ── 4. Average-measures ICC: ICC(1,k), ICC(2,k), ICC(3,k) ───────────────────

icc_average <- function(params) {
  .need("irr")
  m <- .agreement_matrix(params)
  conflev <- .num(params[["conflev"]], 0.95)
  forms <- list(
    list(label = "ICC(1,k) — one-way random, average",
         model = "oneway", type = "consistency"),
    list(label = "ICC(2,k) — two-way random, average (agreement)",
         model = "twoway", type = "agreement"),
    list(label = "ICC(3,k) — two-way mixed, average (consistency)",
         model = "twoway", type = "consistency")
  )
  out <- list()
  for (f in forms) {
    r <- suppressWarnings(irr::icc(m, model = f$model, type = f$type,
                                   unit = "average", conf.level = conflev))
    out[[length(out) + 1]] <- list(
      label = f$label, model = f$model, type = f$type,
      value = .safe(r$value), ci_low = .safe(r$lbound),
      ci_high = .safe(r$ubound), p = .safe(r$p.value),
      f = .safe(r$Fvalue), df1 = .safe(r$df1), df2 = .safe(r$df2)
    )
  }

  # psych::ICC cross-check (ICC1..ICC3k); optional — needs lme4.
  psy <- tryCatch({
    p <- suppressMessages(psych::ICC(m))
    res <- p$results
    lapply(seq_len(nrow(res)), function(i) list(
      type = as.character(res$type[i]), value = .safe(res$ICC[i]),
      ci_low = .safe(res[["lower bound"]][i]),
      ci_high = .safe(res[["upper bound"]][i]), p = .safe(res$p[i])
    ))
  }, error = function(e) NULL)

  list(icc = out, psych = psy, conflev = conflev,
       n_subjects = nrow(m), n_raters = ncol(m))
}

.register_actions(list(
  brennan_prediger = brennan_prediger,
  bangdiwala_b = bangdiwala_b,
  gwet_ac2 = gwet_ac2,
  icc_average = icc_average
))
