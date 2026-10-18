# Statistics Desktop — classical categorical tests migrated from Python to R.
# Mirrors the original Python block output; numbers from stats::chisq.test /
# mcnemar.test / fisher.test / mantelhaen.test. Registered via r_migration.

# Contingency table from role columns (factor-coerced, complete cases).
.cat_table <- function(params, roles) {
  cols <- lapply(roles, function(r) .vec(params, r))
  if (any(vapply(cols, is.null, logical(1)))) stop("select both variables")
  ok <- Reduce(`&`, lapply(cols, function(v) !is.na(v)))
  cols <- lapply(cols, function(v) factor(as.character(v[ok])))
  do.call(table, cols)
}

.cat_rows <- function(tab) {
  lapply(seq_len(nrow(tab)), function(i) as.numeric(tab[i, ]))
}

.register_actions(list(

  # ── chi-square goodness-of-fit ─────────────────────────────────────────────
  chi_square_gof = function(params) {
    v <- .vec(params, "dv")
    if (is.null(v)) stop("select a variable")
    v <- v[!is.na(v)]
    tab <- table(factor(as.character(v)))
    obs <- as.numeric(tab)
    if (length(obs) < 2) stop("need at least 2 categories")
    ch <- stats::chisq.test(obs)
    n <- sum(obs); k <- length(obs)
    list(categories = names(tab), observed = obs, expected = rep(n / k, k),
         chi2 = unname(ch$statistic), df = k - 1, p_value = ch$p.value,
         cramer_v = sqrt(unname(ch$statistic) / (n * (k - 1))),
         method = "R stats::chisq.test (GOF)")
  },

  # ── chi-square 2x2 (Yates) ─────────────────────────────────────────────────
  chi_square_2x2 = function(params) {
    tab <- .cat_table(params, c("col1", "col2"))
    if (!identical(dim(tab), c(2L, 2L))) stop("this test needs a 2x2 table")
    ch <- stats::chisq.test(tab)
    n <- sum(tab)
    list(row_labels = rownames(tab), col_labels = colnames(tab),
         table = .cat_rows(tab), expected = .cat_rows(ch$expected),
         chi2 = unname(ch$statistic), df = unname(ch$parameter), p_value = ch$p.value,
         effect = sqrt(unname(ch$statistic) / n),
         method = "R stats::chisq.test (2x2, Yates)")
  },

  # ── chi-square test of independence (r x c) ────────────────────────────────
  chi_square_independence = function(params) {
    tab <- .cat_table(params, c("col1", "col2"))
    if (nrow(tab) < 2 || ncol(tab) < 2) stop("each variable needs at least 2 categories")
    ch <- stats::chisq.test(tab, correct = FALSE)
    n <- sum(tab); kmin <- min(nrow(tab) - 1, ncol(tab) - 1)
    list(row_labels = rownames(tab), col_labels = colnames(tab),
         table = .cat_rows(tab), expected = .cat_rows(ch$expected),
         chi2 = unname(ch$statistic), df = unname(ch$parameter), p_value = ch$p.value,
         cramer_v = sqrt(unname(ch$statistic) / (n * kmin)),
         method = "R stats::chisq.test (independence)")
  },

  # ── McNemar ────────────────────────────────────────────────────────────────
  mcnemar_test = function(params) {
    tab <- .cat_table(params, c("col1", "col2"))
    if (!identical(dim(tab), c(2L, 2L))) stop("McNemar's test needs a 2x2 table")
    ch <- stats::mcnemar.test(tab, correct = TRUE)
    b <- as.numeric(tab[1, 2]); cc <- as.numeric(tab[2, 1])
    list(row_labels = rownames(tab), col_labels = colnames(tab),
         table = .cat_rows(tab), chi2 = unname(ch$statistic), p_value = ch$p.value,
         b = b, cc = cc,
         odds_ratio = if (cc > 0) b / cc else Inf,
         method = "R stats::mcnemar.test (continuity-corrected)")
  },

  # ── Fisher's exact ─────────────────────────────────────────────────────────
  fisher_exact_test = function(params) {
    tab <- .cat_table(params, c("col1", "col2"))
    if (!identical(dim(tab), c(2L, 2L))) stop("Fisher's exact test needs a 2x2 table")
    tails <- .classical_chr(params$tails, "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    ft <- stats::fisher.test(tab, alternative = alt)
    a <- as.numeric(tab[1, 1]); b <- as.numeric(tab[1, 2])
    cc <- as.numeric(tab[2, 1]); d <- as.numeric(tab[2, 2])
    or_sample <- (a * d) / (b * cc)
    se <- sqrt(sum(1 / tab[tab > 0]))
    list(row_labels = rownames(tab), col_labels = colnames(tab),
         table = .cat_rows(tab), odds_ratio = or_sample,
         ci_low = exp(log(or_sample) - 1.96 * se),
         ci_high = exp(log(or_sample) + 1.96 * se),
         p_value = ft$p.value,
         method = "R stats::fisher.test (sample OR + Woolf CI)")
  },

  # ── Cochran-Mantel-Haenszel ────────────────────────────────────────────────
  cmh_test = function(params) {
    outcome <- .vec(params, "outcome"); exposure <- .vec(params, "exposure")
    strata <- .vec(params, "strata")
    if (is.null(outcome) || is.null(exposure) || is.null(strata)) {
      stop("select outcome, exposure and strata")
    }
    d <- data.frame(o = as.character(outcome), e = as.character(exposure),
                    s = as.character(strata))
    d <- d[stats::complete.cases(d), , drop = FALSE]
    lv <- unique(d$s)
    if (length(lv) < 2) stop("CMH needs at least 2 strata")
    rows <- list()
    for (s in lv) {
      ds <- d[d$s == s, ]
      t <- table(factor(ds$e), factor(ds$o))
      if (!identical(dim(t), c(2L, 2L))) {
        stop("each stratum must yield a 2x2 table (binary exposure and outcome)")
      }
      or_s <- if (t[1, 2] * t[2, 1] > 0) (t[1, 1] * t[2, 2]) / (t[1, 2] * t[2, 1]) else Inf
      rows[[length(rows) + 1]] <- list(stratum = s, a = as.numeric(t[1, 1]),
        b = as.numeric(t[1, 2]), c = as.numeric(t[2, 1]), d = as.numeric(t[2, 2]),
        or = or_s)
    }
    tab3 <- table(factor(d$e), factor(d$o), factor(d$s))
    mh <- stats::mantelhaen.test(tab3, correct = FALSE)
    list(strata = rows,
         chi2 = unname(mh$statistic), p_value = mh$p.value,
         common_or = unname(mh$estimate),
         ci_low = mh$conf.int[[1]], ci_high = mh$conf.int[[2]],
         k = length(lv),
         method = "R stats::mantelhaen.test (CMH)")
  }
))
