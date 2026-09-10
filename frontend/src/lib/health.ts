import { writable } from "svelte/store";
import { checkEngineHealth } from "./api";

/** null = unknown/checking, true = engine reachable, false = engine offline */
export const engineOnline = writable<boolean | null>(null);

let timer: ReturnType<typeof setInterval> | null = null;

export function probeEngine(): void {
  checkEngineHealth().then((ok) => engineOnline.set(ok));
}

export function startHealthPolling(intervalMs = 5000): void {
  if (timer) return;
  probeEngine();
  timer = setInterval(probeEngine, intervalMs);
}

export function stopHealthPolling(): void {
  if (timer) {
    clearInterval(timer);
    timer = null;
  }
}