import type { Provenance } from "./result-contract";

/** One-line "computed with" footer for a result (engine/provenance.py). */
export function provenanceLine(p: Provenance | undefined | null): string {
  if (!p) return "";
  const parts: string[] = [];
  if (p.engine === "R") {
    parts.push(`Computed with R${p.r_version ? ` ${p.r_version}` : ""}`);
    if (p.r_library) parts.push(p.r_library);
  } else {
    parts.push(`Computed with Python ${p.python_version ?? ""}`.trim());
    const pkgs = p.python_packages ?? {};
    const key = ["scipy", "statsmodels"].filter((k) => pkgs[k]).map((k) => `${k} ${pkgs[k]}`);
    if (key.length) parts.push(key.join(", "));
  }
  if (p.fallback_reason) parts.push(`fallback: ${p.fallback_reason}`);
  if (p.seed != null) parts.push(`seed ${p.seed}`);
  parts.push(`Statistics Desktop ${p.app_version}${p.git_sha ? ` (${p.git_sha})` : ""}`);
  return parts.join(" · ");
}
