# Mishkah Stats - Complex Samples: analyses that honour a survey design.
#
# A design declares sampling weights, strata, primary sampling units (clusters,
# optionally a second stage) and finite-population corrections (survey::svydesign).
# Estimates are weighted; standard errors use Taylor linearisation within strata
# and PSUs, so they reflect the design rather than simple random sampling.
# Lonely PSUs (a stratum with one PSU) are centred at the population mean
# (options(survey.lonely.psu = "adjust")), as SPSS and Stata's "centered" do.

.cs_design <- function(params) {
  .need("survey")
  d <- as.data.frame(lapply(params[["data"]], .as_column), stringsAsFactors = FALSE, check.names = FALSE)
  weight <- .role_names(params, "weight")
  strata <- .role_names(params, "strata")
  psu <- .role_names(params, "psu")
  fpc <- .role_names(params, "fpc")
  if (!length(weight) && !length(psu)) stop("give the sampling weights, the clusters (PSUs), or both", call. = FALSE)
  for (v in c(weight, fpc)) if (!is.numeric(d[[v]])) stop(sprintf("'%s' must be numeric", v), call. = FALSE)
  if (length(weight) && any(d[[weight]] <= 0, na.rm = TRUE)) stop("sampling weights must be positive", call. = FALSE)
  design_vars <- c(weight, strata, psu, fpc)
  if (any(!stats::complete.cases(d[design_vars]))) {
    stop("the design variables (weights, strata, clusters, population sizes) must not be missing", call. = FALSE)
  }
  q <- function(v) paste0("~`", v, "`")
  options(survey.lonely.psu = "adjust")
  des <- survey::svydesign(ids = if (length(psu)) stats::as.formula(q(psu)) else ~1,
                           strata = if (length(strata)) stats::as.formula(q(strata)) else NULL,
                           weights = if (length(weight)) stats::as.formula(q(weight)) else NULL,
                           fpc = if (length(fpc)) stats::as.formula(q(fpc)) else NULL,
                           data = d, nest = TRUE)
  list(design = des, d = d, weight = weight, strata = strata, psu = psu, fpc = fpc,
       n_strata = if (length(strata)) length(unique(d[[strata]])) else 1L,
       n_psu = if (length(psu)) length(unique(paste(if (length(strata)) d[[strata]] else "", d[[psu]]))) else nrow(d))
}

# A design with extra columns, added directly: update() evaluates its arguments
# inside the data, where a column can share a name with a local variable.
.cs_with <- function(des, ...) {
  extra <- list(...)
  for (nm in names(extra)) des$variables[[nm]] <- extra[[nm]]
  des
}

.cs_describe <- function(x, alpha) {
  q <- stats::qnorm(1 - alpha / 2)
  est <- as.numeric(stats::coef(x))
  se <- as.numeric(survey::SE(x))
  list(est = est, se = se, low = est - q * se, high = est + q * se,
       deff = tryCatch(unname(as.numeric(survey::deff(x))), error = function(e) rep(NA_real_, length(stats::coef(x)))))
}

.register_actions(list(
  complex_samples = function(params) {
    s <- .cs_design(params)
    des <- s$design
    alpha <- .num(params[["alpha"]], 0.05)
    out <- list(n = nrow(s$d), weight = s$weight, strata = s$strata, psu = s$psu, fpc = s$fpc,
                n_strata = s$n_strata, n_psu = s$n_psu, df = survey::degf(des), alpha = alpha,
                population = if (length(s$weight)) sum(s$d[[s$weight]]) else NULL)
    numeric_vars <- .role_names(params, "variables")
    for (v in numeric_vars) if (!is.numeric(s$d[[v]])) stop(sprintf("'%s' must be numeric for a mean", v), call. = FALSE)
    if (length(numeric_vars)) {
      out$means <- lapply(numeric_vars, function(v) {
        f <- stats::as.formula(paste0("~`", v, "`"))
        m <- survey::svymean(f, des, na.rm = TRUE, deff = TRUE)
        t <- survey::svytotal(f, des, na.rm = TRUE)
        c(list(variable = v), .cs_describe(m, alpha), list(total = as.numeric(stats::coef(t)), total_se = as.numeric(survey::SE(t))))
      })
    }
    categorical <- .role_names(params, "categorical")
    if (length(categorical)) {
      out$proportions <- lapply(categorical, function(v) {
        des2 <- .cs_with(des, .cat. = factor(as.character(s$d[[v]])))
        m <- survey::svymean(~.cat., des2, na.rm = TRUE, deff = TRUE)
        c(list(variable = v, level = sub("^\\.cat\\.", "", names(stats::coef(m)))), .cs_describe(m, alpha))
      })
    }
    by <- .role_names(params, "by")
    if (length(by) && length(categorical)) {
      out$crosstabs <- lapply(categorical, function(v) {
        des2 <- .cs_with(des, .row. = factor(as.character(s$d[[v]])), .col. = factor(as.character(s$d[[by]])))
        tab <- survey::svytable(~.row. + .col., des2)
        test <- survey::svychisq(~.row. + .col., des2, statistic = "F")
        list(variable = v, by = by, rows = rownames(tab), cols = colnames(tab), weighted = as.vector(tab),
             column_pct = as.vector(100 * prop.table(tab, 2)),
             f = unname(test$statistic), df1 = unname(test$parameter[[1L]]), df2 = unname(test$parameter[[2L]]),
             p = unname(test$p.value))
      })
    }
    if (length(by) && length(numeric_vars)) {
      out$group_means <- lapply(numeric_vars, function(v) {
        des2 <- .cs_with(des, .g. = factor(as.character(s$d[[by]])))
        r <- survey::svyby(stats::as.formula(paste0("~`", v, "`")), ~.g., des2, survey::svymean, na.rm = TRUE)
        list(variable = v, by = by, group = as.character(r$.g.), est = as.numeric(r[[2L]]), se = as.numeric(survey::SE(r)))
      })
    }
    dv <- .role_names(params, "dv")
    predictors <- .role_names(params, "predictors")
    if (length(dv) && length(predictors)) {
      family <- as.character(params[["family"]] %||% "gaussian")
      fam <- switch(family, gaussian = stats::gaussian(), binomial = stats::quasibinomial(), poisson = stats::quasipoisson(),
                    stop("the regression family must be gaussian, binomial or poisson", call. = FALSE))
      f <- stats::as.formula(paste0("`", dv, "` ~ ", paste0("`", predictors, "`", collapse = " + ")))
      fit <- survey::svyglm(f, design = des, family = fam)
      cf <- summary(fit)$coefficients
      q <- stats::qt(1 - alpha / 2, fit$df.residual)
      out$regression <- list(dv = dv, family = family, term = rownames(cf), b = unname(cf[, 1]), se = unname(cf[, 2]),
                             stat = unname(cf[, 3]), p = unname(cf[, 4]), low = unname(cf[, 1] - q * cf[, 2]),
                             high = unname(cf[, 1] + q * cf[, 2]), df = fit$df.residual)
    }
    out
  }
))
