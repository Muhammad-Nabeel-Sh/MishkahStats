import { describe, expect, it } from "vitest";
import { LOCALES, MESSAGES, translate } from "./i18n";

describe("i18n", () => {
  const keys = Object.keys(MESSAGES.en).sort();

  it("every language has every message, none left empty", () => {
    for (const { code } of LOCALES) {
      expect(Object.keys(MESSAGES[code]).sort()).toEqual(keys);
      for (const k of keys) expect(MESSAGES[code][k as keyof typeof MESSAGES.en].trim()).not.toBe("");
    }
  });

  it("looks up by locale", () => {
    expect(translate("de", "page.data")).toBe("Daten");
    expect(translate("en", "page.data")).toBe("Data");
  });
});
