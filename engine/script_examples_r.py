"""Bundled **R** example scripts for the Script editor.

These mirror the Python examples (same categories, same topics) using R idioms
and the packages bundled with the app (base R, ggplot2, dplyr, tidyr, broom,
psych, survival, lme4, car, MASS). They use the R SDK: ``data``, ``datasets``,
``sd_text/sd_info/sd_success/sd_warning/sd_error``, ``sd_table``, ``sd_figure``
(ggplot), ``sd_plot`` (base graphics), ``sd_show``, ``sd_save``.

Validated by ``tests_auto/test_r_scripts.py``.
"""

from __future__ import annotations

R_EXAMPLES: list[dict] = [
    # ── Getting started ─────────────────────────────────────────────────────
    {
        "id": "r_hello",
        "title": "Hello, R",
        "description": "A first R script: SDK text blocks and printed output.",
        "category": "Getting started",
        "language": "r",
        "dataset": None,
        "source": '''sd_text("Hello from the R console!")
sd_info("`data` is the active dataset; use sd_text / sd_table / sd_figure / sd_plot.")
for (i in 1:3) cat("printed line", i, "\\n")
''',
    },
    {
        "id": "r_inspect",
        "title": "Inspect a data frame",
        "description": "str(), head() and dimensions.",
        "category": "Getting started",
        "language": "r",
        "dataset": "iris",
        "source": '''sd_show(str(data))
sd_show(head(data))
cat(nrow(data), "rows x", ncol(data), "columns\\n")
''',
    },
    {
        "id": "r_session",
        "title": "R session & packages",
        "description": "Version and platform provenance.",
        "category": "Getting started",
        "language": "r",
        "dataset": None,
        "source": '''sd_text(R.version.string)
sd_text(paste("Platform:", R.version$platform))
pk <- utils::installed.packages()[, c("Package", "Version")]
sd_table(as.data.frame(head(pk[order(pk[, "Package"]), ], 12)), title = "Installed packages")
''',
    },
    # ── Data wrangling ──────────────────────────────────────────────────────
    {
        "id": "r_filter",
        "title": "Filter rows",
        "description": "subset() to keep observations.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "iris",
        "source": '''big <- subset(data, Sepal.Length >= 6)
sd_info(paste(nrow(big), "of", nrow(data), "rows have sepal length >= 6"))
sd_table(head(big), title = "Subset")
''',
    },
    {
        "id": "r_select",
        "title": "Select columns",
        "description": "Keep a column subset.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "iris",
        "source": '''sd_table(head(data[, c("Species", "Sepal.Length", "Petal.Length")]),
         title = "Selected columns")
''',
    },
    {
        "id": "r_sort",
        "title": "Sort rows",
        "description": "order() by two keys.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "iris",
        "source": '''ord <- order(data$Species, -data$Sepal.Length)
sd_table(head(data[ord, ]), title = "Sorted by species, longest sepal first")
''',
    },
    {
        "id": "r_mutate",
        "title": "Compute new columns",
        "description": "Vectorised arithmetic on a data frame.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "iris",
        "source": '''d <- data
d$sepal_ratio <- d$Sepal.Length / d$Sepal.Width
d$petal_area <- d$Petal.Length * d$Petal.Width
sd_table(head(d), title = "Derived columns")
''',
    },
    {
        "id": "r_group_by",
        "title": "dplyr: group & summarise",
        "description": "tidyverse-style aggregation into a table block.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "iris",
        "source": '''library(dplyr)
summ <- data %>%
  group_by(Species) %>%
  summarise(n = n(), mean = mean(Sepal.Length), sd = sd(Sepal.Length))
sd_table(as.data.frame(summ), title = "Sepal length by species")
''',
    },
    {
        "id": "r_pivot",
        "title": "Pivot / reshape",
        "description": "Long-to-wide with tidyr.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "iris",
        "source": '''long <- data.frame(
  Species = data$Species,
  variable = "Sepal.Length",
  value = data$Sepal.Length
)
wide <- tidyr::pivot_wider(long, names_from = Species, values_from = value,
                           values_fn = mean)
sd_table(as.data.frame(wide), title = "Mean sepal length by species (wide)")
''',
    },
    {
        "id": "r_missing",
        "title": "Missing values",
        "description": "Count and drop missing data.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "nhanes",
        "source": '''miss <- colSums(is.na(data))
sd_table(data.frame(column = names(miss), missing = as.integer(miss)),
         title = "Missing per column")
complete <- na.omit(data)
sd_info(paste(nrow(complete), "complete rows of", nrow(data)))
''',
    },
    {
        "id": "r_rename",
        "title": "Rename & inspect types",
        "description": "Rename a column and list classes.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "iris",
        "source": '''d <- data
names(d)[names(d) == "Sepal.Length"] <- "sepal_length"
sd_table(data.frame(column = names(d), class = vapply(d, function(x) class(x)[1], "")),
         title = "Column types")
''',
    },
    {
        "id": "r_distinct",
        "title": "Remove duplicates",
        "description": "Detect and drop duplicate rows.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "iris",
        "source": '''d <- rbind(data, head(data))
sd_info(paste("Before:", nrow(d), "rows;", sum(duplicated(d)), "duplicated"))
d <- d[!duplicated(d), ]
sd_info(paste("After:", nrow(d), "rows"))
''',
    },
    # ── Descriptives ────────────────────────────────────────────────────────
    {
        "id": "r_describe",
        "title": "Describe all variables",
        "description": "psych::describe for numeric columns.",
        "category": "Descriptives",
        "language": "r",
        "dataset": "iris",
        "source": '''num <- data[vapply(data, is.numeric, TRUE)]
sd_table(as.data.frame(psych::describe(num)), title = "Numeric summary")
''',
    },
    {
        "id": "r_frequencies",
        "title": "Frequency table",
        "description": "Counts and proportions.",
        "category": "Descriptives",
        "language": "r",
        "dataset": "iris",
        "source": '''tb <- as.data.frame(table(data$Species))
names(tb) <- c("Species", "count")
tb$percent <- round(100 * tb$count / sum(tb$count), 1)
sd_table(tb, title = "Species frequencies")
''',
    },
    {
        "id": "r_corr",
        "title": "Correlation matrix",
        "description": "Pairwise Pearson correlations.",
        "category": "Descriptives",
        "language": "r",
        "dataset": "mtcars",
        "source": '''num <- data[vapply(data, is.numeric, TRUE)]
m <- round(cor(num), 3)
sd_table(data.frame(variable = rownames(m), as.data.frame(m), check.names = FALSE),
         title = "Correlation matrix")
''',
    },
    {
        "id": "r_skew",
        "title": "Skewness & kurtosis",
        "description": "Shape diagnostics per numeric column.",
        "category": "Descriptives",
        "language": "r",
        "dataset": "mtcars",
        "source": '''num <- data[vapply(data, is.numeric, TRUE)]
d <- psych::describe(num)
sd_table(data.frame(variable = rownames(d), skew = d$skew, kurtosis = d$kurtosis),
         title = "Distribution shape")
''',
    },
    {
        "id": "r_quantiles",
        "title": "Percentiles",
        "description": "Custom quantiles across columns.",
        "category": "Descriptives",
        "language": "r",
        "dataset": "mtcars",
        "source": '''num <- data[vapply(data, is.numeric, TRUE)]
q <- sapply(num, quantile, probs = c(0.05, 0.25, 0.5, 0.75, 0.95))
sd_table(data.frame(quantile = rownames(q), as.data.frame(round(q, 3)), check.names = FALSE),
         title = "Percentiles")
''',
    },
    # ── Visualization ───────────────────────────────────────────────────────
    {
        "id": "r_ggplot_scatter",
        "title": "ggplot2 scatter",
        "description": "A ggplot rendered to an image block.",
        "category": "Visualization",
        "language": "r",
        "dataset": "iris",
        "source": '''library(ggplot2)
p <- ggplot(data, aes(x = Sepal.Length, y = Petal.Length, color = Species)) +
  geom_point(size = 2) +
  theme_minimal()
sd_figure(p, title = "Iris scatter")
''',
    },
    {
        "id": "r_ggplot_hist",
        "title": "ggplot2 histogram",
        "description": "Distribution of a numeric variable.",
        "category": "Visualization",
        "language": "r",
        "dataset": "iris",
        "source": '''library(ggplot2)
p <- ggplot(data, aes(x = Sepal.Length)) +
  geom_histogram(bins = 15, fill = "#4da3ff", color = "white") +
  theme_minimal()
sd_figure(p, title = "Histogram")
''',
    },
    {
        "id": "r_ggplot_box",
        "title": "ggplot2 box plot",
        "description": "Compare distributions across groups.",
        "category": "Visualization",
        "language": "r",
        "dataset": "iris",
        "source": '''library(ggplot2)
p <- ggplot(data, aes(x = Species, y = Sepal.Length, fill = Species)) +
  geom_boxplot() +
  theme_minimal()
sd_figure(p, title = "Box plot")
''',
    },
    {
        "id": "r_ggplot_line",
        "title": "ggplot2 line chart",
        "description": "A run chart over the observation index.",
        "category": "Visualization",
        "language": "r",
        "dataset": "spc_individuals",
        "source": '''library(ggplot2)
p <- ggplot(data, aes(x = observation, y = measurement)) +
  geom_line(color = "#4da3ff") + geom_point(size = 1) +
  theme_minimal()
sd_figure(p, title = "Run chart")
''',
    },
    {
        "id": "r_ggplot_bar",
        "title": "ggplot2 bar chart",
        "description": "Counts per category.",
        "category": "Visualization",
        "language": "r",
        "dataset": "iris",
        "source": '''library(ggplot2)
p <- ggplot(data, aes(x = Species, fill = Species)) +
  geom_bar() +
  theme_minimal()
sd_figure(p, title = "Bar chart")
''',
    },
    {
        "id": "r_base_hist",
        "title": "Base R histogram",
        "description": "A base-graphics plot via sd_plot({ ... }).",
        "category": "Visualization",
        "language": "r",
        "dataset": "iris",
        "source": '''sd_plot({
  hist(data$Sepal.Length, breaks = 15, col = "#4da3ff", border = "white",
       xlab = "Sepal length", main = "Sepal length distribution")
}, title = "Base histogram")
''',
    },
    {
        "id": "r_base_panel",
        "title": "Base R panels",
        "description": "Two plots side by side.",
        "category": "Visualization",
        "language": "r",
        "dataset": "iris",
        "source": '''sd_plot({
  par(mfrow = c(1, 2))
  hist(data$Sepal.Length, breaks = 15, col = "#4da3ff", main = "Sepal length")
  plot(data$Sepal.Length, data$Petal.Length, pch = 19, col = "#8a7bff",
       xlab = "Sepal", ylab = "Petal", main = "Sepal vs petal")
}, title = "Two panels", width = 900, height = 420)
''',
    },
    # ── Hypothesis tests ────────────────────────────────────────────────────
    {
        "id": "r_ttest",
        "title": "t-test",
        "description": "A two-sample t-test with formatted output.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''sub <- subset(data, Species %in% c("setosa", "versicolor"))
tt <- t.test(Sepal.Length ~ Species, data = sub)
sd_text(paste("t =", round(unname(tt$statistic), 3),
              "  df =", round(tt$parameter, 1),
              "  p =", format.pval(tt$p.value, digits = 4)))
''',
    },
    {
        "id": "r_t_test_one",
        "title": "One-sample t-test",
        "description": "Test a mean against a reference value.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''tt <- t.test(data$Sepal.Length, mu = 5.8)
sd_text(paste("t =", round(unname(tt$statistic), 3), "  p =", format.pval(tt$p.value, 4),
              "  95% CI [", round(tt$conf.int[1], 3), ",", round(tt$conf.int[2], 3), "]"))
''',
    },
    {
        "id": "r_paired",
        "title": "Paired t-test",
        "description": "Compare two measurements on the same units.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''tt <- t.test(data$Sepal.Length, data$Petal.Length, paired = TRUE)
sd_text(paste("paired t =", round(unname(tt$statistic), 3),
              "  p =", format.pval(tt$p.value, 4)))
''',
    },
    {
        "id": "r_anova",
        "title": "One-way ANOVA",
        "description": "Compare means across 3+ groups.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''fit <- aov(Sepal.Length ~ Species, data = data)
sd_table(as.data.frame(broom::tidy(fit)), title = "ANOVA")
''',
    },
    {
        "id": "r_kruskal",
        "title": "Kruskal-Wallis",
        "description": "Non-parametric alternative to ANOVA.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''kt <- kruskal.test(Sepal.Length ~ Species, data = data)
sd_text(paste("chi-squared =", round(unname(kt$statistic), 3),
              "  df =", kt$parameter, "  p =", format.pval(kt$p.value, 4)))
''',
    },
    {
        "id": "r_wilcox",
        "title": "Mann-Whitney U (Wilcoxon)",
        "description": "Non-parametric two-group comparison.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''sub <- subset(data, Species %in% c("setosa", "versicolor"))
wt <- wilcox.test(Sepal.Length ~ Species, data = sub)
sd_text(paste("W =", unname(wt$statistic), "  p =", format.pval(wt$p.value, 4)))
''',
    },
    {
        "id": "r_wilcox_paired",
        "title": "Wilcoxon signed-rank",
        "description": "Non-parametric paired comparison.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''wt <- wilcox.test(data$Sepal.Length, data$Petal.Length, paired = TRUE)
sd_text(paste("V =", unname(wt$statistic), "  p =", format.pval(wt$p.value, 4)))
''',
    },
    {
        "id": "r_chisq",
        "title": "Chi-square independence",
        "description": "Association between two categorical variables.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "clinical_example",
        "source": '''tb <- table(data$sex, data$response)
sd_show(tb)
ct <- suppressWarnings(chisq.test(tb))
sd_text(paste("chi-squared =", round(unname(ct$statistic), 3),
              "  df =", ct$parameter, "  p =", format.pval(ct$p.value, 4)))
''',
    },
    {
        "id": "r_shapiro",
        "title": "Shapiro-Wilk normality",
        "description": "Test whether a variable is normal.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''sw <- shapiro.test(data$Sepal.Length)
sd_text(paste("W =", round(unname(sw$statistic), 4), "  p =", format.pval(sw$p.value, 4)))
''',
    },
    {
        "id": "r_levene",
        "title": "Levene's test",
        "description": "Homogeneity of variance across groups.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''lt <- car::leveneTest(Sepal.Length ~ Species, data = data)
sd_table(as.data.frame(lt), title = "Levene's test")
''',
    },
    {
        "id": "r_cor_test",
        "title": "Pearson correlation",
        "description": "Linear association between two variables.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "mtcars",
        "source": '''ct <- cor.test(data$mpg, data$wt)
sd_text(paste("r =", round(unname(ct$estimate), 3),
              "  95% CI [", round(ct$conf.int[1], 3), ",", round(ct$conf.int[2], 3), "]",
              "  p =", format.pval(ct$p.value, 4)))
''',
    },
    {
        "id": "r_cor_spearman",
        "title": "Spearman correlation",
        "description": "Rank-based association.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "mtcars",
        "source": '''ct <- cor.test(data$mpg, data$hp, method = "spearman")
sd_text(paste("rho =", round(unname(ct$estimate), 3), "  p =", format.pval(ct$p.value, 4)))
''',
    },
    {
        "id": "r_tost",
        "title": "Equivalence (TOST)",
        "description": "90% CI of the difference vs a margin.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''sub <- subset(data, Species %in% c("setosa", "versicolor"))
a <- sub$Sepal.Length[sub$Species == "setosa"]
b <- sub$Sepal.Length[sub$Species == "versicolor"]
delta <- 0.5
ci <- t.test(a, b, conf.level = 0.90)$conf.int
sd_text(sprintf("mean diff = %.3f, 90%% CI [%.3f, %.3f], equivalence margin = %.2f",
                mean(a) - mean(b), ci[1], ci[2], delta))
sd_info(if (ci[1] > -delta && ci[2] < delta) "Equivalent within the margin." else
        "Not equivalent within the margin.")
''',
    },
    {
        "id": "r_prop_one",
        "title": "One-sample proportion",
        "description": "Test an observed proportion against p0.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "clinical_example",
        "source": '''k <- sum(data$response == "Success")
pt <- prop.test(k, nrow(data), p = 0.5)
sd_text(paste(k, "of", nrow(data), "successes;",
              "chi-squared =", round(unname(pt$statistic), 3),
              "  p =", format.pval(pt$p.value, 4)))
''',
    },
    {
        "id": "r_prop_two",
        "title": "Two-sample proportion",
        "description": "Compare response rates between two groups.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "clinical_example",
        "source": '''tb <- table(data$sex, data$response)
pt <- prop.test(tb)
sd_text(paste("chi-squared =", round(unname(pt$statistic), 3),
              "  df =", pt$parameter, "  p =", format.pval(pt$p.value, 4)))
''',
    },
    # ── Regression & models ─────────────────────────────────────────────────
    {
        "id": "r_lm_simple",
        "title": "Simple linear regression",
        "description": "One predictor with broom output.",
        "category": "Regression & models",
        "language": "r",
        "dataset": "mtcars",
        "source": '''fit <- lm(mpg ~ wt, data = data)
sd_table(as.data.frame(broom::tidy(fit)), title = "Coefficients")
sd_table(as.data.frame(broom::glance(fit)), title = "Fit")
''',
    },
    {
        "id": "r_lm_multiple",
        "title": "Multiple linear regression",
        "description": "Several predictors at once.",
        "category": "Regression & models",
        "language": "r",
        "dataset": "mtcars",
        "source": '''fit <- lm(mpg ~ wt + hp + disp, data = data)
sd_table(as.data.frame(broom::tidy(fit)), title = "Coefficients")
sd_text(paste("R-squared:", round(summary(fit)$r.squared, 3),
              "  Adj R-squared:", round(summary(fit)$adj.r.squared, 3)))
''',
    },
    {
        "id": "r_glm_logistic",
        "title": "Logistic regression",
        "description": "Binary outcome with odds ratios.",
        "category": "Regression & models",
        "language": "r",
        "dataset": "pima_diabetes",
        "source": '''fit <- glm(outcome ~ glucose + bmi, data = data, family = binomial)
sd_table(as.data.frame(broom::tidy(fit, exponentiate = TRUE, conf.int = TRUE)),
         title = "Odds ratios (95% CI)")
''',
    },
    {
        "id": "r_ancova",
        "title": "ANCOVA",
        "description": "Group comparison adjusting for a covariate.",
        "category": "Regression & models",
        "language": "r",
        "dataset": "clinical_example",
        "source": '''fit <- aov(score ~ group + age, data = data)
sd_table(as.data.frame(broom::tidy(fit)), title = "ANCOVA")
''',
    },
    {
        "id": "r_manova",
        "title": "MANOVA",
        "description": "Several outcomes compared across groups.",
        "category": "Regression & models",
        "language": "r",
        "dataset": "iris",
        "source": '''fit <- manova(cbind(Sepal.Length, Petal.Length, Petal.Width) ~ Species, data = data)
sd_show(summary(fit, test = "Pillai"))
''',
    },
    {
        "id": "r_glm_poisson",
        "title": "Poisson regression",
        "description": "Count outcome from a predictor.",
        "category": "Regression & models",
        "language": "r",
        "dataset": "mtcars",
        "source": '''fit <- glm(carb ~ wt, data = data, family = poisson)
sd_table(as.data.frame(broom::tidy(fit, exponentiate = TRUE, conf.int = TRUE)),
         title = "Rate ratios (95% CI)")
''',
    },
    {
        "id": "r_pca",
        "title": "Principal components (PCA)",
        "description": "Reduce correlated variables to components.",
        "category": "Regression & models",
        "language": "r",
        "dataset": "iris",
        "source": '''num <- data[vapply(data, is.numeric, TRUE)]
pr <- prcomp(num, scale. = TRUE)
sd_table(data.frame(component = colnames(pr$rotation),
                    sd = round(pr$sdev, 3),
                    variance_pct = round(100 * pr$sdev^2 / sum(pr$sdev^2), 1)),
         title = "Components")
''',
    },
    {
        "id": "r_kmeans",
        "title": "Cluster analysis",
        "description": "K-means on standardised variables.",
        "category": "Regression & models",
        "language": "r",
        "dataset": "iris",
        "source": '''num <- data[vapply(data, is.numeric, TRUE)]
km <- kmeans(scale(num), centers = 3, nstart = 10)
sd_table(data.frame(cluster = seq_along(km$size), size = as.integer(km$size)),
         title = "Cluster sizes")
sd_text(paste("Total within-cluster SS:", round(km$tot.withinss, 1)))
''',
    },
    {
        "id": "r_lda",
        "title": "Discriminant analysis",
        "description": "Linear discriminant analysis (MASS).",
        "category": "Regression & models",
        "language": "r",
        "dataset": "iris",
        "source": '''m <- MASS::lda(Species ~ ., data = data)
sd_table(data.frame(group = rownames(m$means), round(m$means, 3), check.names = FALSE),
         title = "Group means")
''',
    },
    # ── Quality & SPC ───────────────────────────────────────────────────────
    {
        "id": "r_xbar_r",
        "title": "X-bar / R control chart",
        "description": "Subgroup means/ranges with limits.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "spc_subgroups",
        "source": '''g <- split(data$measurement, data$subgroup)
xbar <- sapply(g, mean)
rng <- sapply(g, function(v) diff(range(v)))
n <- length(g[[1]])
A2 <- c(`2`=1.880,`3`=1.023,`4`=0.729,`5`=0.577,`6`=0.483,`7`=0.419)[as.character(n)]
D4 <- c(`2`=3.267,`3`=2.574,`4`=2.282,`5`=2.114,`6`=2.004,`7`=1.924)[as.character(n)]
D3 <- 0
xbb <- mean(xbar); rbar <- mean(rng)
sd_text(sprintf("n = %d.  X-bar: CL=%.3f UCL=%.3f LCL=%.3f",
                n, xbb, xbb + A2 * rbar, xbb - A2 * rbar))
sd_plot({
  plot(seq_along(xbar), xbar, type = "o", pch = 16, col = "#4da3ff",
       xlab = "Subgroup", ylab = "Mean", main = "X-bar chart")
  abline(h = c(xbb, xbb + A2 * rbar, xbb - A2 * rbar), col = c("black", "#ff6b6b", "#ff6b6b"))
}, title = "X-bar chart")
''',
    },
    {
        "id": "r_xbar_s",
        "title": "X-bar / S control chart",
        "description": "Subgroup means/standard deviations.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "spc_subgroups",
        "source": '''g <- split(data$measurement, data$subgroup)
xbar <- sapply(g, mean)
s <- sapply(g, sd)
n <- length(g[[1]])
c4 <- c(`2`=0.7979,`3`=0.8862,`4`=0.9213,`5`=0.9400,`6`=0.9515,`7`=0.9594)[as.character(n)]
sbar <- mean(s)
sd_text(sprintf("n = %d.  S: CL=%.3f UCL=%.3f", n, sbar, sbar * (1 + 3 * sqrt(1 - c4^2) / c4)))
sd_plot({
  plot(seq_along(xbar), xbar, type = "o", pch = 16, col = "#4da3ff",
       xlab = "Subgroup", ylab = "Mean", main = "X-bar chart")
  abline(h = mean(xbar), col = "black")
}, title = "X-bar chart")
''',
    },
    {
        "id": "r_imr",
        "title": "Individuals & moving range",
        "description": "I-MR limits from the mean moving range.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "spc_individuals",
        "source": '''x <- data$measurement
mr <- abs(diff(x))
sigma <- mean(mr) / 1.128
sd_text(sprintf("Individuals: CL=%.3f UCL=%.3f LCL=%.3f",
                mean(x), mean(x) + 3 * sigma, mean(x) - 3 * sigma))
sd_text(sprintf("Moving range: CL=%.3f UCL=%.3f", mean(mr), 3.267 * mean(mr)))
sd_plot({
  plot(seq_along(x), x, type = "o", pch = 16, col = "#4da3ff",
       xlab = "Observation", ylab = "Value", main = "I chart")
  abline(h = c(mean(x), mean(x) + 3 * sigma, mean(x) - 3 * sigma),
         col = c("black", "#ff6b6b", "#ff6b6b"))
}, title = "I chart")
''',
    },
    {
        "id": "r_ewma",
        "title": "EWMA chart",
        "description": "Exponentially weighted moving average.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "spc_individuals",
        "source": '''x <- data$measurement
lam <- 0.2; L <- 3
z <- numeric(length(x)); z[1] <- mean(x)
for (i in 2:length(x)) z[i] <- lam * x[i] + (1 - lam) * z[i - 1]
sd <- sd(x)
ucl <- mean(x) + L * sd * sqrt(lam / (2 - lam))
lcl <- mean(x) - L * sd * sqrt(lam / (2 - lam))
sd_plot({
  plot(seq_along(z), z, type = "l", col = "#4da3ff", lwd = 2,
       xlab = "Observation", ylab = "EWMA", main = "EWMA chart")
  abline(h = c(mean(x), ucl, lcl), col = c("black", "#ff6b6b", "#ff6b6b"))
}, title = "EWMA chart")
''',
    },
    {
        "id": "r_cusum",
        "title": "CUSUM chart",
        "description": "Cumulative sum of deviations.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "spc_individuals",
        "source": '''x <- data$measurement
k <- 0.5 * sd(x); h <- 4 * sd(x); target <- mean(x)
cp <- cn <- numeric(length(x))
for (i in 2:length(x)) {
  cp[i] <- max(0, cp[i - 1] + (x[i] - target) - k)
  cn[i] <- min(0, cn[i - 1] + (x[i] - target) + k)
}
sd_plot({
  plot(seq_along(cp), cp, type = "l", col = "#21c354", ylim = range(c(cn, cp)),
       xlab = "Observation", ylab = "CUSUM", main = "CUSUM chart")
  lines(seq_along(cn), cn, col = "#ff6b6b")
  abline(h = c(h, -h), lty = 2, col = "gray")
}, title = "CUSUM chart")
''',
    },
    {
        "id": "r_capability",
        "title": "Process capability",
        "description": "Cp / Cpk against specification limits.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "spc_subgroups",
        "source": '''x <- data$measurement
lsl <- 45; usl <- 65
mu <- mean(x); s <- sd(x)
cp <- (usl - lsl) / (6 * s)
cpk <- min((usl - mu) / (3 * s), (mu - lsl) / (3 * s))
sd_table(data.frame(metric = c("Mean", "SD", "Cp", "Cpk"),
                    value = round(c(mu, s, cp, cpk), 3)),
         title = "Capability")
''',
    },
    {
        "id": "r_pareto",
        "title": "Pareto chart",
        "description": "Categories ranked by frequency.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "clinical_example",
        "source": '''tb <- sort(table(data$site), decreasing = TRUE)
sd_table(data.frame(category = names(tb), count = as.integer(tb),
                    cumulative_pct = round(100 * cumsum(tb) / sum(tb), 1)),
         title = "Pareto")
sd_plot({ barplot(tb, col = "#4da3ff", main = "Pareto", las = 2) }, title = "Pareto")
''',
    },
    {
        "id": "r_p_chart",
        "title": "p-chart (attributes)",
        "description": "Proportion-defective with varying batch size.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "spc_attribute",
        "source": '''p <- data$defectives / data$size
pbar <- sum(data$defectives) / sum(data$size)
se <- sqrt(pbar * (1 - pbar) / data$size)
sd_plot({
  plot(seq_along(p), p, type = "o", pch = 16, col = "#4da3ff",
       xlab = "Batch", ylab = "Proportion", main = "p-chart")
  lines(seq_along(p), pbar + 3 * se, col = "#ff6b6b")
  lines(seq_along(p), pmax(0, pbar - 3 * se), col = "#ff6b6b")
}, title = "p-chart")
''',
    },
    {
        "id": "r_gage_rr",
        "title": "Gage R&R (ANOVA)",
        "description": "Repeatability & reproducibility from a part x operator design.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "gage_rr",
        "source": '''fit <- aov(measurement ~ part * operator, data = data)
a <- anova(fit)
ms_part <- a["part", "Mean Sq"]; ms_op <- a["operator", "Mean Sq"]
ms_int <- a["part:operator", "Mean Sq"]; ms_err <- a["Residuals", "Mean Sq"]
n <- nrow(data) / (length(unique(data$part)) * length(unique(data$operator)))
var_rep <- ms_err
var_op <- max(0, (ms_op - ms_int) / (n * length(unique(data$part))))
var_part <- max(0, (ms_part - ms_int) / (n * length(unique(data$operator))))
grr <- var_rep + var_op
sd_table(data.frame(component = c("Repeatability", "Reproducibility", "Total GRR"),
                    variance = round(c(var_rep, var_op, grr), 4),
                    pct = round(100 * c(var_rep, var_op, grr) / (grr + var_part), 1)),
         title = "Variance components")
''',
    },
    {
        "id": "r_gage_linearity",
        "title": "Gage linearity & bias",
        "description": "Regress measurement bias on the reference.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "gage_linearity",
        "source": '''bias <- data$measurement - data$reference
fit <- lm(bias ~ data$reference)
sd_table(as.data.frame(broom::tidy(fit)), title = "Bias vs reference")
sd_text(paste("Slope p-value:", format.pval(summary(fit)$coefficients["data$reference", 4], 4)))
''',
    },
    {
        "id": "r_attribute_agreement",
        "title": "Attribute agreement",
        "description": "Percent agreement among appraisers vs a standard.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "attribute_agreement",
        "source": '''for (ap in c("appraiser1", "appraiser2", "appraiser3")) {
  agree <- mean(data[[ap]] == data$standard)
  sd_text(sprintf("%s: %.1f%% agreement with the standard", ap, 100 * agree))
}
''',
    },
    {
        "id": "r_multivariate_spc",
        "title": "Multivariate SPC (Hotelling T2)",
        "description": "T2 statistic per observation with an upper limit.",
        "category": "Quality & SPC",
        "language": "r",
        "dataset": "spc_multivariate",
        "source": '''X <- as.matrix(data[, c("length", "width", "thickness")])
mu <- colMeans(X); S <- cov(X); Si <- solve(S)
t2 <- apply(X, 1, function(row) t(row - mu) %*% Si %*% (row - mu))
p <- ncol(X); m <- nrow(X)
ucl <- p * (m - 1) * (m + 1) / (m * (m - p)) * qf(0.95, p, m - p)
sd_text(sprintf("p = %d, m = %d, UCL = %.2f", p, m, ucl))
sd_plot({
  plot(t2, type = "o", pch = 16, col = "#4da3ff", xlab = "Observation", ylab = "T2",
       main = "Hotelling T2 chart")
  abline(h = ucl, col = "#ff6b6b")
}, title = "T2 chart")
''',
    },
    # ── Design of experiments ───────────────────────────────────────────────
    {
        "id": "r_factorial",
        "title": "Factorial design analysis",
        "description": "Main effects and interactions from a 2^3 design.",
        "category": "Design of experiments",
        "language": "r",
        "dataset": "doe_factorial",
        "source": '''fit <- aov(response ~ A * B * C, data = data)
sd_table(as.data.frame(broom::tidy(fit)), title = "Factorial ANOVA")
''',
    },
    {
        "id": "r_rsm",
        "title": "Response surface (RSM)",
        "description": "Quadratic surface fit.",
        "category": "Design of experiments",
        "language": "r",
        "dataset": "doe_rsm",
        "source": '''fit <- lm(response ~ A * B + I(A^2) + I(B^2), data = data)
sd_table(as.data.frame(broom::tidy(fit)), title = "RSM coefficients")
sd_text(paste("R-squared:", round(summary(fit)$r.squared, 3)))
''',
    },
    # ── Survival & clinical ─────────────────────────────────────────────────
    {
        "id": "r_km",
        "title": "Kaplan-Meier curves",
        "description": "Survival curves by group.",
        "category": "Survival & clinical",
        "language": "r",
        "dataset": "veteran",
        "source": '''library(survival)
fit <- survfit(Surv(time, status) ~ trt, data = data)
sd_show(fit)
sd_plot({ plot(fit, col = c("#4da3ff", "#ff6b6b"), lwd = 2,
               xlab = "Time", ylab = "Survival", main = "Kaplan-Meier") },
        title = "Kaplan-Meier")
''',
    },
    {
        "id": "r_cox",
        "title": "Cox proportional hazards",
        "description": "Hazard ratios from a survival model.",
        "category": "Survival & clinical",
        "language": "r",
        "dataset": "veteran",
        "source": '''library(survival)
fit <- coxph(Surv(time, status) ~ age + karno, data = data)
sd_table(as.data.frame(broom::tidy(fit, exponentiate = TRUE, conf.int = TRUE)),
         title = "Hazard ratios (95% CI)")
''',
    },
    {
        "id": "r_logrank",
        "title": "Log-rank test",
        "description": "Compare survival between two groups.",
        "category": "Survival & clinical",
        "language": "r",
        "dataset": "veteran",
        "source": '''library(survival)
sd_show(survdiff(Surv(time, status) ~ trt, data = data))
''',
    },
    # ── Advanced (R-backed) ─────────────────────────────────────────────────
    {
        "id": "r_lmer",
        "title": "Linear mixed model",
        "description": "Random intercepts via lme4.",
        "category": "Advanced (R-backed)",
        "language": "r",
        "dataset": "sleepstudy",
        "source": '''library(lme4)
m <- lmer(Reaction ~ Days + (1 | Subject), data = data)
sd_table(as.data.frame(coef(summary(m))), title = "Fixed effects")
sd_text(paste("Subjects:", length(unique(data$Subject))))
''',
    },
    {
        "id": "r_fa",
        "title": "Exploratory factor analysis",
        "description": "Factor structure of a 9-item scale (psych).",
        "category": "Advanced (R-backed)",
        "language": "r",
        "dataset": "holzinger_swineford",
        "source": '''items <- data[, paste0("x", 1:9)]
fa <- psych::fa(items, nfactors = 3, rotate = "varimax", fm = "ml")
sd_show(fa$loadings)
''',
    },
    {
        "id": "r_cox_zph",
        "title": "Cox PH assumptions",
        "description": "Schoenfeld residual test.",
        "category": "Advanced (R-backed)",
        "language": "r",
        "dataset": "veteran",
        "source": '''library(survival)
fit <- coxph(Surv(time, status) ~ age + karno, data = data)
sd_show(cox.zph(fit))
''',
    },
    {
        "id": "r_packages",
        "title": "List installed R packages",
        "description": "The R libraries available to scripts.",
        "category": "Advanced (R-backed)",
        "language": "r",
        "dataset": None,
        "source": '''pk <- utils::installed.packages()[, c("Package", "Version")]
pk <- as.data.frame(pk[order(pk[, "Package"]), ])
sd_text(paste(nrow(pk), "packages installed"))
sd_table(head(pk, 20), title = "First 20 packages")
''',
    },
    # ── Workflow & reproducibility ──────────────────────────────────────────
    {
        "id": "r_save",
        "title": "Save a dataset from R",
        "description": "Hand an R data.frame back to the app.",
        "category": "Workflow & reproducibility",
        "language": "r",
        "dataset": "iris",
        "source": '''clean <- na.omit(data)
sd_save("iris_clean_r", clean)
sd_info(paste("Saved iris_clean_r with", nrow(clean), "rows - open it from the Data page."))
''',
    },
    {
        "id": "r_model_save",
        "title": "Fit a model, save the coefficients",
        "description": "Persist a tidy model table as a dataset.",
        "category": "Workflow & reproducibility",
        "language": "r",
        "dataset": "mtcars",
        "source": '''fit <- lm(mpg ~ wt + hp, data = data)
coefs <- as.data.frame(broom::tidy(fit))
sd_table(coefs, title = "Coefficients")
sd_save("mtcars_lm_coefs", coefs)
''',
    },
    {
        "id": "r_loop_tests",
        "title": "Loop over several tests",
        "description": "Batch a normality check across variables.",
        "category": "Workflow & reproducibility",
        "language": "r",
        "dataset": "iris",
        "source": '''for (col in c("Sepal.Length", "Sepal.Width", "Petal.Length", "Petal.Width")) {
  sw <- shapiro.test(data[[col]])
  sd_text(sprintf("%s: W = %.4f, p = %s", col, unname(sw$statistic),
                  format.pval(sw$p.value, 4)))
}
''',
    },
    {
        "id": "r_scatter_matrix",
        "title": "Scatter matrix",
        "description": "All pairwise scatterplots via pairs().",
        "category": "Visualization",
        "language": "r",
        "dataset": "iris",
        "source": '''num <- data[vapply(data, is.numeric, TRUE)]
sd_plot({
  pairs(num, col = as.integer(factor(data$Species)), pch = 19)
}, title = "Scatter matrix", width = 820, height = 820)
''',
    },
    {
        "id": "r_heatmap",
        "title": "Correlation heatmap",
        "description": "A correlation matrix as a tile plot.",
        "category": "Visualization",
        "language": "r",
        "dataset": "mtcars",
        "source": '''library(ggplot2)
num <- data[vapply(data, is.numeric, TRUE)]
m <- as.data.frame(as.table(cor(num)))
p <- ggplot(m, aes(Var1, Var2, fill = Freq)) +
  geom_tile() +
  scale_fill_gradient2(limits = c(-1, 1), mid = "white") +
  theme_minimal()
sd_figure(p, title = "Correlation heatmap")
''',
    },
    {
        "id": "r_crosstab",
        "title": "Cross-tabulation",
        "description": "Counts with margins.",
        "category": "Descriptives",
        "language": "r",
        "dataset": "clinical_example",
        "source": '''sd_show(addmargins(table(data$sex, data$response)))
''',
    },
    {
        "id": "r_describe_group",
        "title": "Describe by group",
        "description": "psych::describeBy per group.",
        "category": "Descriptives",
        "language": "r",
        "dataset": "iris",
        "source": '''sd_show(psych::describeBy(data$Sepal.Length, group = data$Species))
''',
    },
    {
        "id": "r_apply",
        "title": "Apply a function to columns",
        "description": "sapply for column-wise spread.",
        "category": "Data wrangling",
        "language": "r",
        "dataset": "mtcars",
        "source": '''num <- data[vapply(data, is.numeric, TRUE)]
sd_table(data.frame(
  variable = names(num),
  range = sapply(num, function(s) diff(range(s))),
  iqr = sapply(num, IQR)
), title = "Column spread")
''',
    },
    {
        "id": "r_filter_analyze",
        "title": "Filter, then analyse",
        "description": "A t-test on a filtered subset.",
        "category": "Workflow & reproducibility",
        "language": "r",
        "dataset": "iris",
        "source": '''sub <- subset(data, Species %in% c("setosa", "versicolor"))
tt <- t.test(Sepal.Length ~ Species, data = sub)
sd_info(paste("Analysing", nrow(sub), "rows (two species)"))
sd_text(paste("t =", round(unname(tt$statistic), 3), "  p =", format.pval(tt$p.value, 4)))
''',
    },
    {
        "id": "r_normality_battery",
        "title": "Normality battery",
        "description": "Shapiro-Wilk and Kolmogorov-Smirnov.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "iris",
        "source": '''sw <- shapiro.test(data$Sepal.Length)
sd_text(sprintf("Shapiro-Wilk: W = %.4f, p = %s", unname(sw$statistic),
                format.pval(sw$p.value, 4)))
ks <- ks.test(scale(data$Sepal.Length)[, 1], "pnorm")
sd_text(sprintf("Kolmogorov-Smirnov: D = %.4f, p = %s", unname(ks$statistic),
                format.pval(ks$p.value, 4)))
''',
    },
    {
        "id": "r_kendall",
        "title": "Kendall's tau",
        "description": "Rank correlation robust to ties.",
        "category": "Hypothesis tests",
        "language": "r",
        "dataset": "mtcars",
        "source": '''ct <- cor.test(data$mpg, data$hp, method = "kendall")
sd_text(paste("tau =", round(unname(ct$estimate), 3), "  p =", format.pval(ct$p.value, 4)))
''',
    },
    {
        "id": "r_outliers_iqr",
        "title": "Outliers by IQR",
        "description": "Flag values beyond 1.5 x IQR.",
        "category": "Descriptives",
        "language": "r",
        "dataset": "iris",
        "source": '''x <- data$Sepal.Length
q <- quantile(x, c(0.25, 0.75))
iqr <- diff(q)
lo <- q[1] - 1.5 * iqr; hi <- q[2] + 1.5 * iqr
out <- x[x < lo | x > hi]
sd_text(sprintf("%d outliers outside [%.2f, %.2f]", length(out), lo, hi))
''',
    },
    {
        "id": "r_summarize_save",
        "title": "Summarise, then save",
        "description": "Aggregate and persist the result as a dataset.",
        "category": "Workflow & reproducibility",
        "language": "r",
        "dataset": "iris",
        "source": '''library(dplyr)
summary <- data %>%
  group_by(Species) %>%
  summarise(mean_sepal = mean(Sepal.Length), mean_petal = mean(Petal.Length), n = n())
summary <- as.data.frame(summary)
sd_table(summary, title = "Species summary")
sd_save("iris_species_summary_r", summary)
''',
    },
]
