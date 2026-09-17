// Small linear-algebra helpers for the diagnostics modules.
// Only what is needed: 2x2 inverse, numpy-style percentile, Jacobi
// eigen-decomposition of a 3x3 symmetric matrix (for condition indices).

export function inv2(a00: number, a01: number, a10: number, a11: number): number[][] {
  const det = a00 * a11 - a01 * a10;
  if (det === 0) throw new Error("Singular 2x2 matrix.");
  return [
    [a11 / det, -a01 / det],
    [-a10 / det, a00 / det],
  ];
}

/** numpy.percentile with linear interpolation (method="linear"). */
export function percentile(x: number[], q: number): number {
  const s = [...x].sort((a, b) => a - b);
  const n = s.length;
  if (n === 1) return s[0];
  const pos = ((n - 1) * q) / 100;
  const lo = Math.floor(pos);
  const hi = Math.ceil(pos);
  if (lo === hi) return s[lo];
  const frac = pos - lo;
  return s[lo] + (s[hi] - s[lo]) * frac;
}

/**
 * Eigenvalues of a 3x3 symmetric matrix via cyclic Jacobi rotations.
 * Returns ascending eigenvalues.
 */
export function eig3Sym(m00: number, m01: number, m02: number, m11: number, m12: number, m22: number): number[] {
  let a = m00, b = m01, c = m02, d = m11, e = m12, f = m22;
  for (let iter = 0; iter < 50; iter++) {
    let off = Math.abs(b) + Math.abs(c) + Math.abs(e);
    if (off < 1e-14) break;
    // rotate (0,1)
    if (Math.abs(b) > 1e-300) {
      const tau = (d - a) / (2 * b);
      const t = Math.sign(tau) / (Math.abs(tau) + Math.sqrt(1 + tau * tau));
      const cs = 1 / Math.sqrt(1 + t * t);
      const sn = t * cs;
      const a1 = a - t * b;
      const d1 = d + t * b;
      const c1 = c * cs - e * sn;
      const e1 = c * sn + e * cs;
      a = a1; d = d1; c = c1; e = e1; b = 0;
    }
    // rotate (0,2)
    if (Math.abs(c) > 1e-300) {
      const tau = (f - a) / (2 * c);
      const t = Math.sign(tau) / (Math.abs(tau) + Math.sqrt(1 + tau * tau));
      const cs = 1 / Math.sqrt(1 + t * t);
      const sn = t * cs;
      const a1 = a - t * c;
      const f1 = f + t * c;
      const b1 = b * cs - e * sn;
      const e1 = b * sn + e * cs;
      a = a1; f = f1; b = b1; e = e1; c = 0;
    }
    // rotate (1,2)
    if (Math.abs(e) > 1e-300) {
      const tau = (f - d) / (2 * e);
      const t = Math.sign(tau) / (Math.abs(tau) + Math.sqrt(1 + tau * tau));
      const cs = 1 / Math.sqrt(1 + t * t);
      const sn = t * cs;
      const d1 = d - t * e;
      const f1 = f + t * e;
      const b1 = b * cs + c * sn;
      const c1 = -b * sn + c * cs;
      d = d1; f = f1; b = b1; c = c1; e = 0;
    }
  }
  return [a, d, f].sort((p, q) => p - q);
}
