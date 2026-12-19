import { describe, expect, it, beforeEach } from "vitest";
import { get } from "svelte/store";
import { pendingProject, takeOpenedProject } from "../openedProject";
import { currentPage } from "../stores";

function fakeShell(name: string | null, bytes = new Uint8Array([80, 75, 3, 4]).buffer) {
  const calls: string[] = [];
  const invoke = async <T>(cmd: string): Promise<T> => {
    calls.push(cmd);
    if (cmd === "take_opened_project") return name as T;
    if (cmd === "opened_project_bytes") return bytes as T;
    throw new Error(`unexpected ${cmd}`);
  };
  return { invoke, calls };
}

describe("projects opened from the OS", () => {
  beforeEach(() => {
    pendingProject.set(null);
    currentPage.set("data");
  });

  it("hands a waiting project to the Output page", async () => {
    const shell = fakeShell("My Study.mishkah");
    expect(await takeOpenedProject(shell.invoke)).toBe(true);
    const file = get(pendingProject);
    expect(file?.name).toBe("My Study.mishkah");
    expect(new Uint8Array(await file!.arrayBuffer())).toEqual(new Uint8Array([80, 75, 3, 4]));
    expect(get(currentPage)).toBe("output");
    expect(shell.calls).toEqual(["take_opened_project", "opened_project_bytes"]);
  });

  it("does nothing when no project is waiting", async () => {
    const shell = fakeShell(null);
    expect(await takeOpenedProject(shell.invoke)).toBe(false);
    expect(get(pendingProject)).toBeNull();
    expect(get(currentPage)).toBe("data");
    expect(shell.calls).toEqual(["take_opened_project"]);
  });
});
