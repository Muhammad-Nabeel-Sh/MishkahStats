import { describe, expect, it } from "vitest";
import {
  canAddToTable,
  engineError,
  missingColumns,
  missingColumnsMessage,
  missingLevels,
  restoreParams,
  runnableParams,
} from "../extraAnalyses";
import type { Result, TestInfo, TestSpec } from "../types";

const info = (id: string, kind: string): TestInfo =>
  ({ id, name: id, category: "", group: "", kind, params: {} }) as TestInfo;

const spec: TestSpec = {
  roles: [
    { name: "dv", label: "Test variable", kind: "variable", numeric: true, required: true },
    { name: "covariates", label: "Covariates", kind: "variables", numeric: true, min: 0 },
  ],
  levels: [],
  options: [
    { name: "alpha", label: "Alpha", kind: "number", default: 0.05 },
    { name: "save_fitted", label: "Save fitted values", kind: "checkbox", default: false },
  ],
};

describe("which analyses a table can keep", () => {
  it("leaves out every step that changes data, by kind and not by name", () => {
    expect(canAddToTable(info("prep_filter", "prep"))).toBe(false);
    expect(canAddToTable(info("some_module_step", "prep"))).toBe(false);
    expect(canAddToTable(info("prep_missing_profile", "dataset"))).toBe(true);
    expect(canAddToTable(info("r_linear_model", "r"))).toBe(true);
  });

  it("never asks for columns to be saved to the dataset", () => {
    const params = { dv: "value", save_fitted: true, save_cooks: true };
    expect(runnableParams(params)).toEqual({ dv: "value" });
    expect(params.save_fitted).toBe(true);
  });
});

describe("columns that no longer exist", () => {
  it("names each one with the field that used it", () => {
    const missing = missingColumns(spec, { dv: "Height", covariates: ["Age", "Weight"] }, ["Weight"]);
    expect(missing).toEqual([
      { field: "Test variable", column: "Height" },
      { field: "Covariates", column: "Age" },
    ]);
    const text = missingColumnsMessage(missing);
    expect(text).toContain("“Height” (Test variable)");
    expect(text).toContain("“Age” (Covariates)");
  });

  it("says nothing when every column is there or the field is empty", () => {
    expect(missingColumns(spec, { covariates: [] }, ["a"])).toEqual([]);
    expect(missingColumns(spec, { dv: "a", covariates: "a" }, ["a"])).toEqual([]);
  });

  it("is taken out of the saved params when the dialog opens", () => {
    const out = restoreParams(spec, { dv: "Height", covariates: ["Age", "Weight"], alpha: 0.01 }, () => ["Weight"]);
    expect(out.params).toEqual({ covariates: ["Weight"], alpha: 0.01 });
    expect(out.missing.map((m) => m.column)).toEqual(["Height", "Age"]);
  });
});

describe("groups that no longer exist", () => {
  const groups: TestSpec = {
    roles: [{ name: "group", label: "Grouping variable", kind: "variable" }],
    levels: [
      { name: "group1", label: "Group 1 level", from: "group" },
      { name: "group2", label: "Group 2 level", from: "group" },
    ] as TestSpec["levels"],
    options: [],
  };
  const check = (params: Record<string, unknown>, levels: unknown[]) =>
    missingLevels(groups, { group: "g", ...params }, async () => levels);

  it("names each one with its field and column", async () => {
    expect(await check({ group1: "Drug", group2: "Control" }, ["Control", "Treated"])).toEqual([
      { field: "Group 1 level", level: "Drug", column: "g" },
    ]);
    expect(await check({ group1: ["A", "Gone"] }, ["A"])).toEqual([
      { field: "Group 1 level", level: "Gone", column: "g" },
    ]);
  });

  it("accepts groups that are there, and fields left to the engine", async () => {
    expect(await check({ group1: "Drug", group2: null }, ["Drug"])).toEqual([]);
    expect(await check({ group1: "" }, [])).toEqual([]);
    expect(await missingLevels(groups, { group1: "x" }, async () => [])).toEqual([]);
  });

  it("compares as the engine does: 1 is 1.0, but the text 1 is neither", async () => {
    expect(await check({ group1: 1 }, JSON.parse("[1.0, 2.0]"))).toEqual([]);
    expect(await check({ group1: "1" }, [1, 2])).toHaveLength(1);
    expect(await check({ group1: "1" }, ["1", "2"])).toEqual([]);
    expect(await check({ group1: "1" }, ["1.0", "2"])).toHaveLength(1);
  });
});

describe("engineError", () => {
  it("reads the text of an error result", () => {
    const bad = { title: "Error", blocks: [{ type: "error", content: "No data." }] } as unknown as Result;
    const ok = { title: "t", blocks: [{ type: "info", content: "x" }] } as unknown as Result;
    expect(engineError(bad)).toBe("No data.");
    expect(engineError(ok)).toBe("");
  });
});
