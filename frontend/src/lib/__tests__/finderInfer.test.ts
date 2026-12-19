import { describe, it, expect } from "vitest";
import { answersFromVariables } from "../finder";

const schema = {
  objective: "Comparison",
  fixed: {},
  options: {
    dependent_var: ["Binary/Dichotomous", "Categorical", "Ordinal", "Continuous"],
    independent_var: ["None", "Binary/Dichotomous", "Categorical", "Continuous", "Multiple Continuous"],
    groups: ["1", "2", "More than 2"],
    distribution: ["Normal", "Non-normal", "Unsure"],
  },
};
const start = { dependent_var: "Binary/Dichotomous", independent_var: "None", groups: "1", distribution: "Normal" };
const score = { name: "score", answer: "Continuous", distinct: 200 };
const site = { name: "site", answer: "Categorical", distinct: 3 };
const sex = { name: "sex", answer: "Binary/Dichotomous", distinct: 2 };
const age = { name: "age", answer: "Continuous", distinct: 60 };
const bp = { name: "bp", answer: "Continuous", distinct: 90 };

describe("answersFromVariables", () => {
  it("uses the chosen outcome and grouping variable, with groups from its levels", () => {
    expect(answersFromVariables(start, schema, score, [site])).toEqual({
      dependent_var: "Continuous", independent_var: "Categorical", groups: "More than 2", distribution: "Unsure",
    });
    expect(answersFromVariables(start, schema, score, [sex]).groups).toBe("2");
  });

  it("with no predictor answers None and one group", () => {
    expect(answersFromVariables({ ...start, groups: "2" }, schema, score, [])).toMatchObject({
      independent_var: "None", groups: "1",
    });
  });

  it("several grouping predictors are a factorial design (two-way ANOVA)", () => {
    expect(answersFromVariables(start, schema, score, [site, sex])).toMatchObject({
      independent_var: "Categorical", groups: "More than 2",
    });
  });

  it("several numeric predictors are Multiple Continuous", () => {
    expect(answersFromVariables(start, schema, score, [age, bp]).independent_var).toBe("Multiple Continuous");
  });

  it("a grouping variable with covariates is ANCOVA when comparing, a regression otherwise", () => {
    expect(answersFromVariables(start, schema, score, [sex, age])).toMatchObject({
      independent_var: "Categorical", groups: "2",
    });
    const prediction = { ...schema, objective: "Prediction" };
    expect(answersFromVariables(start, prediction, score, [sex, age]).independent_var).toBe("Multiple Continuous");
  });

  it("keeps fixed answers and answers a field does not offer", () => {
    const fixed = { ...schema, fixed: { dependent_var: "Binary/Dichotomous" } };
    const count = { name: "count", answer: "Discrete", distinct: 60 };
    const out = answersFromVariables(start, fixed, score, [count]);
    expect(out.dependent_var).toBe("Binary/Dichotomous");
    expect(out.independent_var).toBe("None");
    expect(out.groups).toBe("1");
  });
});
