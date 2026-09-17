import type { ProduceResult } from "./types";
import { computeShapiroWilk, computeKSNormality, computeAndersonDarling, computeJarqueBera, computeDAgostino } from "./normality";
import { computeLevene, computeBrownForsythe, computeBartlett, computeFlignerKilleen, computeCochranC } from "./homogeneity";
import { computeRainbow, computeReset, computeBreuschPagan, computeWhite } from "./regression";
import { computeDurbinWatson, computeLjungBox, computeBreuschGodfrey, computeVonNeumann } from "./independence";
import { computeChow } from "./structural";
import { computeGrubbs, computeRosner, computeIqrOutliers, computeMahalanobis } from "./outliers";
import { computeVif, computeConditionIndex, computeTolerance } from "./multicollinearity";
import { computeCooksDistance, computeDffits, computeLeverage, computeDfbetas } from "./influence";
import { computeChi2Variance, computeMardia, computeBartlettSphericity, computeMauchly } from "./variance";
import { computeKPSS, computeADF, computePettitt, computeTransformationExplorer } from "./timeseries";

export type ComputeFn = (inputs: Record<string, string>) => ProduceResult;

export const TEST_COMPUTE: Record<string, ComputeFn> = {
  "Shapiro-Wilk Test": (i) => computeShapiroWilk(i["x"] ?? ""),
  "Kolmogorov-Smirnov Normality Test": (i) => computeKSNormality(i["x"] ?? ""),
  "Anderson-Darling Test": (i) => computeAndersonDarling(i["x"] ?? ""),
  "Jarque-Bera Test": (i) => computeJarqueBera(i["x"] ?? ""),
  "D'Agostino-Pearson Test": (i) => computeDAgostino(i["x"] ?? ""),
  "Levene's Test": (i) => computeLevene(i["x"] ?? "", i["g"] ?? ""),
  "Bartlett's Test": (i) => computeBartlett(i["x"] ?? "", i["g"] ?? ""),
  "Fligner-Killeen Test": (i) => computeFlignerKilleen(i["x"] ?? "", i["g"] ?? ""),
  "Brown-Forsythe Test": (i) => computeBrownForsythe(i["x"] ?? "", i["g"] ?? ""),
  "Cochran's C Test": (i) => computeCochranC(i["x"] ?? "", i["g"] ?? ""),
  "Rainbow Test (Linearity)": (i) => computeRainbow(i["y"] ?? "", i["x"] ?? ""),
  "Ramsey RESET Test": (i) => computeReset(i["y"] ?? "", i["x"] ?? ""),
  "Breusch-Pagan Test": (i) => computeBreuschPagan(i["y"] ?? "", i["x"] ?? ""),
  "White's Test": (i) => computeWhite(i["y"] ?? "", i["x"] ?? ""),
  "Durbin-Watson Test": (i) => computeDurbinWatson(i["y"] ?? "", i["x"] ?? ""),
  "Ljung-Box Test": (i) => computeLjungBox(i["x"] ?? "", i["lags"] ?? ""),
  "Breusch-Godfrey Test": (i) => computeBreuschGodfrey(i["y"] ?? "", i["x"] ?? "", i["lags"] ?? ""),
  "von Neumann Ratio Test": (i) => computeVonNeumann(i["x"] ?? ""),
  "Chow Test (Structural Break)": (i) => computeChow(i["y"] ?? "", i["x"] ?? "", i["break_frac"] ?? ""),
  "Grubbs' Test (Outlier Detection)": (i) => computeGrubbs(i["x"] ?? ""),
  "Rosner's Test (Multiple Outlier Detection)": (i) => computeRosner(i["x"] ?? "", i["max_outliers"] ?? ""),
  "IQR Method (Outlier Detection)": (i) => computeIqrOutliers(i["x"] ?? ""),
  "Mahalanobis Distance (Multivariate Outliers)": (i) => computeMahalanobis(i["x1"] ?? "", i["x2"] ?? ""),
  "Variance Inflation Factor (Multicollinearity)": (i) => computeVif(i["x1"] ?? "", i["x2"] ?? ""),
  "Condition Index (Multicollinearity)": (i) => computeConditionIndex(i["x1"] ?? "", i["x2"] ?? ""),
  "Tolerance (Multicollinearity)": (i) => computeTolerance(i["x1"] ?? "", i["x2"] ?? ""),
  "Cook's Distance (Influential Points)": (i) => computeCooksDistance(i["y"] ?? "", i["x"] ?? ""),
  "DFFITS (Influential Points)": (i) => computeDffits(i["y"] ?? "", i["x"] ?? ""),
  "Leverage (Influential Points)": (i) => computeLeverage(i["y"] ?? "", i["x"] ?? ""),
  "DFBETAs (Influential Points)": (i) => computeDfbetas(i["y"] ?? "", i["x"] ?? ""),
  "\u03C7\u00B2 Test for a Population Variance": (i) => computeChi2Variance(i["x"] ?? "", i["sigma0"] ?? ""),
  "Mardia's Test (Multivariate Normality)": (i) => computeMardia(i["x1"] ?? "", i["x2"] ?? ""),
  "Bartlett's Test of Sphericity": (i) => computeBartlettSphericity(i["x1"] ?? "", i["x2"] ?? ""),
  "Mauchly's Test of Sphericity": (i) => computeMauchly(i["x1"] ?? "", i["x2"] ?? "", i["x3"] ?? ""),
  "KPSS Test (Stationarity)": (i) => computeKPSS(i["x"] ?? ""),
  "Augmented Dickey-Fuller Test (Unit Root)": (i) => computeADF(i["x"] ?? ""),
  "Pettitt Test (Change Point)": (i) => computePettitt(i["x"] ?? ""),
  "Data Transformation Explorer": (i) => computeTransformationExplorer(i["x"] ?? ""),
};

export { TEST_GROUPS, TEST_INFO, ALL_TESTS } from "./registry";
export type { TestInfo, TestGroup } from "./registry";
