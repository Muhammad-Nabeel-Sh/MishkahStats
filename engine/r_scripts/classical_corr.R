# Statistics Desktop — classical correlation tests migrated from Python to R.
# Mirrors the original Python block output; numbers from stats::cor.test.
# Registered via r_migration (Python fallback preserved).

.corr_two <- function(params) {
  x <- .numvec(.vec(params, "x_col")); y <- .numvec(.vec(params, "y_col"))
  if (is.null(x) || is.null(y)) stop("select two numeric variables")
  ok <- is.finite(x) & is.finite(y); x <- x[ok]; y <- y[ok]
  if (length(x) < 3) stop("need at least 3 complete pairs")
  xn <- .role_names(params, "x_col"); yn <- .role_names(params, "y_col")
  list(x = x, y = y,
       xname = if (length(xn)) xn[[1]] else "X",
       yname = if (length(yn)) yn[[1]] else "Y")
}

.register_actions(list(

  # ── Pearson ────────────────────────────────────────────────────────────────
  pearson_correlation = function(params) {
    d <- .corr_two(params)
    ct <- stats::cor.test(d$x, d$y, method = "pearson")
    list(x_col = d$xname, y_col = d$yname, n = length(d$x),
         mean_x = mean(d$x), sd_x = stats::sd(d$x),
         mean_y = mean(d$y), sd_y = stats::sd(d$y),
         r = unname(ct$estimate), p_value = ct$p.value,
         values_x = d$x, values_y = d$y,
         method = "R stats::cor.test (Pearson)")
  },

  # ── Spearman ───────────────────────────────────────────────────────────────
  spearman_correlation = function(params) {
    d <- .corr_two(params)
    ct <- stats::cor.test(d$x, d$y, method = "spearman")
    list(x_col = d$xname, y_col = d$yname, n = length(d$x),
         rho = unname(ct$estimate), p_value = ct$p.value,
         r_pearson = unname(stats::cor(d$x, d$y, method = "pearson")),
         values_x = d$x, values_y = d$y,
         method = "R stats::cor.test (Spearman)")
  },

  # ── Kendall tau-b ──────────────────────────────────────────────────────────
  kendall_tau_b = function(params) {
    d <- .corr_two(params)
    ct <- stats::cor.test(d$x, d$y, method = "kendall")
    list(x_col = d$xname, y_col = d$yname, n = length(d$x),
         tau = unname(ct$estimate), p_value = ct$p.value,
         r_pearson = unname(stats::cor(d$x, d$y, method = "pearson")),
         rho = unname(stats::cor(d$x, d$y, method = "spearman")),
         values_x = d$x, values_y = d$y,
         method = "R stats::cor.test (Kendall tau-b)")
  },

  # ── Point-biserial ─────────────────────────────────────────────────────────
  point_biserial = function(params) {
    dv <- .numvec(.vec(params, "dv")); g <- .vec(params, "group")
    if (is.null(dv) || is.null(g)) stop("select a variable and a grouping variable")
    d <- data.frame(y = dv, g = as.character(g))
    d <- d[stats::complete.cases(d), , drop = FALSE]
    lv <- unique(d$g)
    if (length(lv) != 2) stop("point-biserial needs a binary grouping variable")
    g0 <- d$y[d$g == lv[[1]]]; g1 <- d$y[d$g == lv[[2]]]
    y <- c(g0, g1)
    constant <- stats::sd(y) == 0
    if (constant) {
      r_pb <- NA_real_; p <- NA_real_; t_ind <- NA_real_; p_ind <- NA_real_
    } else {
      binary <- c(rep(0, length(g0)), rep(1, length(g1)))
      ct <- stats::cor.test(binary, y)
      r_pb <- unname(ct$estimate); p <- ct$p.value
      tt <- stats::t.test(g0, g1)
      t_ind <- unname(tt$statistic); p_ind <- tt$p.value
    }
    list(group1 = lv[[1]], group2 = lv[[2]], n0 = length(g0), n1 = length(g1),
         mean0 = mean(g0), sd0 = stats::sd(g0), mean1 = mean(g1), sd1 = stats::sd(g1),
         r_pb = r_pb, p_value = p, t_ind = t_ind, p_ind = p_ind, constant = constant,
         values0 = g0, values1 = g1,
         method = "R stats::cor.test (point-biserial)")
  }
))
