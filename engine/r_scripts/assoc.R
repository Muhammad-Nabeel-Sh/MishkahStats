# Mishkah Stats — ordinal association / stratified categorical handlers.
#
# Ordinal association (DescTools):
#   goodman_kruskal_gamma  Goodman-Kruskal gamma (two ordinal columns)
#   somers_d               Somers' D, direction = row / column
#   kendall_tau_c          Kendall's tau-c (Stuart's tau-c)
#   yule_q / yule_y        Yule's Q / Y from a 2x2 table
#
# Paired / stratified categorical:
#   bhapkar                Bhapkar test (marginal homogeneity, square table)
#   lehmacher              Lehmacher test (per-category marginal homogeneity)
#   woolf                  Woolf test (homogeneity of odds ratios over strata)
#   exact_rxc              Exact test (Exact::exact.test for 2x2; Fisher network algorithm for r x c)
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params[["data"]][[role]] (use .vec(params, role))
#   * option fields arrive as top-level params (use .num / .assoc_chr)

# A scalar string option (JSON scalars arrive wrapped in a length-1 list).
.assoc_chr <- function(x, default) {
  if (is.null(x) || length(x) == 0) return(default)
  if (is.list(x)) x <- x[[1]]
  v <- as.character(x)
  if (length(v) == 0 || is.na(v)) default else v
}

# Pairwise-complete vectors for a two-column test (numeric or ordinal labels).
.assoc_pair <- function(params, role_x = "x", role_y = "y") {
  x <- .vec(params, role_x)
  y <- .vec(params, role_y)
  if (is.null(x) || is.null(y)) stop("select both variables")
  ok <- !is.na(x) & !is.na(y)
  x <- x[ok]
  y <- y[ok]
  if (length(x) < 3) stop("need at least 3 complete pairs")
  list(x = x, y = y)
}

# Build a contingency table from role columns (factor-coerced, complete cases).
.assoc_table <- function(params, roles) {
  cols <- lapply(roles, function(r) .vec(params, r))
  names(cols) <- roles
  if (any(vapply(cols, is.null, logical(1)))) stop("select every variable")
  ok <- Reduce(`&`, lapply(cols, function(v) !is.na(v)))
  cols <- lapply(cols, function(v) factor(v[ok]))
  do.call(table, cols)
}

# Compact, JSON-friendly description of a 2-D table.
.assoc_tab_payload <- function(tab) {
  list(
    row_labels = rownames(tab),
    col_labels = colnames(tab),
    rows = lapply(seq_len(nrow(tab)), function(i) as.numeric(tab[i, ])),
    n = sum(tab)
  )
}

# A 2x2 table exposed as the four cells (a b / c d).
.assoc_2x2 <- function(tab) {
  list(
    row_labels = rownames(tab),
    col_labels = colnames(tab),
    a = as.numeric(tab[1, 1]), b = as.numeric(tab[1, 2]),
    c = as.numeric(tab[2, 1]), d = as.numeric(tab[2, 2]),
    n = sum(tab)
  )
}

.register_actions(list(
  goodman_kruskal_gamma = function(params) {
    .need("DescTools")
    p <- .assoc_pair(params)
    g <- DescTools::GoodmanKruskalGamma(p$x, p$y, conf.level = 0.95)
    list(
      estimate = as.numeric(g[["gamma"]]),
      ci_low = as.numeric(g[["lwr.ci"]]),
      ci_high = as.numeric(g[["upr.ci"]]),
      n = length(p$x),
      conf_level = 0.95,
      method = "Goodman-Kruskal gamma"
    )
  },

  somers_d = function(params) {
    .need("DescTools")
    direction <- .assoc_chr(params[["direction"]], "row")
    if (!(direction %in% c("row", "column"))) direction <- "row"
    p <- .assoc_pair(params)
    s <- DescTools::SomersDelta(p$x, p$y, direction = direction, conf.level = 0.95)
    list(
      estimate = as.numeric(s[["somers"]]),
      ci_low = as.numeric(s[["lwr.ci"]]),
      ci_high = as.numeric(s[["upr.ci"]]),
      direction = direction,
      n = length(p$x),
      conf_level = 0.95,
      method = "Somers' D"
    )
  },

  kendall_tau_c = function(params) {
    .need("DescTools")
    p <- .assoc_pair(params)
    t <- DescTools::StuartTauC(p$x, p$y, conf.level = 0.95)
    list(
      estimate = as.numeric(t[["tauc"]]),
      ci_low = as.numeric(t[["lwr.ci"]]),
      ci_high = as.numeric(t[["upr.ci"]]),
      n = length(p$x),
      conf_level = 0.95,
      method = "Kendall's tau-c (Stuart)"
    )
  },

  yule_q = function(params) {
    .need("DescTools")
    tab <- .assoc_table(params, c("row", "col"))
    if (!identical(dim(tab), c(2L, 2L))) {
      stop("Yule's Q requires a 2x2 table (two binary variables)")
    }
    c(.assoc_2x2(tab), list(
      estimate = as.numeric(DescTools::YuleQ(tab)),
      method = "Yule's Q"
    ))
  },

  yule_y = function(params) {
    .need("DescTools")
    tab <- .assoc_table(params, c("row", "col"))
    if (!identical(dim(tab), c(2L, 2L))) {
      stop("Yule's Y requires a 2x2 table (two binary variables)")
    }
    c(.assoc_2x2(tab), list(
      estimate = as.numeric(DescTools::YuleY(tab)),
      method = "Yule's Y"
    ))
  },

  bhapkar = function(params) {
    .need("DescTools")
    tab <- .assoc_table(params, c("row", "col"))
    if (nrow(tab) != ncol(tab)) {
      stop("Bhapkar's test requires a square table of paired ratings")
    }
    res <- DescTools::BhapkarTest(tab)
    c(.assoc_tab_payload(tab), list(
      statistic = as.numeric(res$statistic),
      df = as.numeric(res$parameter),
      p_value = as.numeric(res$p.value),
      N = as.numeric(res$N),
      method = as.character(res$method)
    ))
  },

  lehmacher = function(params) {
    .need("DescTools")
    tab <- .assoc_table(params, c("row", "col"))
    if (nrow(tab) != ncol(tab)) {
      stop("Lehmacher's test requires a square table of paired ratings")
    }
    res <- DescTools::LehmacherTest(tab)
    list(
      categories = rownames(tab),
      statistic = as.numeric(res$statistic),
      df = as.numeric(res$parameter),
      p_value = as.numeric(res$p.value),
      p_adj = as.numeric(res$p.value.corr),
      n = sum(tab),
      method = as.character(res$method)
    )
  },

  woolf = function(params) {
    .need("DescTools")
    # WoolfTest expects the strata as the LAST dimension of a 2x2xk table.
    tab <- .assoc_table(params, c("row", "col", "strata"))
    if (length(dim(tab)) != 3 || dim(tab)[1] != 2 || dim(tab)[2] != 2) {
      stop("Woolf's test requires two binary variables plus a stratification variable")
    }
    if (dim(tab)[3] < 2) stop("Woolf's test needs at least two strata")
    res <- DescTools::WoolfTest(tab)
    list(
      statistic = as.numeric(res$statistic),
      df = as.numeric(res$parameter),
      p_value = as.numeric(res$p.value),
      odds_ratios = exp(as.numeric(res$observed)),
      pooled_odds = exp(as.numeric(res$expected)),
      strata = as.character(dimnames(tab)[[3]]),
      n = sum(tab),
      method = as.character(res$method)
    )
  },

  exact_rxc = function(params) {
    tab <- .assoc_table(params, c("row", "col"))
    if (!identical(dim(tab), c(2L, 2L))) {
      # r x c: Fisher's exact test (Mehta-Patel network algorithm); a Monte-Carlo
      # p-value only when the exact enumeration does not fit in the workspace.
      res <- tryCatch(stats::fisher.test(tab, workspace = 2e8),
                      error = function(e) NULL)
      mc <- is.null(res)
      if (mc) {
        set.seed(20240601)
        res <- stats::fisher.test(tab, simulate.p.value = TRUE, B = 1e5)
      }
      return(list(
        statistic = NA_real_, statistic_name = "exact",
        p_value = as.numeric(res$p.value),
        rows = nrow(tab), cols = ncol(tab), n = sum(tab),
        table = unclass(tab), row_levels = rownames(tab), col_levels = colnames(tab),
        method = if (mc) "Fisher's exact test (Monte-Carlo p, 100000 tables)"
                 else "Fisher's exact test for r x c tables (network algorithm)"
      ))
    }
    .need("Exact")
    res <- Exact::exact.test(tab, to.plot = FALSE)
    c(.assoc_2x2(tab), list(
      statistic = as.numeric(res$statistic),
      p_value = as.numeric(res$p.value),
      estimate = as.numeric(res$estimate),
      null_value = as.numeric(res$null.value),
      alternative = as.character(res$alternative),
      method = as.character(res$method)
    ))
  },

  zelen_test = function(params) {
    # Zelen's exact test for homogeneity of odds ratios across strata.
    tab <- .assoc_table(params, c("row", "col", "strata"))
    if (length(dim(tab)) != 3 || dim(tab)[1] != 2 || dim(tab)[2] != 2) {
      stop("Zelen's test requires a 2x2 table within each stratum")
    }
    z <- array(as.numeric(tab), dim = dim(tab))
    # Zelen (1971), computed here as NSM3::zelen.test does but with the full
    # p-value (NSM3 prints it rounded to 3 decimals) and a relative tolerance
    # when comparing configuration probabilities. Given every stratum's margins
    # and the total of the a-cells, each configuration of a-cells has
    # probability proportional to the product of hypergeometric terms.
    k <- dim(z)[3]
    n1 <- z[1, 1, ] + z[1, 2, ]
    m1 <- z[1, 1, ] + z[2, 1, ]
    nn <- apply(z, 3, sum)
    lo <- pmax(0, n1 + m1 - nn)
    hi <- pmin(n1, m1)
    total <- sum(z[1, 1, ])
    logp <- function(a) sum(lchoose(n1, a) + lchoose(nn - n1, m1 - a) - lchoose(nn, m1))
    probs <- numeric(0)
    rec <- function(j, a, left) {
      if (j > k) {
        if (left == 0) probs[[length(probs) + 1L]] <<- logp(a)
        return(invisible())
      }
      for (v in lo[j]:hi[j]) if (v <= left) rec(j + 1L, c(a, v), left - v)
    }
    rec(1L, integer(0), total)
    lp_obs <- logp(z[1, 1, ])
    pr <- exp(probs - max(probs))
    p <- sum(pr[probs <= lp_obs + 1e-7]) / sum(pr)
    list(
      statistic = NA_real_, statistic_name = "exact",
      p_value = p, k = dim(tab)[3], n = sum(tab),
      method = "Zelen's exact test for homogeneity of odds ratios"
    )
  },

  tarone_breslow_day = function(params) {
    # Breslow-Day with Tarone's sparse-data correction (correct = TRUE).
    .need("DescTools")
    tab <- .assoc_table(params, c("row", "col", "strata"))
    if (length(dim(tab)) != 3 || dim(tab)[1] != 2 || dim(tab)[2] != 2) {
      stop("Tarone's test requires a 2x2 table within each stratum")
    }
    z <- array(as.numeric(tab), dim = dim(tab))
    if (any(z == 0)) {
      stop("Breslow-Day needs a non-zero count in every cell; ",
           "use Zelen's exact test for sparse strata")
    }
    b <- DescTools::BreslowDayTest(z, correct = TRUE)
    list(
      statistic = as.numeric(b$statistic), statistic_name = "X2",
      df = as.numeric(b$parameter), p_value = as.numeric(b$p.value),
      k = dim(tab)[3], n = sum(tab),
      method = "Breslow-Day test with Tarone correction (DescTools)"
    )
  }
))
