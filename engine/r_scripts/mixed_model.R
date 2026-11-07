# Statistics Desktop - Mixed Models on the shared model specification.
#
# Linear mixed models with lmerTest. Tests of fixed effects always come from a
# sum-to-zero fit, the only coding for which Type III is meaningful, with the
# denominator df the user chose (Satterthwaite or Kenward-Roger) or asymptotic
# chi-squares. Random-effect expressions may come from a shared project file, so
# they are parsed and checked against an allow-list before anything is evaluated.

.mm_check_lhs <- function(e, vars) {
  if (is.numeric(e)) {
    if (length(e) == 1L && e %in% c(0, 1)) return(invisible())
    stop("inside a random term, the only numbers allowed are 0 and 1", call. = FALSE)
  }
  if (is.symbol(e)) {
    if (as.character(e) %in% vars) return(invisible())
    stop(sprintf("'%s' in a random term is not a selected factor or covariate", as.character(e)), call. = FALSE)
  }
  if (is.call(e) && is.symbol(e[[1L]]) && is.null(names(e))) {
    fn <- as.character(e[[1L]])
    if ((fn %in% c("+", "-", ":", "*") && length(e) == 3L) || (fn == "(" && length(e) == 2L)) {
      for (a in as.list(e)[-1L]) .mm_check_lhs(a, vars)
      return(invisible())
    }
    stop(sprintf("'%s' is not allowed in a random term", fn), call. = FALSE)
  }
  stop("could not read a random term; write it like (1 + age | subject)", call. = FALSE)
}

.mm_check_rhs <- function(e, groups) {
  if (is.symbol(e)) {
    if (as.character(e) %in% groups) return(invisible())
    stop(sprintf("'%s' after | in a random term is not a selected grouping variable", as.character(e)), call. = FALSE)
  }
  if (is.call(e) && is.symbol(e[[1L]]) && is.null(names(e))) {
    fn <- as.character(e[[1L]])
    if ((fn %in% c("/", ":") && length(e) == 3L) || (fn == "(" && length(e) == 2L)) {
      for (a in as.list(e)[-1L]) .mm_check_rhs(a, groups)
      return(invisible())
    }
    stop(sprintf("'%s' is not allowed after | in a random term", fn), call. = FALSE)
  }
  stop("after | in a random term, use grouping variables only, such as school/class", call. = FALSE)
}

.mm_check_random <- function(e, fixed_vars, groups) {
  if (is.call(e) && is.symbol(e[[1L]]) && is.null(names(e))) {
    fn <- as.character(e[[1L]])
    if (fn == "+" && length(e) == 3L) {
      .mm_check_random(e[[2L]], fixed_vars, groups)
      .mm_check_random(e[[3L]], fixed_vars, groups)
      return(invisible())
    }
    if (fn == "(" && length(e) == 2L) return(.mm_check_random(e[[2L]], fixed_vars, groups))
    if (fn %in% c("|", "||") && length(e) == 3L) {
      .mm_check_lhs(e[[2L]], fixed_vars)
      .mm_check_rhs(e[[3L]], groups)
      return(invisible())
    }
  }
  stop("write random terms like (1 | subject) or (1 + age | subject)", call. = FALSE)
}

# Random part of the formula, in internal names.
.mm_random_terms <- function(params, spec) {
  # [[ ]], because $ would partially match the random_tests option.
  text <- trimws(as.character(params[["random"]] %||% ""))
  fixed_vars <- c(spec$factors, spec$covariates)
  slopes <- .role_names(params, "random_slopes")
  if (nzchar(text)) {
    if (length(slopes)) stop("give either random slopes or typed random terms, not both", call. = FALSE)
    s <- gsub("[\r\n;]+", " + ", text)
    exprs <- tryCatch(parse(text = s, keep.source = FALSE), error = function(e) {
      stop(sprintf("could not read the random terms '%s'. Write them like (1 + age | subject).", text), call. = FALSE)
    })
    if (length(exprs) != 1L) stop("give the random terms as one expression", call. = FALSE)
    .mm_check_random(exprs[[1L]], fixed_vars, spec$groups)
    return(paste(deparse(.ms_subst(exprs[[1L]], spec$map), width.cutoff = 500L), collapse = " "))
  }
  bad <- setdiff(slopes, fixed_vars)
  if (length(bad)) {
    stop(sprintf("random slope '%s' must also be selected as a factor or covariate", bad[[1L]]), call. = FALSE)
  }
  toks <- unlist(spec$map[spec$groups], use.names = FALSE)
  slope_part <- paste(c("1", unlist(spec$map[slopes], use.names = FALSE)), collapse = " + ")
  paste(c(sprintf("(%s | %s)", slope_part, toks[[1L]]), if (length(toks) > 1L) sprintf("(1 | %s)", toks[-1L])),
        collapse = " + ")
}

.mm_fit <- function(f, d, contrasts, reml) {
  .need("lmerTest")
  used <- contrasts[intersect(names(contrasts), all.vars(f))]
  if (!length(used)) used <- NULL
  if (is.null(d$.w.)) {
    lmerTest::lmer(f, data = d, REML = reml, contrasts = used)
  } else {
    lmerTest::lmer(f, data = d, REML = reml, weights = .w., contrasts = used)
  }
}

.mm_tests <- function(fit_ss, spec, ss_type, ddf) {
  a <- as.data.frame(stats::anova(fit_ss, type = c("1" = "I", "2" = "II", "3" = "III")[[ss_type]],
                                  ddf = if (ddf == "kenward-roger") "Kenward-Roger" else "Satterthwaite"))
  f <- a[["F value"]]
  num <- a[["NumDF"]]
  out <- list(term = .ms_display(rownames(a), spec), num_df = num)
  if (ddf == "asymptotic") {
    out$stat <- f * num
    out$p <- stats::pchisq(f * num, num, lower.tail = FALSE)
  } else {
    out$stat <- f
    out$den_df <- a[["DenDF"]]
    out$p <- a[["Pr(>F)"]]
  }
  out
}

.mm_coefficients <- function(fit, spec, ddf, alpha) {
  s <- summary(fit, ddf = if (ddf == "kenward-roger") "Kenward-Roger" else "Satterthwaite")
  tab <- as.data.frame(stats::coef(s))
  b <- tab[["Estimate"]]
  se <- tab[["Std. Error"]]
  stat <- b / se
  if (ddf == "asymptotic") {
    df <- rep(Inf, length(b))
    p <- 2 * stats::pnorm(abs(stat), lower.tail = FALSE)
  } else {
    df <- tab[["df"]]
    p <- 2 * stats::pt(abs(stat), df, lower.tail = FALSE)
  }
  q <- stats::qt(1 - alpha / 2, df)
  labels <- rownames(tab)
  labels[labels == "(Intercept)"] <- "Intercept"
  list(term = .ms_display(labels, spec), b = b, se = se, df = ifelse(is.finite(df), df, NA_real_),
       stat = stat, p = p, low = b - q * se, high = b + q * se)
}

# Variances, SDs and correlations, optionally with profile intervals.
.mm_variance_components <- function(fit, spec, want_ci, alpha) {
  vc <- as.data.frame(lme4::VarCorr(fit))
  is_var <- is.na(vc$var2)
  label <- function(x) {
    x <- as.character(x)
    x[x == "(Intercept)"] <- "Intercept"
    .ms_display(x, spec)
  }
  out <- list(
    group = ifelse(vc$grp[is_var] == "Residual", "Residual", .ms_display(vc$grp[is_var], spec)),
    term = ifelse(vc$grp[is_var] == "Residual", "", label(vc$var1[is_var])),
    variance = vc$vcov[is_var], sd = vc$sdcor[is_var])
  if (any(!is_var)) {
    out$correlations <- list(group = .ms_display(vc$grp[!is_var], spec), term1 = label(vc$var1[!is_var]),
                             term2 = label(vc$var2[!is_var]), r = vc$sdcor[!is_var])
  }
  if (want_ci) {
    prof <- tryCatch(suppressWarnings(suppressMessages(
      stats::confint(fit, parm = "theta_", method = "profile", level = 1 - alpha, oldNames = FALSE))),
      error = function(e) e)
    if (inherits(prof, "error")) {
      out$ci_note <- paste0("Profile intervals could not be computed: ", conditionMessage(prof))
    } else {
      # confint lists every SD and correlation in VarCorr's order.
      prof <- as.matrix(prof)
      out$sd_low <- prof[is_var, 1L]
      out$sd_high <- prof[is_var, 2L]
    }
  }
  out
}

# Nakagawa R2 with Johnson's (2014) extension to random slopes: a term's variance
# is the mean of diag(Z Sigma Z') over the observations.
.mm_r2 <- function(fit) {
  var_fixed <- stats::var(as.vector(lme4::getME(fit, "X") %*% lme4::fixef(fit)))
  vc <- lme4::VarCorr(fit)
  mm <- lme4::getME(fit, "mmList")
  var_random <- sum(mapply(function(z, s) mean(rowSums((z %*% s) * z)), mm, vc[seq_along(vc)]))
  var_error <- stats::sigma(fit)^2
  total <- var_fixed + var_random + var_error
  list(marginal = var_fixed / total, conditional = (var_fixed + var_random) / total)
}

.mm_icc <- function(fit, spec) {
  vc <- as.data.frame(lme4::VarCorr(fit))
  if (any(!is.na(vc$var2)) || any(vc$var1[vc$grp != "Residual"] != "(Intercept)")) return(NULL)
  total <- sum(vc$vcov)
  rows <- vc[vc$grp != "Residual", , drop = FALSE]
  list(group = .ms_display(rows$grp, spec), icc = rows$vcov / total)
}

# Likelihood-ratio test of each random term: dropped, or reduced to its intercept.
.mm_random_tests <- function(fit, spec, d, env, fixed_rhs, offset_terms, contrasts, reml) {
  bars <- lme4::findbars(stats::formula(fit))
  text <- vapply(bars, function(b) paste(deparse(b, width.cutoff = 500L), collapse = " "), "")
  n_cols <- function(b) {
    length(attr(stats::terms(stats::as.formula(call("~", b[[2L]]))), "term.labels")) +
      attr(stats::terms(stats::as.formula(call("~", b[[2L]]))), "intercept")
  }
  ll_full <- as.numeric(stats::logLik(fit, REML = reml))
  fit_with <- function(terms) {
    if (length(terms)) {
      f <- stats::as.formula(paste0(fixed_rhs, " + ", paste(sprintf("(%s)", terms), collapse = " + ")), env = env)
      suppressWarnings(suppressMessages(as.numeric(stats::logLik(.mm_fit(f, d, contrasts, reml), REML = reml))))
    } else {
      f <- stats::as.formula(fixed_rhs, env = env)
      used <- contrasts[intersect(names(contrasts), all.vars(f))]
      if (!length(used)) used <- NULL
      plain <- if (is.null(d$.w.)) {
        stats::lm(f, data = d, contrasts = used)
      } else {
        stats::lm(f, data = d, weights = .w., contrasts = used)
      }
      as.numeric(stats::logLik(plain, REML = reml))
    }
  }
  rows <- lapply(seq_along(bars), function(i) {
    b <- bars[[i]]
    k <- n_cols(b)
    others <- text[-i]
    # Slopes are tested by reducing to the random intercept; an intercept by dropping it.
    if (k > 1L) {
      reduced <- c(others, paste("1 |", paste(deparse(b[[3L]], width.cutoff = 500L), collapse = " ")))
      df <- k * (k + 1L) / 2L - 1L
      what <- "slopes removed"
    } else {
      reduced <- others
      df <- 1L
      what <- "term removed"
    }
    ll <- tryCatch(fit_with(reduced), error = function(e) NA_real_)
    stat <- max(2 * (ll_full - ll), 0)
    list(term = .ms_display(text[[i]], spec), what = what, stat = stat, df = df,
         p = stats::pchisq(stat, df, lower.tail = FALSE))
  })
  list(term = vapply(rows, `[[`, "", "term"), what = vapply(rows, `[[`, "", "what"),
       stat = vapply(rows, `[[`, 0, "stat"), df = vapply(rows, `[[`, 0, "df"), p = vapply(rows, `[[`, 0, "p"))
}

.mm_emmeans <- function(fit_ss, spec, d, text, adjust, alpha, ddf) {
  if (!nzchar(trimws(text))) return(NULL)
  .need("emmeans")
  level <- 1 - alpha
  n <- nrow(d)
  lmer_df <- switch(ddf, "kenward-roger" = "kenward-roger", asymptotic = "asymptotic", "satterthwaite")
  lapply(.lm_emm_specs(text, spec), function(e) {
    toks <- unlist(spec$map[e$main], use.names = FALSE)
    by <- if (length(e$by)) unlist(spec$map[e$by], use.names = FALSE) else NULL
    g <- suppressMessages(emmeans::emmeans(fit_ss, specs = toks, by = by, data = d, lmer.df = lmer_df,
                                           lmerTest.limit = n, pbkrtest.limit = n))
    tab <- as.data.frame(summary(g, level = level, infer = c(TRUE, FALSE)))
    levels_of <- lapply(c(toks, by), function(t) as.character(tab[[t]]))
    names(levels_of) <- c(e$main, e$by)
    out <- list(spec = e$text, main = e$main, by = e$by, levels = levels_of, emmean = tab$emmean, se = tab$SE,
                df = ifelse(is.finite(tab$df), tab$df, NA_real_),
                low = .glm_first_column(tab, c("lower.CL", "asymp.LCL")),
                high = .glm_first_column(tab, c("upper.CL", "asymp.UCL")))
    if (adjust != "skip" && nrow(tab) > 1L) {
      ctr <- emmeans::contrast(g, "pairwise", adjust = adjust)
      sm <- summary(ctr, level = level, infer = c(TRUE, TRUE))
      pt <- as.data.frame(sm)
      label <- as.character(pt$contrast)
      for (nm in c(e$main, e$by)) label <- gsub(spec$map[[nm]], paste0(nm, " "), label, fixed = TRUE)
      out$pairs <- list(
        contrast = label,
        by = if (length(by)) do.call(paste, c(lapply(by, function(t) as.character(pt[[t]])), sep = ", ")) else NULL,
        estimate = pt$estimate, se = pt$SE, df = ifelse(is.finite(pt$df), pt$df, NA_real_),
        stat = .glm_first_column(pt, c("t.ratio", "z.ratio")), p = pt$p.value,
        low = .glm_first_column(pt, c("lower.CL", "asymp.LCL")),
        high = .glm_first_column(pt, c("upper.CL", "asymp.UCL")),
        note = paste0(paste(attr(sm, "mesg"), collapse = ". "), "."))
    }
    if (length(by)) {
      # F from the estimates (emmeans rounds it); its denominator df from emmeans.
      simple <- .lm_simple_effects(g, by, Inf)
      joint <- as.data.frame(emmeans::test(emmeans::contrast(g, "pairwise", adjust = "none"), joint = TRUE, by = by))
      df2 <- joint$df2
      simple$df2 <- ifelse(is.finite(df2), df2, NA_real_)
      simple$p <- stats::pf(simple$f, simple$df1, df2, lower.tail = FALSE)
      out$simple <- simple
    }
    out
  })
}

.register_actions(list(
  mixed_model = function(params) {
    .need("lme4")
    if (identical(as.character(params[["missing"]] %||% "listwise"), "mi")) {
      stop(paste0("multiple imputation is not available for mixed models yet: clustered data need a multilevel ",
                  "imputation model, and a single-level one biases the variance components. Missing responses ",
                  "need no imputation here: the likelihood uses every observed measurement, which is valid when ",
                  "they are missing at random."), call. = FALSE)
    }
    spec <- .ms_build(params)
    if (!length(spec$groups)) stop("select at least one grouping variable, such as subject or school", call. = FALSE)
    d <- spec$d
    alpha <- .num(params$alpha, 0.05)
    reml <- as.character(params$method %||% "reml") != "ml"
    ddf <- as.character(params$ddf %||% "satterthwaite")
    if (!ddf %in% c("satterthwaite", "kenward-roger", "asymptotic")) stop("unknown df method", call. = FALSE)
    if (ddf == "kenward-roger" && !reml) stop("Kenward-Roger needs REML estimation", call. = FALSE)
    ss_type <- as.character(params$ss_type %||% "3")
    if (!ss_type %in% c("1", "2", "3")) stop("the test type must be I, II or III", call. = FALSE)

    random <- .mm_random_terms(params, spec)
    env <- environment()
    fixed_rhs <- paste0(".y. ~ ", paste(spec$labels, collapse = " + "), if (spec$intercept) "" else " - 1")
    f <- stats::as.formula(paste(fixed_rhs, "+", random), env = env)

    notes <- character(0)
    quietly <- function(contrasts) {
      withCallingHandlers(
        tryCatch(.mm_fit(f, d, contrasts, reml), error = function(e) {
          msg <- conditionMessage(e)
          if (grepl("number of observations .* number of random effects|number of levels of each grouping", msg)) {
            stop(paste0("each group needs repeated observations, and the data do not have enough for these ",
                        "random effects. Simplify the random terms."), call. = FALSE)
          }
          stop(sprintf("the model could not be fitted: %s", msg), call. = FALSE)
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
    dropped <- names(attr(lme4::getME(fit_ss, "X"), "col.dropped"))
    if (length(dropped)) {
      stop(sprintf(paste0("%s cannot be estimated: it is a combination of other fixed effects, or the design has ",
                          "empty cells. Remove it from the model terms."),
                   .ms_display(dropped[[1L]], spec)), call. = FALSE)
    }
    singular <- lme4::isSingular(fit)
    # lme4 reports "boundary (singular) fit" through a message; say it once, in plain words.
    notes <- notes[!grepl("singular", notes, fixed = TRUE)]
    conv <- fit@optinfo$conv$lme4$messages
    notes <- union(notes, as.character(conv))

    group_sizes <- lapply(spec$groups, function(nm) table(d[[spec$map[[nm]]]]))
    residuals_conditional <- stats::residuals(fit)
    fitted_conditional <- stats::fitted(fit)
    fitted_marginal <- as.vector(lme4::getME(fit, "X") %*% lme4::fixef(fit))

    out <- list(
      response = spec$y_name, fixed_formula = paste(.ms_display(attr(stats::terms(stats::lm(
        stats::as.formula(fixed_rhs, env = env), data = d)), "term.labels"), spec), collapse = " + "),
      random_formula = .ms_display(gsub("(Intercept)", "1", random, fixed = TRUE), spec),
      intercept = spec$intercept, reml = reml, ddf = ddf, ss_type = ss_type, alpha = alpha, contrast = spec$contrast,
      weight = spec$weight, factors = spec$factors, covariates = spec$covariates, groups = spec$groups,
      unused = spec$unused, n = nrow(d), n_total = spec$n_total, n_excluded = spec$n_excluded,
      missing_mode = spec$missing_mode, missing_by_var = spec$missing_by_var,
      group_counts = list(name = spec$groups, n = vapply(group_sizes, length, 0L),
                          min = vapply(group_sizes, function(t) as.integer(min(t)), 0L),
                          mean = vapply(group_sizes, function(t) mean(as.numeric(t)), 0),
                          max = vapply(group_sizes, function(t) as.integer(max(t)), 0L)),
      singular = singular, notes = notes,
      tests = .mm_tests(fit_ss, spec, ss_type, ddf),
      coefficients = .mm_coefficients(fit, spec, ddf, alpha),
      variance = .mm_variance_components(fit, spec, isTRUE(params$vc_ci), alpha),
      icc = .mm_icc(fit, spec),
      r2 = .mm_r2(fit),
      # -2 log-likelihood: the "REML criterion" lme4 prints for a REML fit.
      log_lik = as.numeric(stats::logLik(fit)), deviance = -2 * as.numeric(stats::logLik(fit)),
      aic = stats::AIC(fit), bic = stats::BIC(fit), sigma = stats::sigma(fit),
      emmeans = .mm_emmeans(fit_ss, spec, d, as.character(params$emm %||% ""),
                            as.character(params$adjust %||% "tukey"), alpha, ddf)
    )
    if (!identical(params$random_tests, FALSE)) {
      out$random_tests <- .mm_random_tests(fit, spec, d, env, fixed_rhs, NULL, spec$contrasts, reml)
    }
    if (isTRUE(params$blups)) {
      re <- as.data.frame(lme4::ranef(fit, condVar = FALSE))
      if (nrow(re) <= 500L) {
        term <- as.character(re$term)
        term[term == "(Intercept)"] <- "Intercept"
        out$blups <- list(group = .ms_display(re$grpvar, spec), level = as.character(re$grp),
                          term = .ms_display(term, spec), value = re$condval)
      } else {
        notes <- c(notes, "More than 500 random effects, so they are not listed.")
        out$notes <- notes
      }
    }

    plot_n <- 5000L
    take <- if (nrow(d) > plot_n) unique(round(seq(1, nrow(d), length.out = plot_n))) else seq_len(nrow(d))
    std <- residuals_conditional / stats::sigma(fit)
    sorted <- sort(as.numeric(std))
    theoretical <- stats::qnorm(stats::ppoints(length(sorted)))
    out$plot <- list(fitted = as.numeric(fitted_conditional)[take], residuals = as.numeric(residuals_conditional)[take],
                     qq_x = theoretical[take], qq_y = sorted[take], thinned = nrow(d) > plot_n)

    save <- list()
    if (isTRUE(params$save_fitted)) save$fitted <- .lm_pad(fitted_conditional, spec)
    # [[ ]], because $ would partially match save_marginal_residuals.
    if (isTRUE(params[["save_marginal"]])) save$marginal <- .lm_pad(fitted_marginal, spec)
    if (isTRUE(params$save_residuals)) save$residuals <- .lm_pad(residuals_conditional, spec)
    if (isTRUE(params$save_marginal_residuals)) save$marginal_residuals <- .lm_pad(d$.y. - fitted_marginal, spec)
    if (isTRUE(params$save_standardized)) save$standardized <- .lm_pad(std, spec)
    if (length(save)) out$save <- save
    out
  }
))
