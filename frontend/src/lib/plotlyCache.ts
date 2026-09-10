const MAX_PNG_CACHE = 60;

export const plotlyPngCache = new Map<string, string>();

export function cachePng(key: string, dataUrl: string) {
  if (plotlyPngCache.has(key)) plotlyPngCache.delete(key);
  plotlyPngCache.set(key, dataUrl);
  if (plotlyPngCache.size > MAX_PNG_CACHE) {
    const oldest = plotlyPngCache.keys().next().value;
    if (oldest !== undefined) plotlyPngCache.delete(oldest);
  }
}