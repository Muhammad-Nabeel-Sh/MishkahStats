# Mishkah Stats — classical categorical tests migrated from Python to R.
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

.cat_scalar <- function(x) {
  v <- suppressWarnings(as.numeric(unlist(x, use.names = FALSE)))
  if (length(v)) v[[1]] else NA_real_
}

# Expected proportions typed as "a=9, b=3" (by category) or "9, 3, 3, 1" (in the
# categories' order); any positive weights, rescaled to sum to 1.
.gof_props <- function(spec, cats) {
  spec <- trimws(as.character(spec %||% ""))
  if (!nzchar(spec)) return(NULL)
  parts <- trimws(strsplit(spec, "[,;]")[[1]])
  parts <- parts[nzchar(parts)]
  if (all(grepl("=", parts, fixed = TRUE))) {
    keys <- trimws(sub("=.*$", "", parts)); vals <- suppressWarnings(as.numeric(sub("^[^=]*=", "", parts)))
    miss <- setdiff(cats, keys)
    if (length(miss)) stop(paste0("no expected proportion for: ", paste(miss, collapse = ", ")))
    w <- vals[match(cats, keys)]
  } else {
    w <- suppressWarnings(as.numeric(parts))
    if (length(w) != length(cats))
      stop(sprintf("give %d expected proportions (one per category: %s)", length(cats), paste(cats, collapse = ", ")))
  }
  if (any(!is.finite(w)) || any(w <= 0)) stop("expected proportions must be positive numbers")
  w / sum(w)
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
    n <- sum(obs); k <- length(obs)
    prob <- .gof_props(params[["expected"]], names(tab))
    ch <- if (is.null(prob)) stats::chisq.test(obs) else stats::chisq.test(obs, p = prob)
    list(categories = names(tab), observed = obs,
         expected = if (is.null(prob)) rep(n / k, k) else n * prob,
         custom_expected = !is.null(prob),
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
    correct <- !identical(tolower(as.character(params[["correction"]] %||% "yes")), "no")
    ch <- stats::mcnemar.test(tab, correct = correct)
    b <- as.numeric(tab[1, 2]); cc <- as.numeric(tab[2, 1])
    list(row_labels = rownames(tab), col_labels = colnames(tab),
         table = .cat_rows(tab), chi2 = unname(ch$statistic), p_value = ch$p.value,
         b = b, cc = cc,
         odds_ratio = if (cc > 0) b / cc else Inf,
         correct = correct,
         method = if (correct) "R stats::mcnemar.test (continuity-corrected)" else "R stats::mcnemar.test (uncorrected)")
  },

  # ── Fisher's exact ─────────────────────────────────────────────────────────
  fisher_exact_test = function(params) {
    tab <- .cat_table(params, c("col1", "col2"))
    if (!identical(dim(tab), c(2L, 2L))) stop("Fisher's exact test needs a 2x2 table")
    tails <- .classical_chr(params[["tails"]], "two")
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
  },

  # ── one-sample proportion ──────────────────────────────────────────────────
  one_sample_proportion = function(params) {
    v <- .vec(params, "dv")
    if (is.null(v)) stop("select a variable")
    v <- as.character(v[!is.na(v)]); n <- length(v)
    if (n < 5) stop("need at least 5 observations")
    p0 <- .num(params[["p0"]], 0.5)
    if (p0 <= 0 || p0 >= 1) stop("p0 must be between 0 and 1")
    lv <- unique(v)
    success <- .classical_chr(params[["success"]], NULL)
    sv <- if (!is.null(success) && success %in% lv) success else lv[[1]]
    k <- sum(v == sv)
    tails <- .classical_chr(params[["tails"]], "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    bt <- stats::binom.test(k, n, p0, alternative = alt)
    p_hat <- k / n; se <- sqrt(p0 * (1 - p0) / n); z <- (p_hat - p0) / se
    zc <- stats::qnorm(0.975); se_hat <- sqrt(p_hat * (1 - p_hat) / n)
    list(success = sv, k = k, n = n, p_hat = p_hat, p0 = p0, z = z,
         p_value = bt$p.value, ci_low = p_hat - zc * se_hat,
         ci_high = p_hat + zc * se_hat,
         method = "R stats::binom.test (one-sample proportion)")
  },

  # ── two-sample proportion ──────────────────────────────────────────────────
  two_sample_proportion = function(params) {
    dv <- .vec(params, "dv"); g <- .vec(params, "group")
    if (is.null(dv) || is.null(g)) stop("select a variable and a grouping variable")
    d <- data.frame(y = as.character(dv), g = as.character(g))
    d <- d[stats::complete.cases(d), , drop = FALSE]
    lv <- unique(d$g)
    if (length(lv) < 2) stop("grouping variable needs at least two levels")
    req1 <- .classical_chr(params[["group1"]], NULL); req2 <- .classical_chr(params[["group2"]], NULL)
    g1 <- if (!is.null(req1) && req1 %in% lv) req1 else lv[[1]]
    g2 <- if (!is.null(req2) && req2 %in% lv && req2 != g1) req2 else lv[lv != g1][[1]]
    ylv <- unique(d$y)
    success <- .classical_chr(params[["success"]], NULL)
    sv <- if (!is.null(success) && success %in% ylv) success else ylv[[1]]
    s1 <- sum(d$y[d$g == g1] == sv); n1 <- sum(d$g == g1)
    s2 <- sum(d$y[d$g == g2] == sv); n2 <- sum(d$g == g2)
    if (n1 < 5 || n2 < 5) stop("each group needs at least 5 observations")
    p1 <- s1 / n1; p2 <- s2 / n2
    pt <- stats::prop.test(c(s1, s2), c(n1, n2), correct = FALSE)
    list(group1 = g1, group2 = g2, success = sv, s1 = s1, n1 = n1, p1 = p1,
         s2 = s2, n2 = n2, p2 = p2, diff = p1 - p2,
         z = sqrt(unname(pt$statistic)) * sign(p1 - p2), p_value = pt$p.value,
         ci_low = pt$conf.int[[1]], ci_high = pt$conf.int[[2]],
         method = "R stats::prop.test (two-sample proportion)")
  },

  # ── G-test goodness-of-fit ─────────────────────────────────────────────────
  g_test_gof = function(params) {
    .need("DescTools")
    v <- .vec(params, "dv"); v <- as.character(v[!is.na(v)])
    tab <- table(factor(v))
    obs <- as.numeric(tab)
    if (length(obs) < 2) stop("G-test needs at least 2 categories")
    g <- DescTools::GTest(obs)
    list(categories = names(tab), observed = obs,
         expected = as.numeric(g$expected), g = unname(g$statistic),
         df = unname(g$parameter), p_value = g$p.value,
         method = "R DescTools::GTest")
  },

  # ── Cochran's Q ────────────────────────────────────────────────────────────
  cochrans_q = function(params) {
    .need("DescTools")
    vars <- .role_names(params, "variables")
    if (length(vars) < 2) stop("Cochran's Q needs at least 2 binary columns")
    d <- .frame_of(params, vars)
    d <- d[stats::complete.cases(d), , drop = FALSE]
    m <- as.matrix(d)
    if (nrow(m) < 3) stop("need at least 3 complete subjects")
    if (!all(m %in% c(0, 1))) stop("Cochran's Q requires binary (0/1) columns")
    q <- DescTools::CochranQTest(m)
    pairs <- list()
    for (i in seq_len(ncol(m) - 1)) for (j in (i + 1):ncol(m)) {
      pairs[[length(pairs) + 1]] <- list(i = i - 1, j = j - 1,
        b = sum(m[, i] == 1 & m[, j] == 0), c = sum(m[, i] == 0 & m[, j] == 1))
    }
    list(variables = vars, means = as.numeric(colMeans(m)), pairs = pairs,
         q = .cat_scalar(q$statistic), df = .cat_scalar(q$parameter),
         p_value = .cat_scalar(q$p.value), n = nrow(m), k = ncol(m),
         method = "R DescTools::CochranQTest")
  },

  # ── Stuart-Maxwell ─────────────────────────────────────────────────────────
  stuart_maxwell = function(params) {
    .need("DescTools")
    tab <- .cat_table(params, c("col1", "col2"))
    if (nrow(tab) != ncol(tab) || nrow(tab) < 3) {
      stop("Stuart-Maxwell needs a square table with at least 3 categories")
    }
    sm <- DescTools::StuartMaxwellTest(tab)
    list(labels = rownames(tab), table = .cat_rows(tab),
         chi2 = .cat_scalar(sm$statistic), df = .cat_scalar(sm$parameter),
         p_value = .cat_scalar(sm$p.value), k = nrow(tab), n = sum(tab),
         row_marg = as.numeric(rowSums(tab)), col_marg = as.numeric(colSums(tab)),
         method = "R DescTools::StuartMaxwellTest")
  },

  # ── Barnard's exact test ───────────────────────────────────────────────────
  barnard_exact_test = function(params) {
    .need("Barnard")
    tab <- .cat_table(params, c("col1", "col2"))
    if (!identical(dim(tab), c(2L, 2L))) stop("Barnard's test needs a 2x2 table")
    tails <- .classical_chr(params[["tails"]], "two")
    bt <- Barnard::barnard.test(as.numeric(tab[1, 1]), as.numeric(tab[1, 2]),
                                as.numeric(tab[2, 1]), as.numeric(tab[2, 2]))
    pv <- as.numeric(bt$p.value)
    p <- if (tails == "two") pv[[length(pv)]] else pv[[1]]
    n1 <- sum(tab[1, ]); n2 <- sum(tab[2, ])
    p1 <- as.numeric(tab[1, 1]) / n1; p2 <- as.numeric(tab[2, 1]) / n2
    pp <- (tab[1, 1] + tab[2, 1]) / (n1 + n2)
    se <- sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2))
    list(row_labels = rownames(tab), col_labels = colnames(tab),
         table = .cat_rows(tab), statistic = (p1 - p2) / se, p_value = p,
         p1 = p1, p2 = p2, n1 = n1, n2 = n2,
         s1 = as.numeric(tab[1, 1]), s2 = as.numeric(tab[2, 1]),
         method = "R Barnard::barnard.test")
  },

  # ── Boschloo's exact test ──────────────────────────────────────────────────
  boschloo_exact_test = function(params) {
    .need("exact2x2")
    tab <- .cat_table(params, c("col1", "col2"))
    if (!identical(dim(tab), c(2L, 2L))) stop("Boschloo's test needs a 2x2 table")
    tails <- .classical_chr(params[["tails"]], "two")
    alt <- switch(tails, greater = "greater", less = "less", "two.sided")
    bz <- exact2x2::boschloo(as.numeric(tab[1, 1]), sum(tab[1, ]),
                             as.numeric(tab[2, 1]), sum(tab[2, ]), alternative = alt)
    n1 <- sum(tab[1, ]); n2 <- sum(tab[2, ])
    list(row_labels = rownames(tab), col_labels = colnames(tab),
         table = .cat_rows(tab), p_value = as.numeric(bz$p.value),
         p1 = as.numeric(tab[1, 1]) / n1, p2 = as.numeric(tab[2, 1]) / n2,
         n1 = n1, n2 = n2, s1 = as.numeric(tab[1, 1]), s2 = as.numeric(tab[2, 1]),
         method = "R exact2x2::boschloo")
  }
))
