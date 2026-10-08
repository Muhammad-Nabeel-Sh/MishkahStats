import { activeDatasetId } from "./stores";
import { getRecommendedDataset } from "./api";

/**
 * Select the preset dataset that best illustrates a given analysis (or the
 * registry default). Returns the dataset id, or null if none/app not ready.
 */
export async function loadExampleDataset(testId: string): Promise<string | null> {
  try {
    const rec = await getRecommendedDataset(testId);
    activeDatasetId.set(rec.dataset_id);
    return rec.dataset_id;
  } catch {
    return null;
  }
}
