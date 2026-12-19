import type { FinderDecision } from "./types";

export const FINDER_SCHEMA_VERSION = "2026-11-14";

export interface FinderPayload {
  objective: string;
  refinement?: string;
  dependent_var?: string;
  independent_var?: string;
  groups?: string;
  relation?: string;
  distribution?: string;
}

/** Build the wire payload from the wizard state, omitting empty answers. */
export function buildFinderPayload(
  objective: string,
  answers: Record<string, string>,
  refinement: string | null,
): FinderPayload {
  const payload: Record<string, string> = { objective };
  for (const [key, value] of Object.entries(answers)) {
    if (!value) continue;
    payload[key] = value;
  }
  if (refinement) payload.refinement = refinement;
  return payload as unknown as FinderPayload;
}

/** Provenance attached to an analysis launched from a finder result. */
export function buildFinderDecision(
  objective: string,
  answers: Record<string, string>,
  refinement: string | null,
  testId: string,
  now = new Date(),
): FinderDecision {
  return {
    schema_version: FINDER_SCHEMA_VERSION,
    objective,
    answers: { ...answers },
    refinement: refinement || null,
    test_id: testId,
    selected_at: now.toISOString(),
  };
}

/** A dataset variable as the finder's "Infer types" chooser offers it. */
export interface FinderVariable {
  name: string;
  /** The finder's word for its type (Continuous, Categorical, …). */
  answer: string;
  /** Distinct non-missing values, when known. */
  distinct: number | null;
}

const GROUPING = new Set(["Binary/Dichotomous", "Categorical", "Ordinal"]);

function groupsOf(v: FinderVariable): string | null {
  if (v.answer === "Binary/Dichotomous") return "2";
  if (v.distinct == null || v.distinct < 2) return null;
  return v.distinct === 2 ? "2" : "More than 2";
}

/**
 * The finder answers implied by the variables the user chose: the outcome's
 * type, the predictors' type and, for grouping predictors, the number of
 * groups. Several predictors are described the way the finder's tests are:
 * all grouping (two-way ANOVA) Categorical with more than 2 groups; all
 * numeric Multiple Continuous; a grouping variable with numeric covariates
 * Categorical when comparing groups (ANCOVA), otherwise Multiple Continuous
 * (a regression). Answers a field does not offer, and the objective's fixed
 * answers, are left as they were.
 */
export function answersFromVariables(
  answers: Record<string, string>,
  schema: { objective?: string; fixed?: Record<string, string>; options: Record<string, string[]> },
  outcome: FinderVariable,
  predictors: FinderVariable[],
): Record<string, string> {
  const next = { ...answers };
  const set = (field: string, value: string | null) => {
    if (value == null || !(field in next) || schema.fixed?.[field] !== undefined) return;
    if ((schema.options[field] ?? []).includes(value)) next[field] = value;
  };
  set("dependent_var", outcome.answer);
  const grouping = predictors.filter((p) => GROUPING.has(p.answer));
  if (predictors.length === 0) {
    set("independent_var", "None");
    set("groups", "1");
  } else if (predictors.length === 1) {
    set("independent_var", predictors[0].answer);
    if (grouping.length === 1) set("groups", groupsOf(grouping[0]));
  } else if (grouping.length === predictors.length) {
    set("independent_var", "Categorical");
    set("groups", "More than 2");
  } else if (grouping.length > 0 && schema.objective === "Comparison") {
    set("independent_var", "Categorical");
    set("groups", grouping.length === 1 ? groupsOf(grouping[0]) : "More than 2");
  } else {
    set("independent_var", "Multiple Continuous");
  }
  set("distribution", "Unsure");
  return next;
}
