"""Regression Plots — Graph Explorer (desktop port).

Each widget: a pure ``*_graph(controls, dataset=None)`` that generates
deterministic synthetic data (seeded), builds a Plotly figure, and returns it.
``controls`` holds the user's values keyed by the ``name`` of each schema
control. ``dataset`` is unused here (synthetic mode) but accepted for signature
parity with the "use current dataset" upgrade.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from scipy import stats

from .shared import finalize_figure, _gen_reg


def _spec(graph_id, render_fn, controls, help_):
    return {"id": graph_id, "render": render_fn, "controls": controls, "help": help_}


def _num(controls, name, default):
    v = controls.get(name)
    return default if v is None else v


def _opt(controls, name, default):
    v = controls.get(name)
    return default if v in (None, "") else v


# =========================
# WIDGET FUNCTIONS
# =========================

def linear_reg_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 50))
    slope = float(_num(controls, "true_slope", 1.0))
    noise = float(_num(controls, "error_sigma", 1.0))
    show_ci = bool(_num(controls, "show_confidence_band", True))
    show_resid = bool(_num(controls, "show_residuals", False))
    np.random.seed(42)
    x, y = _gen_reg(n, slope, noise)
    slope_est, intercept, r_val, p_val, se = stats.linregress(x, y)
    x_line = np.linspace(min(x), max(x), 200)
    y_line = slope_est * x_line + intercept
    fig = go.Figure()
    if show_resid:
        y_pred = slope_est * x + intercept
        for xi, yi, ypi in zip(x, y, y_pred):
            fig.add_trace(
                go.Scatter(
                    x=[xi, xi],
                    y=[yi, ypi],
                    mode="lines",
                    line=dict(color="rgba(200,200,200,0.3)", width=1),
                    showlegend=False,
                )
            )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            name="Data",
            marker=dict(color="#4C78A8", size=6, opacity=0.7),
            hovertemplate="x = %{x:.2f}<br>y = %{y:.2f}<extra></extra>",
        )
    )
    if show_ci:
        t_val = stats.t.ppf(0.975, n - 2)
        pred_se = np.sqrt(
            se**2
            * (1 + 1 / n + (x_line - np.mean(x)) ** 2 / np.sum((x - np.mean(x)) ** 2))
        )
        ci = t_val * pred_se
        fig.add_trace(
            go.Scatter(
                x=x_line,
                y=y_line + ci,
                mode="lines",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=x_line,
                y=y_line - ci,
                mode="lines",
                line=dict(width=0),
                fill="tonexty",
                fillcolor="rgba(228, 87, 86, 0.15)",
                name="95% CI",
                hoverinfo="skip",
            )
        )
    fig.add_trace(
        go.Scatter(
            x=x_line,
            y=y_line,
            mode="lines",
            name=f"beta1={slope_est:.2f}, R-squared={r_val**2:.3f}",
            line=dict(color="#E45756", width=2),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="closest",
        xaxis_title="X",
        yaxis_title="Y",
    )
    return finalize_figure(fig, height=400)


def multiple_reg_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    b1 = float(_num(controls, "coefficient_beta1", 0.7))
    b2 = float(_num(controls, "coefficient_beta2", 0.5))
    noise = float(_num(controls, "noise", 0.5))
    show_interaction = bool(_num(controls, "show_interaction", False))
    np.random.seed(42)
    x1 = np.random.uniform(-2, 2, n)
    x2 = np.random.uniform(-2, 2, n)
    if show_interaction:
        y = b1 * x1 + b2 * x2 + 0.5 * x1 * x2 + np.random.normal(0, noise, n)
    else:
        y = b1 * x1 + b2 * x2 + np.random.normal(0, noise, n)
    grid = np.linspace(-2, 2, 20)
    X1, X2 = np.meshgrid(grid, grid)
    if show_interaction:
        Y_pred = b1 * X1 + b2 * X2 + 0.5 * X1 * X2
    else:
        Y_pred = b1 * X1 + b2 * X2
    fig = go.Figure()
    fig.add_trace(
        go.Scatter3d(
            x=x1,
            y=x2,
            z=y,
            mode="markers",
            name="Data",
            marker=dict(size=4, color="#4C78A8", opacity=0.7),
            hovertemplate="X1=%{x:.2f}<br>X2=%{y:.2f}<br>Y=%{z:.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Surface(
            x=grid,
            y=grid,
            z=Y_pred,
            name="Predicted",
            colorscale="Reds",
            opacity=0.5,
            showscale=False,
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=450,
        margin=dict(l=10, r=10, t=30, b=10),
        scene=dict(
            xaxis_title="X1",
            yaxis_title="X2",
            zaxis_title="Y",
            camera=dict(eye=dict(x=1.5, y=1.5, z=0.8)),
        ),
    )
    return finalize_figure(fig, height=450)


def logistic_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    separation = float(_num(controls, "class_separation", 2.0))
    threshold = float(_num(controls, "decision_threshold", 0.5))
    show_data = bool(_num(controls, "show_data_points", True))
    show_prob = bool(_num(controls, "show_probability_curve", True))
    np.random.seed(42)
    x0 = np.random.normal(-separation / 2, 1, n // 2)
    x1 = np.random.normal(separation / 2, 1, n - n // 2)
    x = np.concatenate([x0, x1])
    y = np.concatenate([np.zeros(n // 2), np.ones(n - n // 2)])
    from sklearn.linear_model import LogisticRegression
    model = LogisticRegression(C=1000)
    model.fit(x.reshape(-1, 1), y)
    x_grid = np.linspace(min(x) - 1, max(x) + 1, 300)
    y_prob = model.predict_proba(x_grid.reshape(-1, 1))[:, 1]
    fig = go.Figure()
    if show_prob:
        fig.add_trace(
            go.Scatter(
                x=x_grid,
                y=y_prob,
                mode="lines",
                name="P(Y=1)",
                line=dict(color="#4C78A8", width=3),
                hovertemplate="X = %{x:.2f}<br>P(Y=1) = %{y:.3f}<extra></extra>",
            )
        )
        fig.add_hline(
            y=threshold,
            line_dash="dash",
            line_color="#E45756",
            annotation_text=f"Threshold = {threshold}",
        )
    if show_data:
        jitter = np.random.uniform(-0.05, 0.05, n)
        fig.add_trace(
            go.Scatter(
                x=x,
                y=y + jitter,
                mode="markers",
                marker=dict(
                    color=y, colorscale="RdBu", size=6, showscale=False, opacity=0.7
                ),
                name="Data",
                hovertemplate="X = %{x:.2f}<br>Y = %{y:.0f}<extra></extra>",
            )
        )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        xaxis_title="Predictor (X)",
        yaxis_title="Probability",
    )
    return finalize_figure(fig, height=400)


def multinomial_graph(controls, dataset=None):
    n = int(_num(controls, "samples_per_class", 30))
    n_classes = int(_num(controls, "number_of_classes", 3))
    separation = float(_num(controls, "class_separation", 2.0))
    show_boundaries = bool(_num(controls, "show_decision_regions", True))
    np.random.seed(42)
    k = n_classes
    centers = [
        [np.cos(2 * np.pi * i / k) * separation, np.sin(2 * np.pi * i / k) * separation]
        for i in range(k)
    ]
    X_list2, y_list2 = [], []
    for i, center in enumerate(centers):
        X_list2.append(np.random.normal(center, 0.5, (n, 2)))
        y_list2.append(np.full(n, i))
    X = np.vstack(X_list2)
    y = np.concatenate(y_list2)
    colors = px.colors.qualitative.Plotly[:k]
    fig = go.Figure()
    if show_boundaries:
        from sklearn.linear_model import LogisticRegression
        model = LogisticRegression(C=10, solver="lbfgs")
        model.fit(X, y)
        xx, yy = np.meshgrid(
            np.linspace(X[:, 0].min() - 1, X[:, 0].max() + 1, 100),
            np.linspace(X[:, 1].min() - 1, X[:, 1].max() + 1, 100),
        )
        Z = model.predict(np.c_[xx.ravel(), yy.ravel()])
        Z = Z.reshape(xx.shape)
        fig.add_trace(
            go.Contour(
                x=xx[0],
                y=yy[:, 0],
                z=Z,
                showscale=False,
                colorscale=[[i / (k - 1), colors[i]] for i in range(k)],
                opacity=0.3,
                name="Decision Regions",
                hovertemplate="x1=%{x:.2f}<br>x2=%{y:.2f}<extra></extra>",
            )
        )
    for i in range(k):
        mask = y == i
        fig.add_trace(
            go.Scatter(
                x=X[mask, 0],
                y=X[mask, 1],
                mode="markers",
                name=f"Class {i}",
                marker=dict(color=colors[i], size=6, opacity=0.8),
                hovertemplate=f"Class {i}<br>x1=%{{x:.2f}}<br>x2=%{{y:.2f}}<extra></extra>",
            )
        )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="closest",
        xaxis_title="Feature 1",
        yaxis_title="Feature 2",
    )
    return finalize_figure(fig, height=400)


def ordinal_logit_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 200))
    n_levels = int(_num(controls, "number_of_ordinal_levels", 4))
    effect = float(_num(controls, "predictor_effect", 1.0))
    show_cumulative = bool(_num(controls, "show_cumulative_probabilities", False))
    k = n_levels
    np.random.seed(42)
    x = np.random.uniform(-3, 3, n)
    thresholds = np.sort(np.random.uniform(-2, 2, k - 1))
    logit = effect * x
    cum_probs = []
    for thresh in thresholds:
        cum_probs.append(1 / (1 + np.exp(-(logit - thresh))))
    cum_probs.append(np.ones(n))
    x_grid = np.linspace(-3, 3, 200)
    logit_grid = effect * x_grid
    cum_grid = []
    for thresh in thresholds:
        cum_grid.append(1 / (1 + np.exp(-(logit_grid - thresh))))
    cum_grid.append(np.ones(200))
    fig = go.Figure()
    colors = px.colors.qualitative.Plotly[:k]
    if show_cumulative:
        for i in range(k - 1):
            fig.add_trace(
                go.Scatter(
                    x=x_grid,
                    y=cum_grid[i],
                    mode="lines",
                    name=f"P(Y <= {i+1})",
                    line=dict(dash="dash", color=colors[i]),
                    hovertemplate=f"X = %{{x:.2f}}<br>P(Y <= {i+1}) = %{{y:.3f}}<extra></extra>",
                )
            )
    for i in range(k):
        prob_i = (
            cum_grid[i]
            if i == 0
            else [cum_grid[i][j] - cum_grid[i - 1][j] for j in range(200)]
        )
        fig.add_trace(
            go.Scatter(
                x=x_grid,
                y=prob_i,
                mode="lines",
                name=f"P(Y = {i+1})",
                line=dict(color=colors[i], width=2.5),
                fill="tozeroy" if not show_cumulative else None,
                hovertemplate=f"X = %{{x:.2f}}<br>P(Y={i+1}) = %{{y:.3f}}<extra></extra>",
            )
        )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        xaxis_title="Predictor",
        yaxis_title="Probability",
    )
    return finalize_figure(fig, height=400)


def poisson_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    base_rate = float(_num(controls, "base_rate", 2.0))
    effect = float(_num(controls, "effect", 0.5))
    show_mean = bool(_num(controls, "show_mean_curve", True))
    show_overdisp = bool(_num(controls, "add_overdispersion", False))
    np.random.seed(42)
    x = np.random.uniform(0, 5, n)
    log_lambda = np.log(base_rate) + effect * x
    if show_overdisp:
        y = np.random.negative_binomial(np.exp(log_lambda) * 2, 0.5, n)
    else:
        y = np.random.poisson(np.exp(log_lambda), n)
    x_grid = np.linspace(0, 5, 100)
    log_lambda_grid = np.log(base_rate) + effect * x_grid
    y_grid = np.exp(log_lambda_grid)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            name="Observed",
            marker=dict(color="#4C78A8", size=5, opacity=0.6),
            hovertemplate="X = %{x:.2f}<br>Count = %{y:.0f}<extra></extra>",
        )
    )
    if show_mean:
        fig.add_trace(
            go.Scatter(
                x=x_grid,
                y=y_grid,
                mode="lines",
                name="Predicted Mean",
                line=dict(color="#E45756", width=3),
                hovertemplate="X = %{x:.2f}<br>Mean = %{y:.1f}<extra></extra>",
            )
        )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        xaxis_title="Predictor",
        yaxis_title="Count",
    )
    return finalize_figure(fig, height=400)


def residuals_fitted_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    noise = float(_num(controls, "noise_level", 1.0))
    pattern = _opt(controls, "pattern", "Linear (OK)")
    np.random.seed(42)
    x = np.random.uniform(0, 10, n)
    if pattern == "Linear (OK)":
        y = 2 + 1.5 * x + np.random.normal(0, noise, n)
    elif pattern == "Heteroscedastic":
        y = 2 + 1.5 * x + np.random.normal(0, noise * (0.5 + 0.5 * x / 10), n)
    elif pattern == "Non-linear":
        y = 2 + 1.5 * x + 0.5 * x**2 + np.random.normal(0, noise, n)
    else:
        y = 2 + 1.5 * x + np.random.normal(0, noise, n)
        y[-1] += 15
    from sklearn.linear_model import LinearRegression
    model = LinearRegression()
    model.fit(x.reshape(-1, 1), y)
    fitted = model.predict(x.reshape(-1, 1))
    residuals = y - fitted
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=fitted,
            y=residuals,
            mode="markers",
            marker=dict(color="#4C78A8", size=5),
            name="Residuals",
            hovertemplate="Fitted=%{x:.2f}<br>Residual=%{y:.2f}<extra></extra>",
        )
    )
    fig.add_hline(y=0, line=dict(color="red", dash="dash"), opacity=0.7)
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Fitted Values",
        yaxis_title="Residuals",
    )
    return finalize_figure(fig, height=400)


def poly_reg_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 80))
    degree = int(_num(controls, "polynomial_degree", 1))
    noise = float(_num(controls, "noise_level", 0.5))
    true_fn = _opt(controls, "true_relationship", "Linear")
    np.random.seed(42)
    x = np.sort(np.random.uniform(-3, 3, n))
    if true_fn == "Linear":
        y_true = 2 + 1.5 * x
    elif true_fn == "Quadratic":
        y_true = 1 + x + 0.5 * x**2
    elif true_fn == "Cubic":
        y_true = 1 + x + 0.5 * x**2 - 0.2 * x**3
    else:
        y_true = 2 * np.sin(x)
    y = y_true + np.random.normal(0, noise, n)
    from sklearn.preprocessing import PolynomialFeatures
    from sklearn.pipeline import make_pipeline
    from sklearn.linear_model import LinearRegression
    poly = make_pipeline(PolynomialFeatures(degree), LinearRegression())
    poly.fit(x.reshape(-1, 1), y)
    x_smooth = np.linspace(min(x), max(x), 300)
    y_pred = poly.predict(x_smooth.reshape(-1, 1))
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=x,
            y=y,
            mode="markers",
            marker=dict(color="#4C78A8", size=5, opacity=0.6),
            name="Data",
            hovertemplate="x=%{x:.2f}<br>y=%{y:.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x_smooth,
            y=y_pred,
            mode="lines",
            line=dict(color="#E45756", width=3),
            name=f"Degree {degree}",
            hovertemplate="x=%{x:.2f}<br>Pred=%{y:.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x_smooth,
            y=y_true,
            mode="lines",
            line=dict(color="gray", width=2, dash="dot"),
            name="True Function",
            hovertemplate="x=%{x:.2f}<br>True=%{y:.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="X",
        yaxis_title="Y",
    )
    return finalize_figure(fig, height=400)


def reg_path_graph(controls, dataset=None):
    n = int(_num(controls, "sample_size", 100))
    n_features = int(_num(controls, "number_of_features", 10))
    reg_type = _opt(controls, "regularization", "Lasso (L1)")
    np.random.seed(42)
    true_coefs = np.zeros(n_features)
    true_coefs[:5] = [3, -2, 1.5, -1, 0.5]
    np.random.shuffle(true_coefs)
    X = np.random.normal(0, 1, (n, n_features))
    y = X @ true_coefs + np.random.normal(0, 1, n)
    from sklearn.linear_model import Lasso, Ridge
    alphas = np.logspace(-2, 2, 100)
    if reg_type == "Lasso (L1)":
        coefs = np.array(
            [Lasso(alpha=a, max_iter=10000).fit(X, y).coef_ for a in alphas]
        )
    else:
        coefs = np.array([Ridge(alpha=a).fit(X, y).coef_ for a in alphas])
    fig = go.Figure()
    for i in range(n_features):
        fig.add_trace(
            go.Scatter(
                x=np.log10(alphas),
                y=coefs[:, i],
                mode="lines",
                line=dict(width=1.5),
                name=f"Feature {i+1}",
                hovertemplate="log10(α)=%{x:.2f}<br>Coeff=%{y:.3f}<extra></extra>",
            )
        )
    fig.add_hline(y=0, line=dict(color="gray", width=1, dash="dash"))
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="log10(Alpha)",
        yaxis_title="Coefficient Value",
        hovermode="closest",
    )
    return finalize_figure(fig, height=400)


def growth_curve_graph(controls, dataset=None):
    n = int(_num(controls, "time_points", 30))
    noise = float(_num(controls, "noise_level", 0.3))
    model = _opt(controls, "growth_model", "Logistic")
    np.random.seed(42)
    t = np.linspace(0, 20, n)
    if model == "Logistic":
        L, k, t0 = 10, 0.5, 10
        y_true = L / (1 + np.exp(-k * (t - t0)))
    elif model == "Gompertz":
        L, k, t0 = 10, 0.3, 5
        y_true = L * np.exp(-np.exp(-k * (t - t0)))
    else:
        r, y0 = 0.2, 0.5
        y_true = y0 * np.exp(r * t)
    y = y_true + np.random.normal(0, noise, n)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=t,
            y=y,
            mode="markers",
            marker=dict(color="#4C78A8", size=5, opacity=0.6),
            name="Observed",
            hovertemplate="t=%{x:.1f}<br>y=%{y:.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=t,
            y=y_true,
            mode="lines",
            line=dict(color="#E45756", width=3),
            name="True Growth",
            hovertemplate="t=%{x:.1f}<br>y=%{y:.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_title="Time",
        yaxis_title="Size / Population",
    )
    return finalize_figure(fig, height=400)


# =========================
# HELP BOXES
# =========================

_LINEAR_REG_HELP = {
    "interpretation": [
        "Line = best fit (minimizes residuals)",
        "Band = 95% CI for prediction",
        "Slope = change in Y per unit X",
        "R-squared = prop of variance explained",
        "p-value = test if slope != 0",
    ],
    "when_to_use": [
        "Model continuous outcome",
        "Estimate effect size (beta1)",
        "Predict Y from X",
        "Test linear relationship",
    ],
    "tests": [
        "F-test (overall model)",
        "t-test (coefficient)",
        "Pearson correlation",
        "ANOVA (nested models)",
    ],
    "mistake": (
        "Extrapolating beyond the observed x-range. "
        "Linear relationships may not hold outside "
        "the data - never predict beyond your data."
    ),
}

_MULTIPLE_REG_HELP = {
    "interpretation": [
        "Plane = predicted Y from X1, X2",
        "Slope along X1 = beta1 (holding X2 constant)",
        "Slope along X2 = beta2 (holding X1 constant)",
        "Twisted surface = interaction",
    ],
    "when_to_use": [
        "Model multiple predictors",
        "Control for confounders",
        "Test interaction effects",
        "Understand partial effects",
    ],
    "tests": [
        "F-test (overall model)",
        "Partial F-test (nested models)",
        "t-test (individual coefficients)",
        "VIF (multicollinearity)",
    ],
    "mistake": (
        "Coefficients are sensitive to predictor scaling. "
        "Standardize (z-score) predictors before comparing "
        "coefficient magnitudes. Unstandardized betas "
        "depend on the unit of X."
    ),
}

_LOGISTIC_HELP = {
    "interpretation": [
        "S-curve = logistic probability",
        "Steep curve = strong predictor",
        "Shallow curve = weak predictor",
        "Threshold = classification cutoff",
        "Above threshold -> predict class 1",
    ],
    "when_to_use": [
        "Binary outcome prediction",
        "Estimate odds ratios",
        "Medical diagnosis models",
        "Risk factor analysis",
    ],
    "tests": [
        "Likelihood ratio test",
        "Wald test (coefficients)",
        "Hosmer-Lemeshow (calibration)",
        "ROC-AUC (discrimination)",
    ],
    "mistake": (
        "Changing the decision threshold changes "
        "sensitivity and specificity. Default 0.5 "
        "is not always optimal - adjust based on "
        "the cost of false positives vs false negatives."
    ),
}

_MULTINOMIAL_HELP = {
    "interpretation": [
        "Colored regions = decision zones",
        "Boundaries = where model is uncertain",
        "Overlap = classification difficulty",
        "Filled area = multinomial probability",
    ],
    "when_to_use": [
        "Multi-class classification",
        "Understand decision boundaries",
        "Compare classifier geometries",
        "Feature space exploration",
    ],
    "tests": [
        "Multinomial logistic regression",
        "MANOVA",
        "Discriminant analysis",
        "Classification metrics",
    ],
    "mistake": (
        "Linear decision boundaries (logistic regression) "
        "cannot separate non-linear class patterns. "
        "If classes are interleaved, consider non-linear "
        "methods (kernels, trees, neural nets)."
    ),
}

_ORDINAL_LOGIT_HELP = {
    "interpretation": [
        "Each curve = probability of one level",
        "Curves shift with predictor value",
        "Non-parallel = proportional odds violation",
        "Steep transition = strong predictor",
    ],
    "when_to_use": [
        "Ordered categorical outcomes",
        "Likert scale responses",
        "Disease severity staging",
        "Patient-reported outcomes",
    ],
    "tests": [
        "Proportional odds test",
        "Brant test (parallel regression)",
        "Likelihood ratio test",
        "Score test",
    ],
    "mistake": (
        "The proportional odds assumption (parallel curves) "
        "must hold. If curves cross or are non-parallel, "
        "a generalized ordered logit or multinomial model "
        "is needed."
    ),
}

_POISSON_HELP = {
    "interpretation": [
        "Y-axis = count (0, 1, 2, ...)",
        "Curve = predicted mean count",
        "Spread increases with mean",
        "Clustering at zero = zero-inflation",
    ],
    "when_to_use": [
        "Modeling count outcomes",
        "Event frequencies",
        "Rare disease incidence",
        "Hospital readmissions",
    ],
    "tests": [
        "Likelihood ratio test",
        "Wald test",
        "Deviance goodness-of-fit",
        "Dispersion test",
    ],
    "mistake": (
        "Poisson assumes mean = variance. If variance > mean "
        "(overdispersion), use Negative Binomial. Many zeros? "
        "Consider zero-inflated or hurdle models."
    ),
}

_RESIDUALS_FITTED_HELP = {
    "interpretation": [
        "Random scatter around 0 = OK",
        "Fan shape = heteroscedasticity",
        "U-shape = non-linearity",
        "Isolated points = outliers",
    ],
    "when_to_use": [
        "After fitting linear regression",
        "Check homoscedasticity assumption",
        "Check linearity assumption",
        "Identify influential points",
    ],
    "tests": [
        "Breusch-Pagan test",
        "Goldfeld-Quandt test",
        "RESET test",
        "Cook's distance",
    ],
    "mistake": (
        "Patterned residuals indicate model "
        "misspecification — do NOT interpret "
        "coefficients until residuals are "
        "well-behaved."
    ),
}

_POLY_REG_HELP = {
    "interpretation": [
        "Higher degree = more flexible",
        "Degree 1 = straight line",
        "Degree 2 = one bend",
        "Degree 10 can overfit wildly",
    ],
    "when_to_use": [
        "Model non-linear relationships",
        "Test for curvature in data",
        "Understand bias-variance tradeoff",
        "Teaching overfitting concepts",
    ],
    "tests": [
        "F-test for nested models",
        "Cross-validation MSE",
        "AIC / BIC comparison",
        "ANOVA model comparison",
    ],
    "mistake": (
        "High-degree polynomials overfit "
        "near boundaries. Never extrapolate "
        "beyond data range. Use splines "
        "for better behavior."
    ),
}

_REG_PATH_HELP = {
    "interpretation": [
        "Each line = one coefficient",
        "Left (low α) = unregularized",
        "Right (high α) = strong shrinkage",
        "Lasso forces coefficients to zero",
    ],
    "when_to_use": [
        "High-dimensional data",
        "Feature selection (Lasso)",
        "Combat multicollinearity (Ridge)",
        "Bias-variance tradeoff analysis",
    ],
    "tests": [
        "Cross-validated MSE",
        "Regularization path stability",
        "Bayesian information criterion",
        "Bootstrap coefficient stability",
    ],
    "mistake": (
        "Lasso selects at most n features. "
        "With p > n, Ridge may generalize "
        "better. Always standardize predictors "
        "before regularization."
    ),
}

_GROWTH_CURVE_HELP = {
    "interpretation": [
        "S-curve = logistic growth",
        "Asymptote = carrying capacity",
        "Steepest = max growth rate",
        "Lag → log → stationary phases",
    ],
    "when_to_use": [
        "Population growth modeling",
        "Epidemic curve analysis",
        "Learning curve analysis",
        "Biological growth processes",
    ],
    "tests": [
        "Non-linear regression F-test",
        "Model comparison (AIC/BIC)",
        "Residual diagnostics",
        "Bootstrap parameter CIs",
    ],
    "mistake": (
        "Extrapolating beyond observed "
        "data is risky. Asymptote "
        "depends strongly on model "
        "choice."
    ),
}


# =========================
# REGISTRY
# =========================

GRAPHS = {
    "Linear Regression Plot": _spec("linear-regression-plot", linear_reg_graph, [
        {"name": "sample_size", "kind": "number", "min": 10, "max": 200, "step": 1, "default": 50},
        {"name": "true_slope", "kind": "number", "min": -3.0, "max": 3.0, "step": 0.1, "default": 1.0, "help": "True slope (beta1) of the population"},
        {"name": "error_sigma", "kind": "number", "min": 0.1, "max": 5.0, "step": 0.1, "default": 1.0, "help": "Standard deviation of error term"},
        {"name": "show_confidence_band", "kind": "boolean", "default": True},
        {"name": "show_residuals", "kind": "boolean", "default": False},
    ], _LINEAR_REG_HELP),
    "Multiple Regression Surface": _spec("multiple-regression-surface", multiple_reg_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 1, "default": 100},
        {"name": "coefficient_beta1", "kind": "number", "min": -2.0, "max": 2.0, "step": 0.1, "default": 0.7, "help": "Coefficient for X1"},
        {"name": "coefficient_beta2", "kind": "number", "min": -2.0, "max": 2.0, "step": 0.1, "default": 0.5, "help": "Coefficient for X2"},
        {"name": "noise", "kind": "number", "min": 0.1, "max": 3.0, "step": 0.1, "default": 0.5},
        {"name": "show_interaction", "kind": "boolean", "default": False, "help": "Include beta12 x X1 x X2 term"},
    ], _MULTIPLE_REG_HELP),
    "Logistic Regression Sigmoid Curve": _spec("logistic-regression-sigmoid-curve", logistic_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 1, "default": 100},
        {"name": "class_separation", "kind": "number", "min": 0.5, "max": 5.0, "step": 0.1, "default": 2.0, "help": "How far apart the two classes are on X"},
        {"name": "decision_threshold", "kind": "number", "min": 0.1, "max": 0.9, "step": 0.05, "default": 0.5},
        {"name": "show_data_points", "kind": "boolean", "default": True},
        {"name": "show_probability_curve", "kind": "boolean", "default": True},
    ], _LOGISTIC_HELP),
    "Multinomial Decision Boundaries": _spec("multinomial-decision-boundaries", multinomial_graph, [
        {"name": "samples_per_class", "kind": "number", "min": 10, "max": 100, "step": 1, "default": 30},
        {"name": "number_of_classes", "kind": "select", "options": [3, 4], "default": 3},
        {"name": "class_separation", "kind": "number", "min": 0.5, "max": 4.0, "step": 0.1, "default": 2.0},
        {"name": "show_decision_regions", "kind": "boolean", "default": True},
    ], _MULTINOMIAL_HELP),
    "Ordinal Logistic Probability Curves": _spec("ordinal-logistic-probability-curves", ordinal_logit_graph, [
        {"name": "sample_size", "kind": "number", "min": 50, "max": 500, "step": 1, "default": 200},
        {"name": "number_of_ordinal_levels", "kind": "select", "options": [3, 4, 5], "default": 4},
        {"name": "predictor_effect", "kind": "number", "min": 0.0, "max": 3.0, "step": 0.1, "default": 1.0},
        {"name": "show_cumulative_probabilities", "kind": "boolean", "default": False},
    ], _ORDINAL_LOGIT_HELP),
    "Poisson Count Regression": _spec("poisson-count-regression", poisson_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 300, "step": 1, "default": 100},
        {"name": "base_rate", "kind": "number", "min": 0.5, "max": 5.0, "step": 0.1, "default": 2.0, "help": "Expected count when X = 0"},
        {"name": "effect", "kind": "number", "min": 0.0, "max": 2.0, "step": 0.05, "default": 0.5, "help": "Multiplicative effect per unit X"},
        {"name": "show_mean_curve", "kind": "boolean", "default": True},
        {"name": "add_overdispersion", "kind": "boolean", "default": False, "help": "Extra-Poisson variability"},
    ], _POISSON_HELP),
    "Residuals vs Fitted Plot": _spec("residuals-vs-fitted-plot", residuals_fitted_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 500, "step": 1, "default": 100},
        {"name": "noise_level", "kind": "number", "min": 0.1, "max": 3.0, "step": 0.1, "default": 1.0},
        {"name": "pattern", "kind": "select", "options": ["Linear (OK)", "Heteroscedastic", "Non-linear", "Outlier"], "default": "Linear (OK)"},
    ], _RESIDUALS_FITTED_HELP),
    "Polynomial Regression Fit": _spec("polynomial-regression-fit", poly_reg_graph, [
        {"name": "sample_size", "kind": "number", "min": 20, "max": 300, "step": 1, "default": 80},
        {"name": "polynomial_degree", "kind": "number", "min": 1, "max": 10, "step": 1, "default": 1},
        {"name": "noise_level", "kind": "number", "min": 0.1, "max": 3.0, "step": 0.1, "default": 0.5},
        {"name": "true_relationship", "kind": "select", "options": ["Linear", "Quadratic", "Cubic", "Sine"], "default": "Linear"},
    ], _POLY_REG_HELP),
    "Regularization Path": _spec("regularization-path", reg_path_graph, [
        {"name": "sample_size", "kind": "number", "min": 50, "max": 500, "step": 1, "default": 100},
        {"name": "number_of_features", "kind": "number", "min": 5, "max": 30, "step": 1, "default": 10},
        {"name": "regularization", "kind": "select", "options": ["Lasso (L1)", "Ridge (L2)"], "default": "Lasso (L1)"},
    ], _REG_PATH_HELP),
    "Growth Curve Plot": _spec("growth-curve-plot", growth_curve_graph, [
        {"name": "time_points", "kind": "number", "min": 10, "max": 100, "step": 1, "default": 30},
        {"name": "noise_level", "kind": "number", "min": 0.0, "max": 2.0, "step": 0.05, "default": 0.3},
        {"name": "growth_model", "kind": "select", "options": ["Logistic", "Gompertz", "Exponential"], "default": "Logistic"},
    ], _GROWTH_CURVE_HELP),
}
