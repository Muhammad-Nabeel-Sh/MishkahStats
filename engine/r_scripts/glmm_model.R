# Statistics Desktop - Generalized Mixed Models on the shared model specification.
#
# Binomial (logit, probit, cloglog), Poisson and Gamma mixed models with lme4's
# glmer; negative binomial with glmmTMB. Maximum likelihood by the Laplace
# approximation or, for a single scalar random effect, adaptive Gauss-Hermite
# quadrature. Fixed effects are tested by Wald chi-squares from a sum-to-zero fit
# (Type II or III); random terms by likelihood ratios of refitted models. Random
# terms are parsed and checked by mixed_model.R's allow-list.

.GM_LINKS <- list(binomial = c("logit", "probit", "cloglog"), poisson = c("log", "identity", "sqrt"),
                  negbin = "log", gamma = c("log", "identity", "inverse"))

# Tighter than lme4's defaults, which leave 4-5 correct digits (see mixed.R).
.gm_control <- function() {
  lme4::glmerControl(optimizer = "bobyqa", tolPwrss = 1e-12, optCtrl = list(rhoend = 1e-10, maxfun = 1e5))
}

.gm_fit <- function(f, d, family, link, contrasts, nagq) {
  used <- contrasts[intersect(names(contrasts), all.vars(f))]
  if (!length(used)) used <- NULL
  if (family == "negbin") {
    .need("glmmTMB")
    args <- list(formula = f, data = d, family = glmmTMB::nbinom2(link = "log"), contrasts = used,
                 control = glmmTMB::glmmTMBControl(optimizer = .tmb_optimizer))
    if (!is.null(d$.w.)) args$weights <- d$.w.
    return(do.call(glmmTMB::glmmTMB, args))
  }
  .need("lme4")
  fam <- .glm_family(family, link)
  run <- function(control) {
    if (is.null(d$.w.)) {
      lme4::glmer(f, data = d, family = fam, contrasts = used, nAGQ = nagq, control = control)
    } else {
      lme4::glmer(f, data = d, family = fam, contrasts = used, nAGQ = nagq, weights = .w., control = control)
    }
  }
  # The tight PIRLS tolerance can fail on hard data; fall back to lme4's defaults.
  tryCatch(run(.gm_control()), error = function(e) run(lme4::glmerControl()))
}

# A model without random effects, for the likelihood-ratio test of the last term.
.gm_fit_fixed <- function(f, d, family, link, contrasts) {
  used <- contrasts[intersect(names(contrasts), all.vars(f))]
  if (!length(used)) used <- NULL
  if (family == "negbin") {
    .need("MASS")
    if (is.null(d$.w.)) MASS::glm.nb(f, data = d, contrasts = used, control = .glm_control("negbin"))
    else MASS::glm.nb(f, data = d, contrasts = used, weights = .w., control = .glm_control("negbin"))
  } else {
    fam <- .glm_family(family, link)
    if (is.null(d$.w.)) stats::glm(f, data = d, family = fam, contrasts = used, control = .glm_control(family))
    else stats::glm(f, data = d, family = fam, contrasts = used, weights = .w., control = .glm_control(family))
  }
}

.gm_fixef <- function(fit) {
  if (inherits(fit, "glmmTMB")) glmmTMB::fixef(fit)$cond else lme4::fixef(fit)
}

.gm_vcov <- function(fit) {
  if (inherits(fit, "glmmTMB")) as.matrix(stats::vcov(fit)$cond) else as.matrix(stats::vcov(fit))
}

.gm_coefficients <- function(fit, spec, alpha) {
  b <- .gm_fixef(fit)
  se <- sqrt(diag(.gm_vcov(fit)))
  z <- b / se
  q <- stats::qnorm(1 - alpha / 2)
  labels <- names(b)
  labels[labels == "(Intercept)"] <- "Intercept"
  list(term = .ms_display(labels, spec), b = unname(b), se = unname(se), stat = unname(z),
       p = unname(2 * stats::pnorm(abs(z), lower.tail = FALSE)), low = unname(b - q * se), high = unname(b + q * se))
}

.gm_tests <- function(fit_ss, spec, ss_type) {
  .need("car")
  a <- as.data.frame(suppressMessages(car::Anova(fit_ss, type = if (ss_type == "3") 3L else 2L)))
  a <- a[rownames(a) != "(Intercept)", , drop = FALSE]
  list(term = .ms_display(rownames(a), spec), stat = a[["Chisq"]], df = a[["Df"]], p = a[["Pr(>Chisq)"]])
}

.gm_variance <- function(fit, spec, want_ci, alpha) {
  if (!inherits(fit, "glmmTMB")) return(.mm_variance_components(fit, spec, want_ci, alpha))
  vc <- glmmTMB::VarCorr(fit)$cond
  rows <- list(group = character(0), term = character(0), variance = numeric(0), sd = numeric(0))
  corr <- list(group = character(0), term1 = character(0), term2 = character(0), r = numeric(0))
  for (g in names(vc)) {
    m <- vc[[g]]
    terms <- colnames(m)
    terms[terms == "(Intercept)"] <- "Intercept"
    rows$group <- c(rows$group, rep(.ms_display(g, spec), length(terms)))
    rows$term <- c(rows$term, .ms_display(terms, spec))
    rows$variance <- c(rows$variance, diag(m))
    rows$sd <- c(rows$sd, sqrt(diag(m)))
    r <- attr(m, "correlation")
    if (length(terms) > 1L) {
      for (i in seq_len(length(terms) - 1L)) for (j in (i + 1L):length(terms)) {
        corr$group <- c(corr$group, .ms_display(g, spec))
        corr$term1 <- c(corr$term1, .ms_display(terms[[i]], spec))
        corr$term2 <- c(corr$term2, .ms_display(terms[[j]], spec))
        corr$r <- c(corr$r, r[i, j])
      }
    }
  }
  if (length(corr$r)) rows$correlations <- corr
  if (want_ci) rows$ci_note <- "Profile intervals are available for the binomial, Poisson and Gamma families only."
  rows
}

# Latent-scale ICC for binomial models with random intercepts only.
.gm_icc <- function(fit, spec, family, link) {
  if (family != "binomial" || !link %in% c("logit", "probit") || inherits(fit, "glmmTMB")) return(NULL)
  vc <- as.data.frame(lme4::VarCorr(fit))
  if (any(!is.na(vc$var2)) || any(vc$var1 != "(Intercept)")) return(NULL)
  level1 <- if (link == "logit") pi^2 / 3 else 1
  list(group = .ms_display(vc$grp, spec), icc = vc$vcov / (sum(vc$vcov) + level1))
}

.gm_r2 <- function(fit) {
  if (!requireNamespace("performance", quietly = TRUE)) return(NULL)
  r <- tryCatch(suppressWarnings(suppressMessages(performance::r2_nakagawa(fit))), error = function(e) NULL)
  if (is.null(r)) return(NULL)
  marginal <- suppressWarnings(as.numeric(r$R2_marginal))
  conditional <- suppressWarnings(as.numeric(r$R2_conditional))
  if (length(marginal) != 1L || !is.finite(marginal)) return(NULL)
  list(marginal = marginal, conditional = if (length(conditional) == 1L && is.finite(conditional)) conditional else NA_real_)
}

# Likelihood-ratio test of each random term: dropped, or reduced to its intercept.
.gm_random_tests <- function(fit, spec, d, env, fixed_rhs, family, link, contrasts, nagq) {
  bars <- lme4::findbars(stats::formula(fit))
  text <- vapply(bars, function(b) paste(deparse(b, width.cutoff = 500L), collapse = " "), "")
  n_cols <- function(b) {
    tt <- stats::terms(stats::as.formula(call("~", b[[2L]])))
    length(attr(tt, "term.labels")) + attr(tt, "intercept")
  }
  ll_full <- as.numeric(stats::logLik(fit))
  ll_of <- function(terms) {
    if (length(terms)) {
      f <- stats::as.formula(paste0(fixed_rhs, " + ", paste(sprintf("(%s)", terms), collapse = " + ")), env = env)
      # Quadrature applies to one scalar random effect; reduced models keep it only then.
      k <- if (length(terms) == 1L && nagq > 1L) nagq else 1L
      suppressWarnings(suppressMessages(as.numeric(stats::logLik(.gm_fit(f, d, family, link, contrasts, k)))))
    } else {
      f <- stats::as.formula(fixed_rhs, env = env)
      as.numeric(stats::logLik(suppressWarnings(.gm_fit_fixed(f, d, family, link, contrasts))))
    }
  }
  rows <- lapply(seq_along(bars), function(i) {
    b <- bars[[i]]
    k <- n_cols(b)
    others <- text[-i]
    if (k > 1L) {
      reduced <- c(others, paste("1 |", paste(deparse(b[[3L]], width.cutoff = 500L), collapse = " ")))
      df <- k * (k + 1L) / 2L - 1L
      what <- "slopes removed"
    } else {
      reduced <- others
      df <- 1L
      what <- "term removed"
    }
    ll <- tryCatch(ll_of(reduced), error = function(e) NA_real_)
    stat <- max(2 * (ll_full - ll), 0)
    list(term = .ms_display(text[[i]], spec), what = what, stat = stat, df = df,
         p = stats::pchisq(stat, df, lower.tail = FALSE))
  })
  list(term = vapply(rows, `[[`, "", "term"), what = vapply(rows, `[[`, "", "what"),
       stat = vapply(rows, `[[`, 0, "stat"), df = vapply(rows, `[[`, 0, "df"), p = vapply(rows, `[[`, 0, "p"))
}

.register_actions(list(
  generalized_mixed_model = function(params) {
    if (identical(as.character(params[["missing"]] %||% "listwise"), "mi")) {
      stop("multiple imputation is not available for mixed models yet", call. = FALSE)
    }
    family <- as.character(params[["family"]] %||% "binomial")
    if (!family %in% names(.GM_LINKS)) stop(sprintf("unknown family '%s'", family), call. = FALSE)
    link <- as.character(params[["link"]] %||% "auto")
    if (link == "auto") link <- if (family == "binomial") "logit" else "log"
    if (!link %in% .GM_LINKS[[family]]) {
      stop(sprintf("the %s link is not available for this family (choose: %s)", link,
                   paste(.GM_LINKS[[family]], collapse = ", ")), call. = FALSE)
    }
    estimation <- as.character(params[["estimation"]] %||% "laplace")
    if (!estimation %in% c("laplace", "agq")) stop("estimation must be laplace or agq", call. = FALSE)
    nagq <- if (estimation == "agq") suppressWarnings(as.integer(.num(params[["nagq"]], 15))) else 1L
    if (is.na(nagq) || nagq < 1L || nagq > 50L) stop("quadrature points must be between 2 and 50", call. = FALSE)
    if (estimation == "agq" && family == "negbin") {
      stop("adaptive quadrature is available for the binomial, Poisson and Gamma families; use Laplace", call. = FALSE)
    }
    ss_type <- as.character(params[["ss_type"]] %||% "3")
    if (!ss_type %in% c("2", "3")) stop("the test type must be II or III", call. = FALSE)
    alpha <- .num(params[["alpha"]], 0.05)

    state <- new.env(parent = emptyenv())
    trials <- .glm_trials(params, family)
    response_family <- if (family == "negbin") "negbin" else family
    spec <- .ms_build(params, if (length(trials)) .glm_count_response else
                        .glm_response(response_family, trimws(as.character(params[["event"]] %||% "")), state),
                      extra_columns = if (length(trials)) .glm_trials_column(trials) else NULL,
                      extra_labels = if (length(trials)) c(.n. = trials) else NULL)
    if (length(trials)) spec <- .glm_as_proportion(spec, trials)
    if (!length(spec$groups)) stop("select at least one grouping variable, such as subject or school", call. = FALSE)
    if (length(spec$exposure) && link != "log") {
      stop("exposure enters as log(exposure), so it needs the log link", call. = FALSE)
    }
    d <- spec$d
    random <- .mm_random_terms(params, spec)
    if (estimation == "agq") {
      bars <- lme4::findbars(stats::as.formula(paste("~", random)))
      scalar <- length(bars) == 1L && identical(deparse(bars[[1L]][[2L]]), "1")
      if (!scalar) {
        stop(paste0("adaptive quadrature needs exactly one random intercept and no random slopes; ",
                    "use Laplace for these random terms"), call. = FALSE)
      }
    }
    env <- environment()
    offset <- if (length(spec$exposure)) " + offset(log(.e.))" else ""
    fixed_rhs <- paste0(".y. ~ ", if (length(spec$labels)) paste(spec$labels, collapse = " + ") else "1",
                        if (spec$intercept) "" else " - 1", offset)
    f <- stats::as.formula(paste(fixed_rhs, "+", random), env = env)

    notes <- character(0)
    quietly <- function(contrasts) {
      withCallingHandlers(
        tryCatch(.gm_fit(f, d, family, link, contrasts, nagq), error = function(e) {
          stop(sprintf("the model could not be fitted: %s. Simpler random terms or rescaled covariates may help.",
                       conditionMessage(e)), call. = FALSE)
        }),
        warning = function(w) {
          notes <<- union(notes, conditionMessage(w))
          invokeRestart("muffleWarning")
        },
        message = function(m) {
          notes <<- union(notes, trimws(conditionMessage(m)))
          invokeRestart("muffleMessage")
        })
    }
    fit <- quietly(spec$contrasts)
    fit_ss <- quietly(spec$sum_contrasts)
    if (!inherits(fit_ss, "glmmTMB")) {
      dropped <- names(attr(lme4::getME(fit_ss, "X"), "col.dropped"))
      if (length(dropped)) {
        stop(sprintf(paste0("%s cannot be estimated: it is a combination of other fixed effects, or the design has ",
                            "empty cells. Remove it from the model terms."),
                     .ms_display(dropped[[1L]], spec)), call. = FALSE)
      }
    }
    tmb <- inherits(fit, "glmmTMB")
    singular <- if (tmb) {
      vc <- glmmTMB::VarCorr(fit)$cond
      any(vapply(vc, function(m) any(diag(m) < 1e-8), logical(1L)))
    } else {
      lme4::isSingular(fit)
    }
    converged <- if (tmb) isTRUE(fit$fit$convergence == 0) && isTRUE(fit$sdr$pdHess) else
      !length(fit@optinfo$conv$lme4$messages)
    notes <- notes[!grepl("singular", notes, fixed = TRUE)]
    if (!tmb) notes <- union(notes, as.character(fit@optinfo$conv$lme4$messages))

    pearson <- stats::residuals(fit, type = "pearson")
    df_res <- stats::df.residual(fit)
    dispersion <- if (family %in% c("binomial", "poisson") && df_res > 0) sum(pearson^2) / df_res else NULL
    if (family == "binomial" && !length(trials)) dispersion <- NULL
    group_sizes <- lapply(spec$groups, function(nm) table(d[[spec$map[[nm]]]]))
    ll <- as.numeric(stats::logLik(fit))

    out <- list(
      family = family, link = link, response = spec$y_name, event = state$event, reference = state$reference,
      trials = spec$trials, estimation = estimation, nagq = nagq,
      fixed_formula = if (length(spec$labels)) paste(.ms_display(spec$labels, spec), collapse = " + ") else "1",
      random_formula = .ms_display(gsub("(Intercept)", "1", random, fixed = TRUE), spec),
      intercept = spec$intercept, ss_type = ss_type, alpha = alpha, contrast = spec$contrast,
      weight = spec$weight, exposure = spec$exposure, factors = spec$factors, covariates = spec$covariates,
      groups = spec$groups, unused = spec$unused, n = nrow(d), n_total = spec$n_total, n_excluded = spec$n_excluded,
      missing_mode = spec$missing_mode, missing_by_var = spec$missing_by_var,
      group_counts = list(name = spec$groups, n = vapply(group_sizes, length, 0L),
                          mean = vapply(group_sizes, function(t) mean(as.numeric(t)), 0)),
      singular = singular, converged = converged, notes = notes,
      tests = .gm_tests(fit_ss, spec, ss_type),
      coefficients = .gm_coefficients(fit, spec, alpha),
      variance = .gm_variance(fit, spec, isTRUE(params[["vc_ci"]]), alpha),
      icc = .gm_icc(fit, spec, family, link),
      r2 = .gm_r2(fit),
      dispersion = dispersion,
      theta = if (family == "negbin") unname(glmmTMB::sigma(fit)) else NULL,
      sigma = if (family == "gamma") unname(stats::sigma(fit)) else NULL,
      log_lik = ll, deviance = -2 * ll, aic = stats::AIC(fit), bic = stats::BIC(fit),
      emmeans = .glm_emmeans(fit_ss, spec, d, as.character(params[["emm"]] %||% ""),
                             as.character(params[["adjust"]] %||% "tukey"), alpha),
      planned = .ms_planned(fit_ss, spec, d, params[["planned"]], alpha, as.character(params[["planned_adjust"]] %||% "none"), exp_scale = .ms_ratio_link(fit_ss)),
      coding = spec$coding
    )
    if (!identical(params[["random_tests"]], FALSE)) {
      out$random_tests <- .gm_random_tests(fit, spec, d, env, fixed_rhs, family, link, spec$contrasts, nagq)
    }

    save <- list()
    if (isTRUE(params[["save_fitted"]])) save$fitted <- .lm_pad(stats::fitted(fit), spec)
    if (isTRUE(params[["save_marginal"]])) {
      save$marginal <- .lm_pad(stats::predict(fit, type = "response", re.form = NA), spec)
    }
    if (isTRUE(params[["save_pearson"]])) save$pearson <- .lm_pad(pearson, spec)
    out$syntax <- .syn_try(.syn_glmm(params, spec, d, fit, family, link, nagq, ss_type, state$event, trials))
    if (length(save)) out$save <- save
    out
  }
))
