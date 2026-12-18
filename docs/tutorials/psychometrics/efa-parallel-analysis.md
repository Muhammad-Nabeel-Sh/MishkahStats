# EFA with parallel analysis

> **Level:** Advanced · **Time:** 10–15 min ·
> **Datasets:** `holzinger_swineford` ·
> **Manual links:** [Agreement and psychometrics — EFA](../../manual/28-agreement-and-psychometrics.md) · [Interpreting statistics](../../manual/13-interpreting-statistics.md)

## Goal

Run an exploratory factor analysis on nine ability tests with oblique rotation and parallel analysis, read factor loadings and decide how many factors to retain.

## Steps

1. On **Data**, choose **holzinger_swineford** (301 students; `x1`–`x9` ability tests). Open **Analyze → Psychometrics → Exploratory Factor Analysis**.
2. Select **Items / indicators** = `x1`–`x9`; **Factors** = `3`; **Rotation** = **Oblimin**; **Extraction** = **Minres**; leave **Polychoric correlations** unchecked; tick **Parallel analysis**. Run.
3. Read the KMO, Bartlett and parallel-analysis messages, the **Factor loadings** table (loadings, communality h², uniqueness u²) and the **Variance explained** table (SS loadings, proportion and cumulative). The loadings columns appear in the order MR1, MR3, MR2.
4. Identify which items load on MR1, MR2 and MR3 and note cross-loadings. Compare with the expected visual (`x1`–`x3`), textual (`x4`–`x6`) and speed (`x7`–`x9`) structure.

## What you should see

- **KMO = .752**; **Bartlett χ²(36) = 904.10, p < .001**; parallel analysis suggests **3 factors**.
- Variance explained: MR1 **2.240 (24.9%)**, MR3 **1.343 (14.9%)**, MR2 **1.274 (14.2%)**; **cumulative 54.0%**.
- Loadings: MR1 = textual `x4 .846, x5 .886, x6 .805`; MR3 = visual `x1 .592, x2 .509, x3 .686` (with `x9 .382` cross-loading); MR2 = speed `x7 .737, x8 .686` with `x9 .456` cross-loading. `x9` splits across MR2/MR3.
- Communalities: x1 .477, x2 .255, x3 .453, x4 .728, x5 .754, x6 .691, x7 .519, x8 .520, x9 .460. `x2` has the lowest communality.
- Parallel analysis compares observed eigenvalues to those from random data of the same size; retain factors whose variance exceeds random thresholds rather than using eigenvalue >1 alone.

## Common pitfalls

- Using PCA/orthogonal Varimax by default with correlated factors; oblique rotation allows factor correlations and gives pattern loadings.
- Ignoring cross-loadings (`x9`) and low communalities (`x2`).
- Rotating/explaining factors post hoc without theory; EFA is exploratory and needs replication and CFA in independent data.

## Next steps

- [CFA with lavaan syntax](cfa-lavaan.md)
- [Psychometrics: reliability → EFA → CFA](../../course/lab19-psychometrics-efa-cfa.md)
