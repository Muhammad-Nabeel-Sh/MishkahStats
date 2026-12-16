# Mishkah Stats - runnable R code for the model builder's analyses.
#
# Each model-builder action ends by writing the R code that refits its model
# outside the app: read the dataset from a CSV file, drop the cases the app
# dropped, give each factor the app's levels and its exact coding matrix, and fit
# with the formula the app fitted (taken from the fitted object, with the internal
# column names turned back into the dataset's). Tests run this code in vanilla R
# and compare its numbers with the app's.

.syn_q <- function(nm) {
  nm <- as.character(nm)
  ok <- make.names(nm) == nm & !grepl("^\\.", nm)
  # A backslash escapes inside backticks too: left alone, a name could close its own quotes.
  ifelse(ok, nm, paste0("`", gsub("([\\\\`])", "\\\\\\1", nm), "`"))
}

.syn_str <- function(x) paste(deparse(as.character(x), width.cutoff = 500L), collapse = "")

.syn_num <- function(x) paste(deparse(x, width.cutoff = 500L, control = c("keepNA", "digits17")), collapse = "")

# A response or status column as the app used it: the column itself when it is
# already 0/1 with 1 the event, else a comparison with the event value.
.syn_event <- function(raw, name, event) {
  v <- raw[!is.na(raw)]
  if (is.numeric(v) && all(v %in% c(0, 1)) && identical(as.character(event), "1")) return(.syn_q(name))
  sprintf("(as.character(%s) == %s)", .syn_q(name), .syn_str(event))
}

# Internal name -> R expression, longest first so .v1. never clips .v10.
.syn_tokens <- function(spec, extra = character()) {
  map <- c(.y. = .syn_q(spec$y_name),
           stats::setNames(.syn_q(names(spec$map)), unlist(spec$map, use.names = FALSE)),
           if (length(spec$weight)) c(.w. = .syn_q(spec$weight)),
           if (length(spec$exposure)) c(.e. = .syn_q(spec$exposure)))
  map[names(extra)] <- extra
  map[order(-nchar(names(map)))]
}

.syn_sub <- function(text, map) {
  for (tok in names(map)) text <- gsub(tok, map[[tok]], text, fixed = TRUE)
  text
}

.syn_formula <- function(fit) {
  f <- stats::formula(fit)
  environment(f) <- globalenv()
  paste(trimws(deparse(f, width.cutoff = 500L)), collapse = " ")
}

# The whole script. `body` is R code using internal names; `columns` are the
# dataset columns the app required to be present (complete cases).
.syn_script <- function(spec, d, title, body, packages = character(), extra_map = character(),
                        columns = character(), sort_lines = character(), contrasts = spec$contrasts) {
  map <- .syn_tokens(spec, extra_map)
  vars <- unique(c(spec$y_name, spec$factors, spec$covariates, spec$groups, spec$weight, spec$exposure, columns))
  lines <- c(
    sprintf("# R code for: %s", title),
    "# Written by Mishkah Stats. It refits the same model outside the app.",
    "# Save the dataset next to this file as data.csv (Data > Export > CSV), or change the path below.",
    if (length(packages)) sprintf("# Packages: %s.", paste(packages, collapse = ", ")),
    "",
    'data <- utils::read.csv("data.csv", check.names = FALSE, stringsAsFactors = FALSE)',
    "# The app leaves out every case with a missing value in a selected variable.",
    sprintf("data <- data[stats::complete.cases(data[c(%s)]), , drop = FALSE]",
            paste(vapply(vars, .syn_str, ""), collapse = ", ")),
    if (length(spec$weight)) sprintf("data <- data[data[[%s]] > 0, , drop = FALSE]  # zero weights are left out", .syn_str(spec$weight)),
    sort_lines
  )
  for (nm in spec$factors) {
    tok <- spec$map[[nm]]
    lv <- levels(d[[tok]])
    lines <- c(lines, sprintf("data[[%s]] <- factor(as.character(data[[%s]]), levels = %s)", .syn_str(nm), .syn_str(nm), .syn_num(lv)))
    m <- contrasts[[tok]]
    if (!is.null(m)) {
      mat <- sprintf("matrix(%s, nrow = %d, dimnames = list(%s, %s))", .syn_num(as.vector(m)), nrow(m),
                     .syn_num(rownames(m) %||% lv), .syn_num(colnames(m)))
      lines <- c(lines, sprintf("contrasts(data[[%s]], how.many = %d) <- %s", .syn_str(nm), ncol(m), mat))
    }
  }
  for (nm in spec$groups) {
    lines <- c(lines, sprintf("data[[%s]] <- factor(as.character(data[[%s]]))", .syn_str(nm), .syn_str(nm)))
  }
  paste(c(lines, "", .syn_sub(body, map), ""), collapse = "\n")
}

# The sum-to-zero refit for Type III tests, as the app does it: the same model on
# a copy of the data whose factors have sum-to-zero coding (works for every
# fitting function, unlike a contrasts argument).
.syn_sum_refit <- function(spec, call = "fit") {
  if (!length(spec$factors)) return(sprintf("fit_ss <- %s", call))
  c("data_ss <- data",
    vapply(spec$factors, function(nm) sprintf("contrasts(data_ss[[%s]]) <- stats::contr.sum(nlevels(data_ss[[%s]]))",
                                               .syn_str(nm), .syn_str(nm)), ""),
    sprintf("fit_ss <- stats::update(%s, data = data_ss)", call))
}

# Code generation must never break an analysis.
.syn_try <- function(expr) tryCatch(expr, error = function(e) NULL)

# ── one function per dialog ─────────────────────────────────────────────────

.syn_tests_lm <- function(spec, ss_type, what = "fit", test = NULL) {
  stat <- if (is.null(test)) "" else sprintf(", test.statistic = %s", .syn_str(test))
  switch(ss_type,
    "1" = sprintf("stats::anova(%s%s)", what, if (is.null(test)) "" else sprintf(", test = %s", .syn_str(if (test == "LR") "Chisq" else test))),
    "2" = sprintf("car::Anova(%s, type = 2%s)", what, stat),
    "3" = c(.syn_sum_refit(spec, what), sprintf("car::Anova(fit_ss, type = 3%s)", stat)))
}

.syn_linear <- function(spec, d, fit, ss_type, alpha) {
  w <- if (length(spec$weight)) ", weights = .w." else ""
  .syn_script(spec, d, "Linear Models", c(
    sprintf("fit <- stats::lm(%s, data = data%s)", .syn_formula(fit), w),
    "summary(fit)",
    sprintf("stats::confint(fit, level = %s)", format(1 - alpha)),
    "# Tests of model effects (Type III from a sum-to-zero refit, as in the app)",
    .syn_tests_lm(spec, ss_type)), packages = "car")
}

.syn_family_call <- function(family, link) {
  name <- switch(family, binomial = "binomial", poisson = "poisson", quasipoisson = "quasipoisson",
                 gamma = "Gamma", inverse_gaussian = "inverse.gaussian", gaussian = "gaussian")
  sprintf("stats::%s(link = %s)", name, .syn_str(link))
}

.syn_response <- function(params, spec, family, event, trials = character()) {
  if (length(trials)) return(c(.y. = sprintf("I(%s / %s)", .syn_q(spec$y_name), .syn_q(trials)), .w. = .syn_q(trials)))
  if (family == "binomial" && !is.null(event)) {
    return(c(.y. = .syn_event(.as_column(params[["data"]][[spec$y_name]]), spec$y_name, event)))
  }
  character()
}

.syn_glm <- function(params, spec, d, fit, family, link, ss_type, test, alpha, event, trials = character()) {
  w <- if (!is.null(d$.w.)) ", weights = .w." else ""
  call <- if (family == "negbin") {
    sprintf("fit <- MASS::glm.nb(%s, data = data%s, control = stats::glm.control(epsilon = 1e-12, maxit = 500))",
            .syn_formula(fit), w)
  } else {
    sprintf("fit <- stats::glm(%s, family = %s, data = data%s, control = stats::glm.control(epsilon = 1e-15, maxit = 500))",
            .syn_formula(fit), .syn_family_call(family, link), w)
  }
  .syn_script(spec, d, "Generalized Linear Models", c(
    "# A tighter stopping rule than glm()'s default, as in the app.",
    call, "summary(fit)",
    "# Tests of model effects",
    .syn_tests_lm(spec, ss_type, test = if (test %in% c("LR", "Wald")) test else "F")),
    packages = c("car", if (family == "negbin") "MASS"),
    extra_map = .syn_response(params, spec, family, event, trials), columns = trials)
}

.syn_mixed <- function(spec, d, fit, reml, ddf, ss_type) {
  w <- if (!is.null(d$.w.)) ", weights = .w." else ""
  ddf_r <- switch(ddf, "kenward-roger" = "Kenward-Roger", asymptotic = "lme4", "Satterthwaite")
  .syn_script(spec, d, "Mixed Models", c(
    sprintf("fit <- lmerTest::lmer(%s, data = data, REML = %s%s)", .syn_formula(fit), reml, w),
    "summary(fit)",
    "# Tests of fixed effects (Type III from a sum-to-zero refit)",
    if (ss_type == "3") .syn_sum_refit(spec) else "fit_ss <- fit",
    sprintf("stats::anova(fit_ss, type = %s, ddf = %s)", .syn_str(ss_type), .syn_str(ddf_r))),
    packages = c("lmerTest", "lme4"))
}

.syn_mmrm <- function(spec, d, fit, reml, method, repeated, ss_type) {
  w <- if (!is.null(d$.w.)) ", weights = data[[.w.]]" else ""
  lv <- levels(d$.visit.)
  .syn_script(spec, d, "Mixed Models (residual covariance, MMRM)", c(
    "# The covariance follows the visits in their natural order (W2 before W10).",
    sprintf("data$.visit. <- factor(as.character(data[[%s]]), levels = %s)", .syn_str(repeated), .syn_num(lv)),
    sprintf(paste0("fit <- mmrm::mmrm(%s, data = data, reml = %s%s, control = mmrm::mmrm_control(method = %s, ",
                   "optimizer = \"nlminb\", optimizer_control = list(rel.tol = 1e-14, iter.max = 1000, eval.max = 2000)))"),
            .syn_formula(fit), reml, w, .syn_str(method)),
    "summary(fit)",
    if (ss_type == "3") .syn_sum_refit(spec) else "fit_ss <- fit",
    sprintf("car::Anova(fit_ss, type = %s)", .syn_str(if (ss_type == "3") "III" else "II"))),
    packages = c("mmrm", "car"), extra_map = c(.visit. = ".visit."), columns = repeated)
}

.syn_survival <- function(params, spec, d, fit, ties, ss_type, test, status_name, event, entry_name) {
  w <- if (!is.null(d$.w.)) ", weights = .w." else ""
  status <- .syn_event(.as_column(params[["data"]][[status_name]]), status_name, event)
  .syn_script(spec, d, "Survival Models (Cox regression)", c(
    sprintf("fit <- survival::coxph(%s, data = data, ties = %s%s, control = survival::coxph.control(eps = 1e-11, iter.max = 100))",
            .syn_formula(fit), .syn_str(ties), w),
    "summary(fit)",
    "survival::cox.zph(fit)",
    "# Tests of model effects",
    .syn_tests_lm(spec, ss_type, test = test)),
    packages = c("survival", "car"), extra_map = c(.s. = status, if (length(entry_name)) c(.t0. = .syn_q(entry_name))),
    columns = c(status_name, entry_name))
}

.syn_gee <- function(params, spec, d, fit, family, link, corstr, std_err, cluster, order_name, event, trials = character()) {
  w <- if (!is.null(d$.w.)) ", weights = .w." else ""
  key <- if (length(order_name)) sprintf("data[[%s]]", .syn_str(order_name)) else "seq_len(nrow(data))"
  sort_lines <- c(
    "# geeglm reads each cluster as consecutive rows, so sort by cluster (as text, as the app does).",
    sprintf("data <- data[order(as.character(data[[%s]]), %s), , drop = FALSE]", .syn_str(cluster), key),
    if (length(order_name)) {
      sprintf("data$.wave. <- match(data[[%s]], sort(unique(data[[%s]])))", .syn_str(order_name), .syn_str(order_name))
    } else {
      sprintf("data$.wave. <- stats::ave(seq_len(nrow(data)), data[[%s]], FUN = seq_along)", .syn_str(cluster))
    })
  fam <- if (family == "gaussian") sprintf("stats::gaussian(link = %s)", .syn_str(link)) else .syn_family_call(family, link)
  .syn_script(spec, d, "Generalized Estimating Equations", c(
    sprintf(paste0("fit <- geepack::geeglm(%s, data = data, id = %s, waves = .wave., family = %s, corstr = %s, ",
                   "std.err = %s%s, control = geepack::geese.control(epsilon = 1e-12, maxit = 500))"),
            .syn_formula(fit), .syn_q(cluster), fam, .syn_str(corstr), .syn_str(std_err), w),
    "summary(fit)",
    "geepack::QIC(fit)"),
    packages = "geepack", extra_map = c(.syn_response(params, spec, family, event, trials), .wave. = ".wave."),
    columns = c(order_name, trials), sort_lines = sort_lines)
}

.syn_glmm <- function(params, spec, d, fit, family, link, nagq, ss_type, event, trials = character()) {
  w <- if (!is.null(d$.w.)) ", weights = .w." else ""
  call <- if (family == "negbin") {
    sprintf("fit <- glmmTMB::glmmTMB(%s, data = data, family = glmmTMB::nbinom2(link = \"log\")%s)", .syn_formula(fit), w)
  } else {
    sprintf(paste0("fit <- lme4::glmer(%s, data = data, family = %s, nAGQ = %d%s, ",
                   "control = lme4::glmerControl(optimizer = \"bobyqa\", tolPwrss = 1e-12, ",
                   "optCtrl = list(rhoend = 1e-10, maxfun = 1e5)))"),
            .syn_formula(fit), .syn_family_call(family, link), as.integer(nagq), w)
  }
  .syn_script(spec, d, "Generalized Mixed Models", c(
    call, "summary(fit)",
    if (ss_type == "3") .syn_sum_refit(spec) else "fit_ss <- fit",
    sprintf("car::Anova(fit_ss, type = %s)", .syn_str(if (ss_type == "3") "III" else "II"))),
    packages = c(if (family == "negbin") "glmmTMB" else "lme4", "car"),
    extra_map = .syn_response(params, spec, family, event, trials), columns = trials)
}
