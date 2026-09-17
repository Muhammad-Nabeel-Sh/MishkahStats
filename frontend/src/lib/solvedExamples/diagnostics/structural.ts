import type { SummaryTable } from "./types";
import { parseNums, fCDF } from "../math";
import { StepLibrary, f } from "./utils";
import type { ProduceResult } from "./types";
import { olsFit } from "./regression";

// ---------------------------------------------------------------------------
// Structural break diagnostics. Chow test mirrors the engine exactly
// (pooled + two segment fits, F test).
// ---------------------------------------------------------------------------

export function computeChow(rawY: string, rawX: string, fracRaw: string): ProduceResult {
  const y = parseNums(rawY);
  const x = parseNums(rawX);
  if (x.length !== y.length) throw new Error("x and y must have the same number of values.");
  if (x.length < 10) throw new Error("Need at least 10 observations.");
  const frac = parseFloat(fracRaw) || 0.5;
  if (frac < 0.1 || frac > 0.9) throw new Error("Break fraction must be between 0.1 and 0.9.");
  const n = y.length;
  const k = 2;
  const brk = Math.floor(n * frac);
  if (Math.min(brk, n - brk) <= k) throw new Error("Each subsample needs more rows than parameters.");

  const pooled = olsFit(y, x.map((v) => [v]));
  const seg1 = olsFit(y.slice(0, brk), x.slice(0, brk).map((v) => [v]));
  const seg2 = olsFit(y.slice(brk), x.slice(brk).map((v) => [v]));
  const rssSum = seg1.rss + seg2.rss;
  const fStat = ((pooled.rss - rssSum) / k) / (rssSum / (n - 2 * k));
  const p = 1 - fCDF(fStat, k, n - 2 * k);

  const lib = new StepLibrary();
  lib.step(
    "Fit the pooled model on all observations",
    "\\hat{y} = \\hat{\\beta}_0 + \\hat{\\beta}_1 x, \\qquad RSS_{pooled} = " + f(pooled.rss),
    `$\\hat{\\beta}_0 = ${f(pooled.beta[0])}$, $\\hat{\\beta}_1 = ${f(pooled.beta[1])}$.`
  );
  lib.step(
    "Fit separate models on the two segments",
    `\\text{segment 1: rows 1..${brk}}, \\qquad \\text{segment 2: rows ${brk + 1}..${n}}`,
    `$RSS_1 = ${f(seg1.rss)}$, $RSS_2 = ${f(seg2.rss)}$, sum $= ${f(rssSum)}$.`
  );
  lib.step(
    "Test the equality of the segments with an F test",
    "F = \\frac{(RSS_{pooled} - (RSS_1 + RSS_2)) / k}{(RSS_1 + RSS_2) / (n - 2k)}",
    `$F = ${f(fStat)}$, $p = ${f(p)}$ (df ${k}, ${n - 2 * k}). ${
      p < 0.05 ? `The relationship changes at row ${brk}.` : "No structural break detected."
    }`
  );
  const summary: SummaryTable = {
    columns: ["Metric", "Value"],
    data: [
      ["Break row", brk],
      ["F", f(fStat)],
      ["df", `${k}, ${n - 2 * k}`],
      ["p-value", f(p)],
      ["RSS pooled", f(pooled.rss)],
      ["RSS segment 1 + 2", f(rssSum)],
    ],
  };
  return lib.build(summary, "chow.csv");
}
