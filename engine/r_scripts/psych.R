# Statistics Desktop — psychometrics / SEM / IRT handlers.
#
# Packages: psych, lavaan, semTools, mirt, ltm, eRm, difR, lordif, GPArotation.
# Shared helpers live in dispatch.R.

.items_numeric <- function(params, role = "variables") {
  vars <- .role_names(params, role)
  if (!length(vars)) stop("select at least one item / indicator variable")
  df <- .frame_of(params, vars)
  as.data.frame(lapply(df, function(x) suppressWarnings(as.numeric(x))),
                check.names = FALSE, stringsAsFactors = FALSE)
}

# ── exploratory factor analysis ─────────────────────────────────────────────

psych_efa <- function(params) {
  .need("psych")
  df <- .items_numeric(params)
  nf <- as.integer(.num(params$nfactors, 1))
  rotation <- params$rotation %||% "oblimin"
  fm <- params$fm %||% "minres"
  corr <- if (isTRUE(params$polychoric)) "poly" else "cor"
  fit <- psych::fa(df, nfactors = nf, rotate = rotation, fm = fm, cor = corr)
  L <- unclass(fit$loadings)
  loadings <- lapply(seq_len(nrow(L)), function(i) {
    row <- as.list(as.numeric(L[i, ]))
    names(row) <- colnames(L)
    c(list(item = rownames(L)[i]), row)
  })
  kmo <- tryCatch(psych::KMO(df), error = function(e) NULL)
  bart <- tryCatch(psych::cortest.bartlett(df), error = function(e) NULL)
  pa_n <- NA_integer_
  if (isTRUE(params$parallel)) {
    pa <- tryCatch(psych::fa.parallel(df, fa = "fa", plot = FALSE), error = function(e) NULL)
    if (!is.null(pa)) pa_n <- as.integer(pa$nfact)
  }
  list(
    loadings = loadings,
    factors = as.list(colnames(L)),
    variance = tryCatch(as.list(as.data.frame(fit$Vaccounted)$Proportion),
                        error = function(e) list()),
    kmo = if (!is.null(kmo)) .safe(kmo$MSA) else NA_real_,
    bartlett = if (!is.null(bart)) list(chisq = .safe(bart$chisq), df = .safe(bart$df),
                                        p = .safe(bart$p.value)) else NULL,
    parallel_factors = pa_n, n = nrow(df), nfactors = nf,
    rotation = rotation, fm = fm, n_items = ncol(df)
  )
}

# ── reliability (McDonald's omega + alpha) ──────────────────────────────────

psych_reliability <- function(params) {
  .need("psych")
  df <- .items_numeric(params)
  nf <- as.integer(.num(params$nfactors, 1))
  om <- tryCatch(psych::omega(df, nfactors = nf, plot = FALSE, warnings = FALSE),
                 error = function(e) NULL)
  al <- tryCatch(psych::alpha(df, warnings = FALSE), error = function(e) NULL)
  list(
    omega_total = if (!is.null(om)) .safe(om$omega.tot) else NA_real_,
    omega_hierarchical = if (!is.null(om)) .safe(om$omega_h) else NA_real_,
    alpha = if (!is.null(om)) .safe(om$alpha) else if (!is.null(al)) .safe(al$total$raw_alpha) else NA_real_,
    std_alpha = if (!is.null(al)) .safe(al$total$std.alpha) else NA_real_,
    n = nrow(df), n_items = ncol(df)
  )
}

psych_item_analysis <- function(params) {
  .need("psych")
  df <- .items_numeric(params)
  al <- psych::alpha(df, warnings = FALSE)
  it <- as.data.frame(al$item.stats)
  drop <- tryCatch(al$alpha.drop$raw_alpha, error = function(e) rep(NA_real_, nrow(it)))
  rows <- lapply(seq_len(nrow(it)), function(i) list(
    item = rownames(it)[i], mean = .safe(it$mean[i]), sd = .safe(it$sd[i]),
    r_drop = .safe(it$r.drop[i]), alpha_if_deleted = .safe(drop[i])
  ))
  list(items = rows, raw_alpha = .safe(al$total$raw_alpha),
       std_alpha = .safe(al$total$std.alpha), n = nrow(df), n_items = ncol(df))
}

# ── CFA / SEM / growth (lavaan) ─────────────────────────────────────────────

.lavaan_out <- function(fit) {
  fitm <- lavaan::fitMeasures(fit, c("chisq", "df", "pvalue", "cfi", "tli",
                                     "rmsea", "srmr", "aic", "bic"))
  pe <- lavaan::parameterEstimates(fit, standardized = TRUE)
  params <- lapply(seq_len(nrow(pe)), function(i) list(
    lhs = as.character(pe$lhs[i]), op = as.character(pe$op[i]), rhs = as.character(pe$rhs[i]),
    est = .safe(pe$est[i]), se = .safe(pe$se[i]), z = .safe(pe$z[i]),
    p = .safe(pe$pvalue[i]), std = .safe(pe$std.all[i])
  ))
  list(fit = as.list(fitm), parameters = params,
       n = tryCatch(as.integer(lavaan::nobs(fit)), error = function(e) NA_integer_),
       converged = tryCatch(lavaan::lavInspect(fit, "converged"), error = function(e) NA))
}

.psych_sem_fit <- function(params, type) {
  .need("lavaan")
  vars <- .role_names(params, "variables")
  model <- params$model
  if (is.null(model) || !nzchar(trimws(paste(unlist(model), collapse = "\n")))) {
    stop("provide lavaan model syntax")
  }
  model <- paste(unlist(model), collapse = "\n")
  df <- .frame_of(params, vars)
  estimator <- params$estimator %||% "ML"
  missing <- params$missing %||% "listwise"
  fit <- switch(
    type,
    cfa = lavaan::cfa(model, data = df, estimator = estimator, missing = missing),
    growth = lavaan::growth(model, data = df, estimator = estimator, missing = missing),
    lavaan::sem(model, data = df, estimator = estimator, missing = missing)
  )
  .lavaan_out(fit)
}

psych_cfa <- function(params) .psych_sem_fit(params, "cfa")
psych_sem <- function(params) .psych_sem_fit(params, "sem")
psych_growth <- function(params) .psych_sem_fit(params, "growth")

# ── item response theory (mirt) ─────────────────────────────────────────────

psych_irt <- function(params) {
  .need("mirt")
  df <- .items_numeric(params)
  itemtype <- params$itemtype %||% "graded"
  dims <- as.integer(.num(params$dim, 1))
  fit <- mirt::mirt(df, dims, itemtype = itemtype, verbose = FALSE)
  co <- tryCatch(as.data.frame(mirt::coef(fit, IRTpars = TRUE, simplify = TRUE)$items),
                 error = function(e) NULL)
  items <- list()
  cols <- character(0)
  if (!is.null(co)) {
    cols <- colnames(co)
    items <- lapply(seq_len(nrow(co)), function(i) {
      row <- as.list(as.numeric(co[i, ]))
      names(row) <- cols
      c(list(item = rownames(co)[i]), row)
    })
  }
  m2 <- tryCatch(mirt::M2(fit), error = function(e) NULL)
  list(
    items = items, columns = as.list(cols),
    m2 = if (!is.null(m2)) list(stat = .safe(m2$stat), df = .safe(m2$df),
                                p = .safe(if (!is.null(m2$p)) m2$p else m2$p.value),
                                rmsea = .safe(m2$RMSEA)) else NULL,
    itemtype = itemtype, n = nrow(df), n_items = ncol(df)
  )
}

# ── differential item functioning ───────────────────────────────────────────

psych_dif <- function(params) {
  .need("difR")
  items <- .role_names(params, "variables")
  grp_name <- .role_names(params, "group")
  if (!length(items) || !length(grp_name)) stop("select item variables and a group variable")
  grp_name <- grp_name[[1]]
  df <- .frame_of(params, unique(c(items, grp_name)))
  items_df <- as.data.frame(lapply(df[, items, drop = FALSE],
                                   function(x) suppressWarnings(as.numeric(x))),
                            check.names = FALSE)
  grp <- as.factor(df[[grp_name]])
  focal <- levels(grp)[2]
  method <- params$method %||% "MH"
  res <- if (identical(method, "logistic")) {
    difR::difLogistic(Data = items_df, group = grp, focal.name = focal)
  } else {
    difR::difMH(Data = items_df, group = grp, focal.name = focal)
  }
  stat <- if (!is.null(res$MH)) res$MH else res$Logistik
  pvals <- res$p.value
  eff <- if (!is.null(res$alphaMH)) res$alphaMH else if (!is.null(res$deltaR2)) res$deltaR2 else res$alpha
  labels <- res$names
  if (is.null(labels)) labels <- names(stat)
  n_items <- length(stat)
  if (is.null(labels)) labels <- paste0("item", seq_len(n_items))
  rows <- lapply(seq_len(n_items), function(i) list(
    item = as.character(labels[i]), statistic = .safe(stat[i]),
    p = .safe(pvals[i]), effect = .safe(eff[i])
  ))
  list(items = rows, method = method, focal = focal, n = nrow(df),
       flagged = sum(pvals < 0.05, na.rm = TRUE))
}

.register_actions(list(
  efa = psych_efa,
  reliability = psych_reliability,
  item_analysis = psych_item_analysis,
  cfa = psych_cfa,
  sem = psych_sem,
  growth = psych_growth,
  irt = psych_irt,
  dif = psych_dif
))
