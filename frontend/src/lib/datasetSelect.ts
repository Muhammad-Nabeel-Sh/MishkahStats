/**
 * Which dataset a page should open when the app has no valid current dataset.
 *
 * The engine marks one bundled example (`clinical_example`) as the default.
 * Falling back to the alphabetically first table made the app look like it
 * switched to a random dataset when new examples were added, so pages ask for
 * the explicit default first.
 */
import type { DatasetInfo } from "./types";

export function defaultDatasetId(datasets: DatasetInfo[]): string | null {
  if (!datasets.length) return null;
  return (datasets.find((d) => d.default) ?? datasets[0]).id;
}
