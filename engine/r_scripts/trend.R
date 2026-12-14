# Mishkah Stats — trend / time-series / circular handlers.
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params[["data"]][[role]] (use .vec(params, role))
#   * option fields arrive as top-level params (use .num)
#
# Packages: `trend` (seasonal Mann-Kendall, Theil-Sen, Buishand, SNHT),
# `tseries` (Phillips-Perron) and `circular` (Rayleigh, Watson U^2).

# Drop non-finite values and enforce a minimum sample size.
.trend_series <- function(params, role = "x", min_n = 4) {
  x <- .numvec(.vec(params, role))
  if (is.null(x)) stop(sprintf("column '%s' is required", role))
  x <- x[is.finite(x)]
  if (length(x) < min_n) {
    stop(sprintf("need at least %d finite observations (got %d)", min_n, length(x)))
  }
  x
}

.trend_units <- function(params) {
  u <- params[["units"]] %||% "degrees"
  if (!is.character(u) || !u %in% c("degrees", "radians")) u <- "degrees"
  u
}

# Coerce a numeric vector of angles to a circular object.
.trend_circular <- function(x, units) {
  suppressWarnings(circular::as.circular(x, units = units))
}

.register_actions(list(
  # ── Seasonal Mann-Kendall (Hirsch-Slack) ──────────────────────────────────
  seasonal_mann_kendall = function(params) {
    .need("trend")
    x <- .trend_series(params, "x", min_n = 4)
    f <- round(.num(params[["frequency"]], 12))
    if (!is.finite(f) || f < 2) f <- 2
    if (length(x) < 2 * f) {
      stop(sprintf("frequency (%d) is too large for %d observations", f, length(x)))
    }
    tsx <- stats::ts(x, frequency = f)
    r <- trend::smk.test(tsx)
    slope <- tryCatch(as.numeric(trend::sea.sens.slope(tsx)),
                      error = function(e) NA_real_, warning = function(w) NA_real_)
    list(
      statistic = .safe(r$statistic),
      p_value = .safe(r$p.value),
      s = .safe(unname(r$estimates["S"])),
      var_s = .safe(unname(r$estimates["varS"])),
      sen_slope = .safe(slope),
      n = length(x),
      frequency = f,
      n_seasons = f,
      method = "Seasonal Mann-Kendall (Hirsch-Slack)"
    )
  },

  # ── Theil-Sen slope ───────────────────────────────────────────────────────
  theil_sen = function(params) {
    .need("trend")
    x <- .trend_series(params, "x", min_n = 4)
    cl <- .num(params[["conf_level"]], 0.95)
    if (!is.finite(cl) || cl <= 0 || cl >= 1) cl <- 0.95
    r <- trend::sens.slope(x, conf.level = cl)
    ci <- r$conf.int
    list(
      slope = .safe(r$estimates),
      ci_low = .safe(ci[1]),
      ci_high = .safe(ci[2]),
      statistic = .safe(r$statistic),
      p_value = .safe(r$p.value),
      n = length(x),
      conf_level = cl,
      method = "Theil-Sen slope estimator"
    )
  },

  # ── Phillips-Perron unit-root test ────────────────────────────────────────
  phillips_perron = function(params) {
    .need("tseries")
    x <- .trend_series(params, "x", min_n = 10)
    type <- params[["type"]] %||% "Z(alpha)"
    if (!is.character(type) || !type %in% c("Z(alpha)", "Z(t_alpha)")) {
      type <- "Z(alpha)"
    }
    r <- suppressWarnings(tseries::pp.test(x, type = type))
    # tseries interpolates p in its table (p = 0.01 ... 0.99) and returns the table
    # end when the statistic lies beyond it.
    pv <- .safe(r$p.value)
    list(
      statistic = .safe(r$statistic),
      p_value = pv,
      p_bound = if (is.finite(pv) && pv <= 0.01) "below" else if (is.finite(pv) && pv >= 0.99) "above" else "",
      lag = .safe(r$parameter),
      type = type,
      n = length(x),
      method = "Phillips-Perron unit-root test"
    )
  },

  # ── Buishand range homogeneity test ───────────────────────────────────────
  buishand = function(params) {
    .need("trend")
    x <- .trend_series(params, "x", min_n = 10)
    m <- round(.num(params[["n_boot"]], 20000))
    if (!is.finite(m) || m < 100) m <- 100
    set.seed(20240601)
    r <- trend::br.test(x, m = m)
    list(
      statistic = .safe(r$statistic),
      p_value = .safe(r$p.value),
      change_point = .safe(r$estimate),
      n = length(x),
      n_boot = m,
      method = "Buishand range test"
    )
  },

  # ── Standard Normal Homogeneity Test (SNHT) ───────────────────────────────
  snht = function(params) {
    .need("trend")
    x <- .trend_series(params, "x", min_n = 10)
    m <- round(.num(params[["n_boot"]], 20000))
    if (!is.finite(m) || m < 100) m <- 100
    set.seed(20240601)
    r <- trend::snh.test(x, m = m)
    list(
      statistic = .safe(r$statistic),
      p_value = .safe(r$p.value),
      change_point = .safe(r$estimate),
      n = length(x),
      n_boot = m,
      method = "Standard Normal Homogeneity Test (SNHT)"
    )
  },

  # ── Rayleigh test of circular uniformity ──────────────────────────────────
  rayleigh_test = function(params) {
    .need("circular")
    x <- .trend_series(params, "x", min_n = 3)
    units <- .trend_units(params)
    ang <- .trend_circular(x, units)
    r <- circular::rayleigh.test(ang)
    list(
      statistic = .safe(r$statistic),
      p_value = .safe(r$p.value),
      mean_direction = .safe(r$mu),
      n = length(x),
      units = units,
      method = "Rayleigh test of circular uniformity"
    )
  },

  # ── Watson's U^2 test for circular uniformity ─────────────────────────────
  watson_u2 = function(params) {
    .need("circular")
    x <- .trend_series(params, "x", min_n = 8)
    units <- .trend_units(params)
    ang <- .trend_circular(x, units)
    r <- circular::watson.test(ang)
    u2 <- .safe(r$statistic)
    # `watson.test` only reports a bracketed p-value (Stephens 1970 critical
    # values); reproduce the band here so the UI can show a decision.
    band <- if (!is.finite(u2)) "—"
      else if (u2 > 0.267) "< 0.01"
      else if (u2 > 0.221) "0.01-0.025"
      else if (u2 > 0.187) "0.025-0.05"
      else if (u2 > 0.152) "0.05-0.10"
      else "> 0.10"
    list(
      statistic = u2,
      p_band = band,
      n = length(x),
      units = units,
      method = "Watson's U2 test for circular uniformity"
    )
  }
))
