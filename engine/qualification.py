"""Installation and operational qualification (IQ/OQ) for a regulated deployment.

* IQ: the installed software is what was validated. The R version and every R
  package against ``r/r-lock.json``, every Python package against
  ``requirements.lock``, and a SHA-256 manifest of the engine's code, so a later
  run can show nothing changed.
* OQ: the installed software computes correctly here. It reruns the published
  worked examples (NIST/SEMATECH e-Handbook and textbooks) through the
  analyses a user would run, and requires every published value.

The report states what the app does not provide for 21 CFR Part 11: identity
verification at signing (11.200) is left to the operating system's accounts.
"""

from __future__ import annotations

import hashlib
import platform
import re
from datetime import datetime, timezone
from pathlib import Path

import provenance

ENGINE = Path(__file__).resolve().parent


def _python_lock() -> dict[str, str]:
    out = {}
    for line in (ENGINE / "requirements.lock").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s;]+)", line.strip())
        if m:
            out[m.group(1).lower().replace("_", "-")] = m.group(2)
    return out


def code_manifest() -> dict[str, str]:
    files = sorted([*ENGINE.glob("*.py"), *ENGINE.glob("tests/*.py"), *ENGINE.glob("calculators/*.py"),
                    *ENGINE.glob("r_scripts/*.R")])
    return {str(f.relative_to(ENGINE)).replace("\\", "/"): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


def iq() -> dict:
    import json

    py_lock = _python_lock()
    installed = {k.lower().replace("_", "-"): v for k, v in provenance.python_packages().items()}
    py_diff = sorted(f"{k}: locked {v}, installed {installed.get(k, 'missing')}"
                     for k, v in py_lock.items() if installed.get(k) not in (v, None) or k not in installed)
    r_lock = json.loads((ENGINE / "r" / "r-lock.json").read_text(encoding="utf-8"))
    r_installed = provenance.installed_r_packages()
    r_diff = sorted(f"{k}: locked {v}, installed {r_installed.get(k, 'missing')}"
                    for k, v in r_lock["packages"].items() if r_installed.get(k) != v) if r_installed else ["R library not found"]
    r_ver = provenance.r_version()
    manifest = code_manifest()
    combined = hashlib.sha256("".join(f"{k}:{v}\n" for k, v in manifest.items()).encode()).hexdigest()
    import release_lock

    defaults = release_lock.check()
    checks = [
        ("R version", r_lock["r_version"], r_ver, r_ver == r_lock["r_version"]),
        ("Analysis defaults match release_defaults.json", defaults["expected"], defaults["found"], defaults["pass"]),
        ("R packages match r-lock.json", f"{len(r_lock['packages'])} packages", f"{len(r_diff)} differences", not r_diff),
        ("Python packages match requirements.lock", f"{len(py_lock)} packages", f"{len(py_diff)} differences", not py_diff),
    ]
    return {"checks": [dict(zip(("check", "expected", "found", "pass"), c)) for c in checks],
            "python_differences": py_diff, "r_differences": r_diff[:50], "code_files": len(manifest),
            "default_differences": defaults["differences"],
            "code_hash": combined, "app_version": provenance.APP_VERSION, "git_sha": provenance.git_sha(),
            "platform": platform.platform(), "python": platform.python_version()}


def oq() -> dict:
    from validation import reference

    checks = reference.run_all()
    failed = [f"{c.dataset}: {c.quantity} (published {c.certified}, got {c.computed})" for c in checks
              if c.status not in ("pass", "display")]
    return {"values": len(checks), "passed": len(checks) - len(failed), "failed": failed,
            "examples": len({c.dataset for c in checks})}


def report() -> dict:
    i, o = iq(), oq()
    ok = all(c["pass"] for c in i["checks"]) and not o["failed"]
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines = [f"# Installation and Operational Qualification", "",
             f"Statistics Desktop {i['app_version']} ({i['git_sha'] or 'no git'}), {i['platform']}, Python {i['python']}. "
             f"Run {stamp}.", "", f"**Result: {'PASS' if ok else 'FAIL'}**", "", "## Installation qualification", "",
             "| Check | Expected | Found | Result |", "|---|---|---|---|"]
    lines += [f"| {c['check']} | {c['expected']} | {c['found']} | {'pass' if c['pass'] else 'FAIL'} |" for c in i["checks"]]
    lines += ["", f"Code manifest: {i['code_files']} files, SHA-256 of the manifest `{i['code_hash']}`. Compare it "
              "with the next qualification to show the code did not change.", ""]
    if i.get("default_differences"):
        lines += ["Analysis defaults that differ from the release lock:", *[f"- {d}" for d in i["default_differences"]], ""]
    if i["python_differences"]:
        lines += ["Python differences:", *[f"- {d}" for d in i["python_differences"]], ""]
    if i["r_differences"] and i["r_differences"] != []:
        lines += ["R differences (first 50):", *[f"- {d}" for d in i["r_differences"]], ""]
    lines += ["## Operational qualification", "",
              f"{o['passed']} of {o['values']} published values reproduced, from {o['examples']} worked examples "
              "(NIST/SEMATECH e-Handbook, Montgomery, Hosmer & Lemeshow, Agresti), each run through the analysis a "
              "user would run.", ""]
    if o["failed"]:
        lines += ["Failures:", *[f"- {f}" for f in o["failed"]], ""]
    lines += ["## Scope", "", "The app records an append-only, hash-chained audit trail of analyses, data changes and "
              "signatures (meaning, name, time). It does not verify a signer's identity with credentials "
              "(21 CFR 11.200): a regulated deployment must use individual operating-system accounts and "
              "procedural controls, and keep this report with its validation records."]
    return {"pass": ok, "iq": i, "oq": o, "markdown": "\n".join(lines)}
