import { parseNums } from "../math";

export function mean(v: number[]): number {
  return v.reduce((a, b) => a + b, 0) / v.length;
}

export function sd(v: number[]): number {
  const m = mean(v);
  return Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / (v.length - 1));
}

export function parseGroups(raw: string): number[][] {
  if (!raw.trim()) return [];
  return raw
    .split(";")
    .map((g) => parseNums(g))
    .filter((g) => g.length > 0);
}

export function requireSample(x: number[], min: number, label: string): void {
  if (x.length < min) {
    throw new Error(`${label} needs at least ${min} values (got ${x.length}).`);
  }
}

export function requireEqualLength(a: number[], b: number[]): void {
  if (a.length !== b.length) {
    throw new Error("Both variables must have the same number of observations.");
  }
}
