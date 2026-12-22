import { describe, expect, it } from "vitest";
import indexHtml from "../../../index.html?raw";
import { readFileSync } from "node:fs";
import splash from "../components/SplashScreen.svelte?raw";

// Read from disk: vitest replaces imported stylesheets with an empty module.
const bootCss = readFileSync("src/boot.css", "utf-8");

const sources = import.meta.glob("../components/*.svelte", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

describe("room for the window controls", () => {
  it("is not cancelled by an inline padding on any full-window view", () => {
    let views = 0;
    for (const [file, src] of Object.entries(sources)) {
      for (const rule of src.matchAll(/\.([\w-]+)\)?\s*\{[^{}]*padding-top:[^;]*--chrome-top/g)) {
        views += 1;
        const cls = rule[1];
        const tags = [...src.matchAll(/<\w+[^>]*>/g)]
          .map((m) => m[0])
          .filter((t) => new RegExp(`class(="[^"]*|:)\\b${cls}\\b`).test(t));
        for (const tag of tags) expect(tag, `${file} .${cls}`).not.toMatch(/style="[^"]*padding/);
      }
    }
    expect(views).toBeGreaterThan(15);
  });
});

describe("start-up screen (index.html)", () => {
  const shapes = (s: string) => [...s.matchAll(/ d="([^"]+)"/g)].map((m) => m[1]);

  it("draws the splash screen's mark", () => {
    const mark = splash.slice(splash.indexOf('<svg class="mark'), splash.indexOf("</svg>"));
    expect(shapes(indexHtml)).toEqual(shapes(mark));
  });

  it("runs the splash screen's animation with the same timing", () => {
    const timings = (s: string) =>
      [...s.matchAll(/animation: (?:boot-)?([a-z-]+ [\d.]+s [^;]+);/g)].map((m) =>
        m[1].replace(/calc\(([\d.]+s) - var\(--boot-elapsed, 0s\)\)/, "$1"),
      );
    const inSplash = timings(splash);
    const inBoot = timings(bootCss);
    expect(inBoot.length).toBeGreaterThan(8);
    for (const t of inBoot) expect(inSplash).toContain(t);
  });

  it("has no style element, which would tighten the desktop app's CSP", () => {
    expect(indexHtml.replace(/<!--[\s\S]*?-->/g, "")).not.toMatch(/<style/);
  });
});
