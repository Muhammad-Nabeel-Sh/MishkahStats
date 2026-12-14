# Mishkah Stats - prediction profiler for the Linear and Generalized Linear
# Models dialogs (JMP's Prediction Profiler).
#
# For each predictor, the predicted response and its confidence interval as that
# predictor moves over its range (covariates) or levels (factors), with every
# other predictor held at its current setting. Settings default to the mean of
# each covariate and the first level of each factor. GLM predictions and limits
# are computed on the link scale and transformed, so the limits stay in range.

.prof_settings <- function(spec, d, given) {
  out <- list()
  for (nm in spec$covariates) {
    v <- given[[nm]]
    out[[nm]] <- if (is.null(v)) mean(d[[spec$map[[nm]]]]) else as.numeric(v)
  }
  for (nm in spec$factors) {
    v <- given[[nm]]
    lv <- levels(d[[spec$map[[nm]]]])
    out[[nm]] <- if (is.null(v) || !as.character(v) %in% lv) lv[[1L]] else as.character(v)
  }
  out
}

.prof_frame <- function(spec, d, settings, n) {
  nd <- d[rep(1L, n), , drop = FALSE]
  for (nm in spec$covariates) nd[[spec$map[[nm]]]] <- settings[[nm]]
  for (nm in spec$factors) {
    tok <- spec$map[[nm]]
    nd[[tok]] <- factor(settings[[nm]], levels = levels(d[[tok]]))
  }
  nd
}

.prof_predict <- function(fit, nd, alpha, glm) {
  q <- stats::qnorm(1 - alpha / 2)
  if (glm) {
    p <- stats::predict(fit, newdata = nd, type = "link", se.fit = TRUE)
    inv <- stats::family(fit)$linkinv
    list(fit = inv(p$fit), low = inv(p$fit - q * p$se.fit), high = inv(p$fit + q * p$se.fit))
  } else {
    p <- stats::predict(fit, newdata = nd, interval = "confidence", level = 1 - alpha)
    list(fit = p[, "fit"], low = p[, "lwr"], high = p[, "upr"])
  }
}

.register_actions(list(
  model_profile = function(params) {
    kind <- as.character(params[["profile_model"]] %||% "linear")
    alpha <- .num(params[["alpha"]], 0.05)
    params[["missing"]] <- "listwise"
    glm <- kind == "glm"
    state <- new.env(parent = emptyenv())
    family <- as.character(params[["family"]] %||% "binomial")
    link <- as.character(params[["link"]] %||% "auto")
    if (glm && link == "auto") link <- if (family == "binomial") "logit" else "log"
    spec <- if (glm) .ms_build(params, .glm_response(family, trimws(as.character(params[["event"]] %||% "")), state)) else
      .ms_build(params)
    d <- spec$d
    env <- environment()
    f <- .ms_formula(spec$labels, spec$intercept, env)
    fit <- if (glm) .glm_fit(f, d, family, link, spec$contrasts) else .lm_fit(f, d, spec$contrasts)
    settings <- .prof_settings(spec, d, params[["settings"]] %||% list())
    traces <- list()
    for (nm in spec$covariates) {
      x <- d[[spec$map[[nm]]]]
      grid <- seq(min(x), max(x), length.out = 41L)
      nd <- .prof_frame(spec, d, settings, length(grid))
      nd[[spec$map[[nm]]]] <- grid
      pr <- .prof_predict(fit, nd, alpha, glm)
      traces[[length(traces) + 1L]] <- list(name = nm, type = "covariate", x = grid, fit = unname(pr$fit),
                                            low = unname(pr$low), high = unname(pr$high))
    }
    for (nm in spec$factors) {
      lv <- levels(d[[spec$map[[nm]]]])
      nd <- .prof_frame(spec, d, settings, length(lv))
      nd[[spec$map[[nm]]]] <- factor(lv, levels = lv)
      pr <- .prof_predict(fit, nd, alpha, glm)
      traces[[length(traces) + 1L]] <- list(name = nm, type = "factor", x = lv, fit = unname(pr$fit),
                                            low = unname(pr$low), high = unname(pr$high))
    }
    at <- .prof_predict(fit, .prof_frame(spec, d, settings, 1L), alpha, glm)
    list(response = spec$y_name, settings = settings, traces = traces,
         current = list(fit = unname(at$fit), low = unname(at$low), high = unname(at$high)),
         scale = if (glm) (if (family == "binomial") "probability" else "mean response") else "response",
         event = state$event)
  }
))
