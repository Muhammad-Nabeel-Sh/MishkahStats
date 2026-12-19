import { describe, expect, it } from "vitest";
import {
  TABLE_LIBRARY_KEY,
  cellIssue,
  cloneTable,
  cloneTemplate,
  columnSummaries,
  describeTable,
  fitRows,
  formatTableText,
  groupedSummaries,
  loadTableLibrary,
  newTable,
  normalizeTable,
  parseClipboardGrid,
  pasteMatrix,
  replicateAt,
  saveTableLibrary,
  setReplicateAt,
  tableDefinition,
  tableFromRecord,
  tableIsAnalyzable,
  tableIssues,
  tableToClipboard,
  type KeyValueStore,
  type StoredTable,
} from "../dataTables";

function memoryStore(): KeyValueStore & { data: Map<string, string> } {
  const data = new Map<string, string>();
  return {
    data,
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => void data.set(key, value),
    removeItem: (key) => void data.delete(key),
  };
}

describe("table library", () => {
  it("round-trips tables and survives malformed entries", () => {
    const store = memoryStore();
    const a = newTable("column", "First");
    const b = newTable("xy", "Second");
    saveTableLibrary([a, b], store);
    expect(store.data.has(TABLE_LIBRARY_KEY)).toBe(true);
    expect(loadTableLibrary(store).map((t) => t.name)).toEqual(["First", "Second"]);

    store.data.set(
      TABLE_LIBRARY_KEY,
      JSON.stringify([
        { id: "bad", kind: "nope", columns: [], rows: [] },
        { id: "good", kind: "column", columns: ["A"], rows: [["1"]], name: "ok" },
      ]),
    );
    const loaded = loadTableLibrary(store);
    expect(loaded.map((t) => t.id)).toEqual(["good"]);
  });

  it("clones templates and tables without sharing arrays", () => {
    const tpl = cloneTemplate("column");
    tpl.rows[0][0] = "changed";
    expect(newTable("column").rows[0][0]).toBe("4.1");

    const original = newTable("survival", "Original");
    const copy = cloneTable(original, "Copy");
    copy.rows[0][0] = "99";
    expect(original.rows[0][0]).toBe("5");
    expect(copy.datasetId).toBeNull();
  });

  it("normalises ragged rows and invalid table metadata", () => {
    const table = normalizeTable({
      id: "t1",
      name: "  ",
      kind: "column",
      columns: ["A", "B"],
      rows: [["1"], ["2", "3", "extra"]],
    });
    expect(table?.name).toBe("Column table");
    expect(table?.rows).toEqual([
      ["1", ""],
      ["2", "3"],
    ]);
    expect(normalizeTable({ kind: "column", columns: [], rows: [] })).toBeNull();
    expect(fitRows(["A"], [[null as unknown as string]])).toEqual([[""]]);
  });
});

describe("clipboard parsing and paste", () => {
  it("parses tab-separated blocks copied from a spreadsheet", () => {
    expect(parseClipboardGrid("1\t2\n3\t4\n")).toEqual([
      ["1", "2"],
      ["3", "4"],
    ]);
  });

  it("keeps a single value as one cell", () => {
    expect(parseClipboardGrid("1,5")).toEqual([["1,5"]]);
    expect(parseClipboardGrid("12")).toEqual([["12"]]);
  });

  it("treats newline-separated decimal-comma values as one column", () => {
    expect(parseClipboardGrid("1,5\n2,5\n")).toEqual([["1,5"], ["2,5"]]);
  });

  it("parses multi-line comma-separated and quoted values", () => {
    expect(parseClipboardGrid('a,b\n"x,y",2\n')).toEqual([
      ["a", "b"],
      ["x,y", "2"],
    ]);
  });

  it("grows the grid when a larger block is pasted", () => {
    const table = {
      columns: ["X", "Y1"],
      rows: [["1", "2"]],
    };
    const out = pasteMatrix(table, 1, 1, [
      ["3", "4"],
      ["5", "6"],
    ]);
    expect(out.columns).toEqual(["X", "Y1", "Column 3"]);
    expect(out.rows).toEqual([
      ["1", "2", ""],
      ["", "3", "4"],
      ["", "5", "6"],
    ]);
  });
});

describe("validation", () => {
  it("accepts decimal commas but rejects text in numeric cells", () => {
    expect(cellIssue("column", 0, "1,25")).toBeNull();
    expect(cellIssue("column", 0, "abc")).toMatch(/number/i);
    expect(cellIssue("column", 0, "")).toBeNull();
  });

  it("validates grouped replicate cells", () => {
    expect(cellIssue("grouped", 1, "5.1; 4.8; 6.0")).toBeNull();
    expect(cellIssue("grouped", 1, "5.1, 4.8, 6.0")).toBeNull();
    expect(cellIssue("grouped", 1, "5.1, bad")).toMatch(/commas or semicolons/i);
    expect(cellIssue("grouped", 0, "Young")).toBeNull();
  });

  it("rejects negative or fractional counts", () => {
    expect(cellIssue("contingency", 1, "12")).toBeNull();
    expect(cellIssue("contingency", 1, "1.5")).toMatch(/whole numbers/i);
    expect(cellIssue("contingency", 1, "-2")).toMatch(/whole numbers/i);
  });

  it("validates survival event codes and required fields", () => {
    expect(cellIssue("survival", 1, "1")).toBeNull();
    expect(cellIssue("survival", 1, "2")).toMatch(/1 \(event\) or 0/i);
    const issues = tableIssues({
      kind: "survival",
      columns: ["Time", "Event", "Group"],
      rows: [["5", "", "A"]],
    });
    expect(issues).toEqual([
      { row: 0, col: 1, message: "Event (1/0) is required." },
    ]);
  });

  it("flags a missing X when Y is present", () => {
    const issues = tableIssues({
      kind: "xy",
      columns: ["X", "Y"],
      rows: [["", "4.2"]],
    });
    expect(issues).toHaveLength(1);
    expect(issues[0].message).toMatch(/X is required/i);
  });
});

describe("summaries", () => {
  const columnTable: StoredTable = {
    id: "t",
    name: "t",
    kind: "column",
    columns: ["A", "B"],
    rows: [
      ["1", "4"],
      ["2", "6"],
      ["", ""],
    ],
    replicates: 1,
    enabledAnalyses: null,
    analysisParams: {},
    formats: ["auto", "auto"],
    widths: [160, 160],
    cellStyles: {},
    extraAnalyses: [],
    datasetId: null,
    updatedAt: 0,
  };

  it("counts non-missing values and reports mean/SD", () => {
    const sums = columnSummaries(columnTable);
    expect(sums[0].n).toBe(2);
    expect(sums[0].mean).toBe(1.5);
    expect(sums[0].sd).toBeCloseTo(Math.SQRT1_2);
    expect(describeTable(columnTable)).toBe("2 groups · 4 values");
    expect(tableIsAnalyzable(columnTable)).toBe(true);
  });

  it("describes XY pairs and contingency totals", () => {
    const xy: StoredTable = {
      ...columnTable,
      kind: "xy",
      columns: ["X", "Y1"],
      rows: [["1", "2"], ["2", "4"], ["", "9"]],
    };
    expect(describeTable(xy)).toBe("2 X–Y pairs");

    const contingency: StoredTable = {
      ...columnTable,
      kind: "contingency",
      columns: ["", "Yes", "No"],
      rows: [["Drug", "28", "12"], ["Placebo", "15", "25"]],
    };
    expect(describeTable(contingency)).toBe("2 × 2 table · N = 80");
    expect(columnSummaries(contingency)[1].total).toBe(43);
    expect(tableIsAnalyzable(contingency)).toBe(true);
  });

  it("builds clipboard TSV", () => {
    expect(tableToClipboard(columnTable)).toBe("A\tB\n1\t4\n2\t6\n\t");
  });

  it("summarises grouped replicates and formats display values", () => {
    const grouped: StoredTable = {
      ...columnTable,
      kind: "grouped",
      columns: ["", "A", "B"],
      rows: [
        ["Young", "5.1; 4.8; 6.0", "5.9; 6.2"],
        ["Old", "6.3", "7.4; 7.1"],
      ],
    };
    const rows = groupedSummaries(grouped);
    expect(rows.map((r) => r.label)).toEqual(["Young", "Old"]);
    expect(rows[0].groups[0].n).toBe(3);
    expect(rows[0].groups[0].mean).toBeCloseTo(5.3);
    expect(rows[0].groups[0].sem).toBeCloseTo(rows[0].groups[0].sd! / Math.sqrt(3));
    expect(rows[1].groups[1].n).toBe(2);

    expect(replicateAt("5.1; 4.8; 6.0", 1)).toBe("4.8");
    expect(setReplicateAt("5.1; 4.8; 6.0", 1, "9.9", 3)).toBe("5.1; 9.9; 6.0");
    // XY only splits on semicolons, so a decimal comma survives.
    expect(replicateAt("1,5; 2,5", 1, "xy")).toBe("2,5");
    expect(setReplicateAt("1,5; 2,5", 0, "3,5", 2, "xy")).toBe("3,5; 2,5");
    expect(formatTableText("1.2345", ".2f")).toBe("1.23");
    expect(formatTableText("12", ".0f")).toBe("12");
    expect(formatTableText("text", ".2f")).toBe("text");
  });

  it("supports parts-of-whole and multiple-variable layouts", () => {
    const parts: StoredTable = {
      ...columnTable,
      kind: "parts",
      columns: ["Category", "Count"],
      rows: [["A", "10"], ["B", "20"], ["C", "0"]],
    };
    expect(describeTable(parts)).toBe("3 categories · N = 30");
    expect(columnSummaries(parts)[1].total).toBe(30);
    expect(tableIsAnalyzable(parts)).toBe(true);
    expect(cellIssue("parts", 1, "2.5")).toMatch(/whole numbers/i);

    const multiple: StoredTable = {
      ...columnTable,
      kind: "multiple",
      columns: ["Variable", "S1", "S2", "S3"],
      rows: [
        ["Height", "170", "168", "181"],
        ["Weight", "70", "62", "84"],
      ],
    };
    expect(describeTable(multiple)).toBe("2 variables × 3 subjects");
    expect(tableIsAnalyzable(multiple)).toBe(true);
    expect(cellIssue("multiple", 1, "x")).toMatch(/number/i);

    const nested: StoredTable = {
      ...columnTable,
      kind: "nested",
      columns: ["Outer", "Inner", "Value"],
      rows: [
        ["School A", "Class 1", "72"],
        ["School A", "Class 2", "68"],
        ["School B", "Class 3", "77"],
      ],
    };
    expect(describeTable(nested)).toBe("2 outer × 3 inner levels · 3 values");
    expect(tableIsAnalyzable(nested)).toBe(true);
    expect(cellIssue("nested", 2, "x")).toMatch(/number/i);
  });

  it("round-trips the server/project definition", () => {
    const table = newTable("grouped", "Roundtrip");
    table.rows[0][1] = "5.1; 4.8";
    table.replicates = 2;
    table.enabledAnalyses = ["two_way_anova"];
    table.analysisParams = { two_way_anova: { alpha: 0.01 } };
    table.formats[1] = ".1f";
    table.widths[1] = 210;
    table.cellStyles = { "0:1": { bold: true, align: "center" } };
    const record = {
      id: table.id,
      name: table.name,
      datasetId: "working",
      table: tableDefinition(table),
      updatedAt: "2026-01-01T00:00:00",
    };
    const restored = tableFromRecord(record);
    expect(restored?.replicates).toBe(2);
    expect(restored?.enabledAnalyses).toEqual(["two_way_anova"]);
    expect(restored?.analysisParams.two_way_anova.alpha).toBe(0.01);
    expect(restored?.formats[1]).toBe(".1f");
    expect(restored?.widths[1]).toBe(210);
    expect(restored?.cellStyles["0:1"]).toEqual({ bold: true, align: "center" });
    expect(restored?.datasetId).toBe("working");
    expect(restored?.serverUpdatedAt).toBe("2026-01-01T00:00:00");
  });

  it("does not treat labels without data as analyzable", () => {
    const xy: StoredTable = {
      ...columnTable,
      kind: "xy",
      columns: ["X", "Y"],
      rows: [["1", ""]],
    };
    expect(tableIsAnalyzable(xy)).toBe(false);

    const grouped: StoredTable = {
      ...columnTable,
      kind: "grouped",
      columns: ["", "A"],
      rows: [["1", ""]],
    };
    expect(tableIsAnalyzable(grouped)).toBe(false);

    const survival: StoredTable = {
      ...columnTable,
      kind: "survival",
      columns: ["Time", "Event", "Group"],
      rows: [["5", "", "A"]],
    };
    expect(tableIsAnalyzable(survival)).toBe(false);
  });
});

describe("analyses the user added to a table", () => {
  const added = {
    id: "a_1",
    test_id: "one_sample_ttest",
    title: "One-sample t test",
    params: { variable: "value", mu: 5, list: ["value"] },
  };

  it("starts empty, and an older record without the field loads as none", () => {
    const table = newTable("column", "T");
    expect(table.extraAnalyses).toEqual([]);
    const old: Record<string, unknown> = { ...tableDefinition(table) };
    delete old.extraAnalyses;
    expect(normalizeTable(old)?.extraAnalyses).toEqual([]);
    expect(normalizeTable({ ...old, extraAnalyses: "x" })?.extraAnalyses).toEqual([]);
  });

  it("survives normalise, the saved definition and the browser copy", () => {
    const table = { ...newTable("column", "T"), extraAnalyses: [added] };
    expect(normalizeTable(table)?.extraAnalyses).toEqual([added]);
    const record = { id: table.id, name: "T", table: JSON.parse(JSON.stringify(tableDefinition(table))) };
    expect(tableFromRecord(record)?.extraAnalyses).toEqual([added]);
    const store = memoryStore();
    saveTableLibrary([table], store);
    expect(loadTableLibrary(store)[0].extraAnalyses).toEqual([added]);
  });

  it("drops malformed entries and keeps the good ones", () => {
    const raw = {
      ...newTable("column", "T"),
      extraAnalyses: [
        null,
        "text",
        { id: "a_2", title: "No test id", params: {} },
        { id: "a_3", test_id: "  ", params: {} },
        { id: "a_4", test_id: "x", params: ["not", "params"] },
        added,
      ],
    };
    expect(normalizeTable(raw)?.extraAnalyses).toEqual([added]);
  });

  it("gives every entry an id of its own and a title", () => {
    const out = normalizeTable({
      ...newTable("column", "T"),
      extraAnalyses: [added, { ...added }, { test_id: "chi", params: {} }],
    })!.extraAnalyses;
    expect(out).toHaveLength(3);
    expect(new Set(out.map((a) => a.id)).size).toBe(3);
    expect(out[0].id).toBe("a_1");
    expect(out[2].title).toBe("chi");
  });

  it("copies share no params with the original", () => {
    const table = { ...newTable("column", "T"), extraAnalyses: [structuredClone(added)] };
    const copies = [
      cloneTable(table).extraAnalyses,
      normalizeTable(table)!.extraAnalyses,
      tableDefinition(table).extraAnalyses as typeof table.extraAnalyses,
    ];
    for (const copy of copies) {
      expect(copy).toEqual([added]);
      (copy[0].params.list as string[]).push("changed");
      copy[0].params.mu = 9;
    }
    expect(table.extraAnalyses).toEqual([added]);
  });
});
