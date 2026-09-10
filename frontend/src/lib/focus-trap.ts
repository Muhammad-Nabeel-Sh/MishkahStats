import type { Action } from "svelte/action";

export interface FocusTrap {
  set(on: boolean): void;
  detach(): void;
}

const FOCUSABLE =
  'a[href], button:not([disabled]), textarea, input, select, [tabindex]:not([tabindex="-1"])';

export function createFocusTrap(root: HTMLElement): FocusTrap {
  let on = true;
  const handler = (e: FocusEvent) => {
    if (!on) return;
    const target = e.target as HTMLElement | null;
    if (target && root.contains(target)) return;
    const focusables = root.querySelectorAll<HTMLElement>(FOCUSABLE);
    if (!focusables.length) return;
    focusables[0].focus();
  };
  root.addEventListener("focusin", handler);
  return {
    set(value: boolean) {
      on = value;
    },
    detach() {
      root.removeEventListener("focusin", handler);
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