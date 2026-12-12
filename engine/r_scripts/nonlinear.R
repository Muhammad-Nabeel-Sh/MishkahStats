# Mishkah Stats — nonlinear regression with a user-typed model (stats::nls).
#
# The model expression and the parameter names come from the user, and may
# come from a shared project file, so they are parsed and checked against an
# allow-list before anything is evaluated. Only the selected variables, the
# parameters given starting values, numeric literals, `pi` and the arithmetic
# and elementary functions stats::deriv() differentiates may appear.
# Assignment, indexing, `::`, function definitions and every other call are
# rejected, so a model cannot run code.
#
# Derivatives are exact (stats::deriv), not finite differences, so converged
# estimates are limited by the problem's conditioning rather than by
# derivative error. The default Levenberg-Marquardt iteration brings distant
# starting values into range and iterates to full double precision; the
# Gauss-Newton and PORT choices run stats::nls() exactly as R does. Inference
# (SEs from sigma^2 (J'J)^-1, t tests, Wald or profile intervals) always
# comes from an nls() fit at the converged estimates.

.NLS_UNARY <- c("exp", "log", "log10", "log2", "log1p", "expm1", "sqrt",
                "sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh",
                "pnorm", "dnorm", "gamma", "lgamma")
.NLS_MAX_CHARS <- 2000L

.nls_check <- function(e, allowed) {
  if (is.numeric(e)) {
    if (length(e) == 1L && is.finite(e)) return(invisible())
  } else if (is.symbol(e)) {
    nm <- as.character(e)
    if (nm %in% c(allowed, "pi")) return(invisible())
    stop(sprintf(paste0("'%s' in the model is neither a selected predictor nor a ",
                        "parameter with a starting value"), nm), call. = FALSE)
  } else if (is.call(e) && is.symbol(e[[1L]]) && is.null(names(e))) {
    fn <- as.character(e[[1L]])
    nargs <- length(e) - 1L
    if ((fn %in% .NLS_UNARY && nargs == 1L) || (fn == "(" && nargs == 1L) ||
        (fn %in% c("+", "-") && nargs %in% 1:2) || (fn %in% c("*", "/", "^") && nargs == 2L)) {
      for (a in as.list(e)[-1L]) .nls_check(a, allowed)
      return(invisible())
    }
    stop(sprintf("'%s' is not allowed in a model expression (allowed: + - * / ^ ( ), %s and pi)",
                 fn, paste(.NLS_UNARY, collapse = ", ")), call. = FALSE)
  }
  stop(sprintf("'%s' is not allowed in a model expression",
               paste(deparse(e), collapse = " ")), call. = FALSE)
}

# "b1 = 500, b2 = 1e-4" (commas, semicolons or new lines) -> named numeric.
.nls_start <- function(txt, reserved) {
  txt <- gsub("−", "-", paste(unlist(txt), collapse = ","), fixed = TRUE)
  parts <- trimws(unlist(strsplit(txt, "[,;\n]")))
  parts <- parts[nzchar(parts)]
  if (!length(parts)) {
    stop("give every parameter a starting value, e.g. 'b1 = 1, b2 = 0.1'", call. = FALSE)
  }
  m <- regmatches(parts, regexec("^([A-Za-z][A-Za-z0-9_.]*)\\s*=\\s*(\\S+)$", parts))
  bad <- lengths(m) != 3L
  if (any(bad)) {
    stop(sprintf("starting value '%s' is not of the form name = number", parts[bad][[1L]]),
         call. = FALSE)
  }
  nm <- vapply(m, `[[`, "", 2L)
  val <- suppressWarnings(as.numeric(vapply(m, `[[`, "", 3L)))
  if (any(!is.finite(val))) {
    stop(sprintf("the starting value of '%s' is not a finite number", nm[!is.finite(val)][[1L]]),
         call. = FALSE)
  }
  if (any(make.names(nm) != nm)) {
    stop(sprintf("'%s' cannot be used as a parameter name", nm[make.names(nm) != nm][[1L]]),
         call. = FALSE)
  }
  if (anyDuplicated(nm)) {
    stop(sprintf("parameter '%s' is given twice", nm[duplicated(nm)][[1L]]), call. = FALSE)
  }
  clash <- intersect(nm, reserved)
  if (length(clash)) {
    stop(sprintf("parameter '%s' has the name of a variable or function; rename it", clash[[1L]]),
         call. = FALSE)
  }
  stats::setNames(val, nm)
}

# R's nls() convergence criterion (relative offset, Bates & Watts 1981): the
# part of the residual vector the parameters could still explain, relative to
# the part they cannot. `so` is nls.control()'s scaleOffset (see the handler),
# which nlsModel() turns into (n - p) * so^2 in the denominator.
.nls_rel_offset <- function(J, r, so = 0) {
  p <- ncol(J)
  qj <- qr(J)
  if (qj$rank < p) return(NA_real_)
  rr <- qr.qty(qj, r)
  sqrt(sum(rr[seq_len(p)]^2) / ((length(r) - p) * so^2 + sum(rr[-seq_len(p)]^2)))
}

# Levenberg-Marquardt with Marquardt's scaling, on the augmented least-squares
# system [J; sqrt(mu) D] s = [r; 0] (QR, so the condition number is not
# squared), until no step lowers the residual sum of squares. Near the optimum
# that test is blind (the possible decrease is below the rounding noise of the
# sum), so full Gauss-Newton steps then continue for as long as the relative
# offset, which is first-order in the parameter error, keeps falling.
.nls_lm <- function(evalf, y, theta, maxiter, so) {
  cur <- evalf(theta)
  r <- y - as.vector(cur)
  J <- attr(cur, "gradient")
  ss <- sum(r^2)
  p <- length(theta)
  mu <- 1e-3
  tries <- 0L
  accepted <- 0L
  while (accepted < maxiter && tries < 20L * maxiter) {
    tries <- tries + 1L
    d <- sqrt(colSums(J^2))
    d[!is.finite(d) | d == 0] <- 1
    step <- tryCatch(qr.coef(qr(rbind(J, diag(sqrt(mu) * d, p))), c(r, numeric(p))),
                     error = function(e) NULL)
    new <- if (is.null(step) || anyNA(step)) NULL else tryCatch(evalf(theta + step), error = function(e) NULL)
    nss <- if (is.null(new)) NA_real_ else sum((y - as.vector(new))^2)
    if (is.finite(nss) && nss < ss && all(is.finite(attr(new, "gradient")))) {
      theta <- theta + step
      r <- y - as.vector(new)
      J <- attr(new, "gradient")
      ss <- nss
      accepted <- accepted + 1L
      mu <- max(mu / 10, 1e-15)
    } else {
      off <- .nls_rel_offset(J, r, so)
      if (mu > 1e16 || (is.finite(off) && off <= 1e-10)) break
      mu <- mu * 10
    }
  }
  off <- .nls_rel_offset(J, r, so)
  for (k in seq_len(20L)) {
    if (!is.finite(off)) break
    step <- tryCatch(qr.coef(qr(J), r), error = function(e) NULL)
    new <- if (is.null(step) || anyNA(step)) NULL else tryCatch(evalf(theta + step), error = function(e) NULL)
    if (is.null(new) || !all(is.finite(new)) || !all(is.finite(attr(new, "gradient")))) break
    nr <- y - as.vector(new)
    noff <- .nls_rel_offset(attr(new, "gradient"), nr, so)
    if (!is.finite(noff) || noff >= off || sum(nr^2) > ss * (1 + 1e-9)) break
    theta <- theta + step
    r <- nr
    J <- attr(new, "gradient")
    ss <- sum(nr^2)
    off <- noff
    accepted <- accepted + 1L
  }
  list(theta = theta, iterations = accepted, rss = ss, offset = off)
}

.nls_hint <- function(msg, algorithm) {
  other <- if (algorithm == "lm") "" else " or the Levenberg-Marquardt algorithm"
  if (grepl("singular gradient", msg, fixed = TRUE)) {
    return(paste0(" The parameters cannot all be estimated from these data at these values: ",
                  "the starting values may be far from the solution, or the model may have ",
                  "more parameters than the data can determine. Try other starting values", other, "."))
  }
  if (grepl("minFactor|maximum|did not converge", msg)) {
    return(paste0(" Try other starting values, more iterations", other, "."))
  }
  if (grepl("NA/NaN/Inf|infinity|[Mm]issing value", msg)) {
    return(paste0(" The model produced missing or infinite values during the iterations ",
                  "(e.g. exp() overflowing). Try starting values closer to the solution", other, "."))
  }
  ""
}

.register_actions(list(

  nonlinear_regression = function(params) {
    resp <- .role_names(params, "dv")
    if (!length(resp)) stop("select the response variable", call. = FALSE)
    resp <- resp[[1L]]
    preds <- setdiff(.role_names(params, "predictors"), resp)
    algorithm <- as.character(params[["algorithm"]] %||% "lm")
    if (!algorithm %in% c("lm", "gauss_newton", "port")) {
      stop(sprintf("unknown algorithm '%s'", algorithm), call. = FALSE)
    }
    maxiter <- as.integer(.num(params[["max_iter"]], 200))
    tol <- .num(params[["tolerance"]], 1e-5)
    alpha <- .num(params[["alpha"]], 0.05)
    ci_method <- as.character(params[["ci_method"]] %||% "wald")

    # ── the model ──
    text <- gsub("−", "-", paste(unlist(params[["model"]] %||% ""), collapse = " "), fixed = TRUE)
    if (!nzchar(trimws(text))) {
      stop("type the model expression, e.g. b1 * (1 - exp(-b2 * x))", call. = FALSE)
    }
    if (nchar(text) > .NLS_MAX_CHARS) {
      stop(sprintf("the model expression is longer than %d characters", .NLS_MAX_CHARS), call. = FALSE)
    }
    ex <- tryCatch(parse(text = text, keep.source = FALSE), error = function(e) {
      stop(sprintf("the model expression does not parse: %s", conditionMessage(e)), call. = FALSE)
    })
    if (length(ex) != 1L) stop("enter a single model expression", call. = FALSE)
    rhs <- ex[[1L]]
    if (is.call(rhs) && identical(rhs[[1L]], as.name("~"))) {
      if (length(rhs) != 3L || !identical(rhs[[2L]], as.name(resp))) {
        stop(sprintf("a model written as '... ~ ...' must have the response ('%s') on the left", resp),
             call. = FALSE)
      }
      rhs <- rhs[[3L]]
    }
    if (resp %in% all.vars(rhs)) {
      stop(sprintf("the response '%s' cannot appear in the model expression", resp), call. = FALSE)
    }
    start <- .nls_start(params[["start"]], reserved = c(resp, preds, .NLS_UNARY, "pi"))
    pnames <- names(start)
    .nls_check(rhs, c(preds, pnames))
    unused_p <- setdiff(pnames, all.vars(rhs))
    if (length(unused_p)) {
      stop(sprintf("parameter '%s' has a starting value but does not appear in the model",
                   unused_p[[1L]]), call. = FALSE)
    }
    used <- intersect(preds, all.vars(rhs))

    # ── the data (complete cases over the response and the variables used) ──
    d <- .frame_of(params, c(resp, used))
    for (nm in names(d)) {
      if (!is.numeric(d[[nm]])) stop(sprintf("'%s' is not numeric", nm), call. = FALSE)
    }
    d <- d[stats::complete.cases(d), , drop = FALSE]
    n <- nrow(d)
    p <- length(pnames)
    if (n <= p) {
      stop(sprintf("need more complete observations (%d) than parameters (%d)", n, p), call. = FALSE)
    }
    # Variables become .v1, .v2, ... so any column name works in the formula.
    vnames <- paste0(".v", seq_along(used))
    rhs_safe <- do.call("substitute", list(rhs, stats::setNames(lapply(vnames, as.name), used)))
    safe <- data.frame(.y = d[[resp]])
    for (i in seq_along(used)) safe[[vnames[[i]]]] <- d[[used[[i]]]]

    # ── exact derivatives ──
    # Where an exact derivative is undefined at a data point although the model
    # value is finite (b1 * x^b2 at x = 0 gives 0 * log(0)), that entry alone
    # is replaced by a central difference.
    gfun <- stats::deriv(rhs_safe, pnames, function.arg = c(pnames, vnames))
    numerical <- FALSE
    model_fn <- function(...) {
      a <- list(...)
      out <- do.call(gfun, a)
      G <- attr(out, "gradient")
      bad <- !is.finite(G)
      if (any(bad) && all(is.finite(out))) {
        for (k in which(colSums(bad) > 0)) {
          h <- 6e-6 * max(abs(a[[k]]), 1)
          up <- a; up[[k]] <- a[[k]] + h
          dn <- a; dn[[k]] <- a[[k]] - h
          cd <- (as.vector(do.call(gfun, up)) - as.vector(do.call(gfun, dn))) / (2 * h)
          G[bad[, k], k] <- cd[bad[, k]]
        }
        attr(out, "gradient") <- G
        numerical <<- TRUE
      }
      out
    }
    env <- new.env(parent = baseenv())
    assign(".f", model_fn, envir = env)
    form <- stats::as.formula(call("~", as.name(".y"),
                                   as.call(c(as.name(".f"), lapply(c(pnames, vnames), as.name)))),
                              env = env)
    vars <- as.list(safe[vnames])
    evalf <- function(theta) do.call(model_fn, c(as.list(unname(theta)), unname(vars)))
    v0 <- tryCatch(evalf(start), error = function(e) NULL)
    if (is.null(v0) || !all(is.finite(v0)) || !all(is.finite(attr(v0, "gradient")))) {
      stop(paste0("the model gives missing or infinite values at the starting values (for ",
                  "example the log or square root of a negative number); change the starting values"),
           call. = FALSE)
    }

    # ── fit ──
    # Noise floor for the convergence test (nls.control's scaleOffset, which
    # R's documentation recommends for near-exact data): the residuals cannot
    # be resolved better than the rounding error of the model values, so the
    # parameters count as converged once the part of the residuals they could
    # still explain is ~10 rounding units. On noisy data this changes nothing.
    so <- 10 * .Machine$double.eps * sqrt(mean(safe$.y^2)) / tol
    warns <- character(0)
    keep_warning <- function(w) {
      warns <<- c(warns, conditionMessage(w))
      invokeRestart("muffleWarning")
    }
    lm_iter <- 0L
    fit <- tryCatch(withCallingHandlers({
      if (algorithm == "lm") {
        lmf <- .nls_lm(evalf, safe$.y, start, maxiter, so)
        lm_iter <- lmf$iterations
        if (is.na(lmf$offset)) {
          stop("singular gradient at the estimates", call. = FALSE)
        }
        if (lmf$offset > tol) {
          stop(sprintf("the fit did not converge (relative offset %.3g after %d iterations)",
                       lmf$offset, lmf$iterations), call. = FALSE)
        }
        # Converged: nls() from the estimates stops at once and provides inference.
        # (Profile intervals re-fit with this control, so maxiter must stay usable.)
        stats::nls(form, data = safe, start = as.list(lmf$theta),
                   control = stats::nls.control(maxiter = max(maxiter, 50L), tol = tol, scaleOffset = so,
                                                warnOnly = TRUE))
      } else {
        stats::nls(form, data = safe, start = as.list(start),
                   algorithm = if (algorithm == "port") "port" else "default",
                   control = stats::nls.control(maxiter = maxiter, tol = tol, scaleOffset = so))
      }
    }, warning = keep_warning), error = function(e) {
      msg <- conditionMessage(e)
      stop(paste0(sub("\\.$", "", msg), ".", .nls_hint(msg, algorithm)), call. = FALSE)
    })
    conv <- fit$convInfo
    if (!isTRUE(conv$isConv)) {
      stop(paste0("the fit did not converge: ", conv$stopMessage, ".", .nls_hint("did not converge", algorithm)),
           call. = FALSE)
    }

    # ── inference ──
    s <- summary(fit, correlation = TRUE)
    cf <- s$coefficients
    df_res <- as.integer(s$df[[2L]])
    q <- stats::qt(1 - alpha / 2, df_res)
    ci_low <- cf[, 1L] - q * cf[, 2L]
    ci_high <- cf[, 1L] + q * cf[, 2L]
    ci_note <- NULL
    if (ci_method == "profile") {
      pr <- tryCatch(withCallingHandlers(suppressMessages(stats::confint(fit, level = 1 - alpha)),
                                         warning = keep_warning),
                     error = function(e) e)
      if (inherits(pr, "error")) {
        ci_method <- "wald"
        ci_note <- sprintf("Profile intervals could not be computed (%s); Wald intervals are shown.",
                           conditionMessage(pr))
      } else {
        pr <- matrix(as.numeric(pr), nrow = p)
        ci_low <- pr[, 1L]
        ci_high <- pr[, 2L]
      }
    }
    fitted <- as.numeric(stats::fitted(fit))
    res <- as.numeric(stats::residuals(fit))
    rss <- sum(res^2)
    curve <- NULL
    if (length(used) == 1L) {
      grid <- seq(min(safe$.v1), max(safe$.v1), length.out = 200L)
      cy <- tryCatch(as.numeric(stats::predict(fit, newdata = data.frame(.v1 = grid))),
                     error = function(e) NULL)
      if (!is.null(cy)) curve <- list(x = grid, y = cy)
    }
    list(
      n = n, p = p, df = df_res, response = resp, variables = used,
      unused = setdiff(preds, used),
      model = paste(deparse(rhs, width.cutoff = 500L), collapse = " "),
      params = pnames, start = unname(start),
      estimates = unname(cf[, 1L]), ses = unname(cf[, 2L]),
      ts = unname(cf[, 3L]), ps = unname(cf[, 4L]),
      ci_low = unname(ci_low), ci_high = unname(ci_high),
      ci_method = ci_method, ci_note = ci_note, alpha = alpha,
      rss = rss, sigma = s$sigma,
      r2 = 1 - rss / sum((safe$.y - mean(safe$.y))^2),
      aic = stats::AIC(fit), bic = stats::BIC(fit),
      correlation = unname(s$correlation),
      algorithm = algorithm, tolerance = tol,
      iterations = lm_iter + as.integer(conv$finIter),
      offset = .nls_rel_offset(fit$m$gradient(), fit$m$resid(), so),
      stop_message = conv$stopMessage, numerical_derivatives = numerical,
      observed = safe$.y, fitted = fitted, residuals = res,
      x = if (length(used) == 1L) safe$.v1 else NULL,
      curve = curve, notes = unique(warns),
      method = "R stats::nls (exact derivatives)"
    )
  }
))
