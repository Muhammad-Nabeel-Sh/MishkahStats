import { writable } from "svelte/store";

/** The Learn portal's sections, as served at /learn/<section>/ (website/learn, copied into the app). */
export type LearnSection = "course" | "labs" | "tutorials";

export const LEARN_SECTIONS: { id: LearnSection; label: string; hint: string }[] = [
  { id: "course", label: "Course", hint: "The whole app, chapter by chapter" },
  { id: "labs", label: "Labs", hint: "Classroom sessions with answers" },
  { id: "tutorials", label: "Tutorials", hint: "One task in 5 to 15 minutes" },
];

/** The section the Learn viewer shows, or null when it is closed. */
export const learnOpen = writable<LearnSection | null>(null);

export function learnUrl(section: LearnSection): string {
  return `/learn/${section}/index.html`;
}
