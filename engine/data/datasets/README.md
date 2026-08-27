# Example datasets (bundled with the desktop app)

These datasets ship with the app and are auto-registered as built-ins. They are
self-contained (no dependency on the legacy Streamlit repo's folder).

## Factor Analysis examples

| Dataset | Description | Recommended use |
|---|---|---|
| `big5_personality.csv` | 200 people × 25 Likert-scale (1–5) items from 5 sub-scales (Extraversion, Agreeableness, Conscientiousness, Neuroticism, Openness) + `gender`. Simulated from a clean 5-factor latent structure. | Default illustration: KMO, scree + parallel analysis, varimax/promax rotation should recover the 5-factor structure; Cronbach's α is high within each sub-scale. Use `gender` to color the factor-score plot. |

The legacy repo's `datasets/` folder (read-only source) also provides real,
factor-friendly datasets that work with Factor Analysis:
`mtcars` (11 numeric variables), `USArrests` (4 crime-rate variables), and
`iris` (4 numeric flower measures) — all give clean eigen/loading output.
