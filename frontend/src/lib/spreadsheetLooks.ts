// The spreadsheet's two looks (Univer): Mishkah dark and Cool light, switched
// from the sun/moon button in the sheet toolbar and remembered per machine.
import { defaultTheme } from "@univerjs/presets";

type Theme = typeof defaultTheme;
type Scale = Theme["gray"];

export type SheetLookId = "dark" | "light";

export interface SheetLook {
  id: SheetLookId;
  label: string;
  dark: boolean;
  theme: Theme;
  // Cell colours the app paints itself. In dark mode Univer inverts cell
  // colours on screen, so the light colours stored for the dark look show
  // dark, and the reverse.
  grid: string;
  header: { bg: string; fg: string };
  // Background for a cell whose edit the engine rejected.
  errorBg: string;
}

// The app's own neutrals (app.css: --bg #111111, --panel #262730,
// --border #3c3f4a, --muted #a3a8b8, --text #fafafa).
const appGray: Scale = {
  50: "#FAFAFA",
  100: "#E6E7EB",
  200: "#C9CCD5",
  300: "#A3A8B8",
  400: "#7F8597",
  500: "#5B6072",
  600: "#3C3F4A",
  700: "#2E303B",
  800: "#262730",
  900: "#111111",
};

// The app's accent blue (--accent #4097ff, --accent-strong #1f6fd1).
const appBlue: Scale = {
  50: "#EEF6FF",
  100: "#D9EBFF",
  200: "#B8D9FF",
  300: "#8CC2FF",
  400: "#5EAAFF",
  500: "#4097FF",
  600: "#1F6FD1",
  700: "#1A5DB0",
  800: "#174B8C",
  900: "#133C6F",
};

const slate: Scale = {
  50: "#F8FAFC",
  100: "#E8EDF3",
  200: "#D3DBE5",
  300: "#94A3B8",
  400: "#64748B",
  500: "#475569",
  600: "#334155",
  700: "#273449",
  800: "#1E293B",
  900: "#172033",
};

export const SHEET_LOOKS: Record<SheetLookId, SheetLook> = {
  dark: {
    id: "dark",
    label: "Mishkah dark",
    dark: true,
    theme: { ...defaultTheme, gray: appGray, primary: appBlue },
    grid: "#d6d8de",
    header: { bg: "#cdd9ec", fg: "#1a1a1a" },
    errorBg: "#f3c4c4",
  },
  light: {
    id: "light",
    label: "Cool light",
    dark: false,
    theme: { ...defaultTheme, gray: slate, primary: appBlue },
    grid: "#dde3ea",
    header: { bg: "#eaf2fd", fg: "#123a6b" },
    errorBg: "#fbd5d5",
  },
};

const KEY = "statsdesk.sheetLook";

export function loadLook(): SheetLook {
  let id: string | null = null;
  try {
    id = localStorage.getItem(KEY);
  } catch {
    /* storage unavailable */
  }
  return id === "light" ? SHEET_LOOKS.light : SHEET_LOOKS.dark;
}

export function saveLook(id: SheetLookId): void {
  try {
    localStorage.setItem(KEY, id);
  } catch {
    /* storage unavailable */
  }
}
