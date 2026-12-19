import { describe, it, expect } from "vitest";
import { answersFromVariables } from "../finder";

const schema = {
  fixed: {},
  options: {
    dependent_var: ["Binary/Dichotomous", "Categorical", "Ordinal", "Continuous"],
    independent_var: ["None", "Binary/Dichotomous", "Categorical", "Continuous"],
    groups: ["1", "2", "More than 2"],
    distribution: ["Normal", "Non-normal", "Unsure"],
  },
};
const start = { dependent_var: "Binary/Dichotomous", independent_var: "None", groups: "1", distribution: "Normal" };
const score = { name: "score", answer: "Continuous", distinct: 200 };

describe("answersFromVariables", () => {
  it("uses the chosen outcome and grouping variable, with groups from its levels", () => {
    const site = { name: "site", answer: "Categorical", distinct: 3 };
    expect(answersFromVariables(start, schema, score, site)).toEqual({
      dependent_var: "Continuous", independent_var: "Categorical", groups: "More than 2", distribution: "Unsure",
    });
    const sex = { name: "sex", answer: "Binary/Dichotomous", distinct: 2 };
    expect(answersFromVariables(start, schema, score, sex).groups).toBe("2");
  });

  it("with no predictor answers None and one group", () => {
    expect(answersFromVariables({ ...start, groups: "2" }, schema, score, null)).toMatchObject({
      independent_var: "None", groups: "1",
    });
  });

  it("keeps fixed answers and answers a field does not offer", () => {
    const fixed = { ...schema, fixed: { dependent_var: "Binary/Dichotomous" } };
    const age = { name: "age", answer: "Discrete", distinct: 60 };
    const out = answersFromVariables(start, fixed, score, age);
    expect(out.dependent_var).toBe("Binary/Dichotomous");
    expect(out.independent_var).toBe("None");
    expect(out.groups).toBe("1");
  });
});
