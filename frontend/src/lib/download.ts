/**
 * Trigger a browser download from a base64 payload (used by the R file export
 * channel: DOCX/PDF/PPTX/PNG produced by R actions).
 */
export function downloadBase64(
  filename: string,
  mime: string,
  base64: string,
): void {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
  const blob = new Blob([bytes], { type: mime || "application/octet-stream" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename || "export";
  a.click();
  URL.revokeObjectURL(url);
}
