// Series fill for the Data Tables grid: continue a run of cell values the way
// a spreadsheet fill handle does. Anything that is not clearly a series is
// copied cyclically; a step is never invented.

export interface SeriesOptions {
  /** Ctrl held during the drag: swaps series and copy. */
  toggle?: boolean;
  /** Plain cyclic copy (keyboard fill). */
  repeat?: boolean;
}

const NUMBER = /^-?\d+(\.\d+)?$/;
const TEXT_INT = /^(.*\D)(\d+)$/;
const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/;
const MS_DAY = 86_400_000;

function cyclic(source: string[], count: number): string[] {
  return Array.from({ length: count }, (_, i) => source[i % source.length]);
}

function decimals(s: string): number {
  const dot = s.indexOf(".");
  return dot < 0 ? 0 : s.length - dot - 1;
}

function sameStep(steps: number[]): boolean {
  const first = steps[0];
  const tol = 1e-9 * Math.max(1, Math.abs(first));
  return steps.every((s) => Math.abs(s - first) <= tol);
}

function steps(values: number[]): number[] {
  return values.slice(1).map((v, i) => v - values[i]);
}

function numberSeries(source: string[], count: number, single: boolean): string[] | null {
  if (!source.every((s) => NUMBER.test(s))) return null;
  const nums = source.map(Number);
  // Rounded to the most decimals in the source; trailing zeros are dropped.
  const places = Math.max(...source.map(decimals));
  const step = single ? 1 : steps(nums)[0];
  if (!single && !sameStep(steps(nums))) return cyclic(source, count);
  const last = nums[nums.length - 1];
  // Zero-padded integer IDs ("001", "002") keep their width.
  const width = source.every((s) => /^\d+$/.test(s))
    ? Math.max(...source.map((s) => (s.length > 1 && s.startsWith("0") ? s.length : 0)))
    : 0;
  return Array.from({ length: count }, (_, i) => {
    const v = String(Number((last + step * (i + 1)).toFixed(places)));
    return width && /^\d+$/.test(v) ? v.padStart(width, "0") : v;
  });
}

function textSeries(source: string[], count: number, single: boolean): string[] | null {
  const parts = source.map((s) => TEXT_INT.exec(s));
  if (parts.some((p) => !p)) return null;
  const prefix = parts[0]![1];
  // The integer is part of a decimal, exponent, comma decimal or time: no series.
  if (/[.,:]$/.test(prefix) || /\d[eE]$/.test(prefix)) return null;
  if (parts.some((p) => p![1] !== prefix)) return null;
  const nums = parts.map((p) => Number(p![2]));
  const width = Math.max(...parts.map((p) => (p![2].startsWith("0") ? p![2].length : 0)));
  const st = single ? 1 : steps(nums)[0];
  if (!single && !sameStep(steps(nums))) return cyclic(source, count);
  const last = nums[nums.length - 1];
  const out = Array.from({ length: count }, (_, i) => last + st * (i + 1));
  if (out.some((n) => n < 0)) return cyclic(source, count);
  return out.map((n) => `${prefix}${String(n).padStart(width, "0")}`);
}

interface Ymd {
  y: number;
  m: number; // 0-based
  d: number;
}

function parseDate(s: string): Ymd | null {
  const g = ISO_DATE.exec(s);
  if (!g) return null;
  const y = Number(g[1]);
  const m = Number(g[2]) - 1;
  const d = Number(g[3]);
  const t = new Date(Date.UTC(y, m, d));
  if (t.getUTCFullYear() !== y || t.getUTCMonth() !== m || t.getUTCDate() !== d) return null;
  return { y, m, d };
}

function lastDay(y: number, m: number): number {
  return new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
}

function fmt(y: number, m: number, d: number): string {
  return `${String(y).padStart(4, "0")}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
}

function fmtMs(ms: number): string {
  const t = new Date(ms);
  return fmt(t.getUTCFullYear(), t.getUTCMonth(), t.getUTCDate());
}

function dateSeries(source: string[], count: number, single: boolean): string[] | null {
  const dates = source.map(parseDate);
  if (dates.some((d) => !d)) return null;
  const ds = dates as Ymd[];
  const ms = ds.map((d) => Date.UTC(d.y, d.m, d.d));
  const lastMs = ms[ms.length - 1];

  if (single) {
    return Array.from({ length: count }, (_, i) => fmtMs(lastMs + MS_DAY * (i + 1)));
  }

  // 1. Month step.
  const idx = ds.map((d) => d.y * 12 + d.m);
  const mSteps = steps(idx);
  const anchor = ds[0].d;
  const monthLike =
    mSteps[0] !== 0 &&
    sameStep(mSteps) &&
    ds.every((d) => d.d === anchor || d.d === lastDay(d.y, d.m));
  if (monthLike) {
    const allEnds = ds.every((d) => d.d === lastDay(d.y, d.m));
    const lastIdx = idx[idx.length - 1];
    return Array.from({ length: count }, (_, i) => {
      const k = lastIdx + mSteps[0] * (i + 1);
      const y = Math.floor(k / 12);
      const m = k - y * 12;
      const end = lastDay(y, m);
      return fmt(y, m, allEnds ? end : Math.min(anchor, end));
    });
  }

  // 2. Day step.
  const dSteps = steps(ms);
  if (sameStep(dSteps)) {
    return Array.from({ length: count }, (_, i) => fmtMs(lastMs + dSteps[0] * (i + 1)));
  }

  // 3. Cyclic copy.
  return cyclic(source, count);
}

/** Return `count` new values that continue `source`. */
export function extendSeries(
  source: string[],
  count: number,
  opts: SeriesOptions = {},
): string[] {
  if (count <= 0) return [];
  if (source.length === 0) return Array(count).fill("");
  if (opts.repeat) return cyclic(source, count);

  // Blanks, numeric-looking strings the number rule rejects (".5", "1e3",
  // "1,5") and ISO-shaped dates that are not real dates are never extended.
  if (
    source.some(
      (s) =>
        s.trim() === "" ||
        (!NUMBER.test(s) && Number.isFinite(Number(s))) ||
        (ISO_DATE.test(s) && !parseDate(s)),
    )
  ) {
    return cyclic(source, count);
  }

  const single = source.length === 1;
  // Default: a single plain number copies; everything else tries a series.
  const isPlainNumber = single && NUMBER.test(source[0]);
  const defaultSeries = !isPlainNumber;
  const wantSeries = opts.toggle ? !defaultSeries : defaultSeries;

  if (!wantSeries) return cyclic(source, count);

  return (
    dateSeries(source, count, single) ??
    numberSeries(source, count, single) ??
    textSeries(source, count, single) ??
    cyclic(source, count)
  );
}
