import { describe, expect, it } from "vitest";
import {
  emptyDraft,
  hasErrors,
  newVariable,
  toCreateBody,
  validateDraft,
  withType,
  type DatasetDraft,
  type VarDraft,
} from "../defineVariables";

const v = (o: Partial<VarDraft>): VarDraft => ({ ...newVariable(), ...o });
const draft = (variables: VarDraft[], name = "D"): DatasetDraft => ({ name, variables });

describe("validateDraft", () => {
  it("flags an empty draft", () => {
    const e = validateDraft(emptyDraft());
    expect(e.datasetName).toBe("Give the dataset a name.");
    expect(e.vars[0].name).toBe("Give this variable a name.");
  });
  it("flags case-insensitive duplicates on the later one only", () => {
    const e = validateDraft(draft([v({ name: "Age" }), v({ name: "age" })]));
    expect(e.vars[0].name).toBeUndefined();
    expect(e.vars[1].name).toBe("Another variable already has this name.");
  });
  it("flags bad names", () => {
    const msg = "Use letters, digits and _ only, starting with a letter or _.";
    const e = validateDraft(draft([v({ name: "1x" }), v({ name: "a b" })]));
    expect(e.vars[0].name).toBe(msg);
    expect(e.vars[1].name).toBe(msg);
  });
  it("rejects rowid, whatever the case", () => {
    const e = validateDraft(draft([v({ name: "rowid" }), v({ name: "RowID" })]));
    expect(e.vars[0].name).toBe("rowid is reserved; choose another name.");
    expect(e.vars[1].name).toBe("rowid is reserved; choose another name.");
  });
  it("requires whole-number codes", () => {
    const e = validateDraft(
      draft([v({ name: "g", type: "nominal", categories: [{ code: "1", label: "a" }, { code: "1.5", label: "b" }] })])
    );
    expect(e.vars[0].categories).toBe("Codes must be whole numbers.");
  });
  it("requires increasing ordinal codes", () => {
    const e = validateDraft(
      draft([v({ name: "g", type: "ordinal", categories: [{ code: "2", label: "a" }, { code: "1", label: "b" }] })])
    );
    expect(e.vars[0].categories).toBe("List ordinal categories with codes increasing in order.");
  });
  it("accepts a valid draft", () => {
    const d = draft([v({ name: "age" }), withType(v({ name: "sex" }), "binary")]);
    expect(hasErrors(validateDraft(d))).toBe(false);
  });
});

describe("withType", () => {
  it("gives binary a No/Yes pair", () => {
    expect(withType(newVariable(), "binary").categories).toEqual([
      { code: "0", label: "No" },
      { code: "1", label: "Yes" },
    ]);
  });
  it("pads nominal to two", () => {
    expect(withType(newVariable(), "nominal").categories).toEqual([
      { code: "1", label: "" },
      { code: "2", label: "" },
    ]);
  });
});

describe("toCreateBody", () => {
  it("drops categories for continuous, trims and numbers codes", () => {
    const body = toCreateBody(
      draft(
        [
          v({ name: " age ", label: " Age ", categories: [{ code: "1", label: "x" }] }),
          v({ name: "g", type: "nominal", categories: [{ code: "1", label: " a " }, { code: "2", label: "b" }] }),
        ],
        " D "
      )
    );
    expect(body.name).toBe("D");
    expect(body.variables[0]).toEqual({ name: "age", label: "Age", type: "continuous", categories: [] });
    expect(body.variables[1].categories).toEqual([{ code: 1, label: "a" }, { code: 2, label: "b" }]);
  });
});
