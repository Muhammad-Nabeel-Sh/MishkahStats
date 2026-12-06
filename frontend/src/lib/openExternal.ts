/** Opens a web link outside the app: in the system browser in the desktop
 * app (tauri-plugin-opener; the capability allows only the project's GitHub
 * pages and gnu.org), in a new tab in a plain browser. */
export async function openExternal(url: string): Promise<void> {
  if (typeof window !== "undefined" && "__TAURI_INTERNALS__" in window) {
    const { openUrl } = await import("@tauri-apps/plugin-opener");
    await openUrl(url);
  } else {
    window.open(url, "_blank", "noopener");
  }
}

/** Click handler for an `<a href>` that should open outside the app. */
export function externalLink(e: MouseEvent): void {
  const a = e.currentTarget as HTMLAnchorElement;
  e.preventDefault();
  openExternal(a.href).catch(() => {});
}
