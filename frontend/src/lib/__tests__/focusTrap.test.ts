// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { createFocusTrap, tabbables, trapFocus, type FocusTrap } from "../focus-trap";

let outside: HTMLButtonElement;
let root: HTMLDivElement;
let a: HTMLButtonElement;
let b: HTMLInputElement;
let c: HTMLButtonElement;
const traps: FocusTrap[] = [];

function trap(el: HTMLElement): FocusTrap {
  const t = createFocusTrap(el);
  traps.push(t);
  return t;
}

/** Dispatch Tab the way the browser would; returns false if the trap blocked the default move. */
function tab(shift = false): boolean {
  const target = (document.activeElement as HTMLElement | null) ?? document.body;
  return target.dispatchEvent(
    new KeyboardEvent("keydown", { key: "Tab", shiftKey: shift, bubbles: true, cancelable: true }),
  );
}

beforeEach(() => {
  document.body.innerHTML = `
    <button id="outside">Skip to main content</button>
    <div id="root" tabindex="-1">
      <button id="a">A</button>
      <button disabled>off</button>
      <input id="b" />
      <span tabindex="-1">not tabbable</span>
      <div hidden><button>hidden</button></div>
      <button id="c">C</button>
    </div>`;
  outside = document.getElementById("outside") as HTMLButtonElement;
  root = document.getElementById("root") as HTMLDivElement;
  a = document.getElementById("a") as HTMLButtonElement;
  b = document.getElementById("b") as HTMLInputElement;
  c = document.getElementById("c") as HTMLButtonElement;
});

afterEach(() => {
  while (traps.length) traps.pop()!.detach();
  document.body.innerHTML = "";
});

describe("tabbables", () => {
  it("skips disabled, negative tabindex and hidden elements", () => {
    expect(tabbables(root)).toEqual([a, b, c]);
  });
});

describe("createFocusTrap", () => {
  it("Tab on the last element wraps to the first", () => {
    trap(root);
    c.focus();
    expect(tab()).toBe(false);
    expect(document.activeElement).toBe(a);
  });

  it("Tab in the middle is left to the browser", () => {
    trap(root);
    a.focus();
    expect(tab()).toBe(true);
    expect(document.activeElement).toBe(a);
  });

  it("Shift+Tab on the first element wraps to the last", () => {
    trap(root);
    a.focus();
    expect(tab(true)).toBe(false);
    expect(document.activeElement).toBe(c);
  });

  it("Shift+Tab from the dialog container itself goes to the last element", () => {
    trap(root);
    root.focus();
    expect(tab(true)).toBe(false);
    expect(document.activeElement).toBe(c);
  });

  it("pulls focus back when it moves outside by another route", () => {
    trap(root);
    b.focus();
    outside.focus();
    expect(document.activeElement).toBe(b);
  });

  it("pulls focus back to the first element when nothing inside had focus", () => {
    trap(root);
    outside.focus();
    expect(document.activeElement).toBe(a);
  });

  it("does nothing while set(false), and resumes on set(true)", () => {
    const t = trap(root);
    t.set(false);
    c.focus();
    expect(tab()).toBe(true);
    outside.focus();
    expect(document.activeElement).toBe(outside);

    t.set(true);
    outside.blur();
    outside.focus();
    expect(document.activeElement).toBe(c);
  });

  it("does nothing after detach()", () => {
    const t = trap(root);
    t.detach();
    c.focus();
    expect(tab()).toBe(true);
    outside.focus();
    expect(document.activeElement).toBe(outside);
  });

  it("only the newest enabled trap acts when dialogs are stacked", () => {
    trap(root);
    const inner = document.createElement("div");
    inner.innerHTML = `<button id="x">X</button><button id="y">Y</button>`;
    document.body.appendChild(inner);
    const innerTrap = trap(inner);
    const x = document.getElementById("x") as HTMLButtonElement;
    const y = document.getElementById("y") as HTMLButtonElement;

    y.focus();
    expect(document.activeElement).toBe(y);
    expect(tab()).toBe(false);
    expect(document.activeElement).toBe(x);

    innerTrap.detach();
    traps.splice(traps.indexOf(innerTrap), 1);
    y.focus();
    expect(document.activeElement).toBe(a);
  });
});

describe("trapFocus action", () => {
  it("follows its enabled parameter and stops on destroy", () => {
    const action = trapFocus(root, false) as { update(v?: boolean): void; destroy(): void };
    c.focus();
    expect(tab()).toBe(true);

    action.update(true);
    expect(tab()).toBe(false);
    expect(document.activeElement).toBe(a);

    action.destroy();
    outside.focus();
    expect(document.activeElement).toBe(outside);
  });
});
