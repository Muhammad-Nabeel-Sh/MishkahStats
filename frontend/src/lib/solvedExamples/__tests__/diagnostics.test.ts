import { describe, it, expect } from "vitest";
import {
  shapiroWilkRaw,
  andersonDarlingRaw,
  skewTestZ,
  kurtTestZ,
  computeJarqueBera,
  computeDAgostino,
  computeKSNormality,
} from "../diagnostics/normality";
import {
  computeLevene,
  computeBrownForsythe,
  computeBartlett,
  computeFlignerKilleen,
  computeCochranC,
} from "../diagnostics/homogeneity";
import {
  computeRainbow,
  computeReset,
  computeBreuschPagan,
  computeWhite,
} from "../diagnostics/regression";
import {
  computeDurbinWatson,
  computeLjungBox,
  computeBreuschGodfrey,
  computeVonNeumann,
} from "../diagnostics/independence";
import { computeChow } from "../diagnostics/structural";
import {
  computeGrubbs,
  computeRosner,
  computeIqrOutliers,
  computeMahalanobis,
} from "../diagnostics/outliers";
import {
  computeVif,
  computeConditionIndex,
  computeTolerance,
} from "../diagnostics/multicollinearity";
import {
  computeCooksDistance,
  computeDffits,
  computeLeverage,
  computeDfbetas,
} from "../diagnostics/influence";
import {
  computeChi2Variance,
  computeMardia,
  computeBartlettSphericity,
  computeMauchly,
} from "../diagnostics/variance";
import {
  computeKPSS,
  computeADF,
  computePettitt,
  computeTransformationExplorer,
} from "../diagnostics/timeseries";

// Reference values verified against scipy 1.18.1 (engine venv) with a fixed
// seed: rng = np.random.default_rng(42). The verification harness lives at
// engine/tests + a scipy comparison; these constants pin the TS ports.
const X10 = [0.3047, -1.04, 0.7505, 0.9406, -1.951, -1.3022, 0.1278, -0.3162, -0.0168, -0.853];
const X30 = [
  0.8794, 0.7778, 0.066, 1.1272, 0.4675, -0.8593, 0.3688, -0.9589, 0.8785, -0.0499,
  -0.1849, -0.6809, 1.2225, -0.1545, -0.4283, -0.3521, 0.5323, 0.3654, 0.4127, 0.4308,
  2.1416, -0.4064, -0.5122, -0.8138, 0.616, 1.129, -0.1139, -0.8402, -0.8245, 0.6506,
];
const G1 = [-0.0408, -0.6548, 0.4461, -0.455, -1.2256];
const G2 = [-2.5559, 0.3452, 3.1582, 0.32, -0.2373];
const G3 = [0.4287, 1.959, 0.3291, -0.6164, 1.6594];

// statsmodels 0.14.6 reference (rng = np.random.default_rng(7), n = 30)
const RX = [
  6.251, 8.9721, 7.7569, 2.2521, 3.0017, 8.7355, 0.0527, 8.2123, 7.9707, 4.6793,
  3.0303, 2.7843, 2.5487, 4.4508, 5.0455, 5.535, 9.955, 7.9266, 6.2218, 9.8896,
  2.1531, 1.6021, 6.1254, 0.4394, 0.3568, 5.1489, 4.6621, 9.1717, 6.2923, 5.1412,
];
const RY = [
  9.8464, 14.9804, 12.6568, 4.5693, 7.5634, 14.2957, 2.0465, 15.2028, 13.3724, 8.9072,
  6.6559, 6.2402, 4.598, 8.7523, 10.9271, 8.7554, 17.7919, 14.0093, 10.6912, 18.8348,
  5.9919, 3.2039, 11.2626, 3.2358, 2.3464, 10.4063, 8.9266, 16.4248, 12.877, 9.0361,
];
// statsmodels 0.14.6 reference (rng = np.random.default_rng(11))
const ISERIES = [-0.2504, 0.7815, -0.4391, -0.0182, 0.3429, -0.8763, 0.5986, -0.105, 0.4925, -0.5218,
  1.0862, 0.6052, -0.178, 0.632, 1.2598, 1.7912, -1.5736, 0.8831, 0.4651, -0.0939];
const IX = [1.2857, 4.9928, 6.015, 0.2869, 1.4793, 9.2821, 0.7042, 1.2977, 9.4833, 6.2188,
  3.6899, 5.1139, 6.6284, 2.7531, 1.3797, 7.8804, 6.7036, 5.1238, 8.1674, 5.4908,
  9.8091, 2.0451, 5.5373, 4.8362, 3.5327, 5.916, 2.353, 8.022, 8.6733, 1.2876];
const IY = [4.8258, 9.2561, 10.2789, 2.8153, 4.9362, 15.6231, 3.601, 4.9894, 16.018, 10.5147,
  7.8825, 9.9184, 13.0414, 4.8451, 3.4079, 12.9824, 10.3214, 9.8121, 14.7789, 9.4974,
  18.0993, 5.8896, 10.9333, 9.656, 8.2547, 9.542, 6.1434, 14.6358, 13.2422, 4.2784];
const CHX = [9.783, 9.4101, 3.4069, 4.36, 3.1432, 7.4651, 0.4001, 0.6744, 4.0404, 2.4509,
  8.4522, 7.4181, 5.4579, 6.6148, 6.9228, 7.8105, 9.275, 1.4974, 6.2613, 1.4362,
  4.4313, 7.8628, 8.947, 7.5923, 0.3541, 3.5941, 1.6306, 9.988, 1.4402, 2.4431,
  3.5722, 0.6089, 8.7038, 6.3636, 1.5975, 4.9827, 0.7867, 6.1098, 2.3166, 0.3864];
const CHY = [6.4877, 4.8747, 2.4329, 2.8302, 2.7636, 5.8274, 1.2221, 2.2561, 2.6003, 2.5532,
  3.0879, 3.2591, 4.5249, 3.7173, 5.0413, 5.4476, 6.9598, 2.5606, 5.1476, 1.6064,
  16.38, 24.9254, 27.8795, 23.8509, 6.3378, 14.8927, 10.3281, 30.6311, 7.6768, 12.0355,
  15.1558, 8.6067, 28.3374, 21.2654, 9.27, 20.4673, 8.7234, 23.1059, 13.9209, 6.1479];
// engine/scipy/statsmodels reference (rng = np.random.default_rng(23))
const OUTX = [5.5533, 5.2176, 4.942, 2.6811, 5.4315, 2.8737, 5.9099, 5.606, 5.8301, 5.8277,
  12.0, 4.465, 4.6929, 6.5081, 4.4178, 4.7719, 4.2755, 4.4828, 4.6934, 5.2566];
const CX1 = [-0.2939, -0.3547, -0.6168, 0.0896, -1.3442, 0.0522, 1.31, -0.7669, -0.0454, 2.8172,
  -0.9927, -1.6211, -0.4268, 1.8069, 2.0351, -1.216, 0.5701, 0.0045, -0.5884, -1.9457];
const CX2 = [0.0723, -0.5419, -0.4037, 0.0962, -0.5143, 0.3946, 0.7014, -0.6922, 0.2747, 1.8539,
  -0.9118, -1.2286, -0.8262, 1.0749, 1.1169, -0.8867, 0.2876, 0.2822, -0.4366, -1.385];
// statsmodels OLSInfluence reference (rng = np.random.default_rng(31), n = 25, y[21] += 12)
const INX = [9.0317, 0.6768, 6.7273, 4.7254, 6.7743, 0.3966, 0.5121, 1.7653, 9.7867, 3.0216,
  5.9028, 9.8383, 7.0509, 2.1003, 4.2439, 1.0374, 2.8486, 3.0223, 0.1932, 8.4247,
  8.9691, 5.176, 6.3541, 5.9532, 6.6121];
const INY = [14.2027, 1.7444, 11.744, 9.9434, 12.7923, 1.9902, 2.0577, 3.8205, 16.8228, 7.4691,
  10.8722, 17.4502, 12.8918, 6.6546, 6.3592, 1.4251, 6.0745, 7.17, 1.8793, 15.0628,
  26.2801, 8.5046, 10.8146, 11.7711, 12.6145];
// engine reference (rng = np.random.default_rng(41), n = 25)
const VARX = [3.7683, 5.2671, 4.9931, 5.5015, 3.6733, 6.1078, 5.0938, 3.8292, 3.6418, 3.6934,
  4.2824, 6.1856, 5.8945, 4.456, 4.4534, 6.9296, 5.9028, 4.1966, 4.8503, 4.5697,
  5.1515, 5.8791, 4.7251, 5.3693, 5.5683];
const MX1 = [0.7835, -0.6304, -0.2218, 1.9724, -0.186, 0.0299, 0.4409, -0.5773, -0.3897, 1.6782,
  1.2965, -1.1034, 0.0652, -1.2894, -1.5317, 0.0027, 1.5246, -0.0818, 1.4702, -1.0569,
  0.1363, 0.0809, 0.0862, 0.9934, 0.5734];
const MX2 = [-0.1573, -1.6665, -0.6647, 0.9656, -0.6437, -1.5101, -1.5432, 0.5226, 0.0616, 0.2535,
  1.0891, -0.0573, -0.1809, -1.0718, 0.383, 0.8546, 2.1948, 0.9713, 0.9935, -0.9776,
  -0.2745, -0.5541, 0.1084, 0.7059, 1.4533];
const MA1 = [6.3476, 4.982, 5.39, 3.8245, 4.3223, 3.9137, 5.1267, 4.4619, 4.2259, 4.9708,
  3.1251, 4.9022, 5.4533, 6.2326, 3.8221, 4.5636, 2.9408, 6.3181, 4.7882, 5.2136,
  3.4605, 4.7263, 4.364, 3.7572, 3.7911];
const MA2 = [4.0128, 4.0916, 3.2012, 6.2728, 4.9207, 5.0602, 5.0446, 4.6703, 4.8134, 5.4264,
  4.6064, 6.139, 4.656, 6.0207, 3.9644, 5.1551, 5.5551, 6.1806, 6.2072, 3.9104,
  4.2324, 6.4228, 4.5064, 3.3787, 5.9785];
const MA3 = [5.4722, 3.6918, 4.2976, 6.143, 4.4386, 4.3315, 4.4735, 6.1641, 3.2414, 5.1944,
  4.9238, 5.2592, 5.5133, 4.8279, 5.3676, 5.2298, 6.1891, 2.5954, 4.6865, 4.9278,
  3.54, 6.2168, 5.3933, 3.241, 4.6412];

function num(r: { summary: { data: (string | number)[][] } }, key: string): number {
  const row = r.summary.data.find((d) => String(d[0]) === key);
  return parseFloat(String(row?.[1]));
}

describe("diagnostics match scipy reference values", () => {
  it("Shapiro-Wilk (AS R94)", () => {
    const s10 = shapiroWilkRaw([...X10].sort((a, b) => a - b));
    expect(s10.W).toBeCloseTo(0.967707, 5);
    expect(s10.p).toBeCloseTo(0.868806, 5);
    const s30 = shapiroWilkRaw([...X30].sort((a, b) => a - b));
    expect(s30.W).toBeCloseTo(0.956237, 5);
    expect(s30.p).toBeCloseTo(0.247490, 5);
  });

  it("Jarque-Bera (biased moments)", () => {
    const r = computeJarqueBera(X10.join(","));
    expect(num(r, "Skewness")).toBeCloseTo(-0.266842, 2);
    expect(num(r, "Excess kurtosis")).toBeCloseTo(-1.005271, 2);
    expect(num(r, "JB")).toBeCloseTo(0.539745, 2);
    expect(num(r, "p-value")).toBeCloseTo(0.763477, 2);
  });

  it("D'Agostino-Pearson z-scores", () => {
    expect(skewTestZ(X10)).toBeCloseTo(-0.476307, 5);
    expect(kurtTestZ(X10)).toBeCloseTo(-0.545506, 5);
  });

  it("Anderson-Darling (scipy 1.18 convention: unadjusted)", () => {
    expect(andersonDarlingRaw(X10)).toBeCloseTo(0.174740, 4);
  });

  it("Kolmogorov-Smirnov D", () => {
    const r = computeKSNormality(X10.join(","));
    expect(num(r, "D")).toBeCloseTo(0.133625, 2);
  });

  it("Levene / Brown-Forsythe / Bartlett / Fligner / Cochran", () => {
    const raw = [...G1, ...G2, ...G3].join(",");
    const lab = [...G1.map(() => "A"), ...G2.map(() => "B"), ...G3.map(() => "C")].join(",");
    expect(num(computeLevene(raw, lab), "F")).toBeCloseTo(1.019768, 2);
    expect(num(computeBrownForsythe(raw, lab), "F")).toBeCloseTo(0.873364, 2);
    expect(num(computeBartlett(raw, lab), "chi2")).toBeCloseTo(4.661413, 2);
    expect(num(computeFlignerKilleen(raw, lab), "chi2")).toBeCloseTo(1.040739, 2);
    expect(num(computeCochranC(raw, lab), "C")).toBeCloseTo(0.733228, 2);
  });

  it("Rainbow / RESET / Breusch-Pagan / White (statsmodels refs)", () => {
    const rx = RX.join(",");
    const ry = RY.join(",");
    expect(num(computeRainbow(ry, rx), "F")).toBeCloseTo(0.911923, 2);
    expect(num(computeRainbow(ry, rx), "p-value")).toBeCloseTo(0.60167, 2);
    expect(num(computeReset(ry, rx), "F")).toBeCloseTo(1.54126, 2);
    expect(num(computeReset(ry, rx), "p-value")).toBeCloseTo(0.233043, 2);
    expect(num(computeBreuschPagan(ry, rx), "LM")).toBeCloseTo(1.608542, 2);
    expect(num(computeBreuschPagan(ry, rx), "LM p-value")).toBeCloseTo(0.204697, 2);
    expect(num(computeWhite(ry, rx), "LM")).toBeCloseTo(1.68017, 2);
    expect(num(computeWhite(ry, rx), "LM p-value")).toBeCloseTo(0.431674, 2);
  });

  it("Durbin-Watson / Ljung-Box / Breusch-Godfrey / von Neumann / Chow", () => {
    const rx = IX.join(",");
    const ry = IY.join(",");
    expect(num(computeDurbinWatson(ry, rx), "d")).toBeCloseTo(2.072539, 2);
    expect(num(computeLjungBox(ISERIES.join(","), "5"), "Q")).toBeCloseTo(3.872623, 2);
    expect(num(computeLjungBox(ISERIES.join(","), "5"), "p-value")).toBeCloseTo(0.567897, 2);
    const bg = computeBreuschGodfrey(ry, rx, "2");
    expect(num(bg, "LM")).toBeCloseTo(0.066463, 2);
    expect(num(bg, "LM p-value")).toBeCloseTo(0.967314, 2);
    expect(num(computeVonNeumann(ISERIES.join(",")), "V")).toBeCloseTo(2.650957, 2);
    expect(num(computeVonNeumann(ISERIES.join(",")), "z")).toBeCloseTo(1.532401, 2);
    expect(num(computeChow(CHY.join(","), CHX.join(","), "0.5"), "F")).toBeCloseTo(1160.201989, 2);
  });

  it("Grubbs / Rosner / IQR / Mahalanobis (engine refs)", () => {
    const x = OUTX.join(",");
    const g = computeGrubbs(x);
    expect(num(g, "G")).toBeCloseTo(3.650806, 2);
    expect(num(g, "Critical value")).toBeCloseTo(2.708246, 2);
    expect(num(g, "p-value")).toBeCloseTo(0.000004, 4);
    const rn = computeRosner(x, "3");
    const rt = rn.steps[0].table!.data;
    expect(parseFloat(String(rt[0][1]))).toBeCloseTo(3.650806, 2);
    expect(parseFloat(String(rt[1][2]))).toBeCloseTo(2.443973, 2);
    expect(parseFloat(String(rt[2][1]))).toBeCloseTo(2.624910, 2);
    const iq = computeIqrOutliers(x);
    expect(num(iq, "Q1")).toBeCloseTo(4.47835, 2);
    expect(num(iq, "IQR")).toBeCloseTo(1.183075, 2);
    expect(num(iq, "Mild outliers")).toBeCloseTo(2, 0);
    const mh = computeMahalanobis(CX1.join(","), CX2.join(","));
    expect(parseFloat(String(mh.steps[1].table!.data[0][1]))).toBeCloseTo(5.407259, 2);
    expect(num(mh, "chi2 critical (2 df)")).toBeCloseTo(11.982929, 2);
  });

  it("VIF / Condition Index / Tolerance (statsmodels refs)", () => {
    const r1 = CX1.join(",");
    const r2 = CX2.join(",");
    expect(parseFloat(String(computeVif(r1, r2).summary.data[0][1]))).toBeCloseTo(12.088059, 2);
    const ci = computeConditionIndex(r1, r2);
    expect(parseFloat(String(ci.steps[1].table!.data[2][1]))).toBeCloseTo(7.421207, 2);
    expect(parseFloat(String(computeTolerance(r1, r2).summary.data[0][1]))).toBeCloseTo(1 / 12.088059, 3);
  });

  it("Cook's D / DFFITS / Leverage / DFBETAs (statsmodels refs)", () => {
    const rx = INX.join(",");
    const ry = INY.join(",");
    const ck = computeCooksDistance(ry, rx);
    expect(parseFloat(String(ck.steps[1].table!.data[0][1]))).toBeCloseTo(1.204663, 3);
    expect(parseInt(String(ck.summary.data[1][1]).split(" / ")[0])).toBe(1);
    const df = computeDffits(ry, rx);
    expect(Math.abs(parseFloat(String(df.steps[0].table!.data[0][1])))).toBeCloseTo(3.706111, 3);
    const lv = computeLeverage(ry, rx);
    expect(parseFloat(String(lv.steps[0].table!.data[0][1]))).toBeCloseTo(0.145262, 3);
    const db = computeDfbetas(ry, rx);
    expect(Math.abs(parseFloat(String(db.steps[0].table!.data[1][1])))).toBeCloseTo(2.970024, 3);
  });

  it("chi2 variance / Mardia / Bartlett sphericity / Mauchly (engine refs)", () => {
    const cv = computeChi2Variance(VARX.join(","), "1");
    expect(num(cv, "Sample variance (s2)")).toBeCloseTo(0.823126, 2);
    expect(num(cv, "chi2")).toBeCloseTo(19.755027, 2);
    expect(num(cv, "p-value")).toBeCloseTo(0.578763, 2);
    const md = computeMardia(MX1.join(","), MX2.join(","));
    expect(num(md, "Skewness (b1,p)")).toBeCloseTo(0.260499, 2);
    expect(num(md, "Kurtosis z")).toBeCloseTo(-1.311669, 2);
    const bs = computeBartlettSphericity(MX1.join(","), MX2.join(","));
    expect(num(bs, "chi2")).toBeCloseTo(7.115826, 2);
    expect(num(bs, "p-value")).toBeCloseTo(0.007641, 2);
    const mw = computeMauchly(MA1.join(","), MA2.join(","), MA3.join(","));
    expect(num(mw, "chi2")).toBeCloseTo(-16537.66923, 2);
    expect(num(mw, "Greenhouse-Geisser eps")).toBeCloseTo(0.632803, 2);
  });

  it("KPSS stationarity (engine ref: rng41 random walk)", () => {
    // Random walk data from rng = np.random.default_rng(41), cumsum of normal(0,1)
    const tsData = [-1.2317,-0.9645,-0.9715,-0.4699,-1.7967,-0.6889,-0.5951,-1.766,-3.1242,-4.4308,-5.1484,-3.9628,-3.0682,-3.6123,-4.1589,-2.2293,-1.3265,-2.1299,-2.2796,-2.7099,-2.5583,-1.6792,-1.9541,-1.5848,-1.0165,-0.233,-0.8635,-1.0853,0.8871,0.7011];
    const r = computeKPSS(tsData.join(","));
    expect(num(r, "KPSS statistic")).toBeCloseTo(0.24197, 3);
    expect(num(r, "Lags (Newey-West)")).toBeCloseTo(3, 0);
  });

  it("ADF unit root (engine ref: rng41 random walk)", () => {
    const tsData = [-1.2317,-0.9645,-0.9715,-0.4699,-1.7967,-0.6889,-0.5951,-1.766,-3.1242,-4.4308,-5.1484,-3.9628,-3.0682,-3.6123,-4.1589,-2.2293,-1.3265,-2.1299,-2.2796,-2.7099,-2.5583,-1.6792,-1.9541,-1.5848,-1.0165,-0.233,-0.8635,-1.0853,0.8871,0.7011];
    const r = computeADF(tsData.join(","));
    expect(num(r, "ADF statistic")).toBeCloseTo(-1.04346, 2);
    expect(num(r, "Lags used")).toBeCloseTo(2, 0);
    expect(num(r, "nobs")).toBeCloseTo(27, 0);
  });

  it("Pettitt change point (engine ref: rng41 random walk)", () => {
    const tsData = [-1.2317,-0.9645,-0.9715,-0.4699,-1.7967,-0.6889,-0.5951,-1.766,-3.1242,-4.4308,-5.1484,-3.9628,-3.0682,-3.6123,-4.1589,-2.2293,-1.3265,-2.1299,-2.2796,-2.7099,-2.5583,-1.6792,-1.9541,-1.5848,-1.0165,-0.233,-0.8635,-1.0853,0.8871,0.7011];
    const r = computePettitt(tsData.join(","));
    expect(num(r, "K")).toBeCloseTo(77, 0);
    expect(num(r, "Change point (row)")).toBeCloseTo(30, 0);
    expect(num(r, "p-value")).toBeCloseTo(0.55883, 2);
  });

  it("Transformation Explorer Box-Cox (engine ref: rng41 exponential)", () => {
    const xPos = [5.0441,0.1638,3.8973,2.5763,1.4557,0.7967,6.4673,0.7312,1.0284,0.5948,0.1364,5.5403,2.0159,3.2869,2.8803,5.2338,0.5177,5.3362,0.7522,2.6716,2.2306,1.1622,0.1496,1.1071,7.9936,1.0154,3.7063,0.7324,0.3379,6.2892];
    const r = computeTransformationExplorer(xPos.join(","));
    expect(num(r, "Optimal λ")).toBeCloseTo(0.2333, 1);
    expect(num(r, "Skewness (original)")).toBeCloseTo(0.8215, 2);
    expect(num(r, "Skewness (transformed)")).toBeCloseTo(-0.0952, 2);
  });

  it("Transformation Explorer Yeo-Johnson (engine ref: rng41 normal)", () => {
    const xMix = [0.4408,0.4944,-0.2135,-0.4271,1.1488,0.8532,1.4325,1.0122,0.2584,-0.4491,-0.3426,-0.5946,0.0653,0.2092,1.1666,1.3476,-0.018,0.39,-1.1755,-0.6777,-1.0863,0.1267,-0.5381,-0.7741,-0.0292,-1.8749,-0.0978,0.4533,1.2326,-1.1779];
    const r = computeTransformationExplorer(xMix.join(","));
    expect(num(r, "Optimal λ")).toBeCloseTo(1.0888, 1);
    expect(num(r, "Skewness (original)")).toBeCloseTo(-0.1450, 2);
    expect(num(r, "Skewness (transformed)")).toBeCloseTo(-0.0399, 2);
  });
});
