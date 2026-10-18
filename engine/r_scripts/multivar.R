# Statistics Desktop — multivariate (MANCOVA / repeated-measures MANOVA) and
# Cox martingale-residual handlers.
#
# Packages: car (multivariate linear models), survival (Cox model).
# Shared helpers live in dispatch.R.
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params$data[[role]] (use .vec(params, role))
#   * multi-role columns arrive as params$roles[[role]] (names) with their
#     values flattened into params$data[[name]] (use .role_names / .frame_of)
#   * option fields arrive as top-level params (use .num / .text)

# ── multivariate-test helpers ───────────────────────────────────────────────

# Pillai's trace and its F approximation, mirroring car:::Pillai exactly so the
# numbers match print(Anova.mlm) without reaching into car's internals.
.pillai <- function(eig, q, df.res) {
  test <- sum(eig / (1 + eig))
  p <- length(eig)
  s <- min(p, q)
  n <- 0.5 * (df.res - p - 1)
  m <- 0.5 * (abs(p - q) - 1)
  tmp1 <- 2 * m + s + 1
  tmp2 <- 2 * n + s + 1
  list(
    test_stat = test,
    approx_f = (tmp2 / tmp1 * test) / (s - test),
    num_df = s * tmp1,
    den_df = s * tmp2
  )
}

# One row per term of a fitted mlm's Type-III multivariate test table
# (Pillai's trace, approx. F, num/den df, p).
.mlm_pillai_terms <- function(model) {
  mt <- summary(model)$multivariate.tests
  out <- list()
  for (nm in names(mt)) {
    lh <- mt[[nm]]
    if (isTRUE(lh$singular)) next
    eigs <- tryCatch({
      SSPE.qr <- qr(lh$SSPE)
      Re(eigen(qr.coef(SSPE.qr, lh$SSPH), symmetric = FALSE)$values)
    }, error = function(e) NULL)
    if (is.null(eigs) || !length(eigs)) next
    row <- .pillai(eigs, lh$df, lh$df.residual)
    p <- stats::pf(row$approx_f, row$num_df, row$den_df, lower.tail = FALSE)
    out[[length(out) + 1]] <- list(
      term = nm,
      df = as.numeric(lh$df),
      test_stat = row$test_stat,
      approx_f = row$approx_f,
      num_df = row$num_df,
      den_df = row$den_df,
      p = p
    )
  }
  out
}

.mlm_formula <- function(response, preds) {
  rhs <- if (length(preds)) paste(sprintf("`%s`", preds), collapse = " + ") else "1"
  lhs <- if (length(response) > 1) {
    sprintf("cbind(%s)", paste(sprintf("`%s`", response), collapse = ", "))
  } else {
    sprintf("`%s`", response)
  }
  f <- stats::as.formula(paste(lhs, "~", rhs))
  environment(f) <- parent.frame()
  f
}

# ── MANCOVA ─────────────────────────────────────────────────────────────────

multivar_mancova <- function(params) {
  .need("car")
  dvs <- .role_names(params, "dvs")
  if (length(dvs) < 2) stop("select at least two dependent variables")
  group <- .role_names(params, "group")
  if (!length(group)) stop("select a grouping variable")
  covs <- .role_names(params, "covariates")

  cols <- unique(c(dvs, group, covs))
  df <- .frame_of(params, cols)
  df[[group]] <- as.factor(df[[group]])

  fit <- stats::lm(.mlm_formula(dvs, c(group, covs)), data = df)
  m <- car::Manova(fit, type = "III", test.statistic = "Pillai")

  # Univariate covariate coefficients (per response), when covariates present.
  coefs <- list()
  if (length(covs)) {
    smry <- summary(fit)
    tl <- attr(stats::terms(fit), "term.labels")
    assign_idx <- fit$assign
    for (resp in names(smry)) {
      cm <- smry[[resp]]$coefficients
      if (is.null(cm)) next
      rname <- sub("^Response ", "", resp)
      for (i in seq_along(tl)) {
        if (!(tl[[i]] %in% covs)) next
        for (j in which(assign_idx == i)) {
          coefs[[length(coefs) + 1]] <- list(
            response = rname,
            term = rownames(cm)[[j]],
            estimate = as.numeric(cm[j, "Estimate"]),
            se = as.numeric(cm[j, "Std. Error"]),
            t = as.numeric(cm[j, "t value"]),
            p = as.numeric(cm[j, "Pr(>|t|)"])
          )
        }
      }
    }
  }

  list(
    terms = .mlm_pillai_terms(m),
    coefficients = coefs,
    dvs = as.list(dvs),
    group = group[[1]],
    covariates = as.list(covs),
    n = nrow(df),
    method = "MANCOVA (Type III, Pillai's trace)"
  )
}

# ── repeated-measures MANOVA ────────────────────────────────────────────────

multivar_rm_manova <- function(params) {
  .need("car")
  measures <- .role_names(params, "measures")
  if (length(measures) < 2) stop("select at least two repeated-measure columns")
  group <- .role_names(params, "group")
  if (!length(group)) stop("select a between-subject factor")

  df <- .frame_of(params, unique(c(measures, group)))
  df[[group]] <- as.factor(df[[group]])

  idata <- data.frame(time = factor(measures))
  fit <- stats::lm(.mlm_formula(measures, group), data = df)
  a <- car::Anova(fit, idata = idata, idesign = ~time, type = "III")

  list(
    terms = .mlm_pillai_terms(a),
    measures = as.list(measures),
    group = group[[1]],
    n = nrow(df),
    method = "Repeated-measures MANOVA (Type III, Pillai's trace)"
  )
}

# ── Cox martingale residuals ────────────────────────────────────────────────

multivar_martingale_residuals <- function(params) {
  .need("survival")
  time <- .numvec(.vec(params, "time"))
  status <- .numvec(.vec(params, "status"))
  preds <- .role_names(params, "predictors")
  if (is.null(time) || is.null(status)) stop("time and status are required")
  if (!length(preds)) stop("select at least one predictor")

  df <- .frame_of(params, preds)
  df$.time <- time
  df$.status <- status
  Surv <- survival::Surv
  fit <- survival::coxph(.mk_formula("Surv(.time, .status)", preds), data = df)

  r <- as.numeric(stats::residuals(fit, type = "martingale"))
  lp <- as.numeric(stats::predict(fit, type = "lp"))
  qs <- as.numeric(stats::quantile(r, probs = c(0, 0.25, 0.5, 0.75, 1), na.rm = TRUE))

  # Residuals vs linear predictor, summarised in quintile bins of the LP.
  bins <- list()
  brks <- unique(as.numeric(stats::quantile(lp, probs = seq(0, 1, length.out = 6), na.rm = TRUE)))
  if (length(brks) >= 3) {
    grp <- cut(lp, breaks = brks, include.lowest = TRUE)
    for (b in levels(grp)) {
      idx <- which(grp == b)
      if (!length(idx)) next
      bins[[length(bins) + 1]] <- list(
        label = b, n = length(idx),
        mean_lp = mean(lp[idx]), mean_resid = mean(r[idx])
      )
    }
  }

  # Largest-magnitude residuals (outlier candidates).
  ord <- order(abs(r), decreasing = TRUE)
  top <- head(ord, 5)
  outliers <- lapply(top, function(i) list(
    row = i, time = time[[i]], status = status[[i]],
    lp = lp[[i]], residual = r[[i]]
  ))

  s <- summary(fit)
  list(
    n = length(r),
    events = sum(status > 0, na.rm = TRUE),
    summary = list(min = qs[[1]], q1 = qs[[2]], median = qs[[3]],
                   q3 = qs[[4]], max = qs[[5]]),
    mean = mean(r), sd = stats::sd(r),
    n_large = sum(abs(r) > 2),
    cor_lp = if (stats::sd(lp) > 0) stats::cor(lp, r) else NA_real_,
    bins = bins,
    outliers = outliers,
    coefficients = .coef_rows(s$coefficients[, "coef"], s$coefficients[, "se(coef)"],
                              rownames(s$coefficients)),
    predictors = as.list(preds),
    method = "Cox martingale residuals"
  )
}

# ── action registration ─────────────────────────────────────────────────────

.register_actions(list(
  mancova = multivar_mancova,
  rm_manova = multivar_rm_manova,
  martingale_residuals = multivar_martingale_residuals
))
