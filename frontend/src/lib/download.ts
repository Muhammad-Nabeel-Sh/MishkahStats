/**
 * Saving exports. In the desktop app every export asks where to save (the
 * `save_export` command shows the system save-as dialog and writes the file).
 * In a browser it uses the browser's save-as picker where there is one, and an
 * ordinary download otherwise.
 */

function inDesktop(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

/**
 * Save `blob`, suggesting `filename`. Resolves to false when the user
 * cancels the save dialog, true once the file is written (or, in a browser,
 * handed to the download).
 */
export async function saveBlob(blob: Blob, filename: string): Promise<boolean> {
  const name = filename || "export";
  if (inDesktop()) {
    const { invoke } = await import("@tauri-apps/api/core");
    const bytes = new Uint8Array(await blob.arrayBuffer());
    const path = await invoke<string | null>("save_export", bytes, {
      headers: { "x-file-name": encodeURIComponent(name) },
    });
    return path !== null;
  }
  const picked = await browserSave(blob, name);
  if (picked !== "unsupported") return picked;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
  return true;
}

type SavePicker = (opts: {
  suggestedName?: string;
  types?: { description: string; accept: Record<string, string[]> }[];
}) => Promise<{ createWritable(): Promise<{ write(b: Blob): Promise<void>; close(): Promise<void> }> }>;

/**
 * In browsers with the File System Access API (Chrome, Edge), ask where to
 * save with the browser's own save-as picker. "unsupported" means fall back
 * to a plain download: the API is missing, or the browser refused to show
 * the picker (it needs a recent click, which a slow export can outlast).
 */
async function browserSave(blob: Blob, name: string): Promise<boolean | "unsupported"> {
  const picker = (window as unknown as { showSaveFilePicker?: SavePicker }).showSaveFilePicker;
  if (typeof picker !== "function") return "unsupported";
  const ext = /\.([A-Za-z0-9]{1,8})$/.exec(name)?.[1];
  const mime = blob.type.split(";")[0] || "application/octet-stream";
  let handle;
  try {
    handle = await picker.call(window, {
      suggestedName: name,
      types: ext ? [{ description: `${ext.toUpperCase()} file`, accept: { [mime]: [`.${ext}`] } }] : undefined,
    });
  } catch (e) {
    if ((e as { name?: string })?.name === "AbortError") return false; // cancelled
    return "unsupported";
  }
  const out = await handle.createWritable();
  await out.write(blob);
  await out.close();
  return true;
}

/** Save text content (CSV, HTML, code) as a file. */
export function saveText(
  filename: string,
  text: string,
  mime = "text/plain",
): Promise<boolean> {
  return saveBlob(new Blob([text], { type: mime }), filename);
}

/** Turn a `data:` URL (base64 or percent-encoded) into a Blob. */
export function dataUrlToBlob(dataUrl: string): Blob {
  const comma = dataUrl.indexOf(",");
  const header = dataUrl.slice(5, comma); // after "data:"
  const payload = dataUrl.slice(comma + 1);
  const mime = header.split(";")[0] || "application/octet-stream";
  if (header.endsWith(";base64")) {
    return new Blob([base64Bytes(payload)], { type: mime });
  }
  return new Blob([decodeURIComponent(payload)], { type: mime });
}

/** Save a `data:` URL (such as a chart image) as a file. */
export function saveDataUrl(dataUrl: string, filename: string): Promise<boolean> {
  return saveBlob(dataUrlToBlob(dataUrl), filename);
}

/** Save a base64 payload (the R file export channel: DOCX/PDF/PPTX/PNG). */
export function downloadBase64(
  filename: string,
  mime: string,
  base64: string,
): Promise<boolean> {
  const blob = new Blob([base64Bytes(base64)], {
    type: mime || "application/octet-stream",
  });
  return saveBlob(blob, filename);
}

function base64Bytes(base64: string): Uint8Array<ArrayBuffer> {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  return bytes;
}
