"""Catalog detail page for nonlinear regression with a user-typed model."""

from __future__ import annotations

DETAILS: dict[str, dict] = {
    "r_nonlinear_regression": {
        "name": "Nonlinear Regression (Custom Model)",
        "test_id": "r_nonlinear_regression",
        "objective": "Relationship",
        "dependent_var": "Continuous",
        "independent_var": "Continuous",
        "groups": "N/A",
        "relation": "N/A",
        "distribution": "Normal (residuals)",
        "explanation": (
            "Fits **any model you can write as a formula** by nonlinear least squares: "
            "you type the right-hand side using the selected predictors and named "
            "parameters (e.g. `b1 * (1 - exp(-b2 * x))`) and give each parameter a "
            "starting value. The parameters are found by minimising the residual sum "
            "of squares iteratively, with exact derivatives. Use it when theory gives "
            "the shape of the curve (growth, decay, saturation, dose–response, "
            "pharmacokinetics) and the built-in curve-fit models do not cover it."
        ),
        "formula": (
            "$$ y_i = f(x_i; \\theta) + \\varepsilon_i, \\qquad "
            "\\hat\\theta = \\arg\\min_\\theta \\sum_i \\bigl(y_i - f(x_i;\\theta)\\bigr)^2 $$"
            "$$ \\hat\\sigma^2 = \\frac{S(\\hat\\theta)}{n-p}, \\qquad "
            "SE(\\hat\\theta_j) = \\hat\\sigma\\sqrt{[(J^\\top J)^{-1}]_{jj}} $$"
        ),
        "decision_rules": (
            "- Trust a fit only when it **converged**; otherwise try other starting values "
            "(a plot of the data usually suggests them).\n"
            "- A parameter's t test asks whether it differs from 0, which is often not the "
            "question: read the confidence interval instead.\n"
            "- Prefer profile-likelihood intervals when the model is strongly nonlinear in a "
            "parameter or n is small; Wald intervals can be badly asymmetric there.\n"
            "- Near-perfect correlation between two estimates (|r| > 0.99) means the data "
            "cannot separate them: simplify or reparameterise the model."
        ),
        "core_assumptions": (
            "- The model form is correct (inspect the residual plot for systematic patterns).\n"
            "- Independent errors with **constant variance**; normal errors for exact t "
            "tests and intervals (they are asymptotic otherwise).\n"
            "- Starting values close enough to the solution for the iteration to converge "
            "to the global, not a local, minimum."
        ),
        "interpretation": (
            "Each estimate is the parameter value that best fits the data under the stated "
            "model, with its standard error and confidence interval. R² is shown for "
            "familiarity but is not a proportion of variance explained for nonlinear models; "
            "compare candidate models with AIC/BIC or the residual SD."
        ),
        "example": (
            "Biochemical oxygen demand y over incubation days x follows "
            "y = b1·(1 − e^(−b2·x)): b1 is the ultimate demand and b2 the rate constant. "
            "With starting values b1 = 200, b2 = 0.5 the fit gives both with SEs and intervals."
        ),
        "realworld_apps": (
            "Enzyme kinetics and pharmacokinetics, growth and decay curves, calibration "
            "curves, physical and chemical rate laws, and any model with parameters "
            "that enter nonlinearly."
        ),
    },
}
