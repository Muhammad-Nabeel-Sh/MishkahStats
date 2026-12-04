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
