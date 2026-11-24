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

import { PHRASES } from "./i18n-phrases";
import { translatePhrase } from "./i18n";

describe("interface phrases", () => {
  it("every phrase has four non-empty translations", () => {
    for (const [en, tr] of Object.entries(PHRASES)) {
      expect(tr.length, en).toBe(4);
      for (const t of tr) expect(t.trim(), en).not.toBe("");
    }
  });

  it("falls back to English", () => {
    expect(translatePhrase("de", "Import")).toBe("Importieren");
    expect(translatePhrase("de", "Some new label")).toBe("Some new label");
    expect(translatePhrase("en", "Import")).toBe("Import");
  });
});
