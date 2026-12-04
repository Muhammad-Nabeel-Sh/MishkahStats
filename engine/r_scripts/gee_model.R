# Statistics Desktop - Generalized Estimating Equations on the shared specification.
#
# Population-averaged models for clustered or repeated outcomes (geepack): a
# marginal GLM whose correlation within clusters is a nuisance, with sandwich
# (robust) standard errors that stay valid when the working correlation is wrong.
# geeglm reads clusters as runs of consecutive rows, so the data are sorted by
# cluster (and by the within-cluster order, when one is given) before fitting.

.GE_LINKS <- list(gaussian = c("identity", "log"), binomial = c("logit", "probit", "cloglog"),
                  poisson = c("log", "identity", "sqrt"), gamma = c("log", "identity", "inverse"))
.GE_CORSTR <- c("independence", "exchangeable", "ar1", "unstructured")

.ge_family <- function(family, link) {
  if (family == "gaussian") stats::gaussian(link = link) else .glm_family(family, link)
}

.ge_fit <- function(f, d, family, link, corstr, std_err, contrasts, cluster_tok) {
  .need("geepack")
  # geeglm has no contrasts argument; the coding goes on the factor columns.
  d <- .sm_with_contrasts(d, contrasts[intersect(names(contrasts), all.vars(f))])
  args <- list(formula = f, data = d, id = d[[cluster_tok]], waves = d$.wave., family = .ge_family(family, link),
               corstr = corstr, std.err = std_err,
               # The default epsilon (1e-4) leaves as few as 4.5 correct digits.
               control = geepack::geese.control(epsilon = 1e-12, maxit = 500L))
  if (!is.null(d$.w.)) args$weights <- d$.w.
  do.call(geepack::geeglm, args)
}

# Wald tests that each term's coefficients are zero, from the sum-coded fit's
# robust covariance (Type III); and of all terms together.
.ge_tests <- function(fit_ss, spec) {
  b <- stats::coef(fit_ss)
  V <- as.matrix(stats::vcov(fit_ss))
  assign <- attr(stats::model.matrix(fit_ss), "assign")
  labels <- attr(stats::terms(fit_ss), "term.labels")
  one <- function(cols) {
    w <- drop(crossprod(b[cols], solve(V[cols, cols, drop = FALSE], b[cols])))
    c(stat = w, df = length(cols), p = stats::pchisq(w, length(cols), lower.tail = FALSE))
  }
  rows <- lapply(seq_along(labels), function(k) one(which(assign == k)))
  term <- .ms_display(labels, spec)
  if (length(labels) > 1L) {
    rows <- c(rows, list(one(which(assign > 0L))))
    term <- c(term, "All terms together")
  }
  list(term = term, stat = vapply(rows, `[[`, 0, "stat"), df = vapply(rows, `[[`, 0, "df"),
       p = vapply(rows, `[[`, 0, "p"))
}

.ge_coefficients <- function(fit, spec, alpha, naive) {
  b <- stats::coef(fit)
  V <- if (naive) fit$geese$vbeta.naiv else as.matrix(stats::vcov(fit))
  se <- sqrt(diag(V))
  z <- b / se
  q <- stats::qnorm(1 - alpha / 2)
  labels <- names(b)
  labels[labels == "(Intercept)"] <- "Intercept"
  list(term = .ms_display(labels, spec), b = unname(b), se = unname(se), stat = unname(z),
       p = unname(2 * stats::pnorm(abs(z), lower.tail = FALSE)), low = unname(b - q * se),
       high = unname(b + q * se), se_naive = unname(sqrt(diag(fit$geese$vbeta.naiv))))
}

.register_actions(list(
  gee_model = function(params) {
    family <- as.character(params[["family"]] %||% "gaussian")
    if (!family %in% names(.GE_LINKS)) stop(sprintf("unknown family '%s'", family), call. = FALSE)
    link <- as.character(params[["link"]] %||% "auto")
    if (link == "auto") link <- switch(family, gaussian = "identity", binomial = "logit", "log")
    if (!link %in% .GE_LINKS[[family]]) {
      stop(sprintf("the %s link is not available for this family (choose: %s)", link,
                   paste(.GE_LINKS[[family]], collapse = ", ")), call. = FALSE)
    }
    corstr <- as.character(params[["corstr"]] %||% "exchangeable")
    if (!corstr %in% .GE_CORSTR) stop("unknown working correlation", call. = FALSE)
    std_err <- as.character(params[["std_err"]] %||% "san.se")
    if (!std_err %in% c("san.se", "jack", "fij")) stop("unknown standard error type", call. = FALSE)
    alpha <- .num(params[["alpha"]], 0.05)
    cluster <- .role_names(params, "cluster")
    if (length(cluster) != 1L) stop("select one cluster variable, such as subject or clinic", call. = FALSE)
    order_name <- .role_names(params, "order")
    if (corstr %in% c("ar1", "unstructured") && !length(order_name)) {
      stop(sprintf("%s working correlation needs the order of observations within each cluster (Order role)",
                   if (corstr == "ar1") "An AR(1)" else "An unstructured"), call. = FALSE)
    }

    state <- new.env(parent = emptyenv())
    trials <- .glm_trials(params, if (family == "binomial") "binomial" else family)
    response_family <- if (family == "gaussian") "gaussian" else family
    response_fn <- if (length(trials)) .glm_count_response else if (family == "gaussian") NULL else
      .glm_response(response_family, trimws(as.character(params[["event"]] %||% "")), state)
    order_column <- if (length(order_name)) function(p) {
      v <- suppressWarnings(as.numeric(.as_column(p$data[[order_name]])))
      list(.t. = v)
    } else NULL
    extra <- function(p) c(if (length(trials)) .glm_trials_column(trials)(p), if (!is.null(order_column)) order_column(p))
    labels <- c(if (length(trials)) c(.n. = trials), if (length(order_name)) c(.t. = order_name))
    spec <- .ms_build(params, response_fn, group_roles = "cluster",
                      extra_columns = if (length(trials) || length(order_name)) extra else NULL,
                      extra_labels = labels)
    if (identical(spec$missing_mode, "mi")) stop("multiple imputation is not available for GEE yet", call. = FALSE)
    if (length(trials)) spec <- .glm_as_proportion(spec, trials)
    if (length(spec$exposure) && link != "log") {
      stop("exposure enters as log(exposure), so it needs the log link", call. = FALSE)
    }
    cluster_tok <- spec$map[[cluster]]
    d <- spec$d
    # Sort by cluster, then order; remember where each row came from.
    d$.row. <- which(spec$kept)
    o <- if (length(order_name)) order(as.character(d[[cluster_tok]]), d$.t.) else
      order(as.character(d[[cluster_tok]]), d$.row.)
    d <- d[o, , drop = FALSE]
    d$.wave. <- stats::ave(seq_len(nrow(d)), d[[cluster_tok]], FUN = seq_along)
    if (length(order_name)) {
      dup <- stats::ave(d$.t., d[[cluster_tok]], FUN = function(v) as.numeric(duplicated(v)))
      if (any(dup > 0)) {
        stop(sprintf("'%s' repeats a value within a cluster; each observation needs its own position", order_name),
             call. = FALSE)
      }
      # Positions by value, so a missed visit leaves a gap in AR(1) and unstructured.
      lv <- sort(unique(d$.t.))
      d$.wave. <- match(d$.t., lv)
    }

    env <- environment()
    offset <- if (length(spec$exposure)) " + offset(log(.e.))" else ""
    f <- stats::as.formula(paste0(".y. ~ ", if (length(spec$labels)) paste(spec$labels, collapse = " + ") else "1",
                                  if (spec$intercept) "" else " - 1", offset), env = env)
    notes <- character(0)
    quietly <- function(contrasts) {
      withCallingHandlers(
        tryCatch(.ge_fit(f, d, family, link, corstr, std_err, contrasts, cluster_tok), error = function(e) {
          stop(sprintf("the model could not be fitted: %s", conditionMessage(e)), call. = FALSE)
        }),
        warning = function(w) {
          notes <<- union(notes, conditionMessage(w))
          invokeRestart("muffleWarning")
        })
    }
    fit <- quietly(spec$contrasts)
    fit_ss <- quietly(spec$sum_contrasts)
    if (anyNA(stats::coef(fit_ss))) {
      bad <- names(stats::coef(fit_ss))[is.na(stats::coef(fit_ss))]
      stop(sprintf("%s cannot be estimated: it is a combination of other terms. Remove it from the model terms.",
                   .ms_display(bad[[1L]], spec)), call. = FALSE)
    }
    sizes <- table(d[[cluster_tok]])
    qic <- tryCatch(as.list(geepack::QIC(fit)), error = function(e) NULL)
    working <- fit$geese$alpha
    out <- list(
      family = family, link = link, response = spec$y_name, event = state$event, reference = state$reference,
      trials = spec$trials, corstr = corstr, std_err = std_err, order = order_name, cluster = cluster,
      formula = if (length(spec$labels)) paste(.ms_display(spec$labels, spec), collapse = " + ") else "1",
      intercept = spec$intercept, alpha = alpha, contrast = spec$contrast, weight = spec$weight,
      exposure = spec$exposure, factors = spec$factors, covariates = spec$covariates, unused = spec$unused,
      n = nrow(d), n_total = spec$n_total, n_excluded = spec$n_excluded,
      missing_mode = spec$missing_mode, missing_by_var = spec$missing_by_var,
      clusters = length(sizes), cluster_min = as.integer(min(sizes)), cluster_mean = mean(as.numeric(sizes)),
      cluster_max = as.integer(max(sizes)), converged = isTRUE(fit$geese$error == 0), notes = notes,
      tests = .ge_tests(fit_ss, spec),
      coefficients = .ge_coefficients(fit, spec, alpha, FALSE),
      working = if (length(working)) list(name = names(working), value = unname(working)) else NULL,
      scale = unname(fit$geese$gamma),
      qic = qic,
      emmeans = .glm_emmeans(fit_ss, spec, .sm_with_contrasts(d, spec$sum_contrasts), as.character(params[["emm"]] %||% ""),
                             as.character(params[["adjust"]] %||% "tukey"), alpha, df = Inf),
      planned = .ms_planned(fit_ss, spec, .sm_with_contrasts(d, spec$sum_contrasts), params[["planned"]], alpha, as.character(params[["planned_adjust"]] %||% "none"),
                            df = Inf, exp_scale = .ms_ratio_link(fit_ss)),
      coding = spec$coding
    )
    back <- function(x) {
      v <- rep(NA_real_, spec$n_total)
      v[d$.row.] <- as.numeric(x)
      v
    }
    save <- list()
    if (isTRUE(params[["save_fitted"]])) save$fitted <- back(stats::fitted(fit))
    if (isTRUE(params[["save_pearson"]])) save$pearson <- back(stats::residuals(fit, type = "pearson"))
    out$syntax <- .syn_try(.syn_gee(params, spec, d, fit, family, link, corstr, std_err, cluster, order_name, state$event, trials))
    if (length(save)) out$save <- save
    out
  }
))
