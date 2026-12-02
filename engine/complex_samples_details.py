"""Catalog detail page for Complex Samples."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_complex_samples": {
        "name": "Complex Samples (Survey Design)",
        "test_id": "r_complex_samples",
        "objective": "Description and relationship",
        "dependent_var": "Continuous or categorical",
        "independent_var": "Optional predictors or subgroups",
        "groups": "A sample drawn with strata, clusters and unequal probabilities",
        "relation": "Design-based",
        "distribution": "None assumed for the estimates; large-sample normal intervals",
        "explanation": (
            "Survey data are rarely a simple random sample. Households are sampled within areas (**clusters**), "
            "areas within regions (**strata**), and some groups on purpose more often than others (**weights**). "
            "Ignoring this gives the wrong population estimates and, more often, standard errors that are far too "
            "small. This analysis declares the design and computes weighted estimates with design-based standard "
            "errors (Taylor linearisation), as SPSS Complex Samples, Stata's svy and SAS's SURVEY procedures do."
        ),
        "formula": (
            r"$$ \hat{\bar Y} = \frac{\sum_i w_i y_i}{\sum_i w_i}, \qquad \hat V = \sum_h (1 - f_h) "
            r"\frac{n_h}{n_h - 1} \sum_i (z_{hi} - \bar z_h)^2 $$"
        ),
        "decision_rules": (
            "- Use the weights, strata and clusters the survey documents; most public surveys name them.\n"
            "- Give the finite population correction only when a large share of each stratum was sampled.\n"
            "- Use the Rao–Scott test, not the ordinary χ², for crosstabs.\n"
            "- The design degrees of freedom (clusters minus strata) limit how many terms a regression can hold."
        ),
        "core_assumptions": (
            "- The weights, strata and clusters describe how the sample was drawn.\n"
            "- Clusters are sampled independently within strata (with replacement, unless a population size is given).\n"
            "- Enough clusters per stratum for the variance estimate; a stratum with one cluster is centred."
        ),
        "interpretation": (
            "Estimates describe the population the weights represent. The design effect compares the design's "
            "precision with simple random sampling of the same size: 2 means the sample is worth half as many "
            "independent cases."
        ),
        "example": "Mean household income and smoking prevalence by region in a national health survey.",
        "realworld_apps": "National health and labour surveys (NHANES, DHS, census samples), opinion polls, audits.",
    },
}
