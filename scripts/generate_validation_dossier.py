"""Generate the accuracy dossier in docs/VALIDATION.md (its "dossier" section).

Runs engine/validation/strd.py (NIST Statistical Reference Datasets) and
engine/validation/reference.py (published worked examples) through the same
registry analyses users run, and writes a per-dataset report with the log
relative error (significant digits agreeing with the certified value).

    $env:STATISTICS_R_HOME = "D:\\Projects\\StatisticsDesktop\\engine\\r\\win-x64"
    engine\\.venv\\Scripts\\python.exe scripts\\generate_validation_dossier.py
"""

from __future__ import annotations

import collections
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

import provenance  # noqa: E402
from validation import reference, strd  # noqa: E402

from doc_sections import VALIDATION, write_section  # noqa: E402

STATUS = {
    "pass": "✅ pass",
    "display": "✅ to digits shown",
    "nonconv": "⚠️ no convergence (reported)",
    "fail": "❌ fail",
    "error": "❌ error",
    "unsupported": "— not supported",
}


def _num(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, str):
        return f"`{v}`"
    return f"{v:.15g}"


def _verdict(cs: list[strd.Check]) -> str:
    statuses = {c.status for c in cs}
    if statuses & {"fail", "error"}:
        return STATUS["fail"]
    if statuses == {"unsupported"}:
        return STATUS["unsupported"]
    if "unsupported" in statuses:
        return "✅ pass (partly supported)"
    if "nonconv" in statuses:
        return "✅ pass (start 1: no convergence, reported)"
    return STATUS["pass"]


def main() -> int:
    checks = strd.run_all()
    refs = reference.run_all()
    by_dataset: dict[tuple[str, str], list[strd.Check]] = collections.defaultdict(list)
    for c in checks:
        by_dataset[(c.suite, c.dataset)].append(c)
    by_case: dict[str, list[strd.Check]] = collections.defaultdict(list)
    for c in refs:
        by_case[c.dataset].append(c)

    totals = collections.Counter(c.status for c in checks + refs)
    failures = totals["fail"] + totals["error"]
    engines = sorted({c.engine for c in checks + refs if c.engine})
    r_lib = provenance.r_library() or "R not available"

    lines = [
        "# Validation Dossier",
        "",
        f"**Generated:** {date.today().isoformat()} · Mishkah Stats {provenance.APP_VERSION}"
        f" ({provenance.git_sha() or 'unknown revision'}) · engines used: {', '.join(engines)}"
        f" · R library: {r_lib}",
        "",
        "Every number below comes from the same analysis a user runs in the app, on",
        "the [NIST Statistical Reference Datasets](https://www.itl.nist.gov/div898/strd/)",
        "(StRD), whose certified results are computed to 15 significant digits, and on",
        "[published worked examples](#published-worked-examples) computed by independent software.",
        "",
        "**How to read it.** *LRE* (log relative error) is the number of significant",
        "digits that agree with the certified value, capped at 15 (McCullough, *The",
        "American Statistician* 52, 1998). A full-precision result passes at",
        f"{strd.MIN_LRE['lower']:g} digits for NIST's lower-difficulty datasets,",
        f"{strd.MIN_LRE['average']:g} for average and {strd.MIN_LRE['higher']:g} for higher (on ill-conditioned",
        "problems with large residuals, such as Wampler5, about 6 digits is the limit of",
        "any double-precision least-squares method, and the last digit varies by platform). Values",
        "the app shows as rounded text are checked to the digits shown. Where the data",
        "cannot be stored exactly as binary numbers (SmLs07–09 share 13 leading",
        "digits), the bar is what exact arithmetic on the stored values reaches, minus",
        "one digit; likewise where residuals are only a few hundred rounding units",
        "(Lanczos1), for the residual sum of squares and the quantities built on it.",
        "*Not supported* means the app has no analysis that computes that quantity yet.",
        "",
        "**Nonlinear regression** runs NIST's model in *Nonlinear Regression (Custom Model)*",
        "with the default Levenberg–Marquardt algorithm from both of NIST's starting points:",
        "start 1 far from the solution, start 2 near it. Failing to converge is acceptable",
        "when the app says so (*no convergence, reported*), as long as it never reports a",
        "wrong answer as converged; every converged fit must meet the bar.",
        "",
        "## Summary",
        "",
        "| Result | Count |",
        "|---|---|",
    ]
    for key in ("pass", "display", "nonconv", "unsupported", "fail", "error"):
        if totals[key]:
            lines.append(f"| {STATUS[key]} | {totals[key]} |")
    # A dataset can be checked by more than one analysis (DanWood, Misra1d and Rat42 also
    # run through the built-in curve fits); count each dataset once.
    lines += ["", f"**{failures} failures** across {len({n for _, n in by_dataset})} NIST StRD datasets "
              f"({len(checks)} certified values) and {len(by_case)} published examples "
              f"({len(refs)} published values).", ""]

    lines += ["| Suite | Dataset | Difficulty | Analysis | Min LRE | Result |", "|---|---|---|---|---|---|"]
    for (suite, name), cs in by_dataset.items():
        scored = [c.lre for c in cs if c.lre is not None and c.status in ("pass", "fail")]
        lines.append(f"| {suite} | {name} | {cs[0].difficulty} | `{cs[0].analysis}` | "
                     f"{min(scored):.1f} | {_verdict(cs)} |" if scored else
                     f"| {suite} | {name} | {cs[0].difficulty} | `{cs[0].analysis}` | — | {_verdict(cs)} |")

    lines += [
        "",
        "## Published worked examples",
        "",
        "Worked examples from the [NIST/SEMATECH e-Handbook of Statistical Methods]"
        f"({reference.HANDBOOK}), computed with NIST's Dataplot. The Handbook prints",
        "rounded (and sometimes truncated) values, so a value passes when the app's",
        "result, rounded or truncated to the printed decimals, gives the printed number.",
        "Examples on the Handbook's data files expose Dataplot's single precision (about six",
        f"significant digits), so they pass within a relative {reference.DATAPLOT_TOL:g}; SciPy and R",
        "reproduce the app's values on those data.",
        "",
        "| Example | Handbook § | Analysis | Values | Result |",
        "|---|---|---|---|---|",
    ]
    for case in reference.CASES:
        cs = by_case[case.name]
        lines.append(f"| {case.name} | [{case.section}]({case.url}) | `{case.analysis}` | "
                     f"{len(cs)} | {_verdict(cs)} |")

    lines += ["", "## Known gaps found by this dossier", ""]
    gaps = collections.OrderedDict()
    for c in checks:
        if c.status == "unsupported":
            gaps.setdefault(c.note.split(" (")[0], set()).add(c.dataset)
    for note, names in gaps.items():
        lines.append(f"- **{note}:** {', '.join(sorted(names))}.")
    shown = sorted({f"{c.suite}: {c.quantity}" for c in checks + refs if c.status == "display"})
    if shown:
        lines += [
            "- **Pre-formatted cells:** these values are shown as rounded text, so they can",
            "  only be verified to the digits shown: " + "; ".join(shown[:6])
            + ("; …" if len(shown) > 6 else "") + ".",
        ]
    if not gaps and not shown:
        lines.append("None: every certified and published value is computed and verified at full precision.")
    lines += ["", "## Detail", ""]
    for (suite, name), cs in by_dataset.items():
        lines += [f"### {suite}: {name} ({cs[0].difficulty} difficulty)", "",
                  "| Quantity | Certified | Computed | LRE | Result | Note |",
                  "|---|---|---|---|---|---|"]
        for c in cs:
            lre = "—" if c.lre is None else f"{c.lre:.1f}"
            lines.append(f"| {c.quantity} | {_num(c.certified)} | {_num(c.computed)} | {lre} | "
                         f"{STATUS[c.status]} | {c.note} |")
        lines.append("")
    for case in reference.CASES:
        lines += [f"### Published example: {case.name} (e-Handbook §{case.section})", ""]
        if case.note:
            lines += [case.note, ""]
        lines += ["| Quantity | Published | App | Result | Note |", "|---|---|---|---|---|"]
        for c, (published, _) in zip(by_case[case.name], case.expected.values()):
            lines.append(f"| {c.quantity} | {published} | {_num(c.computed)} | {STATUS[c.status]} | {c.note} |")
        lines.append("")

    write_section(VALIDATION, "dossier", "\n".join(lines), "scripts/generate_validation_dossier.py")
    print(f"wrote the dossier in docs/VALIDATION.md: {dict(totals)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
