# Statistics Desktop — diagnostic accuracy extras (pROC).
#
# Input conventions (registered via r_runner.make_r_test):
#   * single-role columns arrive as params$data[[role]] (use .vec(params, role))
#   * option fields arrive as top-level params (use .num)
#
# Actions:
#   partial_auc   — partial AUC over a clinically relevant FPR window
#   youden_index  — optimal cutpoint maximising Youden's J
#
# pROC's partial AUC is expressed on the *specificity* scale when
# partial.auc.focus = "sp", so the requested FPR window [fpr_low, fpr_high] is
# converted to the specificity window [1 - fpr_high, 1 - fpr_low].

.diag_roc <- function(params, outcome_role, marker_role) {
  .need("pROC")
  y <- .numvec(.vec(params, outcome_role))
  x <- .numvec(.vec(params, marker_role))
  if (is.null(y) || is.null(x)) {
    stop("select an outcome column and a numeric marker column")
  }
  if (length(y) != length(x)) {
    stop("outcome and marker must have the same number of rows")
  }
  ok <- is.finite(y) & is.finite(x)
  y <- y[ok]; x <- x[ok]
  if (length(y) < 5) stop("need at least 5 complete observations")
  lv <- sort(unique(y))
  if (length(lv) != 2) stop("outcome must be binary (e.g. coded 0/1)")
  r <- pROC::roc(y, x, levels = c(lv[[1]], lv[[2]]),
                 direction = "auto", quiet = TRUE)
  list(roc = r, n = length(y),
       n_cases = sum(y == lv[[2]]), n_controls = sum(y == lv[[1]]),
       direction = r$direction, levels = lv)
}

.register_actions(list(
  partial_auc = function(params) {
    d <- .diag_roc(params, "outcome", "marker")
    r <- d$roc
    fpr_high <- .num(params$fpr_high, 0.2)
    fpr_low <- .num(params$fpr_low, 0.0)
    if (!is.finite(fpr_high) || !is.finite(fpr_low)) {
      stop("provide numeric FPR bounds")
    }
    if (fpr_low < 0 || fpr_high > 1) stop("FPR bounds must lie within [0, 1]")
    if (fpr_high <= fpr_low) stop("fpr_high must be greater than fpr_low")

    # FPR window -> specificity window (pROC, partial.auc.focus = "sp").
    sp_low <- 1 - fpr_high
    sp_high <- 1 - fpr_low

    pa <- pROC::auc(r, partial.auc = c(sp_low, sp_high),
                    partial.auc.focus = "sp", partial.auc.correct = TRUE)
    # DeLong is undefined for partial AUC; use a (seeded) stratified bootstrap.
    set.seed(20240101)
    pa_ci <- pROC::ci.auc(r, partial.auc = c(sp_low, sp_high),
                          partial.auc.focus = "sp",
                          partial.auc.correct = TRUE,
                          reuse.auc = FALSE, boot.n = 2000)

    full <- pROC::auc(r)
    full_ci <- pROC::ci.auc(r)

    list(
      partial_auc = as.numeric(pa),
      partial_auc_low = as.numeric(pa_ci[1]),
      partial_auc_high = as.numeric(pa_ci[3]),
      full_auc = as.numeric(full),
      full_auc_low = as.numeric(full_ci[1]),
      full_auc_high = as.numeric(full_ci[3]),
      fpr_low = fpr_low, fpr_high = fpr_high,
      n = d$n, n_cases = d$n_cases, n_controls = d$n_controls,
      direction = d$direction,
      partial_method = "bootstrap", full_method = "DeLong"
    )
  },

  youden_index = function(params) {
    d <- .diag_roc(params, "outcome", "marker")
    r <- d$roc
    co <- pROC::coords(r, "best", best.method = "youden",
                       ret = c("threshold", "sensitivity", "specificity",
                               "youden", "ppv", "npv"),
                       transpose = FALSE)
    full <- pROC::auc(r)
    full_ci <- pROC::ci.auc(r)
    sens <- as.numeric(co$sensitivity)
    spec <- as.numeric(co$specificity)
    list(
      threshold = as.numeric(co$threshold),
      sensitivity = sens,
      specificity = spec,
      # pROC reports Youden as sens + spec; use the standard J = sens + spec - 1.
      youden = sens + spec - 1,
      ppv = as.numeric(co$ppv),
      npv = as.numeric(co$npv),
      auc = as.numeric(full),
      auc_low = as.numeric(full_ci[1]),
      auc_high = as.numeric(full_ci[3]),
      n = d$n, n_cases = d$n_cases, n_controls = d$n_controls,
      direction = d$direction
    )
  }
))
