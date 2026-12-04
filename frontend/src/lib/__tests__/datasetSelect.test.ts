import { describe, expect, it } from "vitest";
import { defaultDatasetId } from "../datasetSelect";
import type { DatasetInfo } from "../types";

function ds(id: string, isDefault = false): DatasetInfo {
  return { id, label: id, n: 1, source: "builtin", default: isDefault };
}

describe("defaultDatasetId", () => {
  it("prefers the engine's default dataset", () => {
    expect(defaultDatasetId([ds("air_passengers"), ds("clinical_example", true)])).toBe(
      "clinical_example",
    );
  });

  it("falls back to the first dataset and handles an empty list", () => {
    expect(defaultDatasetId([ds("a"), ds("b")])).toBe("a");
    expect(defaultDatasetId([])).toBeNull();
  });
});
