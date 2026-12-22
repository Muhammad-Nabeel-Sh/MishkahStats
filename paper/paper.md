---
title: 'Mishkah Stats: a validated, reproducible statistics workbench for the desktop'
tags:
  - statistics
  - biostatistics
  - reproducibility
  - R
  - Python
authors:
  - given-names: Mohamed Nabil
    surname: Shaesha
    affiliation: 1
affiliations:
  - name: Pharos University in Alexandria
    index: 1
date: 5 December 2026
bibliography: paper.bib
---

# Summary

Mishkah Stats ("mishkah" is the Arabic word for a niche that holds a lamp) is a cross-platform desktop
application for statistical analysis, in the tradition of SPSS, JASP and GraphPad Prism, whose numbers come
from open, version-pinned software: a Python engine
(pandas, statsmodels, SciPy, DuckDB) and a bundled R runtime [@R]. Users import data (SPSS, Stata, SAS, R,
Excel, Parquet and text files), choose an analysis from dialogs, and receive results that carry their own
step-by-step derivation, validity cautions, an analysis checklist and the exact software versions that
produced them. Every result can be exported as R or Python code that reproduces it, and a saved project can be
re-run on another computer to show that its numbers are identical.

# Statement of need

Point-and-click statistics software is how most applied researchers analyse data, yet the popular programs
are closed, and the open alternatives cover either general statistics [@jasp; @jamovi] or a specialist
domain. Researchers in clinical and laboratory sciences in particular combine methods that no single open
tool offers together: general and generalised linear models with modern coding and missing-data handling,
mixed models for repeated measures, survival analysis with time-varying covariates, method comparison and
reference intervals [@clsi_ep09; @clsi_ep28], dose-response curve fitting, complex survey designs [@survey]
and publication-ready tables [@gtsummary]. Mishkah Stats brings these into one application whose
results are reproducible by construction: each analysis records its provenance, can be exported as code, and
is tested against independent computations.

# Design and validation

A shared model specification underlies six model-building dialogs (linear, generalised linear, linear
mixed, generalised mixed, GEE and Cox models), with per-factor coding, planned contrasts, multiple
imputation pooled by Rubin's rules [@rubin; @barnard_rubin] including an MNAR sensitivity analysis, and a
compatibility mode that reproduces the defaults of SPSS, SAS, Stata or R. Analyses run on a job queue with
persistent R workers; datasets live in DuckDB. Third-party analyses can be added as modules described by a
manifest.

The application offers 347 analyses and 28 data-preparation steps. Validation is part of the test suite
rather than a separate exercise. All 58 NIST Statistical Reference Datasets are reproduced (831 certified
values) [@nist_strd], together with 29 published worked examples from the NIST/SEMATECH e-Handbook and
textbooks [@montgomery; @hosmer; @agresti]. Each analysis carries a validation tier derived from this
evidence and shown with every result: 33 reproduce published values, 299 are cross-checked against an
independent calculation, and 15 are labelled experimental. Each model is checked against an independent
implementation (statsmodels, nlme, survreg, hand-written likelihoods) or a published result, and exported
R code is executed in vanilla R in the tests and required to give the application's numbers. Developing these
checks found and fixed real errors, among them a Passing–Bablok implementation that was in fact Theil–Sen
[@passing_bablok], a Cox regression whose likelihood depended on the order of tied times, and a GEE whose
robust standard errors collapsed for text cluster identifiers. An installation and operational
qualification report and a hash-chained audit trail support use in regulated settings.

# AI usage disclosure

Large parts of the code, tests and documentation were written with the assistance of Claude (Anthropic), an
AI model, under the direction of the author, who reviewed the design and the results. The validation suite
described above, which compares results with independent software and published values, is the basis for
confidence in the numbers.

# References
