import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

// WCAG 2.1 AA: normal text needs 4.5:1 against its background.
const css = readFileSync(new URL("../app.css", import.meta.url), "utf8");
const token = (name: string): string => {
  const m = css.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`));
  if (!m) throw new Error(`no token --${name}`);
  return m[1];
};

function luminance(hex: string): number {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
}

export function contrast(a: string, b: string): number {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
}

describe("colour contrast (WCAG 2.1 AA)", () => {
  it("text tokens on the page and on panels", () => {
    for (const fg of ["text", "muted", "accent", "danger", "green", "amber", "blue"]) {
      for (const bg of ["bg", "panel"]) {
        expect(contrast(token(fg), token(bg)), `${fg} on ${bg}`).toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  it("white text on button fills", () => {
    for (const bg of ["accent-strong", "accent-hover", "danger-strong"]) {
      expect(contrast("#ffffff", token(bg)), `white on ${bg}`).toBeGreaterThanOrEqual(4.5);
    }
  });
});
