# Mishkah Stats - multiple imputation of a dataset (SPSS's Multiple Imputation >
# Impute Missing Data Values). The selected variables are imputed m times by chained
# equations (mice: predictive mean matching for numbers, logistic, multinomial or
# proportional-odds regression for factors), each using all the others. The engine
# stacks the m completed copies into a new dataset with an Imputation_ column, and
# every analysis of that dataset then runs once per imputation and is pooled.

.register_actions(list(
  dataset_impute = function(params) {
    .need("mice")
    cols <- as.character(unlist(params[["columns"]]))
    if (!length(cols)) stop("select the variables to impute and to use in the imputation model", call. = FALSE)
    d <- as.data.frame(lapply(cols, function(nm) {
      v <- params[["data"]][[nm]]
      v <- unlist(lapply(v, function(x) if (is.null(x)) NA else x))
      if (is.character(v)) factor(v) else as.numeric(v)
    }), stringsAsFactors = FALSE)
    names(d) <- make.names(cols, unique = TRUE)
    m <- as.integer(.num(params[["m"]], 5))
    if (is.na(m) || m < 2L || m > 100L) stop("the number of imputations must be between 2 and 100", call. = FALSE)
    maxit <- as.integer(.num(params[["maxit"]], 10))
    seed <- as.integer(.num(params[["seed"]], 1))
    if (!anyNA(d)) stop("none of the selected variables has missing values", call. = FALSE)
    method <- mice::make.method(d)
    notes <- character(0)
    imp <- withCallingHandlers(
      mice::mice(d, m = m, maxit = maxit, seed = seed, method = method, printFlag = FALSE),
      warning = function(w) {
        notes <<- union(notes, conditionMessage(w))
        invokeRestart("muffleWarning")
      })
    incomplete <- names(d)[vapply(d, anyNA, logical(1L))]
    out <- lapply(seq_len(m), function(i) {
      ci <- mice::complete(imp, i)
      stats::setNames(lapply(incomplete, function(nm) {
        v <- ci[[nm]]
        if (is.factor(v)) as.character(v) else as.numeric(v)
      }), cols[match(incomplete, names(d))])
    })
    left <- vapply(incomplete, function(nm) anyNA(mice::complete(imp, 1L)[[nm]]), logical(1L))
    if (any(left)) {
      stop(sprintf("the imputation left values of '%s' missing, usually because it is collinear with other variables",
                   cols[match(incomplete[left][[1L]], names(d))]), call. = FALSE)
    }
    list(imputations = out, variables = cols[match(incomplete, names(d))],
         methods = unname(method[incomplete]),
         n_missing = unname(vapply(incomplete, function(nm) sum(is.na(d[[nm]])), integer(1L))),
         m = m, maxit = maxit, seed = seed, notes = notes)
  }
))
