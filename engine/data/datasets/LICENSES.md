# Bundled preset datasets — sources and licenses

These CSVs are illustrative datasets for the app's analyses. Each entry
lists its origin, license, and citation. R-package datasets are
redistributed under the package's GPL license with attribution; the
underlying values are published research results. UCI datasets are
CC BY 4.0. Public-domain datasets are noted as such.

To regenerate, run `python scripts/fetch_datasets.py`.

| File | License | Citation | Source |
|---|---|---|---|
| `bcg_meta.csv` | GPL-2/3 (metadat); underlying data from published study | Colditz GA, Brewer TF, Berkey CS, et al. Efficacy of BCG vaccine in the prevention of tuberculosis. JAMA. 1994;271(9):698-702. | https://wviechtb.github.io/metadat/reference/dat.bcg.html |
| `breast_cancer.csv` | CC BY 4.0 (UCI ML Repository) | Street WN, Wolberg WH, Mangasarian OL. Nuclear feature extraction for breast tumor diagnosis. Proc SPIE. 1993;1905:861-870. | https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic |
| `dietox.csv` | GPL-2/3 (geepack) | Lauridsen C, et al. (see geepack documentation). Data on growth of pigs. | https://cran.r-project.org/package=geepack |
| `gbsg.csv` | GPL-2/3 (survival) | Schumacher M, Bastert G, Bojar H, et al. Randomized 2x2 trial evaluating hormonal treatment and the duration of chemotherapy in node-positive breast cancer patients. J Clin Oncol. 1994;12(10):2086-2093. | https://cran.r-project.org/package=survival |
| `heart_disease.csv` | CC BY 4.0 (UCI ML Repository) | Detrano R, Janosi A, Steinbrunn W, et al. International application of a new probability algorithm for the diagnosis of coronary artery disease. Am J Cardiol. 1989;64(5):304-310. | https://archive.ics.uci.edu/dataset/45/heart+disease |
| `holzinger_swineford.csv` | Public classic (1939) | Holzinger KJ, Swineford F. A study in factor analysis: the stability of a bi-factor solution. Supplementary Educational Monographs. 1939;48. | https://lavaan.ugent.be/ |
| `iris.csv` | Public domain | Fisher RA. The use of multiple measurements in taxonomic problems. Ann Eugen. 1936;7(2):179-188. | https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/iris.html |
| `lalonde.csv` | Public-domain redistributed (MatchIt) | LaLonde RJ. Evaluating the econometric evaluations of training programs. Am Econ Rev. 1986;76(4):604-620. | https://cran.r-project.org/package=MatchIt |
| `lsat6.csv` | Public classic (Thurstone) | Thurstone LL. The reliability and validity of tests. Edwards Brothers; 1932. | https://cran.r-project.org/package=mirt |
| `lung.csv` | GPL-2/3 (survival) | Loprinzi CL, Laurie JA, Wieand HS, et al. Prospective evaluation of prognostic variables from patient-completed questionnaires. J Clin Oncol. 1994;12(3):601-607. | https://cran.r-project.org/package=survival |
| `mtcars.csv` | Public domain | Henderson HV, Velleman PF. Building multiple regression models interactively. Biometrics. 1981;37(2):391-411. | https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/mtcars.html |
| `nhanes.csv` | Public domain (US CDC NHANES), redistributed via mice | US National Health and Nutrition Examination Survey (NHANES). | https://cran.r-project.org/package=mice |
| `orthodont.csv` | GPL-2/3 (nlme) | Pinheiro JC, Bates DM. Mixed-Effects Models in S and S-PLUS. Springer; 2000. | https://cran.r-project.org/package=nlme |
| `pbc.csv` | GPL-2/3 (survival) | Fleming TR, Harrington DP. Counting Processes and Survival Analysis. Wiley; 1991. | https://cran.r-project.org/package=survival |
| `pima_diabetes.csv` | CC BY 4.0 (UCI ML Repository) | Smith JW, Everhart JE, Dickson WC, Knowler WC, Johannes RS. Using the ADAP learning algorithm to forecast the onset of diabetes mellitus. Proc Annu Symp Comput Appl Med Care. 1988:261-265. | https://archive.ics.uci.edu/dataset/34/diabetes |
| `sleepstudy.csv` | GPL-2/3 (lme4) | Belenky G, Wesensten NJ, Thorne DR, et al. Patterns of performance degradation and restoration during sleep restriction and subsequent recovery. J Sleep Res. 2003;12(1):1-12. | https://cran.r-project.org/package=lme4 |
| `us_arrests.csv` | Public domain (US crime statistics) | McNeil DR. Interactive Data Analysis. Wiley; 1977. | https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/USArrests.html |
| `veteran.csv` | GPL-2/3 (survival) | Kalbfleisch JD, Prentice RL. The Statistical Analysis of Failure Time Data. Wiley; 1980. | https://cran.r-project.org/package=survival |
| `yusuf_meta.csv` | GPL-2/3 (metadat) | Yusuf S, Peto R, Lewis J, Collins R, Sleight P. Beta blockade during and after myocardial infarction. Prog Cardiovasc Dis. 1985;27(5):335-371. | https://wviechtb.github.io/metadat/ |
| `big5_personality.csv` | Bundled teaching example | — | Bundled example |
| `spc_subgroups.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `spc_individuals.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `spc_attribute.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `spc_defects.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `spc_multivariate.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `gage_rr.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `gage_linearity.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `attribute_agreement.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `doe_factorial.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `doe_rsm.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `survey_api_strat.csv` | GPL-2/3 (survey) | Lumley T. Complex Surveys: A Guide to Analysis Using R. Wiley; 2010. | https://cran.r-project.org/package=survey |
| `survey_api_clus1.csv` | GPL-2/3 (survey) | Lumley T. Complex Surveys: A Guide to Analysis Using R. Wiley; 2010. | https://cran.r-project.org/package=survey |
| `air_passengers.csv` | GPL-2/3 (R datasets) | Box GEP, Jenkins GM, Reinsel GC. Time Series Analysis. 1976. | https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/AirPassengers.html |
| `nile_flow.csv` | GPL-2/3 (R datasets) | Cobb GW. The problem of the Nile. Biometrika. 1978;65:243-251. | https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/Nile.html |
| `puromycin.csv` | GPL-2/3 (R datasets) | Bates DM, Watts DG. Nonlinear Regression Analysis and Its Applications. Wiley; 1988. | https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/Puromycin.html |
| `dose_response_4pl.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `warpbreaks.csv` | GPL-2/3 (R datasets) | Tippett LHC. Technological Applications of Statistics. 1950. | https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/warpbreaks.html |
| `quine_absence.csv` | GPL-2/3 (MASS) | Venables WN, Ripley BD. Modern Applied Statistics with S. 4th ed. Springer; 2002. | https://cran.r-project.org/package=MASS |
| `ucb_admissions.csv` | GPL-2/3 (R datasets) | Bickel PJ, Hammel EA, O'Connell JW. Sex bias in graduate admissions. Science. 1975;187:398-404. | https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/UCBAdmissions.html |
| `psych_diagnoses.csv` | GPL-2/3 (irr) | Fleiss JL. Measuring nominal scale agreement among many raters. Psychol Bull. 1971;76:378-382. | https://cran.r-project.org/package=irr |
| `asah_biomarkers.csv` | GPL-3 (pROC) | Turck N, Vutskits L, Sanchez-Pena P, et al. Intensive Care Med. 2010;36:107-115. | https://cran.r-project.org/package=pROC |
| `lab_method_comparison.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `lab_qc_controls.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `reference_interval_alt.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
| `bearing_life.csv` | CC0 / public domain | — | Synthetic (Statistics Desktop) |
