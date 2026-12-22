# Security policy

## Supported versions

Security fixes go into the latest release only.

| Version | Supported |
|---|---|
| 1.0.x | Yes |
| 0.9.x betas and 1.0.0 release candidates | No: please update |
| earlier development builds | No |

## Reporting a vulnerability

Please **do not** open a public issue. Report it privately through GitHub:
on the repository page, open **Security → Report a vulnerability** (GitHub's private
vulnerability reporting). Include what you found, the version, your operating system,
and the steps or a proof of concept.

We aim to acknowledge a report within 7 days and to agree on a fix and a disclosure
date with you. We credit reporters in the release notes unless you prefer otherwise.

## What is in scope

Mishkah Stats runs entirely on your computer. The parts that matter most are:

- **The local engine.** The desktop shell starts a Python engine that listens on
  `127.0.0.1` and can run Python, R and SQL. Every request must carry a random
  per-launch token; requests from other web origins and other host names are
  refused (`engine/security.py`). A way for a web page, another user or another
  program to reach the engine without the token is a vulnerability.
- **Text that becomes code.** Model formulas, lavaan syntax, filter and compute
  expressions and column names are checked before they reach R or DuckDB
  (`engine/sql_guard.py` and the R bridge). A way to run arbitrary code through
  them is a vulnerability.
- **Opening files.** Data files (CSV, Excel, SPSS, Stata, SAS, XPT, Parquet),
  projects (`.mishkah`) and installable modules. A file that runs code or reads or
  writes outside what the user chose is a vulnerability. Modules run code by design:
  install only modules you trust.
- **Scripts.** The scripting console runs the code you type, by design.

Out of scope: problems that need an attacker who already controls your user account,
and results that are statistically wrong (please report those as a **Wrong result**
issue; see [CONTRIBUTING.md](CONTRIBUTING.md)).

## Installers

Beta installers may not yet be code-signed. Download them only from the repository's
Releases page and check the published SHA-256 checksums.
