/**
 * Single source of truth for analysis-category colors, used by both the
 * Analyze workflow and the Test Catalog so the two never drift.
 *
 * Every workflow main (and each legacy catalog card) has a distinct accent.
 */

export interface SectionColor {
  accent: string;
  bg: string;
  border: string;
  tag: string;
}

function rgba(hex: string, alpha: number): string {
  const h = hex.replace("#", "");
  const r = parseInt(h.slice(0, 2), 16);
  const g = parseInt(h.slice(2, 4), 16);
  const b = parseInt(h.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}

// Distinct accent per category (no collisions).
const ACCENTS: Record<string, { accent: string; tag: string }> = {
  "Data Preparation": { accent: "#14b8a6", tag: "teal" },
  "Explore & Describe": { accent: "#22c55e", tag: "green" },
  Tabulation: { accent: "#0891b2", tag: "cyan" },
  "Normality & Distribution": { accent: "#f59e0b", tag: "amber" },
  "Variance & Homogeneity": { accent: "#fb923c", tag: "orange" },
  "Independence & Collinearity": { accent: "#d97706", tag: "amber-deep" },
  "Outliers & Influence": { accent: "#ef4444", tag: "red" },
  Parametric: { accent: "#3b82f6", tag: "blue" },
  "Non-parametric": { accent: "#8b5cf6", tag: "violet" },
  Categorical: { accent: "#2dd4bf", tag: "teal" },
  "Association & Regression": { accent: "#10b981", tag: "emerald" },
  "Reliability & Agreement": { accent: "#f43f5e", tag: "rose" },
  "Prediction & Accuracy": { accent: "#f97316", tag: "orange" },
  Reporting: { accent: "#eab308", tag: "yellow" },
  "Mixed Models": { accent: "#7c3aed", tag: "violet" },
  Psychometrics: { accent: "#d946ef", tag: "fuchsia" },
  "Causal Inference": { accent: "#db2777", tag: "pink" },
  Bayesian: { accent: "#a855f7", tag: "purple" },
  "Dimension Reduction": { accent: "#0ea5e9", tag: "sky" },
  "Advanced / Specialized": { accent: "#6366f1", tag: "indigo" },
  "Quality & SPC": { accent: "#84cc16", tag: "lime" },
};

export const SECTION_COLORS: Record<string, SectionColor> = Object.fromEntries(
  Object.entries(ACCENTS).map(([key, { accent, tag }]) => [
    key,
    { accent, bg: rgba(accent, 0.06), border: rgba(accent, 0.25), tag },
  ]),
);

export const GRAY_SECTION: SectionColor = {
  accent: "#888",
  bg: "rgba(136,136,136,0.06)",
  border: "rgba(136,136,136,0.25)",
  tag: "",
};

export function sectionColor(main: string): SectionColor {
  return SECTION_COLORS[main] ?? GRAY_SECTION;
}

function toSection(accent: string, tag: string): SectionColor {
  return { accent, bg: rgba(accent, 0.06), border: rgba(accent, 0.25), tag };
}

// Legacy "All Tests" card names → colors. Each of the design cards gets its
// own accent so the catalog does not show several identical-colored sections.
export const LEGACY_SECTION_COLORS: Record<string, SectionColor> = {
  "One-sample": toSection("#1d4ed8", "blue-deep"),
  "Two-sample (Independent)": toSection("#7c3aed", "violet"),
  "Two-sample (Dependent/Paired)": toSection("#c026d3", "magenta"),
  "Multi-sample (Independent)": toSection("#0d9488", "teal-deep"),
  "Multi-sample (Dependent/Paired)": toSection("#b45309", "brown"),
  "Other Tests": toSection("#64748b", "slate"),
};

export const CATALOG_COLORS: Record<string, SectionColor> = {
  ...SECTION_COLORS,
  ...LEGACY_SECTION_COLORS,
};

// Workflow step numbering — matches the section display order returned by the
// finder `_WORKFLOW` and shown by AnalyzePage.
export const STEP_NUM: Record<string, number> = {
  "Data Preparation": 1,
  "Explore & Describe": 2,
  Tabulation: 3,
  "Normality & Distribution": 4,
  "Variance & Homogeneity": 5,
  "Independence & Collinearity": 6,
  "Outliers & Influence": 7,
  Parametric: 8,
  "Non-parametric": 9,
  Categorical: 10,
  "Association & Regression": 11,
  "Reliability & Agreement": 12,
  "Prediction & Accuracy": 13,
  "Mixed Models": 14,
  Psychometrics: 15,
  "Causal Inference": 16,
  Bayesian: 17,
  Reporting: 18,
  "Dimension Reduction": 19,
  "Advanced / Specialized": 20,
  "Quality & SPC": 21,
};

// Catalog card ordering — same stage order as the workflow.
export const CARD_ORDER: Record<string, number> = {
  "Data Preparation": 1,
  "Explore & Describe": 2,
  Tabulation: 3,
  "Normality & Distribution": 4,
  "Variance & Homogeneity": 5,
  "Independence & Collinearity": 6,
  "Outliers & Influence": 7,
  Parametric: 8,
  "Non-parametric": 9,
  Categorical: 10,
  "Association & Regression": 11,
  "Reliability & Agreement": 12,
  "Prediction & Accuracy": 13,
  "Mixed Models": 14,
  Psychometrics: 15,
  "Causal Inference": 16,
  Bayesian: 17,
  Reporting: 18,
  "Dimension Reduction": 19,
  "Advanced / Specialized": 20,
  "Quality & SPC": 21,
  "One-sample": 41,
  "Two-sample (Independent)": 42,
  "Two-sample (Dependent/Paired)": 43,
  "Multi-sample (Independent)": 44,
  "Multi-sample (Dependent/Paired)": 45,
  "Other Tests": 90,
};
