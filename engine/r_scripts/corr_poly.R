# Mishkah Stats — latent correlation handlers (polychoric / tetrachoric /
# polyserial) via the polycor package.
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params[["data"]][[role]] (use .vec(params, role))
#   * option fields arrive as top-level params (use .num / plain strings)
#
# polychor() covers both the polychoric (two ordinal variables) and tetrachoric
# (two binary variables) cases; polyserial() takes a continuous x and an ordinal
# y. Every estimator returns rho, its standard error, and a Wald confidence
# interval (rho +/- 1.96 * SE).

.polycor_out <- function(action, res, ml, extra = list()) {
  rho <- suppressWarnings(as.numeric(res$rho))
  se <- NA_real_
  v <- res$var
  if (!is.null(v) && length(v) >= 1) {
    vv <- tryCatch(as.numeric(v[1, 1]), error = function(e) NA_real_)
    if (length(vv) == 1 && is.finite(vv) && vv >= 0) se <- sqrt(vv)
  }
  ci_low <- if (is.finite(se)) rho - 1.96 * se else NA_real_
  ci_high <- if (is.finite(se)) rho + 1.96 * se else NA_real_
  c(list(
    rho = rho, se = se, ci_low = ci_low, ci_high = ci_high,
    n = as.integer(res$n), ml = isTRUE(ml),
    chisq = .safe(res$chisq), df = .safe(res$df)
  ), extra)
}

.polycor_ml <- function(params) {
  !identical(as.character(params[["ml"]] %||% "yes"), "no")
}

# Shared extraction of the two role columns (complete cases only).
.polycor_pair <- function(params) {
  x <- .numvec(.vec(params, "x")); y <- .numvec(.vec(params, "y"))
  if (is.null(x) || is.null(y)) stop("select both an x and a y variable")
  ok <- is.finite(x) & is.finite(y)
  x <- x[ok]; y <- y[ok]
  if (length(x) < 3) stop("need at least 3 complete observations")
  if (length(unique(x)) < 2 || length(unique(y)) < 2) {
    stop("each variable needs at least two distinct values")
  }
  list(x = x, y = y)
}

.register_actions(list(
  polychoric = function(params) {
    .need("polycor")
    p <- .polycor_pair(params); ml <- .polycor_ml(params)
    res <- suppressWarnings(polycor::polychor(p$x, p$y, ML = ml, std.err = TRUE))
    .polycor_out("polychoric", res, ml, extra = list(method = "Polychoric"))
  },

  tetrachoric = function(params) {
    .need("polycor")
    p <- .polycor_pair(params); ml <- .polycor_ml(params)
    res <- suppressWarnings(polycor::polychor(p$x, p$y, ML = ml, std.err = TRUE))
    .polycor_out("tetrachoric", res, ml, extra = list(method = "Tetrachoric"))
  },

  polyserial = function(params) {
    .need("polycor")
    p <- .polycor_pair(params); ml <- .polycor_ml(params)
    res <- suppressWarnings(polycor::polyserial(p$x, p$y, ML = ml, std.err = TRUE))
    .polycor_out("polyserial", res, ml, extra = list(method = "Polyserial"))
  }
))
