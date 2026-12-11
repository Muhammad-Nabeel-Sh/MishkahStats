import type { Action } from "svelte/action";

export interface FocusTrap {
  set(on: boolean): void;
  detach(): void;
}

const FOCUSABLE = [
  "a[href]",
  "area[href]",
  "button",
  "input:not([type=hidden])",
  "select",
  "textarea",
  "iframe",
  "summary",
  "[contenteditable]:not([contenteditable=false])",
  "[tabindex]",
].join(",");

/** Elements inside `root` that Tab can reach, in document order. */
export function tabbables(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE)).filter((el) => {
    if (el.tabIndex < 0) return false;
    if ((el as HTMLButtonElement).disabled) return false;
    if (el.closest("[inert],[hidden]")) return false;
    // checkVisibility covers display:none / visibility:hidden ancestors in the
    // webview; jsdom lacks it, so there everything counts as visible.
    const check = (el as HTMLElement & { checkVisibility?: (o?: object) => boolean })
      .checkVisibility;
    return check ? check.call(el, { visibilityProperty: true }) : true;
  });
}

interface Entry {
  root: HTMLElement;
  isOn: () => boolean;
}

// Traps are stacked: when one dialog opens another, only the newest enabled
// trap acts, so the inner dialog isn't fought over by the outer one.
const stack: Entry[] = [];

function topmost(): Entry | undefined {
  for (let i = stack.length - 1; i >= 0; i--) {
    const e = stack[i];
    if (e.isOn() && e.root.isConnected) return e;
  }
  return undefined;
}

/**
 * Keep keyboard focus inside `root` while the trap is on: Tab and Shift+Tab
 * wrap at the ends, and focus that lands outside by any other route
 * (programmatic focus, a click on the page behind) is pulled back in.
 */
export function createFocusTrap(root: HTMLElement): FocusTrap {
  let on = true;
  let last: HTMLElement | null = null;
  const entry: Entry = { root, isOn: () => on };
  stack.push(entry);

  const onKeydown = (e: KeyboardEvent) => {
    if (e.key !== "Tab" || e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
    if (topmost() !== entry) return;
    const active = document.activeElement as HTMLElement | null;
    const items = tabbables(root);
    if (!items.length) {
      // Nothing to move to: keep focus where it is rather than leave.
      e.preventDefault();
      if (!active || !root.contains(active)) root.focus();
      return;
    }
    const first = items[0];
    const end = items[items.length - 1];
    const inside = !!active && root.contains(active);
    if (e.shiftKey) {
      if (!inside || active === first || active === root) {
        e.preventDefault();
        end.focus();
      }
    } else if (!inside || active === end) {
      e.preventDefault();
      first.focus();
    }
  };

  const onFocusin = (e: FocusEvent) => {
    const target = e.target as Node | null;
    if (!target || target === document || root.contains(target)) {
      if (target instanceof HTMLElement && root.contains(target)) last = target;
      return;
    }
    if (topmost() !== entry) return;
    const back =
      last && last.isConnected && root.contains(last) ? last : (tabbables(root)[0] ?? root);
    back.focus();
  };

  document.addEventListener("keydown", onKeydown, true);
  document.addEventListener("focusin", onFocusin, true);

  return {
    set(value: boolean) {
      on = value;
    },
    detach() {
      document.removeEventListener("keydown", onKeydown, true);
      document.removeEventListener("focusin", onFocusin, true);
      const i = stack.indexOf(entry);
      if (i >= 0) stack.splice(i, 1);
    },
  };
}

export const trapFocus: Action<HTMLElement, boolean | undefined> = (
  node,
  enabled = true,
) => {
  const trap = createFocusTrap(node);
  trap.set(enabled);
  return {
    update(value: boolean | undefined) {
      trap.set(value ?? true);
    },
    destroy() {
      trap.detach();
    },
  };
};
