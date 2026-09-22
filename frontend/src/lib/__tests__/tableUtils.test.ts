import { describe, expect, it } from "vitest";
import { formatCell, tableToCsv, tableToSection, tableToTsv } from "../tableUtils";

describe("formatCell", () => {
  it("formats floats per column format", () => {
    expect(formatCell(1.23456, { name: "x", type: "float", format: ".2f" })).toBe("1.23");
  });
  it("rounds ints", () => {
    expect(formatCell(3.7, { name: "n", type: "int" })).toBe("4");
  });
  it("uses APA-style small p-values", () => {
    expect(formatCell(0.0002, { name: "p", type: "float", format: ".3f" })).toBe("< 0.001");
  });
  it("renders blanks for null", () => {
    expect(formatCell(null, { name: "x" })).toBe("");
  });
});

describe("table serialization", () => {
  const table = {
    title: "T",
    columns: [
      { name: "Term", type: "str" },
      { name: "Est", type: "float", format: ".2f" },
    ],
    data: [
      ["age", 1.234],
      ["bmi", 0.5],
    ],
  };
  it("builds TSV", () => {
    expect(tableToTsv(table)).toBe("Term\tEst\nage\t1.23\nbmi\t0.50");
  });
  it("builds CSV with quoting", () => {
    const t = { ...table, data: [["a,b", 1.0]] };
    expect(tableToCsv(t)).toBe('Term,Est\n"a,b",1.00');
  });
  it("converts to a report section", () => {
    const s = tableToSection(table, "test:src", "note");
    expect(s.title).toBe("T");
    expect(s.source).toBe("test:src");
    expect(s.note).toBe("note");
    expect(s.rows.length).toBe(2);
    expect(s.columns[1].format).toBe(".2f");
  });
});
