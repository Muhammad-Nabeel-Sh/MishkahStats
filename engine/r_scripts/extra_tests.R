# Analyses added from the additions backlog (now docs/ROADMAP.md) (second tier).
#
#   competing_risks   cmprsk::cuminc — Aalen-Johansen cumulative incidence and Gray's test
#   case_crossover    survival::clogit — conditional logistic regression on case/control periods
#
# Result builders live in engine/extra_tests_methods.py.

competing_risks <- function(params) {
  .need("cmprsk")
  time <- .numvec(.vec(params, "time"))
  status <- .numvec(.vec(params, "status"))
  if (is.null(time) || is.null(status)) stop("select a time and an event-type column")
  grp <- .vec(params, "group")
  d <- data.frame(time = time, status = status)
  if (!is.null(grp)) d$group <- as.character(grp)
  d <- d[stats::complete.cases(d), , drop = FALSE]
  if (nrow(d) < 5) stop("need at least 5 complete rows")
  if (any(d$time < 0)) stop("times must not be negative")
  if (any(d$status != round(d$status)) || any(d$status < 0)) {
    stop("code the event type as 0 = censored and 1, 2, ... for each type of event")
  }
  if (!any(d$status > 0)) stop("no events (codes above 0)")
  ci <- if (is.null(grp)) cmprsk::cuminc(d$time, d$status, cencode = 0)
        else cmprsk::cuminc(d$time, d$status, d$group, cencode = 0)
  curves <- list()
  for (nm in setdiff(names(ci), "Tests")) {
    cur <- ci[[nm]]
    curves[[length(curves) + 1]] <- list(name = nm, time = as.numeric(cur$time),
                                         est = as.numeric(cur$est), var = as.numeric(cur$var))
  }
  probe <- unique(as.numeric(stats::quantile(d$time[d$status > 0], c(0.25, 0.5, 0.75), names = FALSE)))
  tp <- cmprsk::timepoints(ci, probe)
  tests <- NULL
  if (!is.null(ci$Tests)) {
    tt <- ci$Tests
    tests <- lapply(seq_len(nrow(tt)), function(i) list(
      cause = rownames(tt)[i], stat = .safe(tt[i, "stat"]), p = .safe(tt[i, "pv"]), df = .safe(tt[i, "df"])))
  }
  list(curves = curves, tests = tests, probe = probe,
       est = lapply(seq_len(nrow(tp$est)), function(i) list(name = rownames(tp$est)[i],
                                                            est = as.numeric(tp$est[i, ]),
                                                            var = as.numeric(tp$var[i, ]))),
       n = nrow(d), n_events = as.list(table(d$status[d$status > 0])),
       grouped = !is.null(grp), method = "cmprsk::cuminc (Aalen-Johansen; Gray's test)")
}

case_crossover <- function(params) {
  .need("survival")
  case <- .numvec(.vec(params, "case"))
  stratum <- .vec(params, "stratum")
  ex <- .role_names(params, "exposures")
  if (is.null(case) || is.null(stratum) || !length(ex)) stop("select the case indicator, the person/stratum ID and at least one exposure")
  d <- .frame_of(params, ex)
  d$.case <- case
  d$.stratum <- as.character(stratum)
  d <- d[stats::complete.cases(d), , drop = FALSE]
  if (!all(d$.case %in% c(0, 1))) stop("the case indicator must be 0 (control period) or 1 (case period)")
  informative <- tapply(d$.case, d$.stratum, function(v) any(v == 1) && any(v == 0))
  if (sum(informative) < 3) stop("need at least 3 strata that contain both a case and a control period")
  f <- .mk_formula(".case", ex)
  strata <- survival::strata; coxph <- survival::coxph; Surv <- survival::Surv  # clogit evaluates these here
  f <- stats::update(f, . ~ . + strata(.stratum))
  fit <- survival::clogit(f, data = d, method = "exact")
  s <- summary(fit)
  co <- s$coefficients
  ci <- suppressMessages(stats::confint(fit))
  rows <- lapply(seq_len(nrow(co)), function(i) list(
    term = rownames(co)[i], coef = co[i, "coef"], se = co[i, "se(coef)"], or = co[i, "exp(coef)"],
    lo = exp(ci[i, 1]), hi = exp(ci[i, 2]), z = co[i, "z"], p = co[i, "Pr(>|z|)"]))
  list(terms = rows, lr = .safe(s$logtest["test"]), lr_df = .safe(s$logtest["df"]), lr_p = .safe(s$logtest["pvalue"]),
       n = nrow(d), n_strata = length(unique(d$.stratum)), n_informative = sum(informative),
       n_case = sum(d$.case == 1), method = "survival::clogit (exact conditional likelihood)")
}

.register_actions(list(
  competing_risks = competing_risks,
  case_crossover = case_crossover
))
