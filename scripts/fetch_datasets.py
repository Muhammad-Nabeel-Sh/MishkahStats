"""Fetch / vendor the preset datasets used across the app.

Reproducible source of truth for ``engine/data/datasets/*.csv``. Two sources:

1. R packages already pinned in the R runtime (``metadat``, ``survival``,
   ``lme4``, ``nlme``, ``geepack``, ``mice``, ``lavaan``, ``mirt``, R
   ``datasets``) — exported to CSV with light column renaming.
2. UCI Machine Learning Repository datasets (CC BY 4.0) — downloaded and
   normalised.

Run:  python scripts/fetch_datasets.py
Writes CSVs + ``LICENSES.md`` into ``engine/data/datasets/``.
"""

from __future__ import annotations

import csv
import io
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "engine" / "data" / "datasets"

# (package, dataset name, output file, column renames, row-name column)
R_EXPORTS = [
    ("metadat", "dat.bcg", "bcg_meta.csv",
     {"trial": "study_id", "author": "study", "tpos": "ai", "tneg": "bi",
      "cpos": "ci", "cneg": "di", "ablat": "latitude", "alloc": "allocation"}, None),
    ("metadat", "dat.yusuf1985", "yusuf_meta.csv", {}, None),
    ("survival", "lung", "lung.csv", {}, None),
    ("survival", "pbc", "pbc.csv", {}, None),
    ("survival", "gbsg", "gbsg.csv", {}, None),
    ("survival", "veteran", "veteran.csv", {}, None),
    ("lme4", "sleepstudy", "sleepstudy.csv", {}, None),
    ("nlme", "Orthodont", "orthodont.csv", {}, None),
    ("geepack", "dietox", "dietox.csv", {}, None),
    ("mice", "nhanes", "nhanes.csv", {}, None),
    ("lavaan", "HolzingerSwineford1939", "holzinger_swineford.csv", {}, None),
    ("mirt", "LSAT6", "lsat6.csv", {}, None),
    ("MatchIt", "lalonde", "lalonde.csv", {}, None),
    ("datasets", "iris", "iris.csv", {}, None),
    ("datasets", "mtcars", "mtcars.csv", {}, "model"),
    ("datasets", "USArrests", "us_arrests.csv", {}, "state"),
]

UCI = [
    {
        "name": "heart_disease.csv",
        "url": "https://archive.ics.uci.edu/ml/machine-learning-databases/heart-disease/processed.cleveland.data",
        "columns": ["age", "sex", "cp", "trestbps", "chol", "fbs", "restecg",
                    "thalach", "exang", "oldpeak", "slope", "ca", "thal", "num"],
        "post": True,
    },
    {
        "name": "breast_cancer.csv",
        "url": "https://archive.ics.uci.edu/ml/machine-learning-databases/breast-cancer-wisconsin/breast-cancer-wisconsin.data",
        "columns": ["id", "clump_thickness", "cell_size_uniformity", "cell_shape_uniformity",
                    "marginal_adhesion", "single_epithelial_size", "bare_nuclei",
                    "bland_chromatin", "normal_nucleoli", "mitoses", "class"],
        "post": True,
    },
    {
        "name": "pima_diabetes.csv",
        "url": "https://raw.githubusercontent.com/jbrownlee/Datasets/master/pima-indians-diabetes.data.csv",
        "columns": ["pregnancies", "glucose", "blood_pressure", "skin_thickness",
                    "insulin", "bmi", "diabetes_pedigree", "age", "outcome"],
        "has_header": False,
        "post": True,
    },
]

LICENSE_NOTES = {
    "bcg_meta.csv": ("GPL-2/3 (metadat); underlying data from published study",
                     "Colditz GA, Brewer TF, Berkey CS, et al. Efficacy of BCG vaccine in the prevention of tuberculosis. JAMA. 1994;271(9):698-702.",
                     "https://wviechtb.github.io/metadat/reference/dat.bcg.html"),
    "yusuf_meta.csv": ("GPL-2/3 (metadat)",
                       "Yusuf S, Peto R, Lewis J, Collins R, Sleight P. Beta blockade during and after myocardial infarction. Prog Cardiovasc Dis. 1985;27(5):335-371.",
                       "https://wviechtb.github.io/metadat/"),
    "lung.csv": ("GPL-2/3 (survival)",
                 "Loprinzi CL, Laurie JA, Wieand HS, et al. Prospective evaluation of prognostic variables from patient-completed questionnaires. J Clin Oncol. 1994;12(3):601-607.",
                 "https://cran.r-project.org/package=survival"),
    "pbc.csv": ("GPL-2/3 (survival)",
                "Fleming TR, Harrington DP. Counting Processes and Survival Analysis. Wiley; 1991.",
                "https://cran.r-project.org/package=survival"),
    "gbsg.csv": ("GPL-2/3 (survival)",
                 "Schumacher M, Bastert G, Bojar H, et al. Randomized 2x2 trial evaluating hormonal treatment and the duration of chemotherapy in node-positive breast cancer patients. J Clin Oncol. 1994;12(10):2086-2093.",
                 "https://cran.r-project.org/package=survival"),
    "veteran.csv": ("GPL-2/3 (survival)",
                    "Kalbfleisch JD, Prentice RL. The Statistical Analysis of Failure Time Data. Wiley; 1980.",
                    "https://cran.r-project.org/package=survival"),
    "sleepstudy.csv": ("GPL-2/3 (lme4)",
                       "Belenky G, Wesensten NJ, Thorne DR, et al. Patterns of performance degradation and restoration during sleep restriction and subsequent recovery. J Sleep Res. 2003;12(1):1-12.",
                       "https://cran.r-project.org/package=lme4"),
    "orthodont.csv": ("GPL-2/3 (nlme)",
                      "Pinheiro JC, Bates DM. Mixed-Effects Models in S and S-PLUS. Springer; 2000.",
                      "https://cran.r-project.org/package=nlme"),
    "dietox.csv": ("GPL-2/3 (geepack)",
                   "Lauridsen C, et al. (see geepack documentation). Data on growth of pigs.",
                   "https://cran.r-project.org/package=geepack"),
    "nhanes.csv": ("Public domain (US CDC NHANES), redistributed via mice",
                   "US National Health and Nutrition Examination Survey (NHANES).",
                   "https://cran.r-project.org/package=mice"),
    "holzinger_swineford.csv": ("Public classic (1939)",
                                "Holzinger KJ, Swineford F. A study in factor analysis: the stability of a bi-factor solution. Supplementary Educational Monographs. 1939;48.",
                                "https://lavaan.ugent.be/"),
    "lsat6.csv": ("Public classic (Thurstone)",
                  "Thurstone LL. The reliability and validity of tests. Edwards Brothers; 1932.",
                  "https://cran.r-project.org/package=mirt"),
    "lalonde.csv": ("Public-domain redistributed (MatchIt)",
                    "LaLonde RJ. Evaluating the econometric evaluations of training programs. Am Econ Rev. 1986;76(4):604-620.",
                    "https://cran.r-project.org/package=MatchIt"),
    "iris.csv": ("Public domain", "Fisher RA. The use of multiple measurements in taxonomic problems. Ann Eugen. 1936;7(2):179-188.", "https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/iris.html"),
    "mtcars.csv": ("Public domain", "Henderson HV, Velleman PF. Building multiple regression models interactively. Biometrics. 1981;37(2):391-411.", "https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/mtcars.html"),
    "us_arrests.csv": ("Public domain (US crime statistics)", "McNeil DR. Interactive Data Analysis. Wiley; 1977.", "https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/USArrests.html"),
    "heart_disease.csv": ("CC BY 4.0 (UCI ML Repository)",
                          "Detrano R, Janosi A, Steinbrunn W, et al. International application of a new probability algorithm for the diagnosis of coronary artery disease. Am J Cardiol. 1989;64(5):304-310.",
                          "https://archive.ics.uci.edu/dataset/45/heart+disease"),
    "breast_cancer.csv": ("CC BY 4.0 (UCI ML Repository)",
                          "Street WN, Wolberg WH, Mangasarian OL. Nuclear feature extraction for breast tumor diagnosis. Proc SPIE. 1993;1905:861-870.",
                          "https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic"),
    "pima_diabetes.csv": ("CC BY 4.0 (UCI ML Repository)",
                          "Smith JW, Everhart JE, Dickson WC, Knowler WC, Johannes RS. Using the ADAP learning algorithm to forecast the onset of diabetes mellitus. Proc Annu Symp Comput Appl Med Care. 1988:261-265.",
                          "https://archive.ics.uci.edu/dataset/34/diabetes"),
}


def find_rscript() -> str | None:
    import platform

    key = "win-x64"
    system = platform.system().lower()
    if system == "darwin":
        key = "macos-arm64" if platform.machine().lower() in ("arm64", "aarch64") else "macos-x64"
    elif system == "linux":
        key = "linux-x64"
    bundled = ROOT / "engine" / "r" / key / ("bin/Rscript.exe" if system == "windows" else "bin/Rscript")
    if bundled.exists():
        return str(bundled)
    return shutil.which("Rscript") or shutil.which("Rscript.exe")


def export_r_datasets(rscript: str) -> None:
    lines = []
    for pkg, name, out, rename, rowname_col in R_EXPORTS:
        rename_r = "c(" + ", ".join(f'"{k}" = "{v}"' for k, v in rename.items()) + ")"
        rn = f'"{rowname_col}"' if rowname_col else "NULL"
        lines.append(f'''
tryCatch({{
  if (!requireNamespace("{pkg}", quietly = TRUE)) stop("package not installed")
  d <- tryCatch({{
    e <- new.env()
    utils::data(list = "{name}", package = "{pkg}", envir = e)
    if (exists("{name}", envir = e, inherits = FALSE)) get("{name}", envir = e)
    else stop("not a data() object")
  }}, error = function(err) {{
    getExportedValue("{pkg}", "{name}")
  }})
  rn <- {rn}
  if (!is.null(rn) && !is.null(rownames(d))) {{
    d <- data.frame(setNames(list(rownames(d)), rn), d, check.names = FALSE)
  }}
  ren <- {rename_r}
  hit <- names(d) %in% names(ren)
  names(d)[hit] <- unname(ren[names(d)[hit]])
  utils::write.csv(d, file.path("{OUT_DIR.as_posix()}", "{out}"), row.names = FALSE, na = "")
  cat("OK   {pkg}::{name} -> {out}\\n")
}}, error = function(err) cat("SKIP {pkg}::{name}:", conditionMessage(err), "\\n"))
''')
    script = "\n".join(lines)
    tmp = OUT_DIR / "_export.R"
    tmp.write_text(script, encoding="utf-8")
    try:
        proc = subprocess.run([rscript, "--vanilla", str(tmp)], capture_output=True, text=True, timeout=1800)
        print(proc.stdout.strip())
        if proc.returncode != 0:
            print(proc.stderr.strip(), file=sys.stderr)
    finally:
        tmp.unlink(missing_ok=True)


def download_uci() -> None:
    for spec in UCI:
        target = OUT_DIR / spec["name"]
        try:
            req = urllib.request.Request(spec["url"], headers={"User-Agent": "StatisticsDesktop/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            print(f"SKIP UCI {spec['name']}: {exc}", file=sys.stderr)
            continue
        rows = [r for r in csv.reader(io.StringIO(raw)) if r]
        header = rows[0] if spec.get("has_header") else spec["columns"]
        body = rows[1:] if spec.get("has_header") else rows
        with target.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(header + (["disease"] if spec["name"] == "heart_disease.csv"
                                 else ["malignant"] if spec["name"] == "breast_cancer.csv" else []))
            for r in body:
                if len(r) < len(header):
                    r = r + [""] * (len(header) - len(r))
                extra = []
                if spec["name"] == "heart_disease.csv":
                    extra = [1 if r[-1] not in ("0", "") else 0]
                elif spec["name"] == "breast_cancer.csv":
                    extra = [1 if r[-1].strip() == "4" else 0]
                w.writerow(r[: len(header)] + extra)
        print(f"OK   UCI {spec['name']} ({len(body)} rows)")


def expand_frequency_tables() -> None:
    """Expand frequency-form datasets (e.g. mirt::LSAT6) into one row per respondent."""
    path = OUT_DIR / "lsat6.csv"
    if not path.exists():
        return
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    if not rows:
        return
    header = rows[0]
    if "Freq" not in header:
        return
    fi = header.index("Freq")
    keep = [i for i in range(len(header)) if i != fi]
    out_rows = []
    for r in rows[1:]:
        try:
            n = int(float(r[fi]))
        except (ValueError, IndexError):
            n = 0
        for _ in range(n):
            out_rows.append([r[i] for i in keep])
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([header[i] for i in keep])
        w.writerows(out_rows)
    print(f"OK   expanded lsat6.csv -> {len(out_rows)} rows")


def write_licenses() -> None:
    lines = [
        "# Bundled preset datasets — sources and licenses",
        "",
        "These CSVs are illustrative datasets for the app's analyses. Each entry",
        "lists its origin, license, and citation. R-package datasets are",
        "redistributed under the package's GPL license with attribution; the",
        "underlying values are published research results. UCI datasets are",
        "CC BY 4.0. Public-domain datasets are noted as such.",
        "",
        "To regenerate, run `python scripts/fetch_datasets.py`.",
        "",
        "| File | License | Citation | Source |",
        "|---|---|---|---|",
    ]
    for name, (lic, cite, url) in sorted(LICENSE_NOTES.items()):
        lines.append(f"| `{name}` | {lic} | {cite} | {url} |")
    lines.append("")
    (OUT_DIR / "LICENSES.md").write_text("\n".join(lines), encoding="utf-8")
    print("OK   LICENSES.md")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rscript = find_rscript()
    if rscript:
        print(f"Using Rscript: {rscript}")
        export_r_datasets(rscript)
    else:
        print("Rscript not found — skipping R dataset export (CSVs must already exist).", file=sys.stderr)
    download_uci()
    expand_frequency_tables()
    write_licenses()


if __name__ == "__main__":
    main()
